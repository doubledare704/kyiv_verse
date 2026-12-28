// Environment profiling routes against Vite dev:
//   BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_profile.cjs [capped|uncapped|endurance] [out.json]
// Instruments src/main.ts in-memory so zero probe hooks ship in production.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { chromium } = require('playwright');

// Coordinates are game metres: x east, y up (negative = absolute height, positive = AGL), z south.
const ROUTES = {
  A_Khreshchatyk: {
    path: [
      [-240, 10, 400], [-220, 8, 120], [-185, 8, -160], [-100, 10, -430], [-20, 22, -550],
    ],
  },
  B_Podil: {
    path: [
      [-820, 10, -2170], [-546, 10, -2226], [-380, 10, -2050], [-248, 10, -1870], [-120, 18, -1720],
    ],
  },
  C_Obolon: {
    path: [
      [-425, 12, -6401], [-260, 12, -5950], [-106, 12, -5510], [-320, 18, -5650],
    ],
  },
  D_Holosiiv: {
    path: [
      [-1400, 42, 6200], [-1150, 20, 6480], [-1050, 10, 6680], [-820, 18, 6900], [-680, 40, 6500],
    ],
  },
  E_LeftBank: {
    path: [
      [7379, 24, 4782], [7550, 16, 5050], [7700, 14, 5282], [8020, 18, 5400], [8200, 26, 5150],
    ],
  },
  F_DniproBridge: {
    path: [
      [2150, -42, 55], [2400, -42, 0], [2650, -42, -55], [2950, -42, -105], [3200, -42, -150],
    ],
  },
  G_Nighttime: {
    night: true,
    path: [
      [-240, 10, 400], [-220, 8, 120], [-185, 8, -160], [-100, 10, -430], [-20, 22, -550],
    ],
  },
};

const SPEED = 60;
const uncapped = process.argv[2] === 'uncapped';

async function open(browser) {
  const page = await browser.newPage({ viewport: { width: 1512, height: 982 }, deviceScaleFactor: 2 });
  page.setDefaultTimeout(120000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' || /Failed to (stream|load)/.test(message.text())) {
      errors.push(message.text());
    }
  });
  await page.route('**/src/main.ts*', async route => {
    const response = await route.fetch();
    const code = await response.text();
    assert(code.includes('loop.start();'));
    const hasEnv = code.includes('vegetationRenderer') && code.includes('envStreamer');
    const envBind = hasEnv
      ? `
          getEnvStats: () => {
            const v = vegetationRenderer ? vegetationRenderer.getStats() : null;
            const p = streetPropRenderer ? streetPropRenderer.getStats() : null;
            const c = parkedVehicleRenderer ? parkedVehicleRenderer.getStats() : null;
            const t = trafficRenderer ? trafficRenderer.getStats() : null;
            const tr = transitRenderer ? transitRenderer.getStats() : null;
            return v ? {
              ...v,
              visibleProps: p ? p.visibleProps : 0,
              visibleVehicles: c ? c.visibleVehicles : 0,
              visibleTraffic: t ? t.visibleVehicles : 0,
              visibleTransit: tr ? tr.visibleTransit : 0,
            } : null;
          },
          getColliderCount: () =>
            (envColliders ? envColliders.activeCount + envColliders.activePropCount + envColliders.activeVehicleCount : 0) +
            (vehicleColliders ? vehicleColliders.activeCount + vehicleColliders.activeTransitCount : 0),
          waitEnvIdle: async () => {
            const deadline = performance.now() + 20000;
            while (((envStreamer && !envStreamer.isIdle()) || (propStreamer && !propStreamer.isIdle()) || (parkedStreamer && !parkedStreamer.isIdle()) || (trafficStreamer && !trafficStreamer.isIdle())) && performance.now() < deadline) {
              await new Promise(r => setTimeout(r, 50));
            }
          },`
      : `
          getEnvStats: () => null,
          getColliderCount: () => 0,
          waitEnvIdle: async () => {},`;
    await route.fulfill({
      response,
      body: code.replace('loop.start();', `
        const info = pipeline.renderer.info;
        info.autoReset = false;
        const probe = window.probe = {
          player, springCamera, loop, physics, stream, pipeline, chunkLoader,
          frames: [], pose: null, recording: false,${envBind}
        };
        probe.ready = performance.now();
        function sample(t) {
          if (probe.pose) probe.pose(t);
          if (probe.recording) {
            probe.frames.push([t, info.render.calls, info.render.triangles, performance.memory.usedJSHeapSize]);
          }
          info.reset();
          requestAnimationFrame(sample);
        }
        requestAnimationFrame(sample);
        loop.start();`),
    });
  });
  await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
  await page.waitForFunction(() => window.probe?.stream && !probe.stream.pending.size, null, { timeout: 60000 });
  return { page, errors };
}

