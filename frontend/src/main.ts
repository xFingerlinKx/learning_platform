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

function initLessonPage(): void {
  const root = document.querySelector('[data-lesson-page]');
  if (!root) {
    return;
  }

  root.querySelectorAll('[data-copy-code]').forEach((button) => {
    button.addEventListener('click', async () => {
      const block = button.closest('.code-block');
      const pre = block?.querySelector('pre');
      const text = pre?.textContent ?? '';
      try {
        await navigator.clipboard.writeText(text);
        const previous = button.textContent;
        button.textContent = 'Скопировано';
        window.setTimeout(() => {
          button.textContent = previous;
        }, 1500);
      } catch {
        button.textContent = 'Ошибка';
      }
    });
  });

  const headings = Array.from(root.querySelectorAll('.lesson-prose h2[id], .lesson-prose h3[id]'));
  const tocLinks = Array.from(root.querySelectorAll('[data-toc-link]'));
  if (!headings.length || !tocLinks.length) {
    return;
  }

  const setActive = (id: string): void => {
    tocLinks.forEach((link) => {
      const target = link.getAttribute('data-toc-target');
      link.classList.toggle('is-active', target === id);
    });
  };

  const observer = new IntersectionObserver(
    (entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
      if (visible[0]?.target.id) {
        setActive(visible[0].target.id);
      }
    },
    { rootMargin: '-20% 0px -70% 0px', threshold: [0, 0.25, 0.5, 1] },
  );

  headings.forEach((heading) => observer.observe(heading));
  if (headings[0]?.id) {
    setActive(headings[0].id);
  }
}

document.addEventListener('DOMContentLoaded', () => {
  initThemeToggle();
  initLessonPage();
  window.Alpine = Alpine;
  Alpine.start();
});

document.body.addEventListener('htmx:afterSwap', (event) => {
  const detail = event as CustomEvent<{ target?: HTMLElement }>;
  if (detail.detail.target?.id === 'lesson-progress-control') {
    initLessonPage();
  }
});