import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { Badge } from '../community-api';
import { BadgeUnlockOverlay, type PreviewViewportFrame } from './BadgeUnlockOverlay.web';
import type { BadgeTierId } from './config';

export interface BadgeUnlockRequest {
  badge: Pick<Badge, 'id' | 'title' | 'description'>;
  contribution: string;
  mode: 'award' | 'replay' | 'preview' | 'locked';
  tierOverride?: BadgeTierId;
  forceReducedMotion?: boolean;
  compactOverride?: boolean;
  previewFrame?: PreviewViewportFrame;
  dedupeKey?: string;
  onAcknowledge?: () => Promise<void>;
  onViewImpact?: () => void;
  onDismiss?: () => void;
}

interface InternalQueueItem extends BadgeUnlockRequest {
  instanceId: string;
}

interface BadgeUnlockContextValue {
  activeItem: InternalQueueItem | null;
  queueLength: number;
  busy: boolean;
  error: string | null;
  playBadgeUnlock: (request: BadgeUnlockRequest) => void;
  enqueueBadgeUnlocks: (requests: BadgeUnlockRequest[]) => void;
  clearQueue: () => void;
}

const BadgeUnlockContext = createContext<BadgeUnlockContextValue | null>(null);

let imperativeEnqueue: ((requests: BadgeUnlockRequest[]) => void) | null = null;

export function playBadgeUnlock(request: BadgeUnlockRequest) {
  imperativeEnqueue?.([request]);
}

export function enqueueBadgeUnlocks(requests: BadgeUnlockRequest[]) {
  imperativeEnqueue?.(requests);
}

let seq = 0;

export function BadgeUnlockProvider({ children }: { children: React.ReactNode }) {
  const [queue, setQueue] = useState<InternalQueueItem[]>([]);
  const [sessionTotal, setSessionTotal] = useState(0);
  const [completedCount, setCompletedCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const enqueueBadgeUnlocksInternal = useCallback((requests: BadgeUnlockRequest[]) => {
    if (!requests.length) return;
    setQueue((prev) => {
      const existingKeys = new Set(prev.map((item) => item.dedupeKey).filter(Boolean));
      const additions: InternalQueueItem[] = [];
      for (const req of requests) {
        if (req.dedupeKey && existingKeys.has(req.dedupeKey)) continue;
        if (req.dedupeKey) existingKeys.add(req.dedupeKey);
        seq += 1;
        additions.push({ ...req, instanceId: `unlock-${seq}` });
      }
      if (!additions.length) return prev;
      setSessionTotal((total) => (prev.length === 0 ? additions.length : total + additions.length));
      if (prev.length === 0) {
        setCompletedCount(0);
        setError(null);
      }
      return [...prev, ...additions];
    });
  }, []);

  const playBadgeUnlockInternal = useCallback(
    (request: BadgeUnlockRequest) => {
      enqueueBadgeUnlocksInternal([request]);
    },
    [enqueueBadgeUnlocksInternal],
  );

  const clearQueue = useCallback(() => {
    setQueue([]);
    setSessionTotal(0);
    setCompletedCount(0);
    setBusy(false);
    setError(null);
  }, []);

  useEffect(() => {
    imperativeEnqueue = enqueueBadgeUnlocksInternal;
    return () => {
      if (imperativeEnqueue === enqueueBadgeUnlocksInternal) {
        imperativeEnqueue = null;
      }
    };
  }, [enqueueBadgeUnlocksInternal]);

  const activeItem = queue[0] ?? null;

  const advance = async (viewImpact: boolean) => {
    if (!activeItem || busy) return;
    setError(null);
    if (activeItem.onAcknowledge) {
      setBusy(true);
      try {
        await activeItem.onAcknowledge();
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Could not save badge acknowledgment. Please try again.');
        setBusy(false);
        return;
      }
      setBusy(false);
    }

    const impactCallback = viewImpact ? activeItem.onViewImpact : undefined;
    const dismissCallback = activeItem.onDismiss;

    setQueue((prev) => {
      const remaining = prev.slice(1);
      if (remaining.length === 0) {
        setSessionTotal(0);
        setCompletedCount(0);
      } else {
        setCompletedCount((c) => c + 1);
      }
      return remaining;
    });

    dismissCallback?.();
    impactCallback?.();
  };

  return (
    <BadgeUnlockContext.Provider
      value={{
        activeItem,
        queueLength: queue.length,
        busy,
        error,
        playBadgeUnlock: playBadgeUnlockInternal,
        enqueueBadgeUnlocks: enqueueBadgeUnlocksInternal,
        clearQueue,
      }}
    >
      {children}
      {activeItem && (
        <BadgeUnlockOverlay
          key={activeItem.instanceId}
          badge={activeItem.badge}
          contribution={activeItem.contribution}
          mode={activeItem.mode}
          tierOverride={activeItem.tierOverride}
          forceReducedMotion={activeItem.forceReducedMotion}
          compactOverride={activeItem.compactOverride}
          previewFrame={activeItem.previewFrame}
          queueIndex={sessionTotal > 1 ? completedCount + 1 : undefined}
          queueTotal={sessionTotal > 1 ? sessionTotal : undefined}
          busy={busy}
          error={error}
          onDone={() => void advance(false)}
          onImpact={activeItem.onViewImpact ? () => void advance(true) : undefined}
        />
      )}
    </BadgeUnlockContext.Provider>
  );
}

export function useBadgeUnlock(): BadgeUnlockContextValue {
  const ctx = useContext(BadgeUnlockContext);
  if (!ctx) {
    throw new Error('useBadgeUnlock must be used inside BadgeUnlockProvider.');
  }
  return ctx;
}
