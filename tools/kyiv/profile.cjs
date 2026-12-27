// Run against Vite dev so the browser probe stays out of the shipped game.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const routes = [
  [44.7, 1050], [-65.3, -1050], [-4243.3, 1050], [6344.7, 3150],
];

async function profile(page) {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' || message.text().includes('Failed to stream')) {
      errors.push(message.text());
    }
  });
  await page.route('**/src/main.ts*', async route => {
    const response = await route.fetch();
    const code = await response.text();
    assert(code.includes('loop.start();'));
    const body = code.replace('loop.start();', `
      const probe = window.probe = {
        player, springCamera, loop, physics, stream, scene: pipeline.scene, frames: [], loads: 0, active: false,
      };
      events.on('world:chunkLoaded', () => probe.loads++);
      function sample(t) {
        if (probe.active) {
          const s = player.getSnapshot();
          probe.frames.push({t, z: s.position.z, web: !!s.anchor,
            heap: performance.memory.usedJSHeapSize});
        }
        requestAnimationFrame(sample);
      }
      requestAnimationFrame(sample);
      loop.start();`);
    await route.fulfill({ response, body });
  });
  await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
  await page.waitForFunction(() => window.probe?.stream);
  const session = await page.context().newCDPSession(page);
  const results = [];
  for (let pass = 0; pass < 10; pass++) {
    const [x, edge] = routes[pass % routes.length];
    // Preload the approach, then move to a checkpoint 20 m short of the seam.
    await page.evaluate(({x, edge}) => {
      const position = { x, y: 200, z: edge - 1800 };
      probe.player.reset(position);
      probe.springCamera.reset({ position, yaw: Math.PI });
      probe.stream.update(position);
    }, {x, edge});
    await page.waitForFunction(() => probe.stream.pending.size === 0);
    await page.evaluate(({x, edge}) => {
      const down = {x: 0, y: -1, z: 0};
      const ground = (px, z) => probe.physics.raycast({x:px, y:500, z}, down, 700);
      for (let dx = -900; dx <= 900; dx += 5) {
        for (const dz of [-0.02, 0, 0.02]) {
          if (!ground(x + dx, edge + dz)) throw new Error('Missing floor at ' + [x+dx, edge+dz]);
        }
      }
      // Both sides must contain visible, populated building meshes before moving.
      const column = Math.round(x / 2100);
      for (const row of [Math.floor(edge / 2100), Math.ceil(edge / 2100)]) {
        const id = column === 0 && row === 0 ? 'center' : 'grid_' + column + '_' + row;
        const root = probe.scene.getObjectByName('chunk_visual_' + id);
        let populated = false;
        root?.traverseVisible(mesh => {
          if (mesh.isMesh && mesh.geometry.attributes.position.count > 0 &&
              /wall|roof/.test(mesh.material.name)) populated = true;
        });
        if (!populated) throw new Error('Missing buildings in ' + id);
      }
      probe.loop.stop();
      const position = {x, y: ground(x, edge-20).point.y + 0.02, z: edge-20};
      probe.player.reset(position, Math.PI);
      probe.springCamera.reset({position, yaw: Math.PI, pitch: 0.12});
      probe.frames.length = 0;
      probe.loads = 0;
    }, {x, edge});
    for (const key of ['Shift', 'w', 'Space', 'e']) await page.keyboard.down(key);
    await page.evaluate(() => { probe.active = true; probe.loop.start(); });
    await page.waitForTimeout(240);
    await page.keyboard.up('Space');
    await page.waitForTimeout(2000);
    await page.keyboard.up('e');
    await page.waitForTimeout(550);
    await page.keyboard.up('w');
    await page.keyboard.up('Shift');
    const {frames, loads} = await page.evaluate(() => {
      probe.active = false;
      return {frames: probe.frames, loads: probe.loads};
    });
    assert(loads > 0, 'Expected active tile streaming during the crossing');
    assert(frames.some(f => f.z >= edge && f.web), 'No attached crossing at ' + [x, edge]);
    assert(await page.locator('canvas').first().isVisible());
    await session.send('HeapProfiler.collectGarbage');
    const {usedSize, backingStorageSize} = await session.send('Runtime.getHeapUsage');
    const dt = frames.slice(1).map((f, i) => f.t - frames[i].t).sort((a,b) => a-b);
    const round = n => Math.round(n * 10) / 10;
    results.push({x, edge, loads,
      fps: round(1000 * dt.length / (frames.at(-1).t - frames[0].t)),
      p95ms: round(dt[Math.floor(dt.length * .95)]), maxMs: round(dt.at(-1)),
      over50ms: dt.filter(t => t > 50).length,
      peakMB: round(Math.max(...frames.map(f => f.heap)) / 1e6),
      jsMB: round(usedSize / 1e6), buffersMB: round(backingStorageSize / 1e6),
    });
  }
  console.table(results);
  assert.deepEqual(errors, []);
}

(async () => {
  const browser = await chromium.launch({channel: 'chrome', args: ['--enable-precise-memory-info']});
  try {
    await profile(await browser.newPage({viewport: { width: 1512, height: 982 }, deviceScaleFactor: 2}));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
