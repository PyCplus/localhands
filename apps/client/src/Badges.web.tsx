import React from 'react';
import type { Badge } from './community-api';
import { BadgeArt } from './BadgeArt.web';
import { BadgeUnlockOverlay } from './badge-unlock/BadgeUnlockOverlay.web';
import {
  ALL_BADGE_CATALOG,
  TIERS,
  TIER_ORDER,
  getBadgeVisualProfile,
  getTierConfig,
  type BadgeTierId,
} from './badge-unlock/config';
import './badges.css';

export {
  BadgeArt,
  ALL_BADGE_CATALOG,
  TIERS,
  TIER_ORDER,
  getBadgeVisualProfile,
  getTierConfig,
  type BadgeTierId,
};

export function BadgeReveal({
  badge,
  contribution,
  onDone,
  onImpact,
  busy = false,
  error,
}: {
  badge: Pick<Badge, 'id' | 'title' | 'description'>;
  contribution: string;
  onDone: () => void;
  onImpact?: () => void;
  busy?: boolean;
  error?: string | null;
}) {
  return (
    <BadgeUnlockOverlay
      badge={badge}
      contribution={contribution}
      mode="award"
      onDone={onDone}
      onImpact={onImpact}
      busy={busy}
      error={error}
    />
  );
}
