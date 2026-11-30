import { useSyncExternalStore } from 'react'

// Obsidian dark is the default; "cream" is the warm light mode. Same two modes as the real frontend
// (frontend/src/theme/tokens.ts). The choice is remembered in the browser; if storage is blocked
// the page still works and simply forgets on reload.
export type Mode = 'dark' | 'light'

const KEY = 'nexgen-qms-theme'
let mode: Mode = 'dark'
try {
  const saved = localStorage.getItem(KEY)
  if (saved === 'light' || saved === 'dark') mode = saved
} catch { /* storage unavailable */ }

const listeners = new Set<() => void>()

function apply() {
  document.documentElement.dataset.theme = mode
  document.documentElement.style.colorScheme = mode
}
apply()

export function setMode(next: Mode) {
  mode = next
  try { localStorage.setItem(KEY, next) } catch { /* ignore */ }
  apply()
  listeners.forEach(l => l())
}

export const toggleMode = () => setMode(mode === 'dark' ? 'light' : 'dark')

export function useMode(): Mode {
  return useSyncExternalStore(cb => { listeners.add(cb); return () => listeners.delete(cb) }, () => mode)
}
