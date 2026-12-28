import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { defineConfig, type Plugin } from 'vite';

const RAPIER_MJS_SUFFIX = '/@dimforge/rapier3d-compat/dist/rapier.mjs';
const RAPIER_BASE64_WASM_RE =
  /\b[A-Za-z0-9_$]+\.toByteArray\("AGFzbQE[A-Za-z0-9+/=]*"\)\.buffer\b/;

/**
 * Externalizes Rapier's base64-inlined WASM binary as a hashed asset during
 * production builds so the JS chunk drops from ~4.3 MB to ~230 kB and the
 * browser can stream-compile `rapier_wasm3d_bg.wasm` directly.
 */
function rapierExternalWasm(): Plugin {
  return {
    name: 'rapier-external-wasm',
    apply: 'build',
    transform(code, id) {
      if (!id.replace(/\\/g, '/').endsWith(RAPIER_MJS_SUFFIX)) {
        return null;
      }
      if (!RAPIER_BASE64_WASM_RE.test(code)) {
        this.error('Expected base64-inlined Rapier WASM in rapier.mjs');
      }
      const wasmPath = join(dirname(id), 'rapier_wasm3d_bg.wasm');
      const refId = this.emitFile({
        type: 'asset',
        name: 'rapier_wasm3d_bg.wasm',
        source: readFileSync(wasmPath),
      });
      const replaced = code.replace(
        RAPIER_BASE64_WASM_RE,
        `import.meta.ROLLUP_FILE_URL_${refId}`,
      );
      return { code: replaced, map: null };
    },
  };
}

// GLSL shaders (.vert / .frag / .glsl) are imported via Vite's built-in `?raw`
// suffix (typed in `src/types/glsl.d.ts`), avoiding extra bundler plugin dependencies.
export default defineConfig({
  plugins: [rapierExternalWasm()],
  server: {
    port: 5173,
    open: false,
  },
  build: {
    target: 'es2022',
    rolldownOptions: {
      output: {
        codeSplitting: {
          includeDependenciesRecursively: false,
          groups: [
            {
              name: 'rapier',
              test: /node_modules\/@dimforge\/rapier3d-compat\//,
              priority: 20,
            },
            {
              name: 'three-jsm',
              test: /node_modules\/three\/examples\/jsm\//,
              priority: 20,
            },
            {
              name: 'three-core',
              test: /node_modules\/three\/build\/three\.core\.js/,
              priority: 15,
            },
            {
              name: 'three',
              test: /node_modules\/three\//,
              priority: 10,
            },
          ],
        },
      },
    },
  },
});