const quantile = (sorted, q) => sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * q))];
const round = n => Math.round(n * 10) / 10;

function summary(frames, envStats, colliderCount) {
  const dt = frames.slice(1).map((f, i) => f[0] - frames[i][0]).sort((a, b) => a - b);
  const worst = dt.slice(-Math.max(1, Math.round(dt.length / 100)));
  const calls = frames.map(f => f[1]).sort((a, b) => a - b);
  const triangles = frames.map(f => f[2]).sort((a, b) => a - b);
  return {
    fps: round(1000 * dt.length / (frames.at(-1)[0] - frames[0][0])),
    minFps: round(1000 / dt.at(-1)),
    low1: round(1000 * worst.length / worst.reduce((a, b) => a + b, 0)),
    p95: round(quantile(dt, 0.95)),
    p99: round(quantile(dt, 0.99)),
    over33: dt.filter(t => t > 33.4).length,
    over50: dt.filter(t => t > 50).length,
    calls: quantile(calls, 0.5),
    maxCalls: calls.at(-1),
    kTris: round(quantile(triangles, 0.5) / 1000),
    maxKTris: round(triangles.at(-1) / 1000),
    peakMB: round(Math.max(...frames.map(f => f[3])) / 1e6),
    ...(envStats ? {
      visTrees: envStats.visibleTrees,
      visGround: envStats.visibleGround,
      visClusters: envStats.visibleClusters,
      visProps: envStats.visibleProps ?? 0,
      visVehicles: envStats.visibleVehicles ?? 0,
      visTraffic: envStats.visibleTraffic ?? 0,
      visTransit: envStats.visibleTransit ?? 0,
      envTiles: envStats.tiles,
      trunkCols: colliderCount,
    } : {}),
  };
}

