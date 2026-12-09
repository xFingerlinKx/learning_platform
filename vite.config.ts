import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [tailwindcss()],
  build: {
    manifest: 'manifest.json',
    outDir: 'static_dist',
    emptyOutDir: true,
    rollupOptions: {
      input: {
        main: 'frontend/src/main.ts',
      },
    },
  },
});