import '@fontsource-variable/inter';
import '@fontsource-variable/jetbrains-mono';
import Alpine from 'alpinejs';
import htmx from 'htmx.org';

import './styles/app.css';

declare global {
  interface Window {
    htmx: typeof htmx;
    Alpine: typeof Alpine;
  }
}

window.htmx = htmx;

function initThemeToggle(): void {
  const root = document.documentElement;

  const getStored = (): 'light' | 'dark' | null => {
    const value = localStorage.getItem('theme');
    if (value === 'light' || value === 'dark') {
      return value;
    }
    return null;
  };

  const applyTheme = (theme: 'light' | 'dark'): void => {
    root.classList.toggle('dark', theme === 'dark');
    localStorage.setItem('theme', theme);
  };

  const resolved = getStored() ?? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  applyTheme(resolved);

  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', (event) => {
    if (getStored() !== null) {
      return;
    }
    applyTheme(event.matches ? 'dark' : 'light');
  });

  document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
    button.addEventListener('click', () => {
      const next = root.classList.contains('dark') ? 'light' : 'dark';
      applyTheme(next);
    });
  });
}

document.addEventListener('DOMContentLoaded', () => {
  initThemeToggle();
  window.Alpine = Alpine;
  Alpine.start();
});