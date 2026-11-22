import { useSyncExternalStore } from 'react';

const storageKey = 'ca-mode';
const systemColorScheme = window.matchMedia('(prefers-color-scheme: dark)');
const listeners = new Set();

function normalizePreference(value) {
  return value === 'light' || value === 'dark' ? value : 'system';
}

function readPreference() {
  try {
    return normalizePreference(window.localStorage.getItem(storageKey) ?? 'dark');
  } catch {
    return 'dark';
  }
}

function resolveMode(preference) {
  if (preference !== 'system') return preference;
  return systemColorScheme.matches ? 'dark' : 'light';
}

const initialPreference = readPreference();
let snapshot = { preference: initialPreference, mode: resolveMode(initialPreference) };

function applyPreference(preference) {
  const mode = resolveMode(preference);
  const root = document.documentElement;
  root.dataset.mode = mode;
  root.style.colorScheme = mode;

  if (snapshot.preference === preference && snapshot.mode === mode) return;
  snapshot = { preference, mode };
  listeners.forEach((listener) => listener());
}

function onSystemChange() {
  if (snapshot.preference === 'system') applyPreference('system');
}

function subscribe(listener) {
  listeners.add(listener);
  if (listeners.size === 1) {
    systemColorScheme.addEventListener('change', onSystemChange);
    applyPreference(snapshot.preference);
  }

  return () => {
    listeners.delete(listener);
    if (listeners.size === 0) {
      systemColorScheme.removeEventListener('change', onSystemChange);
    }
  };
}

function getSnapshot() {
  return snapshot;
}

function setPreference(preference) {
  const next = normalizePreference(preference);
  try {
    window.localStorage.setItem(storageKey, next);
  } catch {
    // The preference still applies in memory when storage is unavailable.
  }
  applyPreference(next);
}

export function useColorMode() {
  return { ...useSyncExternalStore(subscribe, getSnapshot), setPreference };
}
