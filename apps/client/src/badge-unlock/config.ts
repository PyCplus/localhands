export type BadgeTierId =
  | 'spark'
  | 'steadfast'
  | 'catalyst'
  | 'architect'
  | 'beacon'
  | 'luminary';

export type BadgeParticleShape = 'orb' | 'diamond' | 'shard' | 'parcel' | 'petal' | 'spark';

export type BadgeMotifId =
  | 'lantern-path'
  | 'embrace-arcs'
  | 'hearth-beacons'
  | 'gable-pulse'
  | 'parcel-lanes'
  | 'chronometer'
  | 'ignition-grid'
  | 'civic-network'
  | 'golden-colonnade'
  | 'botanical-aurora';

export type RingStyle =
  | 'single-halo'
  | 'counter-rings'
  | 'triple-lattice'
  | 'sacred-octagram'
  | 'solar-mandala'
  | 'prism-portals';

export type RevealStyleType =
  | 'warm-pulse'
  | 'astrolabe-turn'
  | 'shockwave-burst'
  | 'cosmic-architect'
  | 'eclipse-corona'
  | 'aurora-genesis';

export type IdleStyleType =
  | 'gentle-glow'
  | 'orbital-drift'
  | 'ember-float'
  | 'constellation-hum'
  | 'radiant-altar'
  | 'living-aurora';

export interface TierConfig {
  id: BadgeTierId;
  rank: 1 | 2 | 3 | 4 | 5 | 6;
  label: string;
  rarityLabel: string;
  celebrationHeader: string;
  durationMs: number;
  compactDurationMs: number;
  anticipationEnd: number; // normalized 0..1
  pauseStart: number; // normalized 0..1
  pauseEnd: number; // normalized 0..1
  revealAt: number; // normalized 0..1
  particleCount: number;
  maxFlashAlpha: number;
  cameraZoomPeak: number;
  pillBg: string;
  pillBorder: string;
  pillText: string;
  pillGlow: string;
  description: string;
}

export interface BadgeVisualProfile {
  id: string;
  tier: BadgeTierId;
  primary: string;
  secondary: string;
  accent: string;
  glow: string;
  bgDeep: string;
  bgMid: string;
  particleShape: BadgeParticleShape;
  motif: BadgeMotifId;
  ringStyle: RingStyle;
  revealStyle: RevealStyleType;
  idleStyle: IdleStyleType;
  celebrationNote: string;
  motifLabel: string;
}

export interface BadgeCatalogEntry {
  id: string;
  title: string;
  description: string;
  sampleContribution: string;
}

export const TIER_ORDER: BadgeTierId[] = [
  'spark',
  'steadfast',
  'catalyst',
  'architect',
  'beacon',
  'luminary',
];

