import {useEffect, useState} from 'react';
import {API_LATEST} from './links.js';

const THEME_KEY = 'couchpad-site-theme';
const systemTheme = () => (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');

/** Light or dark: the visitor's choice if they made one, else the system's (and it follows changes). */
export function useTheme() {
  const [choice, setChoice] = useState(() => {
    try { return localStorage.getItem(THEME_KEY); } catch { return null; }
  });
  const [system, setSystem] = useState(systemTheme);
  useEffect(() => {
    const query = matchMedia('(prefers-color-scheme: dark)');
    const update = () => setSystem(systemTheme());
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);
  const theme = choice === 'light' || choice === 'dark' ? choice : system;
  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);
  const toggle = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setChoice(next);
    try { localStorage.setItem(THEME_KEY, next); } catch { /* private mode: this visit only */ }
  };
  return [theme, toggle];
}

/** The newest release from GitHub (version, date, setup size), or null until it arrives or if it can't. */
export function useLatestRelease() {
  const [release, setRelease] = useState(() => {
    try { return JSON.parse(sessionStorage.getItem('couchpad-release')) ?? null; } catch { return null; }
  });
  useEffect(() => {
    if (release) return;
    const controller = new AbortController();
    fetch(API_LATEST, {signal: controller.signal, headers: {Accept: 'application/vnd.github+json'}})
      .then(response => (response.ok ? response.json() : Promise.reject(new Error(response.statusText))))
      .then(data => {
        const setup = data.assets?.find(asset => asset.name === 'CouchPadSetup.exe');
        const info = {
          version: String(data.tag_name || '').replace(/^v/, ''),
          date: data.published_at,
          size: setup?.size ?? null,
          notes: data.html_url,
        };
        if (!info.version) return;
        setRelease(info);
        try { sessionStorage.setItem('couchpad-release', JSON.stringify(info)); } catch { /* fine */ }
      })
      .catch(() => { /* offline or rate-limited: the links still point at the latest release */ });
    return () => controller.abort();
  }, [release]);
  return release;
}

export const reducedMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/** A short buzz on phones that support it, like the app's key press. */
export function buzz(ms = 12) {
  try { navigator.vibrate?.(ms); } catch { /* not allowed before a gesture */ }
}
