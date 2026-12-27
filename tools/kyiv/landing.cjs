// Drops the real player controller on a 7 x 7 grid over every building landmark, and on up to 49 deck
// or pylon points of every bridge, and checks it lands on the collider below.
// Needs Vite dev: BASE_URL=... node landing.cjs
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({ channel: 'chrome' });
  try {
    const page = await browser.newPage({ viewport: { width: 800, height: 500 } });
    await page.route('**/src/main.ts*', async route => {
      const response = await route.fetch();
      const code = await response.text();
      assert(code.includes('loop.start();'));
      await route.fulfill({ response, body: code.replace('loop.start();', 'window.probe = { player, physics, stream, chunkLoader };') });
    });
    await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
    await page.waitForFunction(() => window.probe?.stream && !probe.stream.pending.size);
    const results = await page.evaluate(async () => {
      const { player, physics, stream, chunkLoader } = probe;
      const dt = 1 / 60;
      const idle = { moveX: 0, moveY: 0, walk: false, run: false, jump: false, jumpDown: false, grip: false,
        gripDown: false, gripUp: false, dive: false, pointerLocked: false, touchAiming: false, device: 'keyboard' };
      physics.step(dt); // Rapier only sees new colliders after a step.
      const down = { x: 0, y: -1, z: 0 };
      const below = (x, z) => physics.raycast({ x, y: 300, z }, down, 400);
      const out = {};
      const drop = (id, points) => {
        const row = out[id] = { landed: 0, missed: [] };
        for (const [x, y, z] of points) {
          player.reset({ x, y: y + 6, z }, 0);
          let snap;
          for (let k = 0; k < 110; k++) snap = player.step(dt, idle, 0, 0);
          const { position: p, mode } = snap;
          if (mode === 'ground' && Math.abs(p.y - below(p.x, p.z).point.y) < 0.35) row.landed++;
          else row.missed.push([x, z, p.y, mode]);
        }
      };
      const grid = ({ min, max }, n) => Array.from({ length: n * n }, (_, k) => [
        min.x + (max.x - min.x) * (k % n + 0.5) / n, min.z + (max.z - min.z) * (Math.floor(k / n) + 0.5) / n]);
      const { chunks } = await (await fetch('/world/manifest.json')).json();
      for (const { id, bounds, surfaceTag } of chunks.filter(c => c.id.startsWith('landmark'))) {
        const { min, max } = bounds;
        stream.update({ x: (min.x + max.x) / 2, y: 100, z: (min.z + max.z) / 2 });
        while (!chunkLoader.getLoadedChunk(id) || stream.pending.size) await new Promise(r => setTimeout(r, 50));
        physics.step(dt);
        if (surfaceTag !== 'bridge') {
          drop(id, grid(bounds, 7).map(([x, z]) => [x, below(x, z).point.y, z]));
          continue;
        }
        const decks = grid(bounds, 160).flatMap(([x, z]) => {
          const hit = below(x, z);
          return hit?.surfaceTag === 'bridge' && hit.normal.y > 0.9 ? [[x, hit.point.y, z]] : [];
        });
        const every = Math.max(1, Math.floor(decks.length / 49));
        drop(id, decks.filter((_, i) => i % every === 0).slice(0, 49));
      }
      return out;
    });
    for (const [id, { landed, missed }] of Object.entries(results)) console.log(id, landed, 'landed', ...missed);
    assert(Object.values(results).every(row => row.landed > 0 && row.missed.length === 0));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