export const TIERS: Record<BadgeTierId, TierConfig> = {
  spark: {
    id: 'spark',
    rank: 1,
    label: 'Beginner',
    rarityLabel: 'Beginner',
    celebrationHeader: 'Badge earned',
    durationMs: 2100,
    compactDurationMs: 1150,
    anticipationEnd: 0.28,
    pauseStart: 0.39,
    pauseEnd: 0.42,
    revealAt: 0.42,
    particleCount: 38,
    maxFlashAlpha: 0.24,
    cameraZoomPeak: 1.025,
    pillBg: 'rgba(138, 207, 130, 0.16)',
    pillBorder: 'rgba(176, 232, 152, 0.48)',
    pillText: '#e6ffd6',
    pillGlow: 'rgba(154, 205, 109, 0.3)',
    description: 'Warm, welcoming reveal celebrating a meaningful first step.',
  },
  steadfast: {
    id: 'steadfast',
    rank: 2,
    label: 'Intermediate',
    rarityLabel: 'Intermediate',
    celebrationHeader: 'Badge earned',
    durationMs: 2900,
    compactDurationMs: 1450,
    anticipationEnd: 0.25,
    pauseStart: 0.44,
    pauseEnd: 0.48,
    revealAt: 0.48,
    particleCount: 58,
    maxFlashAlpha: 0.34,
    cameraZoomPeak: 1.045,
    pillBg: 'rgba(237, 188, 101, 0.18)',
    pillBorder: 'rgba(249, 217, 146, 0.56)',
    pillText: '#fff2ca',
    pillGlow: 'rgba(237, 188, 101, 0.35)',
    description: 'Counter-rotating dual rings and orbital drift marking steady commitment.',
  },
  catalyst: {
    id: 'catalyst',
    rank: 3,
    label: 'Experienced',
    rarityLabel: 'Experienced',
    celebrationHeader: 'Badge earned',
    durationMs: 3800,
    compactDurationMs: 1850,
    anticipationEnd: 0.22,
    pauseStart: 0.46,
    pauseEnd: 0.53,
    revealAt: 0.53,
    particleCount: 84,
    maxFlashAlpha: 0.44,
    cameraZoomPeak: 1.065,
    pillBg: 'rgba(120, 200, 199, 0.18)',
    pillBorder: 'rgba(165, 240, 238, 0.58)',
    pillText: '#dffefb',
    pillGlow: 'rgba(120, 200, 199, 0.42)',
    description: 'Geometric lattice buildup, stillness beat, and dual shockwave release.',
  },
  architect: {
    id: 'architect',
    rank: 4,
    label: 'Expert',
    rarityLabel: 'Expert',
    celebrationHeader: 'Badge earned',
    durationMs: 4700,
    compactDurationMs: 2200,
    anticipationEnd: 0.22,
    pauseStart: 0.52,
    pauseEnd: 0.58,
    revealAt: 0.58,
    particleCount: 112,
    maxFlashAlpha: 0.52,
    cameraZoomPeak: 1.085,
    pillBg: 'rgba(139, 187, 211, 0.2)',
    pillBorder: 'rgba(182, 224, 255, 0.64)',
    pillText: '#e6f5ff',
    pillGlow: 'rgba(139, 187, 211, 0.46)',
    description: 'Full-viewport blueprint cosmos, 3-layer parallax shards, and sacred octagram.',
  },
  beacon: {
    id: 'beacon',
    rank: 5,
    label: 'Master',
    rarityLabel: 'Master',
    celebrationHeader: 'Badge earned',
    durationMs: 5800,
    compactDurationMs: 2600,
    anticipationEnd: 0.21,
    pauseStart: 0.52,
    pauseEnd: 0.59,
    revealAt: 0.59,
    particleCount: 145,
    maxFlashAlpha: 0.6,
    cameraZoomPeak: 1.11,
    pillBg: 'rgba(222, 183, 79, 0.24)',
    pillBorder: 'rgba(255, 232, 146, 0.78)',
    pillText: '#fff6cc',
    pillGlow: 'rgba(248, 206, 98, 0.54)',
    description: 'Eclipse void ignition, gilded gyroscope rings, and solar cathedral corona.',
  },
  luminary: {
    id: 'luminary',
    rank: 6,
    label: 'Community Leader',
    rarityLabel: 'Community Leader',
    celebrationHeader: 'Badge earned',
    durationMs: 6800,
    compactDurationMs: 3000,
    anticipationEnd: 0.2,
    pauseStart: 0.52,
    pauseEnd: 0.59,
    revealAt: 0.59,
    particleCount: 165,
    maxFlashAlpha: 0.62,
    cameraZoomPeak: 1.13,
    pillBg: 'rgba(183, 160, 227, 0.24)',
    pillBorder: 'rgba(224, 206, 255, 0.82)',
    pillText: '#f5eeff',
    pillGlow: 'rgba(183, 160, 227, 0.6)',
    description: 'Multi-act prism-portal dive and sweeping iridescent northern-lights transformation.',
  },
};

