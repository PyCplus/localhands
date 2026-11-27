import {
  getBadgeVisualProfile,
  getTierConfig,
  type BadgeMotifId,
  type BadgeParticleShape,
  type BadgeTierId,
  type BadgeVisualProfile,
  type TierConfig,
} from './config';

export type UnlockPhase = 'anticipation' | 'charge' | 'pause' | 'reveal' | 'settled';

interface Rgb {
  r: number;
  g: number;
  b: number;
}

interface Particle {
  angle: number;
  orbitSpeed: number;
  radiusNorm: number; // fraction of diagRadius
  targetRadiusNorm: number;
  size: number;
  depth: number; // parallax 0.35 .. 1.35
  alpha: number;
  twinklePhase: number;
  burstAngle: number;
  burstSpeed: number;
  spin: number;
  spinSpeed: number;
  colorKind: 0 | 1 | 2; // primary / secondary / accent
}

interface NetworkNode {
  nx: number; // normalized offset from cx in stageRadius units
  ny: number;
  delay: number;
}

const CIVIC_NODES: NetworkNode[] = [
  { nx: -2.15, ny: -0.95, delay: 0.06 },
  { nx: -1.55, ny: -1.25, delay: 0.1 },
  { nx: -1.35, ny: -0.38, delay: 0.14 },
  { nx: -1.85, ny: 0.35, delay: 0.18 },
  { nx: -1.25, ny: 1.05, delay: 0.22 },
  { nx: -0.55, ny: -1.35, delay: 0.25 },
  { nx: 0.55, ny: -1.35, delay: 0.28 },
  { nx: 1.35, ny: -1.2, delay: 0.12 },
  { nx: 2.1, ny: -0.88, delay: 0.16 },
  { nx: 1.4, ny: -0.3, delay: 0.2 },
  { nx: 1.9, ny: 0.42, delay: 0.24 },
  { nx: 1.25, ny: 1.05, delay: 0.3 },
  { nx: -0.65, ny: 1.28, delay: 0.34 },
  { nx: 0.65, ny: 1.28, delay: 0.36 },
];

const CIVIC_EDGES: Array<[number, number]> = [
  [0, 1],
  [1, 2],
  [2, 3],
  [3, 4],
  [1, 5],
  [5, 6],
  [6, 7],
  [7, 8],
  [7, 9],
  [9, 10],
  [10, 11],
  [4, 12],
  [12, 13],
  [13, 11],
  [2, 5],
  [9, 6],
];

let activeCanvasEngineCount = 0;
const countListeners = new Set<(count: number) => void>();

function setActiveCanvasCount(next: number) {
  const safe = Math.max(0, next);
  if (safe === activeCanvasEngineCount) return;
  activeCanvasEngineCount = safe;
  for (const listener of countListeners) {
    listener(safe);
  }
}

export function getActiveBadgeCanvasCount(): number {
  return activeCanvasEngineCount;
}

export function subscribeActiveBadgeCanvasCount(listener: (count: number) => void): () => void {
  countListeners.add(listener);
  return () => countListeners.delete(listener);
}

function hexToRgb(hex: string): Rgb {
  const clean = hex.replace('#', '');
  const full =
    clean.length === 3
      ? clean
          .split('')
          .map((ch) => ch + ch)
          .join('')
      : clean.slice(0, 6);
  const num = Number.parseInt(full, 16);
  if (Number.isNaN(num)) return { r: 240, g: 225, b: 170 };
  return {
    r: (num >> 16) & 255,
    g: (num >> 8) & 255,
    b: num & 255,
  };
}

function rgba(c: Rgb, alpha: number): string {
  const a = alpha <= 0 ? 0 : alpha >= 1 ? 1 : Math.round(alpha * 1000) / 1000;
  return `rgba(${c.r},${c.g},${c.b},${a})`;
}

function clamp01(v: number): number {
  return v <= 0 ? 0 : v >= 1 ? 1 : v;
}

function easeOutCubic(t: number): number {
  const x = clamp01(t);
  return 1 - (1 - x) ** 3;
}

function easeInOutCubic(t: number): number {
  const x = clamp01(t);
  return x < 0.5 ? 4 * x * x * x : 1 - (-2 * x + 2) ** 3 / 2;
}

function easeOutQuint(t: number): number {
  const x = clamp01(t);
  return 1 - (1 - x) ** 5;
}

