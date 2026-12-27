// Drops the real player controller on a 7 x 7 grid over every landmark and checks it lands on
// the collider roof below. Needs Vite dev: BASE_URL=... node landing.cjs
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
    const results = await page.evaluate(() => {
      const { player, physics, chunkLoader } = probe;
      const dt = 1 / 60;
      const idle = { moveX: 0, moveY: 0, walk: false, run: false, jump: false, jumpDown: false, grip: false,
        gripDown: false, gripUp: false, dive: false, pointerLocked: false, touchAiming: false, device: 'keyboard' };
      physics.step(dt); // Rapier only sees new colliders after a step.
      const roof = (x, z) => physics.raycast({ x, y: 300, z }, { x: 0, y: -1, z: 0 }, 400)?.point.y;
      const out = {};
      for (const { id, descriptor: { bounds: { min, max } } } of chunkLoader.loadedChunks.values()) {
        if (!id.startsWith('landmark')) continue;
        const row = out[id] = { landed: 0, missed: [] };
        for (let i = 0.5; i < 7; i++) for (let j = 0.5; j < 7; j++) {
          const x = min.x + (max.x - min.x) * i / 7, z = min.z + (max.z - min.z) * j / 7;
          player.reset({ x, y: roof(x, z) + 6, z }, 0);
          let snap;
          for (let k = 0; k < 110; k++) snap = player.step(dt, idle, 0, 0);
          const { position: p, mode } = snap;
          if (mode === 'ground' && Math.abs(p.y - roof(p.x, p.z)) < 0.35) row.landed++;
          else row.missed.push([x, z, p.y, mode]);
        }
      }
      return out;
    });
    for (const [id, { landed, missed }] of Object.entries(results)) console.log(id, landed, 'landed', ...missed);
    assert.equal(Object.keys(results).length, 9);
    assert(Object.values(results).every(row => row.missed.length === 0));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
