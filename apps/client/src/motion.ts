import React, { useEffect, useRef, useState } from 'react';

export function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

export type CountUpOptions = {
  startFromZero?: boolean;
  from?: number;
  durationMs?: number;
};

export type CountUpResult = {
  value: number;
  delta: number;
  animating: boolean;
  pulseKey: number;
};

export function useCountUp(target: number, options?: CountUpOptions): CountUpResult {
  const safeTarget = Number.isFinite(target) ? target : 0;
  const startFromZero = Boolean(options?.startFromZero);
  const explicitFrom = options?.from;
  const baseDuration = options?.durationMs ?? 900;

  const initialDisplay = (): number => {
    if (prefersReducedMotion()) return safeTarget;
    if (explicitFrom !== undefined && Number.isFinite(explicitFrom)) return explicitFrom;
    if (startFromZero && safeTarget > 0) return 0;
    return safeTarget;
  };

  const [display, setDisplay] = useState<number>(initialDisplay);
  const [delta, setDelta] = useState<number>(0);
  const [animating, setAnimating] = useState<boolean>(false);
  const [pulseKey, setPulseKey] = useState<number>(0);

  const mountedRef = useRef(false);
  const prevTargetRef = useRef<number>(
    explicitFrom !== undefined && Number.isFinite(explicitFrom) ? explicitFrom : safeTarget,
  );
  const displayRef = useRef<number>(display);
  const rafRef = useRef<number>(0);
  const deltaTimerRef = useRef<number>(0);

  useEffect(() => {
    displayRef.current = display;
  }, [display]);

  useEffect(() => {
    if (rafRef.current) {
      window.cancelAnimationFrame(rafRef.current);
      rafRef.current = 0;
    }

    const reduced = prefersReducedMotion();
    const isInitial = !mountedRef.current;
    mountedRef.current = true;

    const prevCommitted = prevTargetRef.current;
    if (!isInitial && safeTarget === prevCommitted) {
      return;
    }

    if (reduced) {
      prevTargetRef.current = safeTarget;
      displayRef.current = safeTarget;
      setDisplay(safeTarget);
      setAnimating(false);
      return;
    }

    let startValue = displayRef.current;
    if (isInitial) {
      if (explicitFrom !== undefined && Number.isFinite(explicitFrom)) {
        startValue = explicitFrom;
      } else if (startFromZero && safeTarget > 0) {
        startValue = 0;
      } else {
        prevTargetRef.current = safeTarget;
        return;
      }
    }

    if (!isInitial && safeTarget > prevCommitted) {
      const gained = Math.round(safeTarget - prevCommitted);
      if (gained > 0) {
        setDelta(gained);
        setPulseKey((k) => k + 1);
        if (deltaTimerRef.current) {
          window.clearTimeout(deltaTimerRef.current);
        }
        deltaTimerRef.current = window.setTimeout(() => {
          setDelta(0);
          deltaTimerRef.current = 0;
        }, 2600);
      }
    }

    prevTargetRef.current = safeTarget;
    if (startValue === safeTarget) {
      displayRef.current = safeTarget;
      setDisplay(safeTarget);
      setAnimating(false);
      return;
    }

    const change = Math.abs(safeTarget - startValue);
    const effectiveDuration = Math.max(
      180,
      Math.min(2000, change <= 5 ? Math.min(baseDuration, 420) : baseDuration),
    );
    const startTime = performance.now();
    setAnimating(true);

    const step = (now: number) => {
      if (prefersReducedMotion()) {
        displayRef.current = safeTarget;
        setDisplay(safeTarget);
        setAnimating(false);
        rafRef.current = 0;
        return;
      }
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / effectiveDuration);
      const eased = 1 - (1 - progress) ** 3;
      const current = startValue + (safeTarget - startValue) * eased;
      displayRef.current = current;
      setDisplay(current);
      if (progress < 1) {
        rafRef.current = window.requestAnimationFrame(step);
      } else {
        displayRef.current = safeTarget;
        setDisplay(safeTarget);
        setAnimating(false);
        rafRef.current = 0;
      }
    };

    rafRef.current = window.requestAnimationFrame(step);

    return () => {
      if (rafRef.current) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = 0;
      }
    };
  }, [safeTarget, startFromZero, explicitFrom, baseDuration]);

  useEffect(
    () => () => {
      if (rafRef.current) window.cancelAnimationFrame(rafRef.current);
      if (deltaTimerRef.current) window.clearTimeout(deltaTimerRef.current);
    },
    [],
  );

  return {
    value: Math.round(display),
    delta,
    animating,
    pulseKey,
  };
}

export function AnimatedNumber({
  value,
  startFromZero = false,
  from,
  durationMs,
  format = (n: number) => n.toLocaleString(),
  className,
  showDelta = false,
}: {
  value: number;
  startFromZero?: boolean;
  from?: number;
  durationMs?: number;
  format?: (n: number) => string;
  className?: string;
  showDelta?: boolean;
}) {
  const { value: displayValue, delta, pulseKey } = useCountUp(value, {
    startFromZero,
    from,
    durationMs,
  });

  return React.createElement(
    'span',
    {
      className: className ? `lh-animated-num ${className}` : 'lh-animated-num',
      style: { fontVariantNumeric: 'tabular-nums' },
    },
    format(displayValue),
    showDelta && delta > 0
      ? React.createElement(
          'span',
          {
            key: pulseKey,
            className: 'lh-points-delta lh-inline-delta',
            'aria-live': 'polite',
          },
          `+${format(delta)}`,
        )
      : null,
  );
}