function seededRandom(seed: number): () => number {
  let s = (seed % 2147483647) || 1337;
  return () => {
    s = (s * 48271) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

export interface CanvasEngineOptions {
  canvas: HTMLCanvasElement;
  badgeId: string;
  tierOverride?: BadgeTierId;
  compact?: boolean;
  reducedMotion?: boolean;
  onPhaseChange?: (phase: UnlockPhase) => void;
  onSettled?: () => void;
}

export class BadgeCanvasEngine {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D | null;
  private profile: BadgeVisualProfile;
  private tier: TierConfig;
  private compact: boolean;
  private reducedMotion: boolean;
  private onPhaseChange?: (phase: UnlockPhase) => void;
  private onSettled?: () => void;

  private width = 1280;
  private height = 720;
  private dpr = 1;
  private centerX = 640;
  private centerY = 300;
  private stageRadius = 180;

  private primaryRgb: Rgb;
  private secondaryRgb: Rgb;
  private accentRgb: Rgb;
  private glowRgb: Rgb;
  private deepRgb: Rgb;
  private midRgb: Rgb;

  private particles: Particle[] = [];
  private rafId = 0;
  private running = false;
  private countedActive = false;
  private startTs = 0;
  private settledTriggered = false;
  private currentPhase: UnlockPhase = 'anticipation';

  constructor(options: CanvasEngineOptions) {
    this.canvas = options.canvas;
    this.ctx = options.canvas.getContext('2d', { alpha: false });
    this.profile = getBadgeVisualProfile(options.badgeId, options.tierOverride);
    this.tier = getTierConfig(this.profile.tier);
    this.compact = Boolean(options.compact);
    this.reducedMotion = Boolean(options.reducedMotion);
    this.onPhaseChange = options.onPhaseChange;
    this.onSettled = options.onSettled;

    this.primaryRgb = hexToRgb(this.profile.primary);
    this.secondaryRgb = hexToRgb(this.profile.secondary);
    this.accentRgb = hexToRgb(this.profile.accent);
    this.glowRgb = hexToRgb(this.profile.glow);
    this.deepRgb = hexToRgb(this.profile.bgDeep);
    this.midRgb = hexToRgb(this.profile.bgMid);

    this.initParticles();
  }

  private getDurationMs(): number {
    return this.compact ? this.tier.compactDurationMs : this.tier.durationMs;
  }

  private initParticles() {
    let seed = 7919;
    for (let i = 0; i < this.profile.id.length; i++) {
      seed = (seed * 31 + this.profile.id.charCodeAt(i)) % 2147483647;
    }
    const rand = seededRandom(seed + this.tier.rank * 97);
    const smallScreen = typeof window !== 'undefined' && window.innerWidth < 640;
    const lowCores =
      typeof navigator !== 'undefined' &&
      typeof navigator.hardwareConcurrency === 'number' &&
      navigator.hardwareConcurrency <= 4;
    const scale = smallScreen ? 0.62 : lowCores ? 0.78 : 1;
    const count = Math.max(18, Math.round(this.tier.particleCount * scale));

    this.particles = [];
    for (let i = 0; i < count; i++) {
      const colorRoll = rand();
      const colorKind: 0 | 1 | 2 = colorRoll < 0.45 ? 0 : colorRoll < 0.8 ? 1 : 2;
      this.particles.push({
        angle: rand() * Math.PI * 2,
        orbitSpeed: (0.28 + rand() * 0.9) * (rand() < 0.5 ? 1 : -1),
        radiusNorm: 0.45 + rand() * 0.85,
        targetRadiusNorm: 0.16 + rand() * 0.36,
        size: 1.8 + rand() * (this.tier.rank >= 4 ? 4.4 : 3.2),
        depth: 0.4 + rand() * 0.95,
        alpha: 0.35 + rand() * 0.65,
        twinklePhase: rand() * Math.PI * 2,
        burstAngle: rand() * Math.PI * 2,
        burstSpeed: 0.55 + rand() * 1.15,
        spin: rand() * Math.PI * 2,
        spinSpeed: (rand() - 0.5) * 3.2,
        colorKind,
      });
    }
  }

  setReducedMotion(reduced: boolean) {
    this.reducedMotion = reduced;
    if (reduced && this.running) {
      this.stopLoop();
      this.skipToSettled();
    }
  }

  setViewport(width: number, height: number, centerX: number, centerY: number, stageRadius: number) {
    const safeW = Math.max(1, Math.round(width));
    const safeH = Math.max(1, Math.round(height));
    const rawDpr = typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1;
    const maxDpr = safeW < 640 ? 1.5 : 2;
    this.dpr = Math.min(rawDpr, maxDpr);
    this.width = safeW;
    this.height = safeH;
    this.centerX = centerX;
    this.centerY = centerY;
    this.stageRadius = Math.max(60, stageRadius);

    const targetW = Math.round(safeW * this.dpr);
    const targetH = Math.round(safeH * this.dpr);
    if (this.canvas.width !== targetW || this.canvas.height !== targetH) {
      this.canvas.width = targetW;
      this.canvas.height = targetH;
    }

    if (this.reducedMotion) {
      this.renderFrame(this.getDurationMs() + 900);
    }
  }

  start() {
    this.stopLoop();
    this.settledTriggered = false;
    if (this.reducedMotion) {
      this.setPhase('settled');
      this.settledTriggered = true;
      this.renderFrame(this.getDurationMs() + 600);
      this.onSettled?.();
      return;
    }
    this.setPhase('anticipation');
    this.startTs = performance.now();
    this.running = true;
    if (!this.countedActive) {
      this.countedActive = true;
      setActiveCanvasCount(activeCanvasEngineCount + 1);
    }
    const loop = (now: number) => {
      if (!this.running) return;
      const elapsed = Math.max(0, now - this.startTs);
      this.updatePhase(elapsed);
      this.renderFrame(elapsed);
      this.rafId = window.requestAnimationFrame(loop);
    };
    this.rafId = window.requestAnimationFrame(loop);
  }

  restart() {
    this.start();
  }

  skipToSettled() {
    const duration = this.getDurationMs();
    this.startTs = performance.now() - duration - 250;
    this.setPhase('settled');
    if (!this.settledTriggered) {
      this.settledTriggered = true;
      this.onSettled?.();
    }
    this.renderFrame(duration + 250);
  }

  private stopLoop() {
    this.running = false;
    if (this.rafId) {
      window.cancelAnimationFrame(this.rafId);
      this.rafId = 0;
    }
    if (this.countedActive) {
      this.countedActive = false;
      setActiveCanvasCount(activeCanvasEngineCount - 1);
    }
  }

  destroy() {
    this.stopLoop();
    this.canvas.width = 0;
    this.canvas.height = 0;
    this.ctx = null;
    this.particles = [];
    this.onPhaseChange = undefined;
    this.onSettled = undefined;
  }

  private setPhase(phase: UnlockPhase) {
    if (this.currentPhase !== phase) {
      this.currentPhase = phase;
      this.onPhaseChange?.(phase);
    }
  }

  private updatePhase(elapsed: number) {
    const duration = this.getDurationMs();
    const p = elapsed / duration;
    if (p >= 1) {
      this.setPhase('settled');
      if (!this.settledTriggered) {
        this.settledTriggered = true;
        this.onSettled?.();
      }
    } else if (p >= this.tier.revealAt) {
      this.setPhase('reveal');
    } else if (p >= this.tier.pauseStart) {
      this.setPhase('pause');
    } else if (p >= this.tier.anticipationEnd) {
      this.setPhase('charge');
    } else {
      this.setPhase('anticipation');
    }
  }

  private colorByKind(kind: 0 | 1 | 2): Rgb {
    if (kind === 0) return this.primaryRgb;
    if (kind === 1) return this.secondaryRgb;
    return this.accentRgb;
  }

  private renderFrame(elapsedMs: number) {
    const ctx = this.ctx;
    if (!ctx) return;

    const w = this.width;
    const h = this.height;
    const cx = this.centerX;
    const cy = this.centerY;
    const stageR = this.stageRadius;
    const diagR = Math.hypot(w, h) * 0.56;
    const duration = this.getDurationMs();
    const p = elapsedMs / duration;
    const idleSec = Math.max(0, (elapsedMs - duration) / 1000);
    const totalSec = elapsedMs / 1000;

    const revealP = clamp01((p - this.tier.revealAt) / Math.max(0.08, 1 - this.tier.revealAt));
    const chargeP = clamp01(
      (p - this.tier.anticipationEnd) /
        Math.max(0.08, this.tier.pauseStart - this.tier.anticipationEnd),
    );
    const pauseP =
      p >= this.tier.pauseStart && p < this.tier.pauseEnd
        ? clamp01((p - this.tier.pauseStart) / Math.max(0.01, this.tier.pauseEnd - this.tier.pauseStart))
        : p >= this.tier.pauseEnd
          ? 1
          : 0;
    const isRevealed = p >= this.tier.revealAt;

    // Camera zoom envelope (smooth, zero abrupt shake)
    let zoom = 1;
    if (!this.reducedMotion) {
      if (p < this.tier.revealAt) {
        const buildZoom = easeInOutCubic(p / this.tier.revealAt);
        zoom = 1 + (this.tier.cameraZoomPeak - 1) * buildZoom;
      } else if (p < 1) {
        const settleZoom = 1 - easeOutCubic(revealP);
        zoom = 1 + (this.tier.cameraZoomPeak - 1) * settleZoom;
      }
    }

    ctx.save();
    ctx.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);

    // 1. Atmospheric Backdrop
    this.drawBackdrop(ctx, w, h, cx, cy, stageR, p, chargeP, revealP, totalSec, idleSec);

    // Camera transform centered on badge focal point
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(zoom, zoom);
    ctx.translate(-cx, -cy);

    // 2. Tier-specific volumetric sky / aurora / blueprint / cathedral structures
    this.drawTierEnvironment(ctx, w, h, cx, cy, stageR, p, chargeP, pauseP, revealP, totalSec, idleSec);

    // 3. Badge-specific symbolic motif (recognizable before text reveal!)
    this.drawBadgeMotif(
      ctx,
      this.profile.motif,
      w,
      h,
      cx,
      cy,
      stageR,
      p,
      chargeP,
      revealP,
      totalSec,
      idleSec,
    );

    // 4. 3D-projected geometric rings & sacred halos
    this.drawTierRings(ctx, cx, cy, stageR, p, chargeP, pauseP, revealP, totalSec, idleSec);

    // 5. Particle Field
    this.drawParticles(ctx, cx, cy, stageR, diagR, p, chargeP, pauseP, revealP, totalSec, idleSec);

    // 6. Climax Flash & Shockwave Rings (smoothly eased, never strobing)
    if (!this.reducedMotion && isRevealed && revealP < 0.95) {
      this.drawRevealImpact(ctx, w, h, cx, cy, stageR, revealP);
    }

    // 7. Central Ignition Point before reveal
    if (!isRevealed) {
      this.drawCentralIgnition(ctx, cx, cy, stageR, p, chargeP, pauseP, totalSec);
    }

    ctx.restore();
    ctx.restore();
  }

  private drawBackdrop(
    ctx: CanvasRenderingContext2D,
    w: number,
    h: number,
    cx: number,
    cy: number,
    stageR: number,
    p: number,
    chargeP: number,
    revealP: number,
    totalSec: number,
    idleSec: number,
  ) {
    // Deep ambient gradient that darkens for Legendary/Mythic anticipation
    ctx.fillStyle = rgba(this.deepRgb, 1);
    ctx.fillRect(0, 0, w, h);

    const darknessFactor =
      this.tier.rank >= 5 && p < this.tier.revealAt
        ? 0.25 + 0.35 * easeInOutCubic(p / this.tier.revealAt)
        : 0.65;

    const midGrad = ctx.createRadialGradient(
      cx,
      cy,
      stageR * 0.1,
      cx,
      cy,
      Math.max(w, h) * 0.78,
    );
    const revealBoost = p >= this.tier.revealAt ? 0.35 * easeOutCubic(Math.min(1, revealP * 1.4)) : 0;
    const breathe = 0.04 * Math.sin(idleSec * 1.3 + totalSec * 0.2);

    midGrad.addColorStop(
      0,
      rgba(this.midRgb, clamp01(darknessFactor + revealBoost + breathe)),
    );
    midGrad.addColorStop(0.55, rgba(this.deepRgb, 0.94));
    midGrad.addColorStop(1, '#04080a');
    ctx.fillStyle = midGrad;
    ctx.fillRect(0, 0, w, h);

    // Post-reveal radiant aura behind medal
    if (p >= this.tier.revealAt || this.reducedMotion) {
      const auraAlpha = this.reducedMotion
        ? 0.36
        : (0.28 + 0.14 * Math.sin(idleSec * 1.4)) * easeOutCubic(Math.min(1, revealP * 2));
      const aura = ctx.createRadialGradient(cx, cy, stageR * 0.12, cx, cy, stageR * 1.85);
      aura.addColorStop(0, rgba(this.accentRgb, auraAlpha * 0.85));
      aura.addColorStop(0.4, rgba(this.primaryRgb, auraAlpha * 0.55));
      aura.addColorStop(0.75, rgba(this.secondaryRgb, auraAlpha * 0.2));
      aura.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.fillStyle = aura;
      ctx.beginPath();
      ctx.arc(cx, cy, stageR * 1.9, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    } else if (chargeP > 0) {
      const glow = ctx.createRadialGradient(cx, cy, 4, cx, cy, stageR * (0.7 + chargeP * 0.7));
      glow.addColorStop(0, rgba(this.glowRgb, 0.24 * chargeP));
      glow.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.save();
      ctx.globalCompositeOperation = 'lighter';
      ctx.fillStyle = glow;
      ctx.beginPath();
      ctx.arc(cx, cy, stageR * 1.4, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  private drawTierEnvironment(
    ctx: CanvasRenderingContext2D,
    w: number,
    h: number,
    cx: number,
    cy: number,
    stageR: number,
    p: number,
    chargeP: number,
    pauseP: number,
    revealP: number,
    totalSec: number,
    idleSec: number,
  ) {
    const rank = this.tier.rank;

    // Tier 3+: Sweeping radial light rays
    if (rank >= 3) {
      const rayCount = rank === 3 ? 10 : rank === 4 ? 14 : rank === 5 ? 18 : 12;
      const rayPresence =
        p < this.tier.revealAt
          ? 0.12 * chargeP * (1 - pauseP * 0.4)
          : 0.22 * easeOutCubic(Math.min(1, revealP * 2)) + 0.03 * Math.sin(idleSec * 1.1);
      if (rayPresence > 0.01) {
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        ctx.translate(cx, cy);
        ctx.rotate(totalSec * (rank >= 5 ? 0.09 : 0.06));
        const maxLen = Math.max(w, h) * 0.9;
        for (let i = 0; i < rayCount; i++) {
          const angle = (i / rayCount) * Math.PI * 2;
          const spread = (rank >= 5 ? 0.07 : 0.05) + 0.02 * Math.sin(totalSec * 1.3 + i);
          const grad = ctx.createLinearGradient(0, 0, Math.cos(angle) * maxLen, Math.sin(angle) * maxLen);
          const col = i % 2 === 0 ? this.primaryRgb : this.secondaryRgb;
          grad.addColorStop(0, rgba(col, rayPresence * 0.65));
          grad.addColorStop(0.45, rgba(col, rayPresence * 0.2));
          grad.addColorStop(1, 'rgba(0,0,0,0)');
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.moveTo(0, 0);
          ctx.lineTo(Math.cos(angle - spread) * maxLen, Math.sin(angle - spread) * maxLen);
          ctx.lineTo(Math.cos(angle + spread) * maxLen, Math.sin(angle + spread) * maxLen);
          ctx.closePath();
          ctx.fill();
        }
        ctx.restore();
      }
    }

    // Tier 4: Starry architectural blueprint drafting grid
    if (rank === 4) {
      const gridAlpha =
        p < this.tier.revealAt
          ? 0.14 * chargeP
          : 0.11 + 0.03 * Math.sin(idleSec * 0.9);
      ctx.save();
      ctx.strokeStyle = rgba(this.primaryRgb, gridAlpha);
      ctx.lineWidth = 1;
      const step = Math.max(46, Math.round(stageR * 0.34));
      for (let x = cx % step; x < w; x += step) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, h);
        ctx.stroke();
      }
      for (let y = cy % step; y < h; y += step) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(w, y);
        ctx.stroke();
      }
      ctx.restore();
    }

    // Tier 5 (Beacon / Legendary): Golden light rivers sweeping inward + Eclipse Halo
    if (rank === 5) {
      if (p < this.tier.revealAt && chargeP > 0) {
        const riverProgress = easeInOutCubic(chargeP);
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        for (let i = 0; i < 6; i++) {
          const baseAngle = (i / 6) * Math.PI * 2 + totalSec * 0.45;
          const startR = Math.max(w, h) * 0.68 * (1 - riverProgress * 0.55);
          const ctrlR = startR * 0.52;
          ctx.strokeStyle = rgba(
            i % 2 === 0 ? this.secondaryRgb : this.primaryRgb,
            0.34 * riverProgress * (1 - pauseP * 0.55),
          );
          ctx.lineWidth = 2.2;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(baseAngle) * startR, cy + Math.sin(baseAngle) * startR);
          ctx.quadraticCurveTo(
            cx + Math.cos(baseAngle + 0.72) * ctrlR,
            cy + Math.sin(baseAngle + 0.72) * ctrlR,
            cx,
            cy,
          );
          ctx.stroke();
        }
        ctx.restore();
      }

      // Eclipse silence silhouette ring right before climax
      if (p >= this.tier.pauseStart && p < this.tier.revealAt) {
        const ringR = stageR * (0.48 - pauseP * 0.08);
        ctx.save();
        ctx.strokeStyle = rgba(this.accentRgb, 0.85 * pauseP);
        ctx.lineWidth = 2.5;
        ctx.shadowColor = rgba(this.primaryRgb, 0.9);
        ctx.shadowBlur = 24;
        ctx.beginPath();
        ctx.arc(cx, cy, ringR, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
    }

    // Tier 6 (Luminary / Mythic): Iridescent Aurora Ribbons across the cosmos
    if (rank === 6) {
      const auroraIntensity =
        p < this.tier.anticipationEnd
          ? 0.14 * (p / this.tier.anticipationEnd)
          : p < this.tier.revealAt
            ? 0.14 + 0.34 * chargeP
            : 0.42 + 0.08 * Math.sin(idleSec * 0.9);
      this.drawAuroraSky(ctx, w, h, cy, totalSec, auroraIntensity);
    }
  }

  private drawAuroraSky(
    ctx: CanvasRenderingContext2D,
    w: number,
    h: number,
    cy: number,
    totalSec: number,
    intensity: number,
  ) {
    const bands = [
      { yBase: cy * 0.36, amp: h * 0.06, speed: 0.65, color: this.primaryRgb, thickness: h * 0.18 },
      { yBase: cy * 0.54, amp: h * 0.05, speed: -0.5, color: this.secondaryRgb, thickness: h * 0.15 },
      { yBase: h * 0.74, amp: h * 0.04, speed: 0.42, color: this.accentRgb, thickness: h * 0.12 },
    ];
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    for (let b = 0; b < bands.length; b++) {
      const band = bands[b];
      const grad = ctx.createLinearGradient(0, band.yBase - band.thickness, 0, band.yBase + band.thickness);
      grad.addColorStop(0, 'rgba(0,0,0,0)');
      grad.addColorStop(0.5, rgba(band.color, intensity * 0.42));
      grad.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.moveTo(0, band.yBase - band.thickness);
      const segments = 12;
      for (let i = 0; i <= segments; i++) {
        const x = (i / segments) * w;
        const wave =
          Math.sin(i * 0.72 + totalSec * band.speed + b * 1.6) * band.amp +
          Math.cos(i * 0.38 - totalSec * 0.4) * (band.amp * 0.45);
        ctx.lineTo(x, band.yBase + wave - band.thickness * 0.45);
      }
      for (let i = segments; i >= 0; i--) {
        const x = (i / segments) * w;
        const wave =
          Math.sin(i * 0.72 + totalSec * band.speed + b * 1.6) * band.amp +
          Math.cos(i * 0.38 - totalSec * 0.4) * (band.amp * 0.45);
        ctx.lineTo(x, band.yBase + wave + band.thickness * 0.55);
      }
      ctx.closePath();
      ctx.fill();
    }
    ctx.restore();
  }

  private drawTiltedRing(
    ctx: CanvasRenderingContext2D,
    cx: number,
    cy: number,
    radius: number,
    tiltX: number, // cosine compression 0.18..1
    rotZ: number,
    color: Rgb,
    alpha: number,
    lineWidth: number,
    dashed?: number[],
  ) {
    if (alpha <= 0.01 || radius <= 2) return;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(rotZ);
    ctx.scale(1, Math.max(0.16, tiltX));
    ctx.strokeStyle = rgba(color, alpha);
    ctx.lineWidth = lineWidth;
    if (dashed) ctx.setLineDash(dashed);
    ctx.beginPath();
    ctx.arc(0, 0, radius, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  private drawPolygonOutline(
    ctx: CanvasRenderingContext2D,
    cx: number,
    cy: number,
    radius: number,
    sides: number,
    rotZ: number,
    color: Rgb,
    alpha: number,
    lineWidth: number,
  ) {
    if (alpha <= 0.01 || radius <= 2) return;
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(rotZ);
    ctx.strokeStyle = rgba(color, alpha);
    ctx.lineWidth = lineWidth;
    ctx.beginPath();
    for (let i = 0; i <= sides; i++) {
      const a = (i / sides) * Math.PI * 2;
      const x = Math.cos(a) * radius;
      const y = Math.sin(a) * radius;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.restore();
  }

  private drawTierRings(
    ctx: CanvasRenderingContext2D,
    cx: number,
    cy: number,
    stageR: number,
    p: number,
    chargeP: number,
    pauseP: number,
    revealP: number,
    totalSec: number,
    idleSec: number,
  ) {
    const style = this.profile.ringStyle;
    const isRevealed = p >= this.tier.revealAt || this.reducedMotion;
    const preFreezeSpin = p >= this.tier.pauseStart && p < this.tier.revealAt ? 1 - pauseP * 0.85 : 1;
    const spinT = totalSec * preFreezeSpin;

    if (style === 'single-halo') {
      const r = isRevealed
        ? stageR * (0.86 + 0.02 * Math.sin(idleSec * 1.4))
        : stageR * (0.4 + 0.45 * chargeP);
      const a = isRevealed ? 0.46 : 0.28 + 0.25 * chargeP;
      this.drawTiltedRing(ctx, cx, cy, r, 1, spinT * 0.2, this.primaryRgb, a, 1.5);
      this.drawTiltedRing(ctx, cx, cy, r * 1.07, 1, -spinT * 0.15, this.secondaryRgb, a * 0.55, 1, [
        4,
        8,
      ]);
      return;
    }

    if (style === 'counter-rings') {
      const scale = isRevealed
        ? 0.92 + 0.03 * Math.sin(idleSec * 1.2)
        : 1.25 - 0.55 * easeInOutCubic(chargeP);
      const a = isRevealed ? 0.56 : 0.35 + 0.35 * chargeP;
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        stageR * 0.88 * scale,
        0.74 + 0.14 * Math.sin(spinT * 0.8),
        spinT * 0.55,
        this.primaryRgb,
        a,
        1.8,
      );
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        stageR * 1.04 * scale,
        0.68 + 0.18 * Math.cos(spinT * 0.7),
        -spinT * 0.48,
        this.secondaryRgb,
        a * 0.72,
        1.25,
        [6, 7],
      );
      return;
    }

    if (style === 'triple-lattice') {
      const baseR = isRevealed ? stageR * 0.94 : stageR * (1.28 - 0.54 * easeInOutCubic(chargeP));
      const a = isRevealed ? 0.62 : 0.26 + 0.48 * chargeP;
      this.drawTiltedRing(ctx, cx, cy, baseR, 0.56, spinT * 0.75, this.primaryRgb, a, 1.8);
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        baseR * 1.08,
        0.56,
        spinT * 0.75 + Math.PI / 3,
        this.secondaryRgb,
        a * 0.8,
        1.4,
      );
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        baseR * 1.15,
        0.92,
        -spinT * 0.35,
        this.accentRgb,
        a * 0.55,
        1.1,
        [3, 9],
      );
      return;
    }

    if (style === 'sacred-octagram') {
      const a = isRevealed ? 0.6 : 0.25 + 0.5 * chargeP;
      const r = isRevealed ? stageR * 0.96 : stageR * (1.22 - 0.44 * easeOutCubic(chargeP));
      this.drawPolygonOutline(ctx, cx, cy, r, 4, spinT * 0.24, this.primaryRgb, a, 1.7);
      this.drawPolygonOutline(
        ctx,
        cx,
        cy,
        r,
        4,
        spinT * 0.24 + Math.PI / 4,
        this.secondaryRgb,
        a * 0.9,
        1.7,
      );
      this.drawTiltedRing(ctx, cx, cy, r * 1.1, 1, -spinT * 0.18, this.accentRgb, a * 0.55, 1.2, [
        8,
        6,
      ]);
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        r * 0.84,
        0.48 + 0.2 * Math.sin(spinT * 0.6),
        -spinT * 0.45,
        this.primaryRgb,
        a * 0.5,
        1.2,
      );
      return;
    }

    if (style === 'solar-mandala') {
      const a = isRevealed ? 0.72 : 0.22 + 0.62 * chargeP;
      const r = isRevealed ? stageR * 1.02 : stageR * (1.35 - 0.55 * easeInOutCubic(chargeP));
      // 3-axis gyroscope rings
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        r * 0.96,
        0.46 + 0.25 * Math.sin(spinT * 0.9),
        spinT * 0.65,
        this.primaryRgb,
        a,
        2.1,
      );
      this.drawTiltedRing(
        ctx,
        cx,
        cy,
        r * 1.08,
        0.46 + 0.25 * Math.cos(spinT * 0.85),
        -spinT * 0.55 + 0.8,
        this.secondaryRgb,
        a * 0.85,
        1.7,
      );
      // 8-point gilded star mandala
      if (isRevealed || chargeP > 0.35) {
        const starAlpha = isRevealed ? 0.58 : (chargeP - 0.35) * 0.65;
        this.drawPolygonOutline(ctx, cx, cy, r * 0.9, 8, spinT * 0.14, this.accentRgb, starAlpha, 1.3);
        this.drawPolygonOutline(
          ctx,
          cx,
          cy,
          r * 1.18,
          8,
          -spinT * 0.11 + Math.PI / 8,
          this.primaryRgb,
          starAlpha * 0.7,
          1.1,
        );
      }
      return;
    }

    // prism-portals (Tier 6 — Luminary / Mythic)
    const portalCount = 6;
    const baseProgress = this.reducedMotion ? 1 : p < this.tier.revealAt ? chargeP : 1;
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < portalCount; i++) {
      const phase = ((totalSec * 0.28 + i / portalCount) % 1);
      const portalR = isRevealed
        ? stageR * (0.76 + i * 0.14 + 0.03 * Math.sin(idleSec * 1.1 + i))
        : stageR * (1.75 - phase * 1.28) * (1.15 - baseProgress * 0.25);
      const alpha = isRevealed
        ? (0.58 - i * 0.06) * easeOutCubic(Math.min(1, revealP * 1.8))
        : Math.sin(phase * Math.PI) * 0.45 * (0.3 + baseProgress * 0.7);
      const col = i % 3 === 0 ? this.primaryRgb : i % 3 === 1 ? this.secondaryRgb : this.accentRgb;
      this.drawPolygonOutline(
        ctx,
        cx,
        cy,
        portalR,
        6,
        spinT * (i % 2 === 0 ? 0.22 : -0.19) + i * 0.25,
        col,
        Math.max(0, alpha),
        1.6,
      );
    }
    ctx.restore();
  }

  private drawBadgeMotif(
    ctx: CanvasRenderingContext2D,
    motif: BadgeMotifId,
    w: number,
    h: number,
    cx: number,
    cy: number,
    stageR: number,
    p: number,
    chargeP: number,
    revealP: number,
    totalSec: number,
    idleSec: number,
  ) {
    const build = this.reducedMotion
      ? 1
      : p < this.tier.revealAt
        ? easeOutCubic(clamp01(p / Math.max(0.15, this.tier.revealAt)))
        : 1;
    const fadeSettled = this.reducedMotion ? 0.65 : p >= this.tier.revealAt ? 0.78 - 0.14 * revealP : 0.92;

    ctx.save();
    ctx.globalCompositeOperation = 'lighter';

    switch (motif) {
      case 'lantern-path': {
        // Curved stepping-stone path of warm glowing lanterns climbing toward center
        const stones = 7;
        for (let i = 0; i < stones; i++) {
          const threshold = i / stones;
          const lit = clamp01((build - threshold * 0.7) * 3);
          if (lit <= 0.01) continue;
          const t = i / (stones - 1);
          const x = cx - stageR * 1.25 * (1 - t) + Math.sin(t * Math.PI) * stageR * 0.28;
          const y = cy + stageR * 0.85 * (1 - t);
          const r = (4 + i * 0.9) * lit;
          ctx.fillStyle = rgba(this.secondaryRgb, 0.72 * lit * fadeSettled);
          ctx.beginPath();
          ctx.arc(x, y, r, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = rgba(this.accentRgb, 0.28 * lit * fadeSettled);
          ctx.beginPath();
          ctx.arc(x, y, r * 2.5, 0, Math.PI * 2);
          ctx.fill();
        }
        break;
      }

      case 'embrace-arcs': {
        // Two opposing crescent light ribbons sweeping together around center
        const span = 0.85 * build;
        for (const side of [-1, 1]) {
          const baseA = side === -1 ? Math.PI * 0.75 : -Math.PI * 0.25;
          ctx.strokeStyle = rgba(
            side === -1 ? this.primaryRgb : this.secondaryRgb,
            0.55 * fadeSettled * build,
          );
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.arc(cx, cy, stageR * 0.95, baseA - span, baseA + span);
          ctx.stroke();
        }
        break;
      }

      case 'hearth-beacons': {
        // 5 sequential warm amber beacons in a pentagon
        for (let i = 0; i < 5; i++) {
          const lit = clamp01((build * 1.15 - i * 0.16) * 2.5);
          if (lit <= 0.01) continue;
          const a = -Math.PI / 2 + (i / 5) * Math.PI * 2 + idleSec * 0.06;
          const dist = stageR * (1.16 - 0.1 * Math.sin(idleSec + i));
          const x = cx + Math.cos(a) * dist;
          const y = cy + Math.sin(a) * dist;
          ctx.strokeStyle = rgba(this.primaryRgb, 0.28 * lit * fadeSettled);
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(x, y);
          ctx.lineTo(cx, cy);
          ctx.stroke();
          this.drawShape(ctx, 'diamond', x, y, 7 * lit, a, this.accentRgb, 0.8 * lit * fadeSettled);
        }
        break;
      }

      case 'gable-pulse': {
        // Architectural roofline gables + warm pulse ring
        const offset = stageR * 1.05;
        ctx.strokeStyle = rgba(this.primaryRgb, 0.48 * build * fadeSettled);
        ctx.lineWidth = 1.8;
        for (const dir of [-1, 1]) {
          const gx = cx + dir * offset;
          ctx.beginPath();
          ctx.moveTo(gx - stageR * 0.24, cy + stageR * 0.14);
          ctx.lineTo(gx, cy - stageR * 0.14);
          ctx.lineTo(gx + stageR * 0.24, cy + stageR * 0.14);
          ctx.stroke();
        }
        const wave = ((totalSec * 0.55) % 1);
        this.drawTiltedRing(
          ctx,
          cx,
          cy,
          stageR * (0.72 + wave * 0.45),
          1,
          0,
          this.secondaryRgb,
          (1 - wave) * 0.42 * fadeSettled,
          1.4,
        );
        break;
      }

      case 'parcel-lanes': {
        // 6 diagonal parcel delivery trajectories converging into center
        const lanes = 6;
        for (let i = 0; i < lanes; i++) {
          const a = (i / lanes) * Math.PI * 2 + 0.35;
          const outer = stageR * 1.6;
          ctx.strokeStyle = rgba(this.primaryRgb, 0.26 * build * fadeSettled);
          ctx.lineWidth = 1.1;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(a) * outer, cy + Math.sin(a) * outer);
          ctx.lineTo(cx + Math.cos(a) * stageR * 0.55, cy + Math.sin(a) * stageR * 0.55);
          ctx.stroke();

          const travel = this.reducedMotion ? 0.55 : ((totalSec * 0.5 + i / lanes) % 1);
          const dist = stageR * (1.55 - travel * 0.95);
          this.drawShape(
            ctx,
            'parcel',
            cx + Math.cos(a) * dist,
            cy + Math.sin(a) * dist,
            6.5,
            a,
            this.secondaryRgb,
            Math.sin(travel * Math.PI) * 0.78 * fadeSettled,
          );
        }
        break;
      }

      case 'chronometer': {
        // 12 precision dial ticks + sweeping light hands
        const r = stageR * 1.08;
        for (let i = 0; i < 12; i++) {
          const lit = clamp01((build * 1.2 - (i / 12) * 0.75) * 3);
          if (lit <= 0.01) continue;
          const a = -Math.PI / 2 + (i / 12) * Math.PI * 2;
          const len = i % 3 === 0 ? 14 : 8;
          ctx.strokeStyle = rgba(i % 3 === 0 ? this.secondaryRgb : this.primaryRgb, 0.72 * lit * fadeSettled);
          ctx.lineWidth = i % 3 === 0 ? 2.2 : 1.3;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(a) * (r - len), cy + Math.sin(a) * (r - len));
          ctx.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r);
          ctx.stroke();
        }
        if (p < this.tier.revealAt && !this.reducedMotion) {
          const handAngle = -Math.PI / 2 + chargeP * Math.PI * 4;
          ctx.strokeStyle = rgba(this.accentRgb, 0.7);
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(cx, cy);
          ctx.lineTo(cx + Math.cos(handAngle) * r * 0.86, cy + Math.sin(handAngle) * r * 0.86);
          ctx.stroke();
        }
        break;
      }

      case 'ignition-grid': {
        // Incandescent filament rays + expanding hexagon coordinates
        for (let i = 0; i < 8; i++) {
          const a = (i / 8) * Math.PI * 2 + totalSec * 0.06;
          const len = stageR * (0.7 + 0.7 * build);
          ctx.strokeStyle = rgba(i % 2 === 0 ? this.primaryRgb : this.secondaryRgb, 0.42 * fadeSettled);
          ctx.lineWidth = 1.4;
          ctx.beginPath();
          ctx.moveTo(cx + Math.cos(a) * stageR * 0.42, cy + Math.sin(a) * stageR * 0.42);
          ctx.lineTo(cx + Math.cos(a) * len, cy + Math.sin(a) * len);
          ctx.stroke();
          this.drawShape(
            ctx,
            'spark',
            cx + Math.cos(a) * len,
            cy + Math.sin(a) * len,
            5.5,
            a,
            this.accentRgb,
            0.72 * build * fadeSettled,
          );
        }
        break;
      }

      case 'civic-network': {
        // 14 distinct civic nodes + animated constellation links
        const scale = Math.min(stageR * 0.92, w * 0.24, h * 0.3);
        for (const [aIdx, bIdx] of CIVIC_EDGES) {
          const na = CIVIC_NODES[aIdx];
          const nb = CIVIC_NODES[bIdx];
          const edgeLit = clamp01((build - Math.max(na.delay, nb.delay)) * 3.5);
          if (edgeLit <= 0.01) continue;
          ctx.strokeStyle = rgba(this.primaryRgb, 0.42 * edgeLit * fadeSettled);
          ctx.lineWidth = 1.25;
          ctx.beginPath();
          ctx.moveTo(cx + na.nx * scale, cy + na.ny * scale);
          ctx.lineTo(cx + nb.nx * scale, cy + nb.ny * scale);
          ctx.stroke();
        }
        for (const node of CIVIC_NODES) {
          const nodeLit = clamp01((build - node.delay) * 4);
          if (nodeLit <= 0.01) continue;
          const x = cx + node.nx * scale;
          const y = cy + node.ny * scale;
          ctx.fillStyle = rgba(this.secondaryRgb, 0.85 * nodeLit * fadeSettled);
          ctx.beginPath();
          ctx.arc(x, y, 4.2 * nodeLit, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = rgba(this.accentRgb, 0.25 * nodeLit * fadeSettled);
          ctx.beginPath();
          ctx.arc(x, y, 10 * nodeLit, 0, Math.PI * 2);
          ctx.fill();
        }
        break;
      }

      case 'golden-colonnade': {
        // Monumental vertical light pillars left & right + pediment arch
        const pillarSpread = Math.min(w * 0.34, stageR * 1.45);
        const pillarH = stageR * 1.7 * build;
        for (const side of [-1, 1]) {
          for (let col = 0; col < 2; col++) {
            const px = cx + side * (pillarSpread + col * stageR * 0.22);
            const pGrad = ctx.createLinearGradient(px, cy + pillarH * 0.5, px, cy - pillarH * 0.65);
            pGrad.addColorStop(0, 'rgba(0,0,0,0)');
            pGrad.addColorStop(0.35, rgba(this.primaryRgb, 0.34 * fadeSettled));
            pGrad.addColorStop(0.75, rgba(this.secondaryRgb, 0.24 * fadeSettled));
            pGrad.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.fillStyle = pGrad;
            ctx.fillRect(px - 5, cy - pillarH * 0.65, 10, pillarH * 1.15);
          }
        }
        // Pediment arc overhead
        ctx.strokeStyle = rgba(this.secondaryRgb, 0.45 * build * fadeSettled);
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(cx, cy, stageR * 1.18, Math.PI * 1.14, Math.PI * 1.86);
        ctx.stroke();
        break;
      }

      case 'botanical-aurora': {
        // Twin symmetric luminous botanical-sprout filigree arcs
        const unfurl = build;
        for (const side of [-1, 1]) {
          ctx.strokeStyle = rgba(
            side === -1 ? this.secondaryRgb : this.primaryRgb,
            0.6 * unfurl * fadeSettled,
          );
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.moveTo(cx, cy + stageR * 0.82);
          ctx.bezierCurveTo(
            cx + side * stageR * 1.15 * unfurl,
            cy + stageR * 0.45,
            cx + side * stageR * 1.25 * unfurl,
            cy - stageR * 0.55 * unfurl,
            cx + side * stageR * 0.32 * unfurl,
            cy - stageR * 1.05 * unfurl,
          );
          ctx.stroke();

          // Luminous leaf buds along arc
          for (let k = 1; k <= 3; k++) {
            const t = (k / 4) * unfurl;
            const bx = cx + side * stageR * (0.4 + 0.55 * Math.sin(t * Math.PI)) * unfurl;
            const by = cy + stageR * (0.6 - t * 1.45);
            this.drawShape(ctx, 'petal', bx, by, 7 * unfurl, side * (0.5 + k * 0.2), this.accentRgb, 0.72 * fadeSettled);
          }
        }
        break;
      }
    }

    ctx.restore();
  }

  private drawShape(
    ctx: CanvasRenderingContext2D,
    shape: BadgeParticleShape,
    x: number,
    y: number,
    size: number,
    rot: number,
    color: Rgb,
    alpha: number,
  ) {
    if (alpha <= 0.01 || size <= 0.3) return;
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.fillStyle = rgba(color, alpha);

    if (shape === 'orb') {
      ctx.beginPath();
      ctx.arc(0, 0, size, 0, Math.PI * 2);
      ctx.fill();
    } else if (shape === 'diamond') {
      ctx.beginPath();
      ctx.moveTo(0, -size * 1.35);
      ctx.lineTo(size * 0.85, 0);
      ctx.lineTo(0, size * 1.35);
      ctx.lineTo(-size * 0.85, 0);
      ctx.closePath();
      ctx.fill();
    } else if (shape === 'shard') {
      ctx.beginPath();
      ctx.moveTo(0, -size * 1.5);
      ctx.lineTo(size * 0.75, size * 0.8);
      ctx.lineTo(-size * 0.65, size * 0.5);
      ctx.closePath();
      ctx.fill();
    } else if (shape === 'parcel') {
      const s = size * 1.1;
      ctx.fillRect(-s, -s * 0.82, s * 2, s * 1.64);
    } else if (shape === 'petal') {
      ctx.beginPath();
      ctx.moveTo(0, -size * 1.5);
      ctx.quadraticCurveTo(size * 1.1, 0, 0, size * 1.5);
      ctx.quadraticCurveTo(-size * 1.1, 0, 0, -size * 1.5);
      ctx.fill();
    } else {
      // 4-point spark star
      const outer = size * 1.6;
      const inner = size * 0.42;
      ctx.beginPath();
      ctx.moveTo(0, -outer);
      ctx.lineTo(inner, -inner);
      ctx.lineTo(outer, 0);
      ctx.lineTo(inner, inner);
      ctx.lineTo(0, outer);
      ctx.lineTo(-inner, inner);
      ctx.lineTo(-outer, 0);
      ctx.lineTo(-inner, -inner);
      ctx.closePath();
      ctx.fill();
    }

    ctx.restore();
  }

  private drawParticles(
    ctx: CanvasRenderingContext2D,
    cx: number,
    cy: number,
    stageR: number,
    diagR: number,
    p: number,
    chargeP: number,
    pauseP: number,
    revealP: number,
    totalSec: number,
    idleSec: number,
  ) {
    const isRevealed = p >= this.tier.revealAt || this.reducedMotion;
    const isPause = p >= this.tier.pauseStart && p < this.tier.revealAt;

    ctx.save();
    ctx.globalCompositeOperation = 'lighter';

    for (let i = 0; i < this.particles.length; i++) {
      const pt = this.particles[i];
      const col = this.colorByKind(pt.colorKind);
      let x = cx;
      let y = cy;
      let alpha = pt.alpha;
      let size = pt.size;

      if (this.reducedMotion) {
        const orbitR = stageR * (0.95 + pt.targetRadiusNorm * 1.7);
        const angle = pt.angle;
        x = cx + Math.cos(angle) * orbitR;
        y = cy + Math.sin(angle) * orbitR;
        alpha *= 0.65;
      } else if (!isRevealed) {
        // Anticipation + Charge: particles gather inward with orbital rotation
        const gather = easeInOutCubic(p / Math.max(0.1, this.tier.pauseStart));
        const freezeSlowdown = isPause ? 1 - pauseP * 0.78 : 1;
        const currR =
          (pt.radiusNorm * diagR * (1 - gather * 0.76) + pt.targetRadiusNorm * stageR * gather) *
          (0.95 + 0.08 * pt.depth);
        const angle = pt.angle + totalSec * pt.orbitSpeed * freezeSlowdown * (0.6 + chargeP * 1.2);
        x = cx + Math.cos(angle) * currR;
        y = cy + Math.sin(angle) * currR;
        alpha *= clamp01(p * 3.5) * (isPause ? 0.92 : 0.78);
        size *= 0.8 + chargeP * 0.35;
      } else {
        // Reveal burst + calm ambient drift
        const burst = easeOutQuint(Math.min(1, revealP * 1.15));
        const drift = idleSec * 14 * pt.depth;
        const burstDist = stageR * (0.45 + pt.burstSpeed * 1.65 * burst) + drift * 0.35;
        const orbitShift = Math.sin(totalSec * 0.45 + pt.twinklePhase) * stageR * 0.08;
        const angle = pt.burstAngle + totalSec * pt.orbitSpeed * 0.14;
        x = cx + Math.cos(angle) * burstDist + orbitShift;
        y =
          cy +
          Math.sin(angle) * burstDist -
          (this.tier.rank >= 3 ? Math.sin(revealP * Math.PI) * 10 : 0);

        // Keep particles gently drifting within viewport after burst
        const twinkle = 0.68 + 0.32 * Math.sin(totalSec * 2.1 + pt.twinklePhase);
        const postFade = p < 1 ? 0.95 - 0.25 * revealP : 0.68;
        alpha *= twinkle * postFade;
      }

      const rot = pt.spin + totalSec * pt.spinSpeed;
      this.drawShape(ctx, this.profile.particleShape, x, y, size, rot, col, alpha);
    }

    ctx.restore();
  }

  private drawRevealImpact(
    ctx: CanvasRenderingContext2D,
    w: number,
    h: number,
    cx: number,
    cy: number,
    stageR: number,
    revealP: number,
  ) {
    ctx.save();
    ctx.globalCompositeOperation = 'lighter';

    // Controlled, smooth flash bloom (peaks quickly and decays smoothly — never strobing)
    const flashEnv =
      revealP < 0.12
        ? easeOutCubic(revealP / 0.12)
        : Math.max(0, 1 - easeOutCubic((revealP - 0.12) / 0.55));
    const flashAlpha = this.tier.maxFlashAlpha * flashEnv;
    if (flashAlpha > 0.005) {
      const flashR = Math.max(w, h) * (0.45 + 0.2 * this.tier.rank);
      const flash = ctx.createRadialGradient(cx, cy, 4, cx, cy, flashR);
      flash.addColorStop(0, rgba(this.accentRgb, flashAlpha));
      flash.addColorStop(0.32, rgba(this.primaryRgb, flashAlpha * 0.55));
      flash.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = flash;
      ctx.fillRect(0, 0, w, h);
    }

    // Expanding shockwave ring(s)
    const waveCount = this.tier.rank >= 5 ? 3 : this.tier.rank >= 3 ? 2 : 1;
    for (let i = 0; i < waveCount; i++) {
      const localP = clamp01((revealP - i * 0.08) / 0.68);
      if (localP <= 0 || localP >= 1) continue;
      const eased = easeOutCubic(localP);
      const waveR = stageR * (0.28 + eased * (1.8 + this.tier.rank * 0.38));
      const waveAlpha = (1 - eased) * (0.72 - i * 0.16);
      const col = i === 0 ? this.accentRgb : i === 1 ? this.primaryRgb : this.secondaryRgb;
      ctx.strokeStyle = rgba(col, waveAlpha);
      ctx.lineWidth = Math.max(1.2, (4.2 - i * 1.1) * (1 - eased * 0.6));
      ctx.beginPath();
      ctx.arc(cx, cy, waveR, 0, Math.PI * 2);
      ctx.stroke();
    }

    ctx.restore();
  }

  private drawCentralIgnition(
    ctx: CanvasRenderingContext2D,
    cx: number,
    cy: number,
    stageR: number,
    p: number,
    chargeP: number,
    pauseP: number,
    totalSec: number,
  ) {
    const ignite = easeOutCubic(clamp01(p / Math.max(0.1, this.tier.revealAt)));
    const pulse = 1 + 0.14 * Math.sin(totalSec * 7.5) * (1 - pauseP * 0.8);
    const r = stageR * (0.09 + 0.18 * chargeP) * pulse;

    ctx.save();
    ctx.globalCompositeOperation = 'lighter';
    const core = ctx.createRadialGradient(cx, cy, 0, cx, cy, r * 2.2);
    core.addColorStop(0, rgba(this.accentRgb, 0.92 * ignite));
    core.addColorStop(0.35, rgba(this.primaryRgb, 0.56 * ignite));
    core.addColorStop(1, 'rgba(0,0,0,0)');
    ctx.fillStyle = core;
    ctx.beginPath();
    ctx.arc(cx, cy, r * 2.2, 0, Math.PI * 2);
    ctx.fill();

    // Horizontal anamorphic gleam for Tier 5-6 anticipation
    if (this.tier.rank >= 5) {
      const flareW = stageR * (0.8 + chargeP * 1.8) * (1 - pauseP * 0.35);
      const fGrad = ctx.createLinearGradient(cx - flareW, cy, cx + flareW, cy);
      fGrad.addColorStop(0, 'rgba(0,0,0,0)');
      fGrad.addColorStop(0.5, rgba(this.accentRgb, 0.78 * ignite));
      fGrad.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = fGrad;
      ctx.fillRect(cx - flareW, cy - 1.5, flareW * 2, 3);
    }
    ctx.restore();
  }
}
