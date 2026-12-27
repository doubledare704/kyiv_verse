// Landmark routes against Vite dev: BASE_URL=... node routes.cjs [capped|uncapped] [out.json] [routes, e.g. EF]
// Every frame places the player on a fixed path, so two builds see identical work.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require('playwright');

// x, metres above ground (or absolute height when negative), z.
const HOTEL = [[-315, 6, 225], [-275, 6, 40], [-215, 6, -240], [-160, 8, -420], [-90, 10, -525], [-40, 14, -560],
  [5, 14, -530], [55, 22, -535], [105, 30, -470], [90, 60, -400], [170, -165, -330]];
const ROUTES = {
  A: { path: [[-240, 5, 800], [-235, 6, 730], [-190, 8, 640], [-110, 8, 610], [-20, 25, 690], [70, 12, 730],
    [105, 14, 775], [70, 60, 850], [150, -200, 900], [165, -196, 829], [240, 60, 800], [230, 6, 815]] },
  B: { path: HOTEL },
  D: { path: HOTEL, night: true },
  // Bridges: Parkovyi, Metro, Paton, Darnytskyi, then Pivnichnyi, railway, Podilskyi, Havanskyi.
  E: { speed: 90, path: [[500, -50, -1080], [600, -38, -1240], [700, -45, -1400], [900, -60, -1300], [1500, -70, -500],
    [2200, -60, 200], [2480, -40, 380], [2800, -38, 250], [3150, -45, 100], [3400, -60, 600], [3400, -50, 1500],
    [3300, -45, 2240], [3600, -34, 2190], [4000, -34, 2000], [4150, -60, 2300], [4200, -60, 2900], [4300, -50, 3230]] },
  F: { speed: 90, path: [[300, -60, -4850], [600, -35, -5000], [1000, -60, -5190], [1200, -90, -4700], [1600, -50, -4310],
    [1200, -90, -3700], [900, -60, -3050], [600, -60, -3130], [250, -50, -2800], [47, -30, -2556]] },
};
const SPEED = 60;
const chosen = Object.entries(ROUTES).filter(([name]) => (process.argv[4] ?? 'ABD').includes(name));
const uncapped = process.argv[2] === 'uncapped';

async function open(browser) {
  const page = await browser.newPage({ viewport: { width: 1512, height: 982 }, deviceScaleFactor: 2 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' || /Failed to (stream|load)/.test(message.text())) errors.push(message.text());
  });
  await page.route('**/src/main.ts*', async route => {
    const response = await route.fetch();
    const code = await response.text();
    assert(code.includes('loop.start();'));
    await route.fulfill({ response, body: code.replace('loop.start();', `
      const info = pipeline.renderer.info;
      info.autoReset = false;
      const probe = window.probe = { player, springCamera, loop, physics, stream, pipeline, chunkLoader, frames: [], pose: null };
      const shown = new Map();
      probe.lods = 0;
      probe.ready = performance.now();
      function sample(t) {
        if (probe.pose) probe.pose(t);
        probe.frames.push([t, info.render.calls, info.render.triangles, performance.memory.usedJSHeapSize]);
        info.reset();
        pipeline.scene.children.forEach(root => {
          if (!root.name.startsWith('chunk_visual_landmark')) return;
          const now = root.children.findIndex(child => child.visible);
          if (shown.has(root.name) && shown.get(root.name) !== root.children[now]) probe.lods++;
          shown.set(root.name, root.children[now]);
        });
        requestAnimationFrame(sample);
      }
      requestAnimationFrame(sample);
      loop.start();`) });
  });
  await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
  await page.waitForFunction(() => window.probe?.stream && !probe.stream.pending.size);
  return { page, errors };
}

const quantile = (sorted, q) => sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * q))];
const round = n => Math.round(n * 10) / 10;

function summary(frames) {
  const dt = frames.slice(1).map((f, i) => f[0] - frames[i][0]).sort((a, b) => a - b);
  const worst = dt.slice(-Math.max(1, Math.round(dt.length / 100)));
  const calls = frames.map(f => f[1]).sort((a, b) => a - b);
  const triangles = frames.map(f => f[2]).sort((a, b) => a - b);
  return {
    fps: round(1000 * dt.length / (frames.at(-1)[0] - frames[0][0])),
    minFps: round(1000 / dt.at(-1)),
    low1: round(1000 * worst.length / worst.reduce((a, b) => a + b, 0)),
    p95: round(quantile(dt, .95)), p99: round(quantile(dt, .99)),
    over33: dt.filter(t => t > 33.4).length, over50: dt.filter(t => t > 50).length,
    calls: quantile(calls, .5), maxCalls: calls.at(-1),
    kTris: round(quantile(triangles, .5) / 1000), maxKTris: round(triangles.at(-1) / 1000),
    peakMB: round(Math.max(...frames.map(f => f[3])) / 1e6),
  };
}

