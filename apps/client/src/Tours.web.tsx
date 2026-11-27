import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {ArrowRight, CheckCircle2, Play, X} from 'lucide-react';
import BrandMark from './BrandMark.web';
import {findTourTarget, revealTourTarget, TourOverlay, useTourTarget} from './TourOverlay.web';
import {tours, tourById, progressKey, TOUR_VERSION, type TourStep} from './tour-registry';
import {readTourProgress, type SavedTour} from './tour-progress';

const mobileNavigation = ['nav-menu'];
const leavePlanner = ['planner-return'];
const mapAlternatives = ['resource-map-list','resource-map-empty'];

export type TourSnapshot = {
  page: string;
  detail: boolean;
  tab: string;
  planner: boolean;
  modal: string | null;
  busy: boolean;
};

function succeeded(step: TourStep, state: TourSnapshot) {
  const rule = step.success ?? '';
  if (rule.startsWith('page:')) {
    const page = rule.slice(5);
    return page === 'planner' ? state.planner : !state.planner && !state.detail && state.page === page;
  }
  if (rule.startsWith('tab:')) return state.detail && state.tab === rule.slice(4);
  if (rule === 'community-view') return !state.planner;
  if (rule === 'detail') return state.detail;
  if (rule === 'map-detail') return Boolean(findTourTarget('resource-map-request-detail'));
  if (rule === 'modal:create') return state.modal === 'create';
  if (rule === 'combine-items') return findTourTarget('combine-items')?.getAttribute('aria-selected') === 'true';
  return false;
}

