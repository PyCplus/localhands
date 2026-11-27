import React, {useId, useLayoutEffect, useRef, useState} from 'react';
import {createPortal} from 'react-dom';
import './tours.css';

type Point = {x: number; y: number};
type Box = {left: number; top: number; right: number; bottom: number};
const focusable = 'button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), summary, [tabindex]:not([tabindex="-1"])';
const overflowClip = /^(auto|scroll|hidden|clip|overlay)$/;

function hasLayout(element: HTMLElement) {
  return !!element.getClientRects().length && !element.closest('[hidden], [inert]') &&
    getComputedStyle(element).visibility === 'visible';
}

export function findTourTarget(id: string, root: ParentNode = document) {
  return Array.from(root.querySelectorAll<HTMLElement>(`[data-tour-id="${id}"]`)).find(hasLayout) ?? null;
}

function reveal(target: HTMLElement, behavior: ScrollBehavior) {
  // Scrolling a viewport-fixed button can move an otherwise visible phone layout
  // sideways when a sibling panel temporarily overflows during its entrance.
  if (getComputedStyle(target).position === 'fixed') {
    const box = target.getBoundingClientRect();
    const screen = viewport();
    if (box.left >= screen.left && box.right <= screen.right &&
        box.top >= screen.top && box.bottom <= screen.bottom) return;
  }
  target.scrollIntoView({block:'center', inline:'nearest', behavior});
}

export function revealTourTarget(target: HTMLElement, interactive = true) {
  reveal(target, window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth');
  if (interactive && target.matches(focusable)) target.focus({preventScroll:true});
}

// Resolve the current control even if it sits outside the viewport or a scroll panel.
export function useTourTarget(id: string | null, fallback?: readonly string[], modalOnly = false) {
  const [match, setMatch] = useState<{id:string; element:HTMLElement | null}>();
  useLayoutEffect(() => {
    if (!id) return;
    let frame = 0;
    const update = () => {
      const root = modalOnly ? document.querySelector('.rg-dialog') : document;
      const element = root ? (findTourTarget(id, root) ?? fallback?.map(candidate => findTourTarget(candidate, root)).find(Boolean) ?? null) : null;
      setMatch(previous => previous?.id === id && previous.element === element ? previous : {id, element});
    };
    const schedule = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(update);
    };
    update();
    const observer = new MutationObserver(records => {
      if (records.some(record => !(record.target instanceof Element && record.target.closest('.lh-tour')))) schedule();
    });
    observer.observe(document.body, {childList:true, subtree:true, attributes:true,
      attributeFilter:['data-tour-id', 'class', 'hidden', 'disabled', 'aria-expanded', 'aria-selected', 'aria-pressed']});
    window.addEventListener('resize', schedule);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      window.removeEventListener('resize', schedule);
    };
  }, [id, fallback, modalOnly]);
  return id && match?.id === id && match.element?.isConnected ? match.element : null;
}

function clip(box: Box, bounds: Box) {
  return {left:Math.max(box.left, bounds.left), top:Math.max(box.top, bounds.top),
    right:Math.min(box.right, bounds.right), bottom:Math.min(box.bottom, bounds.bottom)};
}

function viewport(): Box {
  // Fixed positions and DOMRects use layout coordinates. A mobile browser can
  // pan its smaller visible viewport within that layout without changing scrollX.
  const view = window.visualViewport;
  const left = view?.offsetLeft ?? 0;
  const top = view?.offsetTop ?? 0;
  return {left, top, right:left + (view?.width ?? document.documentElement.clientWidth),
    bottom:top + (view?.height ?? window.innerHeight)};
}

function clippingParents(target: HTMLElement) {
  const parents: {element: HTMLElement; clipsX: boolean; clipsY: boolean}[] = [];
  for (let parent = target.parentElement; parent && parent !== document.body; parent = parent.parentElement) {
    const style = getComputedStyle(parent);
    const clipsX = overflowClip.test(style.overflowX);
    const clipsY = overflowClip.test(style.overflowY);
    if (clipsX || clipsY) parents.push({element:parent, clipsX, clipsY});
  }
  return parents;
}

