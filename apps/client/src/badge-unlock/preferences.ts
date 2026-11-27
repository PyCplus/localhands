import { useEffect, useState } from 'react';

export type BadgeRevealStyle = 'cinematic' | 'compact' | 'reduced';

export interface BadgeRevealPreferences {
  style: BadgeRevealStyle;
  soundEnabled: boolean;
}

const STYLE_STORAGE_KEY = 'localhands.badge_reveal_style';
const SOUND_STORAGE_KEY = 'localhands.badge_reveal_sound';

const DEFAULT_PREFS: BadgeRevealPreferences = {
  style: 'cinematic',
  soundEnabled: false,
};

const listeners = new Set<() => void>();

function notifyListeners() {
  for (const listener of listeners) {
    listener();
  }
}

export function readRevealPreferences(): BadgeRevealPreferences {
  if (typeof window === 'undefined') return DEFAULT_PREFS;
  try {
    const rawStyle = window.localStorage.getItem(STYLE_STORAGE_KEY);
    const rawSound = window.localStorage.getItem(SOUND_STORAGE_KEY);
    const style: BadgeRevealStyle =
      rawStyle === 'compact' || rawStyle === 'reduced' || rawStyle === 'cinematic'
        ? rawStyle
        : 'cinematic';
    return {
      style,
      soundEnabled: rawSound === 'true',
    };
  } catch {
    return DEFAULT_PREFS;
  }
}

export function saveRevealPreferences(patch: Partial<BadgeRevealPreferences>): BadgeRevealPreferences {
  const next: BadgeRevealPreferences = {
    ...readRevealPreferences(),
    ...patch,
  };
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(STYLE_STORAGE_KEY, next.style);
      window.localStorage.setItem(SOUND_STORAGE_KEY, next.soundEnabled ? 'true' : 'false');
    } catch {
      // Ignore private-mode storage failures.
    }
  }
  notifyListeners();
  return next;
}

export function useBadgeRevealPreferences(): [
  BadgeRevealPreferences,
  (patch: Partial<BadgeRevealPreferences>) => void,
] {
  const [prefs, setPrefs] = useState<BadgeRevealPreferences>(() => readRevealPreferences());

  useEffect(() => {
    const sync = () => setPrefs(readRevealPreferences());
    listeners.add(sync);
    const onStorage = (event: StorageEvent) => {
      if (event.key === STYLE_STORAGE_KEY || event.key === SOUND_STORAGE_KEY) {
        sync();
      }
    };
    window.addEventListener('storage', onStorage);
    return () => {
      listeners.delete(sync);
      window.removeEventListener('storage', onStorage);
    };
  }, []);

  return [prefs, saveRevealPreferences];
}

export function isDevPreviewAllowed(): boolean {
  if (typeof window === 'undefined') return false;
  const host = window.location.hostname;
  return (
    host === 'localhost' ||
    host === '127.0.0.1' ||
    host === '[::1]' ||
    host.endsWith('.local') ||
    (typeof process !== 'undefined' && process.env?.NODE_ENV === 'development')
  );
}