async function fly(page, { path, night }) {
  const result = await page.evaluate(async ({ path, night, speed }) => {
    const { player, springCamera, stream, physics, pipeline } = probe;
    pipeline.setNight(night ? 1 : 0);
    probe.recording = false;

    const down = { x: 0, y: -1, z: 0 };
    const ground = (x, z) => {
      let y = 400;
      for (let i = 0; i < 20; i++) {
        const hit = physics.raycast({ x, y, z }, down, 600);
        if (!hit) break;
        if (hit.surfaceTag === 'terrain') return hit.point.y;
        y = hit.point.y - 0.05;
      }
      return 30;
    };

    const waitStream = async () => {
      const deadline = performance.now() + 20000;
      while (stream.pending.size && performance.now() < deadline) {
        await new Promise(r => setTimeout(r, 50));
      }
      await probe.waitEnvIdle();
    };

    const startPt = { x: path[0][0], y: 120, z: path[0][2] };
    probe.pose = () => {
      player.reset(startPt, 0);
      springCamera.reset({ position: startPt, yaw: 0, pitch: 0.05 });
    };
    stream.update(startPt);
    await new Promise(r => setTimeout(r, 700));
    await waitStream();

    const dense = [];
    const at = (i, k) => path[Math.max(0, Math.min(path.length - 1, i))][k];
    for (let i = 0; i < path.length - 1; i++) {
      for (let s = 0; s < 1; s += 1 / 20) {
        const p = [0, 2].map(k => {
          const [a, b, c, d] = [-1, 0, 1, 2].map(j => at(i + j, k));
          return 0.5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s * s + (3 * b - a - 3 * c + d) * s ** 3);
        });
        const height = j => {
          const h = at(j, 1);
          return h < 0 ? -h : ground(at(j, 0), at(j, 2)) + h;
        };
        dense.push({ x: p[0], z: p[1], y: height(i) + (height(i + 1) - height(i)) * s });
      }
    }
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
      const p = place(d);
      const q = place(Math.min(length - 0.1, d + 25));
      const want = Math.atan2(-(q.x - p.x), -(q.z - p.z));
      yaw = yaw === null ? want : yaw + Math.atan2(Math.sin(want - yaw), Math.cos(want - yaw)) * 0.08;
      player.reset(p, yaw);
      springCamera.reset({ position: p, yaw, pitch: 0.04 });
    };
    probe.pose = () => pose(0);
    await new Promise(r => setTimeout(r, 700));
    await waitStream();

    probe.frames.length = 0;
    probe.recording = true;
    await new Promise(resolve => {
      let start = null;
      probe.pose = t => {
        start ??= t;
        const d = (t - start) / 1000 * speed;
        if (d >= length) {
          probe.recording = false;
          probe.pose = () => pose(length);
          probe.done = probe.frames.slice();
          resolve();
        } else {
          pose(d);
        }
      };
    });
    return {
      frames: probe.done,
      envStats: probe.getEnvStats(),
      colliderCount: probe.getColliderCount(),
    };
  }, { path, night: Boolean(night), speed: SPEED });
  return summary(result.frames, result.envStats, result.colliderCount);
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
        if (a) bytes += a.array?.byteLength ?? a.data?.array?.byteLength ?? 0;
      }
    });
    return { geometries: memory.geometries, textures: memory.textures, programs: programs.length, geometryMB: bytes / 1e6 };
  });
  return {
    jsMB: round(usedSize / 1e6),
    buffersMB: round(backingStorageSize / 1e6),
    ...gpu,
    geometryMB: round(gpu.geometryMB),
  };
}

(async () => {
  const browser = await chromium.launch({
    channel: 'chrome',
    args: [
      '--enable-precise-memory-info',
      ...(uncapped ? ['--disable-frame-rate-limit', '--disable-gpu-vsync'] : []),
    ],
  });
  const out = { mode: uncapped ? 'uncapped' : 'capped', timestamp: new Date().toISOString(), routes: {}, cycles: [] };
  try {
    const { page, errors } = await open(browser);
    const session = await page.context().newCDPSession(page);
    out.startMs = Math.round(await page.evaluate(() => probe.ready));
    if (process.argv[2] === 'endurance') {
      out.mode = 'endurance';
      Object.assign(out, await require('./env_endurance.cjs')(page, session, summary, resources));
      out.errors = errors;
      if (process.argv[3]) fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 2) + '\n');
      console.table(out.routes);
      assert.deepEqual(errors, []);
      return;
    }
    for (const [name, route] of Object.entries(ROUTES)) {
      console.log('Route:', name);
      out.routes[name] = await fly(page, route);
    }
    if (!uncapped) {
      for (let i = 0; i < 4; i++) {
        console.log('Streaming cycle:', i + 1);
        for (const [x, z] of [[-1400, 6200], [7450, 5150], [-20, -450]]) {
          await page.evaluate(async ({ x, z }) => {
            probe.pose = () => {
              probe.player.reset({ x, y: 120, z }, 0);
              probe.springCamera.reset({ position: { x, y: 120, z }, yaw: 0, pitch: 0.05 });
            };
            await new Promise(r => setTimeout(r, 350));
            const deadline = performance.now() + 20000;
            while (probe.stream.pending.size && performance.now() < deadline) {
              await new Promise(r => setTimeout(r, 50));
            }
            await probe.waitEnvIdle();
            await new Promise(r => setTimeout(r, 350));
          }, { x, z });
        }
        out.cycles.push(await resources(page, session));
      }
    }
    console.log('env_profile', out.mode, 'start ms', out.startMs);
    console.table(out.routes);
    if (out.cycles.length) console.table(out.cycles);
    if (process.argv[3]) fs.writeFileSync(process.argv[3], JSON.stringify(out, null, 2) + '\n');
    if (errors.length) {
      console.error('Console/page errors:', errors);
      process.exitCode = 1;
    }
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