function viewingArea(screen: Box, parents: ReturnType<typeof clippingParents>, header: Element | null) {
  const area = {...screen};
  for (const {element, clipsX, clipsY} of parents) {
    const bounds = element.getBoundingClientRect();
    if (clipsX) {
      const left = bounds.left + element.clientLeft;
      area.left = Math.max(area.left, left);
      area.right = Math.min(area.right, left + element.clientWidth);
    }
    if (clipsY) {
      const top = bounds.top + element.clientTop;
      area.top = Math.max(area.top, top);
      area.bottom = Math.min(area.bottom, top + element.clientHeight);
    }
  }
  if (header) area.top = Math.max(area.top, header.getBoundingClientRect().bottom);
  return area;
}

function inset(box: Box, amount: number): Box {
  return {left:box.left + amount, top:box.top + amount, right:box.right - amount, bottom:box.bottom - amount};
}

function hasArea(box: Box) {
  return box.left < box.right && box.top < box.bottom;
}

function center(box: Box): Point {
  return {x:(box.left + box.right) / 2, y:(box.top + box.bottom) / 2};
}

function clampPoint(point: Point, box: Box): Point {
  return {x:Math.min(box.right, Math.max(box.left, point.x)), y:Math.min(box.bottom, Math.max(box.top, point.y))};
}

function placeCard(card: HTMLElement, box: Box | null, edge: Point | null) {
  const gap = 12;
  const screen = viewport();
  const width = card.offsetWidth;
  const height = card.offsetHeight;
  const minLeft = screen.left + gap;
  const minTop = screen.top + gap;
  const maxLeft = Math.max(minLeft, screen.right - width - gap);
  const maxTop = Math.max(minTop, screen.bottom - height - gap);
  if (!box && !edge && card.style.left && card.style.top) {
    // Keep the card in place while the destination loads or a control is replaced.
    card.style.left = `${Math.max(minLeft, Math.min(maxLeft, parseFloat(card.style.left)))}px`;
    card.style.top = `${Math.max(minTop, Math.min(maxTop, parseFloat(card.style.top)))}px`;
    return;
  }
  const x = Math.max(minLeft, Math.min(maxLeft, box?.left ?? maxLeft));
  const y = Math.max(minTop, Math.min(maxTop, box?.top ?? maxTop));
  const positions = box ? [48, gap].flatMap(offset => [
    [box.right + offset, y], [box.left - width - offset, y],
    [x, box.bottom + offset], [x, box.top - height - offset],
  ]) : [];
  const fit = positions.find(([left, top]) => left >= minLeft && left <= maxLeft && top >= minTop && top <= maxTop);
  const putAtTop = box ? box.top - screen.top > screen.bottom - box.bottom : edge && edge.y > center(screen).y;
  const [left, top] = fit ?? [maxLeft, putAtTop ? minTop : maxTop];
  card.style.left = `${left}px`;
  card.style.top = `${top}px`;
}

// All other controls are guarded at capture time. The shading stays transparent to wheel,
// touch panning, and scrollbar interaction, including inside a dialog or results list.
function useTourInteraction(target: HTMLElement | null, card: React.RefObject<HTMLElement | null>,
  interactive: boolean, targetReady: React.RefObject<boolean>, onTargetClick?: () => void) {
  const callback = useRef(onTargetClick);
  callback.current = onTargetClick;
  useLayoutEffect(() => {
    const location = (node: EventTarget | null) => {
      if (!(node instanceof Node)) return null;
      if (card.current?.contains(node)) return 'guide';
      if (interactive && targetReady.current && target?.contains(node)) return 'target';
      return null;
    };
    const block = (event: Event) => {
      event.preventDefault();
      event.stopImmediatePropagation();
    };
    const guard = (event: Event) => {
      const region = location(event.target);
      if (!region || (event.type !== 'click' && region === 'target')) block(event);
      else if (region === 'target') callback.current?.();
    };
    const guardPointer = (event: PointerEvent) => {
      if (!location(event.target)) event.stopImmediatePropagation();
    };
    const keepFocus = (event: FocusEvent) => {
      if (!location(event.target)) card.current?.querySelector<HTMLElement>('h2')?.focus({preventScroll:true});
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Tab') {
        const controls = Array.from(card.current?.querySelectorAll<HTMLElement>(focusable) ?? []).filter(hasLayout);
        if (interactive && targetReady.current && target?.matches(focusable)) controls.unshift(target);
        if (!controls.length) return;
        const index = controls.indexOf(document.activeElement as HTMLElement);
        const next = controls[index < 0 ? (event.shiftKey ? controls.length - 1 : 0) :
          (index + (event.shiftKey ? -1 : 1) + controls.length) % controls.length];
        block(event);
        if (next === target) reveal(target, 'instant');
        next.focus({preventScroll:true});
      } else if (event.key === 'Enter' || event.key === ' ') {
        if (!location(event.target)) block(event);
      } else if (target?.getAttribute('role') === 'tab' && location(event.target) === 'target' &&
        ['ArrowLeft','ArrowRight','Home','End'].includes(event.key)) {
        // The tab strip normally changes panels on arrow keys. This step owns one tab only.
        block(event);
      }
    };
    const actions = ['click','auxclick','contextmenu','submit'];
    const pointerEvents = ['pointerdown','pointerup','mousedown','mouseup'] as const;
    for (const name of actions) document.addEventListener(name, guard, true);
    for (const name of pointerEvents) document.addEventListener(name, guardPointer as EventListener, true);
    document.addEventListener('focusin', keepFocus, true);
    document.addEventListener('keydown', key, true);
    return () => {
      for (const name of actions) document.removeEventListener(name, guard, true);
      for (const name of pointerEvents) document.removeEventListener(name, guardPointer as EventListener, true);
      document.removeEventListener('focusin', keepFocus, true);
      document.removeEventListener('keydown', key, true);
    };
  }, [target, card, interactive, targetReady]);
}

