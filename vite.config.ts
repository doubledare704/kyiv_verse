import { defineConfig } from 'vite';

// GLSL shaders (.vert / .frag / .glsl) are imported via Vite's built-in `?raw`
// suffix (typed in `src/types/glsl.d.ts`), avoiding extra bundler plugin dependencies.
export default defineConfig({
  server: {
    port: 5173,
    open: false,
  },
  build: {
    target: 'es2022',
  },
});