async function fly(page, { path, night, speed = SPEED }) {
  await page.evaluate(async ({ path, night, speed }) => {
    const { player, springCamera, stream, physics, pipeline } = probe;
    pipeline.setNight(night ? 1 : 0);
    const down = { x: 0, y: -1, z: 0 };
    // Terrain only: walk rays down through roofs until the terrain collider answers.
    const ground = (x, z) => {
      let y = 400;
      for (let i = 0; i < 20; i++) {
        const hit = physics.raycast({ x, y, z }, down, 600);
        if (!hit) break;
        if (hit.surfaceTag === 'terrain') return hit.point.y;
        y = hit.point.y - 0.05;
      }
      return 60;
    };
    stream.update({ x: path[0][0], y: 100, z: path[0][2] });
    const dense = [];
    const at = (i, k) => path[Math.max(0, Math.min(path.length - 1, i))][k];
    for (let i = 0; i < path.length - 1; i++) {
      for (let s = 0; s < 1; s += 1 / 30) {
        const p = [0, 2].map(k => { const [a, b, c, d] = [-1, 0, 1, 2].map(j => at(i + j, k));
          return .5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s * s + (3 * b - a - 3 * c + d) * s ** 3); });
        const height = j => { const h = at(j, 1); return h < 0 ? -h : ground(at(j, 0), at(j, 2)) + h; };
        dense.push({ x: p[0], z: p[1], y: height(i) + (height(i + 1) - height(i)) * s });
      }
    }
    // Clear the ground between checkpoints on hills.
    for (const p of dense) p.y = Math.max(p.y, ground(p.x, p.z) + 3);
    let length = 0;
    const run = dense.map((p, i) => i ? length += Math.hypot(p.x - dense[i - 1].x, p.y - dense[i - 1].y, p.z - dense[i - 1].z) : 0);
    const place = d => {
      const i = Math.min(run.length - 2, Math.max(0, run.findIndex(r => r > d) - 1));
      const t = Math.min(1, (d - run[i]) / (run[i + 1] - run[i] || 1));
      const [a, b] = [dense[i], dense[i + 1]];
      return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t };
    };
    let yaw = null;
    const pose = d => {
      const p = place(d), q = place(Math.min(length - .1, d + 25));
      const want = Math.atan2(-(q.x - p.x), -(q.z - p.z)) + (probe.flip ?? 0);
      yaw = yaw === null ? want : yaw + Math.atan2(Math.sin(want - yaw), Math.cos(want - yaw)) * .06;
      player.reset(p, yaw);
      springCamera.reset({ position: p, yaw, pitch: .02 });
    };
    probe.pose = () => pose(0);
    await new Promise(r => setTimeout(r, 1500));
    while (stream.pending.size) await new Promise(r => setTimeout(r, 50));
    probe.frames.length = 0;
    probe.lods = 0;
    await new Promise(resolve => {
      let start = null;
      probe.pose = t => {
        start ??= t;
        const d = (t - start) / 1000 * speed;
        if (d >= length) { probe.pose = null; probe.done = probe.frames.slice(); resolve(); } else pose(d);
      };
    });
  }, { path, night, speed });
  const { frames, lods } = await page.evaluate(() => ({ frames: probe.done, lods: probe.lods }));
  return { ...summary(frames), lods };
}

async function resources(page, session) {
  await session.send('HeapProfiler.collectGarbage');
  const { usedSize, backingStorageSize } = await session.send('Runtime.getHeapUsage');
  const gpu = await page.evaluate(() => {
    const { memory, programs } = probe.pipeline.renderer.info;
    let bytes = 0;
    const seen = new Set();
    probe.pipeline.scene.traverse(node => {
      if (!node.geometry || seen.has(node.geometry)) return;
      seen.add(node.geometry);
      for (const a of [...Object.values(node.geometry.attributes), node.geometry.index]) {
        if (a) bytes += a.array?.byteLength ?? a.data?.array.byteLength ?? 0;
      }
    });
    return { geometries: memory.geometries, textures: memory.textures, programs: programs.length, geometryMB: bytes / 1e6 };
  });
  return { jsMB: round(usedSize / 1e6), buffersMB: round(backingStorageSize / 1e6), ...gpu, geometryMB: round(gpu.geometryMB) };
}

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', args: ['--enable-precise-memory-info',
    ...(uncapped ? ['--disable-frame-rate-limit', '--disable-gpu-vsync'] : [])] });
  const out = { mode: uncapped ? 'uncapped' : 'capped', routes: {}, cycles: [] };
  try {
    const { page, errors } = await open(browser);
    const session = await page.context().newCDPSession(page);
    out.startMs = Math.round(await page.evaluate(() => probe.ready));
    for (const [name, route] of chosen) out.routes[name] = await fly(page, route);
    if (!uncapped && !process.argv[4]) {
      // Route C: leave the landmark district and return, watching for retained buffers.
      for (let i = 0; i < 4; i++) {
        for (const [x, z] of [[-9000, 0], [0, -200]]) {
          await page.evaluate(async ({ x, z }) => {
            probe.pose = () => { probe.player.reset({ x, y: 160, z }, 0); probe.springCamera.reset({ position: { x, y: 160, z }, yaw: 0, pitch: .1 }); };
            const settled = () => probe.stream.pending.size === 0;
            await new Promise(r => setTimeout(r, 400));
            while (!settled()) await new Promise(r => setTimeout(r, 50));
            await new Promise(r => setTimeout(r, 700));
          }, { x, z });
        }
        out.cycles.push(await resources(page, session));
      }
      out.landmarkMs = await page.evaluate(() => performance.getEntriesByType('resource')
        .filter(e => e.name.includes('/landmarks/')).map(e => Math.round(e.duration)).sort((a, b) => a - b));
    }
    console.log(out.mode, 'start ms', out.startMs);
    console.table(out.routes);
    if (out.cycles.length) console.table(out.cycles);
    if (process.argv[3]) fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 2) + '\n');
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