export function TourExperience({actor, practice, snapshot, navigate, onClose, onReturn, initialTour = '', badgeActive = false}: {
  actor: string;
  practice: boolean;
  snapshot: TourSnapshot;
  navigate: (intent: string, signal?: AbortSignal) => Promise<void>;
  onClose: () => void;
  onReturn: () => void;
  initialTour?: string;
  badgeActive?: boolean;
}) {
  const key = progressKey(practice, actor);
  const storage = practice ? sessionStorage : localStorage;
  const [saved, setSaved] = useState(() => {
    try { return readTourProgress(storage.getItem(key), tours, TOUR_VERSION); } catch { return {}; }
  });
  const [tourId, setTourId] = useState(tourById(initialTour).id);
  const initialDefinition = tourById(initialTour);
  const initialRecord = initialTour && saved[initialDefinition.id]?.status !== 'completed' ? saved[initialDefinition.id] : undefined;
  const [index, setIndex] = useState(() => Math.max(0, initialDefinition.steps.findIndex(item => item.id === initialRecord?.stepId)));
  const [phase, setPhase] = useState<'library' | 'active' | 'completed'>(initialTour ? 'active' : 'library');
  const [prepared, setPrepared] = useState(false);
  const [problem, setProblem] = useState('');
  const [retry, setRetry] = useState(0);
  const trigger = useRef(document.activeElement as HTMLElement | null);
  const heading = useRef<HTMLHeadingElement>(null);
  const card = useRef<HTMLElement>(null);
  const armed = useRef(false);
  const completed = useRef<string[]>(initialRecord?.completedStepIds ?? []);
  const nav = useRef(navigate);
  const latest = useRef(snapshot);
  nav.current = navigate;
  latest.current = snapshot;

  const tour = tourById(tourId);
  const step = tour.steps[index];
  const active = phase === 'active' && !badgeActive;
  // A successful click can remove its control before the step advances. Don't
  // point back to a menu or the planner exit during that interval.
  const actionApplied = armed.current && Boolean(step.success) && succeeded(step, snapshot);
  const isNav = step.anchor.startsWith('nav-');
  const fallback = isNav ? (snapshot.planner ? leavePlanner : mobileNavigation) :
    step.anchor === 'host-something-good' ? mobileNavigation :
    step.anchor === 'resource-map-request' ? mapAlternatives : undefined;
  const target = useTourTarget(active && prepared && !actionApplied ? step.anchor : null, fallback, snapshot.modal === 'create');
  const substitute = target ? target.dataset.tourId !== step.anchor : false;
  const emptyMap = target?.dataset.tourId === 'resource-map-empty';
  const interactive = !emptyMap && (Boolean(step.success) || step.anchor === 'discover-search');
  const canContinue = (!step.success || emptyMap) && Boolean(target);
  const cue = !substitute ? '' : snapshot.planner ? 'Choose Back to community to return to the main navigation.' :
    emptyMap ? 'There are no requests in this area yet. When a reviewed organization publishes a request, you can see what’s needed, when it was confirmed, and where to help.' :
    target?.dataset.tourId === 'resource-map-list' ? 'Switch to List to see the requests you can open.' :
    'Open the navigation menu to find the control for this step.';
  const practiceLink = '/demo?sandbox=1&learn=' + tour.id;

  function persist(definition: typeof tour, at: number, status: SavedTour['status']) {
    const current = definition.steps[at];
    const record: SavedTour = {version:TOUR_VERSION, stepId:current.id, chapterId:current.chapter,
      completedStepIds:[...new Set(completed.current)], status, lastUpdatedAt:new Date().toISOString()};
    setSaved(old => {
      const next = {...old, [definition.id]:record};
      try { storage.setItem(key, JSON.stringify(next)); } catch {}
      return next;
    });
  }

  function prepareStep(at: number) {
    armed.current = false;
    setPrepared(false);
    setProblem('');
    setIndex(at);
    setPhase('active');
    setRetry(n => n + 1);
  }

  function start(id: string, resume = false) {
    const definition = tourById(id);
    const record = saved[definition.id];
    completed.current = resume && record ? [...record.completedStepIds] : [];
    const at = resume && record ? Math.max(0, definition.steps.findIndex(item => item.id === record.stepId)) : 0;
    setTourId(definition.id);
    prepareStep(at);
    persist(definition, at, 'active');
  }

  function advance() {
    completed.current.push(step.id);
    if (index < tour.steps.length - 1) {
      persist(tour, index + 1, 'active');
      prepareStep(index + 1);
    } else {
      persist(tour, index, 'completed');
      setPhase('completed');
    }
  }

  function exit() {
    if (phase === 'active') persist(tour, index, 'paused');
    onClose();
    if (trigger.current?.isConnected) trigger.current.focus({preventScroll:true});
    else document.querySelector<HTMLElement>('.lh-header-help')?.focus({preventScroll:true});
  }

  useEffect(() => {
    if (initialTour) persist(tour, index, 'active');
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented || badgeActive) return;
      event.preventDefault();
      exit();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  useLayoutEffect(() => {
    if (!badgeActive) heading.current?.focus({preventScroll:true});
  }, [active, phase, tourId, index, retry, badgeActive]);

  useEffect(() => {
    if (!active) return;
    if (step.practiceOnly && !practice) {
      setProblem('Open the Sandbox to try this with a fictional activity.');
      return;
    }
    const controller = new AbortController();
    const prepare = async () => {
      try {
        if (step.intent) await nav.current(step.intent, controller.signal);
        if (!controller.signal.aborted) setPrepared(true);
      } catch (error) {
        if (!controller.signal.aborted) setProblem((error as Error).message || 'This view couldn’t load. Try opening it again.');
      }
    };
    void prepare();
    return () => controller.abort();
  }, [active, tourId, index, retry, practice]);

  useEffect(() => {
    if (!active || !prepared || target) return;
    const timer = window.setTimeout(() => setProblem('The highlighted control couldn’t load here. Try opening this view again.'), 4500);
    return () => window.clearTimeout(timer);
  }, [active, prepared, target, index, retry]);

  useEffect(() => {
    if (!active || !step.success) return;
    // Read the canonical state after React and any API request have settled.
    const timer = window.setInterval(() => {
      if (!armed.current || latest.current.busy || !succeeded(step, latest.current)) return;
      armed.current = false;
      advance();
    }, 80);
    return () => window.clearInterval(timer);
  }, [active, tourId, index, retry]);

  if (badgeActive) return null;

  if (phase === 'library') {
    return (
      <div className="lh-tour lh-tour-library-backdrop" onMouseDown={event => {if (event.target === event.currentTarget) exit();}}>
        <section className="lh-tour-library" role="dialog" aria-modal="true" aria-labelledby="tour-library-title" onKeyDown={event => {
          if (event.key !== 'Tab') return;
          const controls = event.currentTarget.querySelectorAll<HTMLElement>('button:not(:disabled), a[href]');
          const first = controls[0];
          const last = controls[controls.length - 1];
          if (event.shiftKey && (document.activeElement === first || document.activeElement === heading.current)) {
            event.preventDefault();
            last?.focus();
          } else if (!event.shiftKey && document.activeElement === last) {
            event.preventDefault();
            first?.focus();
          }
        }}>
          <header>
            <h2 id="tour-library-title" ref={heading} tabIndex={-1}>Tutorials &amp; Tours</h2>
            <button type="button" className="rg-icon-button" aria-label="Close tutorials" onClick={exit}><X /></button>
          </header>
          <div className="lh-tour-library-grid">
            {tours.map(item => {
              const record = saved[item.id];
              const canResume = record && record.status !== 'completed' && (practice || item.id === 'core');
              const featured = item.id === 'core';
              return <article key={item.id} className={featured ? 'featured' : undefined}>
                {featured && <BrandMark size={46} />}
                <span>{item.audience} · ~{item.minutes} min{featured && ' · Recommended'}</span>
                <h3>{item.title}</h3>
                <p>{item.description}</p>
                <div>
                  {canResume && <button type="button" className="rg-button rg-primary" onClick={() => start(item.id, true)}><Play size={14} /> Resume</button>}
                  {!practice && !featured ? <a className="rg-button" href={'/demo?sandbox=1&learn=' + item.id}>
                    Start in Sandbox <ArrowRight size={14} />
                  </a> : <button type="button" className={featured && !canResume ? 'rg-button rg-primary' : 'rg-button'} onClick={() => start(item.id)}>
                    {record ? 'Restart' : featured ? 'Start the tour' : 'Start'} <ArrowRight size={14} />
                  </button>}
                </div>
              </article>;
            })}
          </div>
          {!practice && <footer><a className="rg-text-button" href="/demo?sandbox=1&learn=library">Practice in Sandbox <ArrowRight size={14} /></a></footer>}
        </section>
      </div>
    );
  }

  if (phase === 'completed') return (
    <aside className="lh-tour lh-tour-complete" role="dialog" aria-labelledby="tour-complete-title">
      <CheckCircle2 size={30} aria-hidden="true" />
      <h2 id="tour-complete-title" ref={heading} tabIndex={-1}>Tour complete</h2>
      <p>You finished {tour.title}.</p>
      <div className="lh-actions">
        <button type="button" className="rg-button rg-primary" onClick={() => {onClose(); void nav.current('page:discover');}}>Find an opportunity</button>
        {practice ? <a className="rg-button" href="/?account=create">Create Free Account</a> :
          <a className="rg-button" href="/demo?sandbox=1">Explore Sandbox</a>}
        <button type="button" className="rg-text-button" onClick={() => setPhase('library')}>Browse tours</button>
        <button type="button" className="rg-text-button" onClick={() => {onClose(); onReturn();}}>Back to what I was doing</button>
        <button type="button" className="rg-text-button" onClick={exit}>Close tour</button>
      </div>
    </aside>
  );

  return (
    <TourOverlay target={target} card={card} interactive={interactive}
      onTargetClick={() => { if (!substitute && step.success) armed.current = true; }}>
      <aside ref={card} className="lh-tour lh-tour-card" role="dialog" aria-labelledby="tour-step-title" aria-describedby="tour-step-description">
        <header>
          <span>{practice ? 'Fictional sandbox' : tour.title}</span>
        </header>
        <span className="lh-tour-step-count">Step {index + 1} of {tour.steps.length} · {step.chapter}</span>
        <progress max={tour.steps.length} value={index + 1} aria-label="Tour progress" />
        <h2 id="tour-step-title" ref={heading} tabIndex={-1}>{emptyMap ? 'Learn how map requests work' : step.title}</h2>
        <p id="tour-step-description">{emptyMap ? cue : step.body}</p>
        {cue && !emptyMap && <p className="lh-tour-instruction">{cue}</p>}
        {!target && problem && <div className="lh-tour-fallback">
          <p role="status">{problem}</p>
          <button type="button" className="rg-text-button" onClick={() => prepareStep(index)}>Try again</button>
          {!practice && <a className="rg-text-button" href={practiceLink}>Practice in Sandbox</a>}
        </div>}
        {!target && !problem && <p role="status">Finding the control…</p>}
        <div className="lh-tour-actions">
          <button type="button" className="rg-text-button" onClick={exit}>End tour</button>
          {target && <button type="button" className="rg-button" onClick={() => revealTourTarget(target, interactive)}>Go to highlight</button>}
          {canContinue && <button type="button" className="rg-button rg-primary" onClick={advance}>{index === tour.steps.length - 1 ? 'Finish' : 'Continue'} <ArrowRight size={14} /></button>}
        </div>
      </aside>
    </TourOverlay>
  );
}
