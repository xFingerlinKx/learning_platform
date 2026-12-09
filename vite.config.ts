import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [],
  build: {
    manifest: true,
    outDir: 'static_dist',
    emptyOutDir: true,
    rollupOptions: {
      input: {
        main: 'frontend/src/main.ts',
      },
    },
  },
});