export const BADGE_VISUAL_PROFILES: Record<string, BadgeVisualProfile> = {
  'first-step': {
    id: 'first-step',
    tier: 'spark',
    primary: '#9acd6d',
    secondary: '#ffd25e',
    accent: '#e9ffb7',
    glow: '#a5df79',
    bgDeep: '#061511',
    bgMid: '#123326',
    particleShape: 'orb',
    motif: 'lantern-path',
    ringStyle: 'single-halo',
    revealStyle: 'warm-pulse',
    idleStyle: 'gentle-glow',
    celebrationNote: 'Every great community story begins with someone deciding to show up.',
    motifLabel: 'Stepping-stone lanterns',
  },
  'first-help': {
    id: 'first-help',
    tier: 'spark',
    primary: '#84c99c',
    secondary: '#ed9976',
    accent: '#e1ffd5',
    glow: '#8fdba8',
    bgDeep: '#061512',
    bgMid: '#133229',
    particleShape: 'petal',
    motif: 'embrace-arcs',
    ringStyle: 'single-halo',
    revealStyle: 'warm-pulse',
    idleStyle: 'gentle-glow',
    celebrationNote: 'A single neighborly hand makes the whole block stronger.',
    motifLabel: 'Twin helping arcs',
  },
  regular: {
    id: 'regular',
    tier: 'steadfast',
    primary: '#edbc65',
    secondary: '#638f6b',
    accent: '#fff2bd',
    glow: '#f3c772',
    bgDeep: '#100c07',
    bgMid: '#2d2113',
    particleShape: 'spark',
    motif: 'hearth-beacons',
    ringStyle: 'counter-rings',
    revealStyle: 'astrolabe-turn',
    idleStyle: 'orbital-drift',
    celebrationNote: 'Five times over, your neighbors knew they could see you there.',
    motifLabel: 'Five hearth beacons',
  },
  'neighbor-you-can-count-on': {
    id: 'neighbor-you-can-count-on',
    tier: 'steadfast',
    primary: '#df9bad',
    secondary: '#f4c79c',
    accent: '#ffe2eb',
    glow: '#e8a8bb',
    bgDeep: '#140910',
    bgMid: '#311725',
    particleShape: 'orb',
    motif: 'gable-pulse',
    ringStyle: 'counter-rings',
    revealStyle: 'astrolabe-turn',
    idleStyle: 'orbital-drift',
    celebrationNote: 'Three verified moments of steady neighborly care.',
    motifLabel: 'Harmonic neighborhood gables',
  },
  'helping-hands': {
    id: 'helping-hands',
    tier: 'catalyst',
    primary: '#eb9b77',
    secondary: '#f4d474',
    accent: '#ffe3ad',
    glow: '#f2a984',
    bgDeep: '#130908',
    bgMid: '#341914',
    particleShape: 'parcel',
    motif: 'parcel-lanes',
    ringStyle: 'triple-lattice',
    revealStyle: 'shockwave-burst',
    idleStyle: 'ember-float',
    celebrationNote: 'Supplies gathered, packed, and delivered straight to where they mattered.',
    motifLabel: 'Converging supply parcels',
  },
  'time-giver': {
    id: 'time-giver',
    tier: 'catalyst',
    primary: '#78c8c7',
    secondary: '#efa75d',
    accent: '#d4f8f7',
    glow: '#88dad9',
    bgDeep: '#051216',
    bgMid: '#103037',
    particleShape: 'diamond',
    motif: 'chronometer',
    ringStyle: 'triple-lattice',
    revealStyle: 'shockwave-burst',
    idleStyle: 'ember-float',
    celebrationNote: 'Ten verified hours invested directly in your community.',
    motifLabel: 'Chronometer dial',
  },
  'idea-to-action': {
    id: 'idea-to-action',
    tier: 'architect',
    primary: '#e9bf51',
    secondary: '#639d76',
    accent: '#fff0a5',
    glow: '#f5d067',
    bgDeep: '#0e1007',
    bgMid: '#262b12',
    particleShape: 'shard',
    motif: 'ignition-grid',
    ringStyle: 'sacred-octagram',
    revealStyle: 'cosmic-architect',
    idleStyle: 'constellation-hum',
    celebrationNote: 'You turned a neighborhood priority into real coordinated results.',
    motifLabel: 'Ignition filament grid',
  },
  'community-builder': {
    id: 'community-builder',
    tier: 'architect',
    primary: '#8bbbd3',
    secondary: '#ffd970',
    accent: '#e0f1ff',
    glow: '#97cbe4',
    bgDeep: '#060e18',
    bgMid: '#12293e',
    particleShape: 'diamond',
    motif: 'civic-network',
    ringStyle: 'sacred-octagram',
    revealStyle: 'cosmic-architect',
    idleStyle: 'constellation-hum',
    celebrationNote: 'Three shared ideas built from blueprint into lasting civic outcomes.',
    motifLabel: 'Expanding civic constellation',
  },
  'community-pillar': {
    id: 'community-pillar',
    tier: 'beacon',
    primary: '#deb74f',
    secondary: '#fff4ae',
    accent: '#fffbe0',
    glow: '#f6d26c',
    bgDeep: '#0a0702',
    bgMid: '#261b08',
    particleShape: 'spark',
    motif: 'golden-colonnade',
    ringStyle: 'solar-mandala',
    revealStyle: 'eclipse-corona',
    idleStyle: 'radiant-altar',
    celebrationNote: 'Twenty community efforts anchored by your presence and dedication.',
    motifLabel: 'Gilded architectural colonnade',
  },
  changemaker: {
    id: 'changemaker',
    tier: 'luminary',
    primary: '#b7a0e3',
    secondary: '#63a880',
    accent: '#ede3ff',
    glow: '#cbb6f7',
    bgDeep: '#060410',
    bgMid: '#1a1233',
    particleShape: 'petal',
    motif: 'botanical-aurora',
    ringStyle: 'prism-portals',
    revealStyle: 'aurora-genesis',
    idleStyle: 'living-aurora',
    celebrationNote: 'Fifty verified hours cultivating real, enduring change across your neighborhood.',
    motifLabel: 'Iridescent botanical aurora',
  },
};

