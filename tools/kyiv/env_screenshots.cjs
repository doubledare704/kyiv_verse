// Captures deterministic camera bookmarks from tools/kyiv/environment/baseline_cameras.json:
//   BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_screenshots.cjs <outDir> [filter]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const CAMERAS_PATH = path.join(__dirname, 'environment/baseline_cameras.json');
const outDir = process.argv[2] || 'docs/environment/baseline';
const filter = process.argv[3] || '';

async function main() {
  const cameras = JSON.parse(fs.readFileSync(CAMERAS_PATH, 'utf8')).filter(c =>
    !filter || c.id.includes(filter) || c.name.toLowerCase().includes(filter.toLowerCase())
  );
  fs.mkdirSync(outDir, { recursive: true });

  const browser = await chromium.launch({ channel: 'chrome' });
  const errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1512, height: 982 }, deviceScaleFactor: 1 });
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', msg => {
      if (msg.type() === 'error') errors.push(msg.text());
    });
    await page.route('**/src/main.ts*', async route => {
      const response = await route.fetch();
      const code = await response.text();
      assert(code.includes('loop.start();'));
      await route.fulfill({
        response,
        body: code.replace('loop.start();', `
          window.probe = {
            player, springCamera, loop, physics, stream, pipeline, chunkLoader,
            setSeason: s => { if (vegetationRenderer) vegetationRenderer.setSeason(s); },
            waitEnvIdle: async () => {
              const deadline = performance.now() + 20000;
              while ((!envStreamer || !envStreamer.isIdle() || (propStreamer && !propStreamer.isIdle()) || (parkedStreamer && !parkedStreamer.isIdle()) || (trafficStreamer && !trafficStreamer.isIdle())) && performance.now() < deadline) {
                await new Promise(r => setTimeout(r, 50));
              }
            },
            stepTraffic: (pos) => {
              if (trafficSim) {
                for (let k = 0; k < 25; k++) trafficSim.step(0.05, pos);
              }
              if (transitSim) {
                for (let k = 0; k < 25; k++) transitSim.step(0.05, pos);
              }
            },
            pose: null,
          };
          function tick() {
            if (window.probe.pose) window.probe.pose();
            requestAnimationFrame(tick);
          }
          requestAnimationFrame(tick);
          loop.start();`),
      });
    });

    await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
    await page.waitForFunction(() => window.probe?.stream && !probe.stream.pending.size, null, { timeout: 60000 });

    for (const cam of cameras) {
      await page.evaluate(async c => {
        const { player, springCamera, stream, physics, pipeline } = window.probe;
        pipeline.setNight(c.night ? 1 : 0);
        window.probe.setSeason(c.season || 'summer');

        const down = { x: 0, y: -1, z: 0 };
        const terrainY = (x, z) => {
          let y = 450;
          for (let i = 0; i < 20; i++) {
            const hit = physics.raycast({ x, y, z }, down, 700);
            if (!hit) break;
            if (hit.surfaceTag === 'terrain') return hit.point.y;
            y = hit.point.y - 0.05;
          }
          return 25;
        };

        // Pre-stream the target tile first
        const pre = { x: c.x, y: 120, z: c.z };
        player.reset(pre, c.yaw);
        springCamera.reset({ position: pre, yaw: c.yaw, pitch: c.pitch });
        stream.update(pre);
        await new Promise(r => setTimeout(r, 450));
        while (stream.pending.size) await new Promise(r => setTimeout(r, 50));
        await window.probe.waitEnvIdle();

        const y = typeof c.y === 'number' ? c.y : terrainY(c.x, c.z) + (c.agl ?? 10);
        const pos = { x: c.x, y, z: c.z };
        window.probe.pose = () => {
          player.reset(pos, c.yaw);
          springCamera.reset({ position: pos, yaw: c.yaw, pitch: c.pitch });
        };
        for (let i = 0; i < 8; i++) {
          await new Promise(r => requestAnimationFrame(r));
        }
        await window.probe.waitEnvIdle();
        window.probe.stepTraffic(pos);
        for (let i = 0; i < 6; i++) {
          await new Promise(r => requestAnimationFrame(r));
        }
      }, cam);

      const filePath = path.join(outDir, `${cam.id}.jpg`);
      await page.screenshot({ path: filePath, type: 'jpeg', quality: 88 });
      console.log(`Captured ${filePath} (${cam.name})`);
    }
    if (errors.length) {
      console.warn('Warnings/errors during capture:', errors.slice(0, 10));
    }
  } finally {
    await browser.close();
  }
}

main().catch(err => {
  console.error(err);
  process.exitCode = 1;
});
