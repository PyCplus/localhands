import React, { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ArrowRight, LockKeyhole } from 'lucide-react';
import type { Badge } from '../community-api';
import { MintedBadge } from '../BadgeArt.web';
import { BadgeAudioEngine } from './audio';
import { BadgeCanvasEngine, type UnlockPhase } from './canvas-engine';
import { getBadgeVisualProfile, getTierConfig, type BadgeTierId } from './config';
import { useBadgeRevealPreferences } from './preferences';
import './badge-unlock.css';

export type PreviewViewportFrame = 'fullscreen' | 'tablet' | 'mobile' | 'landscape';

export interface BadgeUnlockOverlayProps {
  badge: Pick<Badge, 'id' | 'title' | 'description'>;
  contribution: string;
  mode?: 'award' | 'replay' | 'preview' | 'locked';
  tierOverride?: BadgeTierId;
  forceReducedMotion?: boolean;
  compactOverride?: boolean;
  previewFrame?: PreviewViewportFrame;
  queueIndex?: number;
  queueTotal?: number;
  busy?: boolean;
  error?: string | null;
  onDone: () => void;
  onImpact?: () => void;
}

export function BadgeUnlockOverlay({
  badge,
  contribution,
  mode = 'award',
  tierOverride,
  forceReducedMotion = false,
  compactOverride = false,
  previewFrame = 'fullscreen',
  queueIndex,
  queueTotal,
  busy = false,
  error = null,
  onDone,
  onImpact,
}: BadgeUnlockOverlayProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const engineRef = useRef<BadgeCanvasEngine | null>(null);
  const audioRef = useRef<BadgeAudioEngine | null>(null);
  const titleId = useId();

  const [prefs] = useBadgeRevealPreferences();
  const [osReduced, setOsReduced] = useState(() =>
    typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)').matches
      : false,
  );

  const effectiveReduced = osReduced || prefs.style === 'reduced' || forceReducedMotion;
  const effectiveCompact = prefs.style === 'compact' || compactOverride;


  const [phase, setPhase] = useState<UnlockPhase>(effectiveReduced ? 'settled' : 'anticipation');
  const [instantSettled, setInstantSettled] = useState(effectiveReduced);

  const profile = getBadgeVisualProfile(badge.id, tierOverride);
  const tier = getTierConfig(profile.tier);

  // Sync OS prefers-reduced-motion changes
  useEffect(() => {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return;
    const media = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setOsReduced(media.matches);
    media.addEventListener('change', onChange);
    return () => media.removeEventListener('change', onChange);
  }, []);

  // Manage audio engine
  useEffect(() => {
    const audio = new BadgeAudioEngine();
    audio.setEnabled(prefs.soundEnabled && !effectiveReduced);
    audioRef.current = audio;
    return () => {
      audio.dispose();
      audioRef.current = null;
    };
  }, []);

  useEffect(() => {
    audioRef.current?.setEnabled(prefs.soundEnabled && !effectiveReduced);
  }, [prefs.soundEnabled, effectiveReduced]);

  // Native <dialog> top-layer mounting, scroll lock, and focus restoration
  useLayoutEffect(() => {
    const node = dialogRef.current;
    if (!node) return;
    const previousFocus = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    if (!node.open) {
      node.showModal();
    }
    document.body.style.overflow = 'hidden';
    return () => {
      if (node.open) node.close();
      document.body.style.overflow = previousOverflow;
      previousFocus?.focus?.({ preventScroll: true });
    };
  }, []);

  const measureAndSyncViewport = useCallback(() => {
    const engine = engineRef.current;
    const stageEl = stageRef.current;
    const sceneEl = sceneRef.current;
    if (!engine) return;
    const sceneRect = sceneEl?.getBoundingClientRect();
    const w = sceneRect && sceneRect.width > 0 ? sceneRect.width : window.innerWidth || 1280;
    const h = sceneRect && sceneRect.height > 0 ? sceneRect.height : window.innerHeight || 720;
    let cx = w / 2;
    let cy = h * 0.42;
    let radius = Math.min(w, h) * 0.25;
    if (stageEl) {
      const rect = stageEl.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        cx = (sceneRect ? rect.left - sceneRect.left : rect.left) + rect.width / 2;
        cy = (sceneRect ? rect.top - sceneRect.top : rect.top) + rect.height / 2;
        radius = Math.min(rect.width, rect.height) * 0.5;
      }
    }
    engine.setViewport(w, h, cx, cy, radius);
  }, []);

  // Initialize & run Canvas 2D engine for each reveal take
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    setInstantSettled(effectiveReduced);
    setPhase(effectiveReduced ? 'settled' : 'anticipation');

    const engine = new BadgeCanvasEngine({
      canvas,
      badgeId: badge.id,
      tierOverride,
      compact: effectiveCompact,
      reducedMotion: effectiveReduced,
      onPhaseChange: (nextPhase) => {
        setPhase(nextPhase);
        if (nextPhase === 'charge') {
          audioRef.current?.playBuildup(profile.tier);
        } else if (nextPhase === 'reveal') {
          audioRef.current?.playReveal(profile.tier);
        }
      },
      onSettled: () => {
        setPhase('settled');
      },
    });
    engineRef.current = engine;
    measureAndSyncViewport();
    engine.start();

    const onResize = () => measureAndSyncViewport();
    window.addEventListener('resize', onResize);

    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== 'undefined' && stageRef.current) {
      observer = new ResizeObserver(() => measureAndSyncViewport());
      observer.observe(stageRef.current);
    }

    return () => {
      window.removeEventListener('resize', onResize);
      observer?.disconnect();
      engine.destroy();
      if (engineRef.current === engine) {
        engineRef.current = null;
      }
    };
  }, [badge.id, tierOverride, effectiveCompact, effectiveReduced, measureAndSyncViewport, profile.tier]);

  const isRevealed = phase === 'reveal' || phase === 'settled' || instantSettled;


  const sceneStyle = {
    '--award-tint': profile.primary,
    '--tier-pill-bg': tier.pillBg,
    '--tier-pill-border': tier.pillBorder,
    '--tier-pill-text': tier.pillText,
    '--tier-pill-glow': tier.pillGlow,
  } as React.CSSProperties;

  return createPortal(
    <dialog
      className="lh-award-dialog"
      ref={dialogRef}
      data-preview-frame={mode === 'preview' && previewFrame !== 'fullscreen' ? previewFrame : undefined}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) onDone();
      }}
    >
      <div
        ref={sceneRef}
        className={
          'lh-award-scene' +
          (instantSettled ? ' is-instant' : '') +
          (effectiveReduced ? ' is-reduced' : '')
        }
        data-mode={mode}
        data-tier={profile.tier}
        data-phase={phase}
        data-revealed={isRevealed ? 'true' : 'false'}
        style={sceneStyle}
      >
        <canvas className="lh-award-canvas" ref={canvasRef} aria-hidden="true" />
        <div className="lh-award-body">
          <div className="lh-award-stage" ref={stageRef} aria-hidden="true">
            <div className="lh-award-stage-halo" />
            <div className="lh-award-medal-wrap">
              <div className="lh-award-medal">
                <MintedBadge id={badge.id} />
              </div>
            </div>
            <div className="lh-award-glint" />
            {mode==='locked' && <span className="lh-locked-seal" aria-hidden="true"><LockKeyhole className="lh-badge-lock"/></span>}
            
          </div>

          <div className="lh-award-copy">
            <h2 id={titleId}>{badge.title}</h2>
            <p>{badge.description}</p>
            {mode==='locked'&&<div className="lh-award-source"><span>Locked preview</span><span>Preview of a badge you can earn</span></div>}
          </div>
        </div>

        <footer className="lh-award-controls">
          {queueTotal && queueTotal>1 && <small className="lh-award-queue-pill">{queueIndex} of {queueTotal}</small>}
          {error && <div role="alert">{error}</div>}
          <div>
            <button type="button" className="lh-award-done" disabled={busy} onClick={onDone}>
              Done <ArrowRight size={16} />
            </button>
          </div>
        </footer>

        <div className="sr-only" aria-live="polite" style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap' }}>
          {badge.title+'. '+badge.description+(mode==='locked'?'. Locked preview. Preview of a badge you can earn.':'')}
        </div>
      </div>
    </dialog>,
    document.body,
  );
}

