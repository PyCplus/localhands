import type { BadgeTierId } from './config';

interface ChimeRecipe {
  buildupFreq: number;
  chord: number[];
  duration: number;
}

const TIER_CHIMES: Record<BadgeTierId, ChimeRecipe> = {
  spark: { buildupFreq: 392.0, chord: [523.25, 659.25, 783.99], duration: 0.9 },
  steadfast: { buildupFreq: 440.0, chord: [523.25, 659.25, 783.99, 987.77], duration: 1.15 },
  catalyst: { buildupFreq: 329.63, chord: [440.0, 554.37, 659.25, 880.0], duration: 1.35 },
  architect: { buildupFreq: 293.66, chord: [392.0, 493.88, 587.33, 783.99, 987.77], duration: 1.55 },
  beacon: { buildupFreq: 261.63, chord: [261.63, 392.0, 493.88, 659.25, 783.99, 1046.5], duration: 1.9 },
  luminary: { buildupFreq: 246.94, chord: [293.66, 440.0, 554.37, 659.25, 880.0, 1174.66], duration: 2.2 },
};

export class BadgeAudioEngine {
  private ctx: AudioContext | null = null;
  private muted = true;

  setEnabled(enabled: boolean) {
    this.muted = !enabled;
    if (!enabled && this.ctx && this.ctx.state === 'running') {
      void this.ctx.suspend().catch(() => {});
    }
  }

  private ensureContext(): AudioContext | null {
    if (this.muted || typeof window === 'undefined') return null;
    try {
      const AudioCtor =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtor) return null;
      if (!this.ctx) {
        this.ctx = new AudioCtor();
      }
      if (this.ctx.state === 'suspended') {
        void this.ctx.resume().catch(() => {});
      }
      return this.ctx;
    } catch {
      return null;
    }
  }

  playBuildup(tier: BadgeTierId) {
    const ctx = this.ensureContext();
    if (!ctx) return;
    try {
      const recipe = TIER_CHIMES[tier];
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      const filter = ctx.createBiquadFilter();

      osc.type = 'sine';
      osc.frequency.setValueAtTime(recipe.buildupFreq * 0.72, now);
      osc.frequency.exponentialRampToValueAtTime(recipe.buildupFreq * 1.15, now + 0.65);

      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(900, now);

      gain.gain.setValueAtTime(0.0001, now);
      gain.gain.linearRampToValueAtTime(0.032, now + 0.2);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.75);

      osc.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + 0.78);
    } catch {
      // Ignore autoplay blocks cleanly.
    }
  }

  playReveal(tier: BadgeTierId) {
    const ctx = this.ensureContext();
    if (!ctx) return;
    try {
      const recipe = TIER_CHIMES[tier];
      const now = ctx.currentTime;
      const filter = ctx.createBiquadFilter();
      filter.type = 'lowpass';
      filter.frequency.setValueAtTime(2800, now);
      filter.frequency.exponentialRampToValueAtTime(1100, now + recipe.duration);
      filter.connect(ctx.destination);

      recipe.chord.forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        const start = now + idx * 0.042;
        osc.type = idx % 2 === 0 ? 'sine' : 'triangle';
        osc.frequency.setValueAtTime(freq, start);

        const peak = Math.max(0.015, 0.042 - idx * 0.004);
        gain.gain.setValueAtTime(0.0001, start);
        gain.gain.linearRampToValueAtTime(peak, start + 0.035);
        gain.gain.exponentialRampToValueAtTime(0.0001, start + recipe.duration);

        osc.connect(gain);
        gain.connect(filter);
        osc.start(start);
        osc.stop(start + recipe.duration + 0.05);
      });
    } catch {
      // Ignore autoplay blocks cleanly.
    }
  }

  dispose() {
    if (this.ctx) {
      const ctx = this.ctx;
      this.ctx = null;
      void ctx.close().catch(() => {});
    }
  }
}