export const ALL_BADGE_CATALOG: BadgeCatalogEntry[] = [
  {
    id: 'first-step',
    title: 'First good step',
    description: 'Attend your first community event or goal',
    sampleContribution: 'Neighborhood Garden Workday',
  },
  {
    id: 'first-help',
    title: 'First helping hand',
    description: 'Complete a verified help request',
    sampleContribution: '30 minutes helping with the pantry delivery',
  },
  {
    id: 'regular',
    title: 'Community regular',
    description: 'Show up for 5 different community efforts',
    sampleContribution: 'Saturday Library Coding Workshop (5th effort)',
  },
  {
    id: 'neighbor-you-can-count-on',
    title: 'Neighbor you can count on',
    description: 'Complete 3 verified help requests',
    sampleContribution: 'Winter Senior Grocery Delivery',
  },
  {
    id: 'helping-hands',
    title: 'Helping hands',
    description: 'Earn 50 confirmed supply points',
    sampleContribution: 'Back-to-School Kit Drive & Pantry Staples',
  },
  {
    id: 'time-giver',
    title: 'Time well given',
    description: 'Contribute 10 verified volunteer hours',
    sampleContribution: '10 hours verified across Claremont programs',
  },
  {
    id: 'idea-to-action',
    title: 'Idea into action',
    description: 'Organize an event for a community idea and publish the result',
    sampleContribution: 'Maple Street Composting Initiative Outcome',
  },
  {
    id: 'community-builder',
    title: 'Community builder',
    description: 'Publish outcomes for 3 events organized around community ideas',
    sampleContribution: 'Three Neighborhood Priority Campaigns',
  },
  {
    id: 'community-pillar',
    title: 'Community pillar',
    description: 'Attend 20 different community efforts',
    sampleContribution: '20 verified community shifts across the city',
  },
  {
    id: 'changemaker',
    title: 'Changemaker',
    description: 'Contribute 50 verified volunteer hours',
    sampleContribution: '50 verified hours of sustained neighborhood leadership',
  },
];

export function getTierConfig(tier: BadgeTierId): TierConfig {
  return TIERS[tier] ?? TIERS.spark;
}

export function getBadgeVisualProfile(
  badgeId: string,
  tierOverride?: BadgeTierId,
): BadgeVisualProfile {
  const base = BADGE_VISUAL_PROFILES[badgeId] ?? BADGE_VISUAL_PROFILES['first-step'];
  if (!tierOverride || tierOverride === base.tier) {
    return base;
  }
  const ringByTier: Record<BadgeTierId, RingStyle> = {
    spark: 'single-halo',
    steadfast: 'counter-rings',
    catalyst: 'triple-lattice',
    architect: 'sacred-octagram',
    beacon: 'solar-mandala',
    luminary: 'prism-portals',
  };
  const revealByTier: Record<BadgeTierId, RevealStyleType> = {
    spark: 'warm-pulse',
    steadfast: 'astrolabe-turn',
    catalyst: 'shockwave-burst',
    architect: 'cosmic-architect',
    beacon: 'eclipse-corona',
    luminary: 'aurora-genesis',
  };
  const idleByTier: Record<BadgeTierId, IdleStyleType> = {
    spark: 'gentle-glow',
    steadfast: 'orbital-drift',
    catalyst: 'ember-float',
    architect: 'constellation-hum',
    beacon: 'radiant-altar',
    luminary: 'living-aurora',
  };
  return {
    ...base,
    tier: tierOverride,
    ringStyle: ringByTier[tierOverride],
    revealStyle: revealByTier[tierOverride],
    idleStyle: idleByTier[tierOverride],
  };
}