export function TourOverlay({target, card, interactive = false, coveredEntrance = false, onTargetReady, onTargetClick, children}: {
  target: HTMLElement | null;
  card: React.RefObject<HTMLElement | null>;
  interactive?: boolean;
  coveredEntrance?: boolean;
  onTargetReady?: () => void;
  onTargetClick?: () => void;
  children: React.ReactNode;
}) {
  const shade = useRef<HTMLDivElement>(null);
  const spotlight = useRef<HTMLDivElement>(null);
  const offscreen = useRef<HTMLDivElement>(null);
  const strip = useRef<SVGRectElement>(null);
  const pointer = useRef<Point | null>(null);
  const pattern = useId();
  const [outsideView, setOutsideView] = useState(false);
  const targetReady = useRef(false);
  const entrance = useRef(coveredEntrance);
  const readyCallback = useRef(onTargetReady);
  entrance.current = coveredEntrance;
  readyCallback.current = onTargetReady;

  useTourInteraction(target, card, interactive, targetReady, onTargetClick);

  useLayoutEffect(() => {
    let frame = 0;
    let alignUntil = performance.now() + 2500;
    let phase: 'settling' | 'scrolling' | 'ready' = target ? 'settling' : 'ready';
    let phaseStarted = performance.now();
    let lastPosition = '';
    let stableSince = phaseStarted;
    let corrected = false;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const coarse = window.matchMedia('(pointer: coarse)');
    let parents = target ? clippingParents(target) : [];
    const header = target?.closest('.rg-dialog')?.querySelector(':scope > header') ??
      (target && !target.closest('.rg-topbar') ? document.querySelector('.rg-topbar') : null);
    const stickyHeader = target && header?.contains(target) ? null : header;
    let visible: Box | null = null;
    let projected: Point | null = null;
    let edgeLabel = '';
    let lastLayout = '';
    let lastPointer: Point | null = null;
    let lastOffscreen: boolean | undefined;

    function finishPositioning() {
      phase = 'ready';
      if (!target || targetReady.current) return;
      targetReady.current = true;
      target.classList.add('lh-tour-target');
      readyCallback.current?.();
    }

    function cancelScroll() {
      window.scrollTo({left:window.scrollX, top:window.scrollY, behavior:'instant'});
      for (const {element} of parents) {
        element.scrollTo({left:element.scrollLeft, top:element.scrollTop, behavior:'instant'});
      }
    }

    function stopAligning() {
      if (entrance.current) return;
      alignUntil = 0;
      if (phase === 'scrolling') cancelScroll();
      finishPositioning();
    }

    function touchOrScrollbar(event: PointerEvent) {
      if (event.pointerType === 'touch' || event.clientX >= document.documentElement.clientWidth) stopAligning();
    }

    function useScrollKeys(event: KeyboardEvent) {
      if (['ArrowDown','ArrowUp','PageDown','PageUp','Home','End'].includes(event.key)) stopAligning();
    }

    function updatePositioning(bounds: Box, area: Box, now: number) {
      if (!target || !hasArea(bounds)) return;
      const position = [bounds.left, bounds.top, bounds.right, bounds.bottom].map(Math.round).join(',');
      if (position !== lastPosition) {
        lastPosition = position;
        stableSince = now;
      }
      const clipped = clip(bounds, area);
      const fullyVisible = hasArea(clipped) && clipped.left === bounds.left && clipped.top === bounds.top &&
        clipped.right === bounds.right && clipped.bottom === bounds.bottom;
      // Keep quiet while the destination is moving. Wait briefly for entering tabs
      // and lazy content, then start one scroll instead of restarting it each frame.
      if (phase === 'settling') {
        const settled = now - stableSince >= (entrance.current ? 140 : 85);
        if (!settled && now - phaseStarted < 420) return;
        if (fullyVisible) {
          finishPositioning();
          return;
        }
        phase = 'scrolling';
        phaseStarted = now;
        stableSince = now;
        const behavior = entrance.current || reduced.matches ? 'instant' : 'smooth';
        reveal(target, behavior);
        if (behavior === 'instant') {
          // Sample the settled position on the next frame, including nested lists.
          lastPosition = '';
        }
        return;
      }
      if (phase === 'scrolling') {
        if ((now - phaseStarted >= 130 && now - stableSince >= 90) || now - phaseStarted >= 1050) {
          if (!hasArea(clipped) && !corrected && now < alignUntil) {
            corrected = true;
            phase = 'settling';
            phaseStarted = stableSince = now;
          } else finishPositioning();
        }
        return;
      }
      // Correct one late layout shift during entry. Wheel, touch, and keyboard
      // input hand scrolling back to the visitor immediately.
      if (!hasArea(clipped) && !corrected && now < alignUntil) {
        corrected = true;
        phase = 'settling';
        phaseStarted = stableSince = now;
        targetReady.current = false;
        target.classList.remove('lh-tour-target');
      }
    }

    function draw() {
      if (!strip.current) return;
      const end = projected ?? (visible && center(visible));
      if (!end) {
        strip.current.setAttribute('width', '0');
        return;
      }
      const panel = card.current?.getBoundingClientRect();
      const screen = inset(viewport(), 10);
      const fallback = panel ? clampPoint(end, panel) : center(screen);
      // Aim from the cursor. A short offset from the card keeps the cue readable on touch.
      const anchored = clampPoint({x:fallback.x, y:fallback.y}, screen);
      let origin = !reduced.matches && !coarse.matches ? (pointer.current ?? anchored) : anchored;
      if (Math.hypot(end.x - origin.x, end.y - origin.y) < 27 && projected) {
        origin = center(screen);
      }
      const dx = end.x - origin.x;
      const dy = end.y - origin.y;
      const distance = Math.hypot(dx, dy);
      const edgeRatio = visible && distance ? 1 / Math.max(
        Math.abs(dx) / ((visible.right - visible.left) / 2),
        Math.abs(dy) / ((visible.bottom - visible.top) / 2),
      ) : 0;
      const length = Math.max(0, distance * (1 - edgeRatio) - 13);
      strip.current.setAttribute('width', String(length));
      strip.current.setAttribute('transform', `translate(${origin.x} ${origin.y}) rotate(${Math.atan2(dy, dx) * 180 / Math.PI})`);
    }

    function layout() {
      const screen = viewport();
      visible = null;
      projected = null;
      edgeLabel = '';
      if (target?.isConnected) {
        const bounds = target.getBoundingClientRect();
        const area = viewingArea(screen, parents, stickyHeader);
        const clipped = clip(bounds, area);
        updatePositioning(bounds, area, performance.now());
        if (phase === 'ready' && hasArea(clipped)) {
          visible = clip(inset(clipped, -4), inset(screen, 2));
        } else if (phase === 'ready' && hasArea(bounds)) {
          const near = inset(area, 14);
          const actual = center(bounds);
          projected = clampPoint(actual, hasArea(near) ? near : inset(screen, 14));
          const dx = actual.x - projected.x;
          const dy = actual.y - projected.y;
          edgeLabel = Math.abs(dy) >= Math.abs(dx) ? (dy < 0 ? 'Scroll up' : 'Scroll down') :
            (dx < 0 ? 'Scroll left' : 'Scroll right');
          projected.x = Math.max(screen.left + 48, Math.min(screen.right - 48, projected.x));
        }
      }
      const panel = card.current;
      const key = [visible?.left, visible?.top, visible?.right, visible?.bottom, projected?.x, projected?.y,
        edgeLabel, screen.left, screen.top, screen.right, screen.bottom, panel?.offsetWidth, panel?.offsetHeight].join(',');
      if (key === lastLayout) {
        if (lastPointer !== pointer.current) draw();
        lastPointer = pointer.current;
        return;
      }
      lastLayout = key;
      lastPointer = pointer.current;
      if (Boolean(projected) !== lastOffscreen) {
        lastOffscreen = Boolean(projected);
        setOutsideView(lastOffscreen);
      }
      if (shade.current) shade.current.hidden = !!visible;
      if (spotlight.current) {
        spotlight.current.hidden = !visible;
        if (visible) Object.assign(spotlight.current.style, {left:`${visible.left}px`, top:`${visible.top}px`,
          width:`${visible.right - visible.left}px`, height:`${visible.bottom - visible.top}px`});
      }
      if (offscreen.current) {
        offscreen.current.hidden = !projected;
        if (projected) {
          offscreen.current.textContent = edgeLabel;
          offscreen.current.style.left = `${projected.x}px`;
          offscreen.current.style.top = `${projected.y}px`;
        }
      }
      if (panel) placeCard(panel, visible, projected);
      draw();
    }

    // A control can move during an entrance animation, sticky scroll, or an image/font
    // layout shift without resizing. Match the outline and chevrons to each painted frame.
    const track = () => {
      layout();
      frame = requestAnimationFrame(track);
    };
    const resize = () => {
      if (target) parents = clippingParents(target);
      layout();
    };
    const move = (event: PointerEvent) => {
      pointer.current = event.pointerType === 'touch' ? null : {x:event.clientX, y:event.clientY};
    };
    layout();
    if (target) frame = requestAnimationFrame(track);
    const cardResize = new ResizeObserver(layout);
    if (card.current) cardResize.observe(card.current);
    window.addEventListener('wheel', stopAligning, {passive:true});
    window.addEventListener('pointerdown', touchOrScrollbar, true);
    window.addEventListener('keydown', useScrollKeys, true);
    window.addEventListener('resize', resize);
    window.visualViewport?.addEventListener('resize', resize);
    window.visualViewport?.addEventListener('scroll', layout);
    window.addEventListener('pointermove', move, {passive:true});
    reduced.addEventListener('change', draw);
    return () => {
      if (phase === 'scrolling') cancelScroll();
      target?.classList.remove('lh-tour-target');
      targetReady.current = false;
      cardResize.disconnect();
      cancelAnimationFrame(frame);
      window.removeEventListener('wheel', stopAligning);
      window.removeEventListener('pointerdown', touchOrScrollbar, true);
      window.removeEventListener('keydown', useScrollKeys, true);
      window.removeEventListener('resize', resize);
      window.visualViewport?.removeEventListener('resize', resize);
      window.visualViewport?.removeEventListener('scroll', layout);
      window.removeEventListener('pointermove', move);
      reduced.removeEventListener('change', draw);
    };
  }, [target, card]);

  return createPortal(<>
    <div className="lh-tour lh-tour-overlay" aria-hidden="true">
      <div ref={shade} className="lh-tour-shade" />
      <div ref={spotlight} className="lh-tour-spotlight" hidden />
      <div ref={offscreen} className="lh-tour-edge" hidden />
      <svg className="lh-tour-chevron-strip">
        <defs>
          <pattern id={pattern} width="22" height="22" y="-11" patternUnits="userSpaceOnUse">
            <path className="lh-tour-chevron" d="M -17 4 l 7 7 -7 7 M 5 4 l 7 7 -7 7" />
          </pattern>
        </defs>
        <rect ref={strip} x="9" y="-11" width="0" height="22" fill={`url(#${pattern})`} />
      </svg>
    </div>
    <div className="lh-tour-sr" role="status">{outsideView ? 'The highlight is outside your view. Use Go to highlight to return to it.' : ''}</div>
    {children}
  </>, document.body);
}
