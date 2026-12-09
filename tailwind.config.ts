import type { Config } from 'tailwindcss';

export default {
  content: [
    './templates/**/*.html',
    './frontend/src/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {},
  },
  plugins: [
    require('@tailwindcss/typography'),
  ],
} satisfies Config;
