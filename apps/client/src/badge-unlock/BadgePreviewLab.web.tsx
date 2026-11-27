import React, { useEffect, useRef, useState } from 'react';
import { Activity, Layers, Monitor, Play, RotateCcw, Smartphone, Sparkles, Tablet, X } from 'lucide-react';
import { BadgeArt } from '../BadgeArt.web';
import type { PreviewViewportFrame } from './BadgeUnlockOverlay.web';
import {
  BadgeCanvasEngine,
  getActiveBadgeCanvasCount,
  subscribeActiveBadgeCanvasCount,
} from './canvas-engine';
import {
  ALL_BADGE_CATALOG,
  TIERS,
  TIER_ORDER,
  getBadgeVisualProfile,
  getTierConfig,
  type BadgeTierId,
} from './config';
import { useBadgeUnlock } from './controller.web';

export default function BadgePreviewLab({ onClose }: { onClose: () => void }) {
  const { playBadgeUnlock, enqueueBadgeUnlocks } = useBadgeUnlock();
  const [selectedId, setSelectedId] = useState<string>(ALL_BADGE_CATALOG[0].id);
  const [tierOverride, setTierOverride] = useState<BadgeTierId | 'default'>('default');
  const [reducedPreview, setReducedPreview] = useState(false);
  const [compactPreview, setCompactPreview] = useState(false);
  const [viewportFrame, setViewportFrame] = useState<PreviewViewportFrame>('fullscreen');
  const [leakReport, setLeakReport] = useState<string>('');
  const [activeLoops, setActiveLoops] = useState<number>(() => getActiveBadgeCanvasCount());
  const probeCanvasRef = useRef<HTMLCanvasElement>(null);

  const selectedBadge =
    ALL_BADGE_CATALOG.find((item) => item.id === selectedId) ?? ALL_BADGE_CATALOG[0];
  const resolvedTier =
    tierOverride === 'default' ? undefined : tierOverride;
  const profile = getBadgeVisualProfile(selectedBadge.id, resolvedTier);
  const tierConfig = getTierConfig(profile.tier);

  useEffect(() => {
    setActiveLoops(getActiveBadgeCanvasCount());
    return subscribeActiveBadgeCanvasCount((count) => {
      setActiveLoops(count);
    });
  }, []);

  const launchSelected = () => {
    playBadgeUnlock({
      badge: {
        id: selectedBadge.id,
        title: selectedBadge.title,
        description: selectedBadge.description,
      },
      contribution: selectedBadge.sampleContribution,
      mode: 'preview',
      tierOverride: resolvedTier,
      forceReducedMotion: reducedPreview,
      compactOverride: compactPreview,
      previewFrame: viewportFrame,
    });
  };

  const launchMultiQueue = () => {
    const picks = ['first-step', 'community-builder', 'changemaker'];
    enqueueBadgeUnlocks(
      picks.map((id) => {
        const entry = ALL_BADGE_CATALOG.find((item) => item.id === id) ?? ALL_BADGE_CATALOG[0];
        return {
          badge: { id: entry.id, title: entry.title, description: entry.description },
          contribution: entry.sampleContribution,
          mode: 'preview' as const,
          forceReducedMotion: reducedPreview,
          compactOverride: compactPreview,
          previewFrame: viewportFrame,
        };
      }),
    );
  };

  const launchAllSixTiers = () => {
    const representatives = [
      'first-step',
      'regular',
      'time-giver',
      'community-builder',
      'community-pillar',
      'changemaker',
    ];
    enqueueBadgeUnlocks(
      representatives.map((id) => {
        const entry = ALL_BADGE_CATALOG.find((item) => item.id === id) ?? ALL_BADGE_CATALOG[0];
        return {
          badge: { id: entry.id, title: entry.title, description: entry.description },
          contribution: entry.sampleContribution,
          mode: 'preview' as const,
          forceReducedMotion: reducedPreview,
          compactOverride: compactPreview,
          previewFrame: viewportFrame,
        };
      }),
    );
  };

  const runLeakStressTest = () => {
    const canvas = probeCanvasRef.current;
    if (!canvas) return;
    const before = getActiveBadgeCanvasCount();
    for (let i = 0; i < 10; i++) {
      const badge = ALL_BADGE_CATALOG[i % ALL_BADGE_CATALOG.length];
      const engine = new BadgeCanvasEngine({
        canvas,
        badgeId: badge.id,
      });
      engine.setViewport(1280, 720, 640, 320, 180);
      engine.start();
      engine.skipToSettled();
      engine.destroy();
    }
    const after = getActiveBadgeCanvasCount();
    setActiveLoops(after);
    setLeakReport(
      `10 open/close cycles completed. Active loops before: ${before}, after: ${after}.`,
    );
  };

  return (
    <div className="lh-preview-lab" role="region" aria-label="Badge unlock animation preview studio">
      <div className="lh-preview-lab-head">
        <div>
          <span className="rg-kicker">DEV &amp; SANDBOX ONLY · NO REAL BADGES GRANTED</span>
          <h2>Badge Unlock Animation Studio</h2>
          <p className="rg-body-copy">
            Test every badge, tier choreography, simultaneous queue, reduced motion, and responsive framing without altering any contribution records.
          </p>
        </div>
        <button type="button" className="rg-button" onClick={onClose}>
          <X size={15} /> Close studio
        </button>
      </div>

      <div className="lh-preview-lab-grid">
        <section className="rg-panel lh-preview-catalog">
          <h3>1. Select a badge ({ALL_BADGE_CATALOG.length})</h3>
          <div className="lh-preview-badge-list">
            {ALL_BADGE_CATALOG.map((item) => {
              const itemProfile = getBadgeVisualProfile(item.id);
              const itemTier = getTierConfig(itemProfile.tier);
              const active = item.id === selectedId;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`lh-preview-badge-item ${active ? 'selected' : ''}`}
                  aria-pressed={active}
                  onClick={() => setSelectedId(item.id)}
                >
                  <BadgeArt id={item.id} size={46} />
                  <span>
                    <strong>{item.title}</strong>
                    <small>{itemTier.label} · {itemProfile.motifLabel}</small>
                  </span>
                </button>
              );
            })}
          </div>
        </section>

        <section className="rg-panel lh-preview-controls">
          <h3>2. Configure animation &amp; launch</h3>
          <div className="lh-preview-summary">
            <BadgeArt id={selectedBadge.id} size={74} />
            <div>
              <span className={`lh-tier-tag lh-tier-tag--${profile.tier}`}>
                {tierConfig.label} · {tierConfig.rarityLabel}
              </span>
              <strong>{selectedBadge.title}</strong>
              <p>{selectedBadge.description}</p>
              <small>Motif: {profile.motifLabel} · Ring: {profile.ringStyle}</small>
            </div>
          </div>

          <div className="lh-actions" style={{ marginBottom: 10 }}>
            <button type="button" className="rg-button rg-primary" onClick={launchSelected}>
              <Play size={15} /> Play reveal
            </button>
            <button type="button" className="rg-button" onClick={launchMultiQueue}>
              <Layers size={15} /> Test 3-badge queue
            </button>
            <button type="button" className="rg-button" onClick={launchAllSixTiers}>
              <Sparkles size={15} /> Tour all 6 tiers
            </button>
          </div>

          <label className="rg-field">
            Animation group override
            <select
              value={tierOverride}
              onChange={(event) =>
                setTierOverride(event.target.value as BadgeTierId | 'default')
              }
            >
              <option value="default">
                Natural badge tier ({getTierConfig(getBadgeVisualProfile(selectedBadge.id).tier).label})
              </option>
              {TIER_ORDER.map((tid) => (
                <option key={tid} value={tid}>
                  {TIERS[tid].label} ({TIERS[tid].rarityLabel} · {(TIERS[tid].durationMs / 1000).toFixed(1)}s)
                </option>
              ))}
            </select>
          </label>

          <div className="lh-preview-frame-row" role="group" aria-label="Viewport preview frame">
            {(
              [
                { id: 'fullscreen', label: 'Full screen', Icon: Monitor },
                { id: 'tablet', label: 'Tablet 768', Icon: Tablet },
                { id: 'mobile', label: 'Mobile 390', Icon: Smartphone },
                { id: 'landscape', label: 'Landscape 667×375', Icon: Smartphone },
              ] as const
            ).map(({ id, label, Icon }) => (
              <button
                key={id}
                type="button"
                className="rg-button"
                aria-pressed={viewportFrame === id}
                onClick={() => setViewportFrame(id)}
              >
                <Icon size={14} /> {label}
              </button>
            ))}
          </div>

          <div className="lh-preview-toggles">
            <label className="rg-checkbox">
              <input
                type="checkbox"
                checked={reducedPreview}
                onChange={(event) => setReducedPreview(event.target.checked)}
              />
              Preview reduced-motion reveal
            </label>
            <label className="rg-checkbox">
              <input
                type="checkbox"
                checked={compactPreview}
                onChange={(event) => setCompactPreview(event.target.checked)}
              />
              Preview quick/compact timing
            </label>
          </div>

          <div className="lh-preview-diagnostics">
            <div>
              <Activity size={15} />
              <span>Active Canvas RAF loops: <strong>{activeLoops}</strong></span>
            </div>
            <button type="button" className="rg-button" onClick={runLeakStressTest}>
              <RotateCcw size={14} /> Run 10× open/close cleanup test
            </button>
            {leakReport && (
              <p className="rg-hint" role="status">
                {leakReport}
              </p>
            )}
            <canvas ref={probeCanvasRef} width={1} height={1} hidden aria-hidden="true" />
          </div>
        </section>
      </div>
    </div>
  );
}
