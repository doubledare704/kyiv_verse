// Captures deterministic camera bookmarks from tools/kyiv/environment/baseline_cameras.json:
//   BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/env_screenshots.cjs <outDir> [filter]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const CAMERAS_PATH = path.join(__dirname, 'environment/baseline_cameras.json');
const outDir = process.argv[2] || 'docs/environment/baseline';
const filter = process.argv[3] || '';
// Pass "seasons" after the filter for a matched day/night set at each bookmark.
const seasonal = process.argv[4] === 'seasons';
// 'districts' captures summer day/night pairs across the Phase 7.2 street and park views.
const districts = process.argv[4] === 'districts';
const bridges = process.argv[4] === 'bridges';
const vegetation = process.argv[4] === 'vegetation';
const motion = process.argv[4] === 'motion';
const qualities = ['high', 'ultra', 'low', 'medium'];

async function selectQuality(page, quality) {
  if ((await page.evaluate(() => probe.vegetationStats().quality)) !== quality) {
    await page.keyboard.press('g');
  }
  await page.evaluate(async () => {
    await new Promise(requestAnimationFrame);
    await probe.waitEnvIdle();
    for (let i = 0; i < 6; i++) await new Promise(requestAnimationFrame);
  });
  const stats = await page.evaluate(() => probe.vegetationStats());
  assert.equal(stats.quality, quality);
  assert(Math.max(stats.treeUse, stats.groundUse, stats.clusterUse) < 1);
  return stats;
}

async function checkMovement(page) {
  await page.waitForFunction(() => window.probe.vegetationReady());
  for (const quality of qualities) {
    await selectQuality(page, quality);
    for (const swing of [false, true]) {
      await page.evaluate(async swing => {
        const { physics, player, springCamera } = probe;
        const x = swing ? 44.7 : -945;
        const z = swing ? 1030 : 6825;
        const yaw = swing ? Math.PI : 0.6;
        const pre = {x, y: 120, z};
        probe.pose = () => player.reset(pre, yaw);
        await new Promise(r => setTimeout(r, 600));
        await probe.waitEnvIdle();
        while (probe.stream.pending.size) await new Promise(requestAnimationFrame);
        const hit = physics.raycast({x, y: 400, z}, {x: 0, y: -1, z: 0}, 600);
        const position = {x, y: hit.point.y + 0.02, z};
        probe.pose = () => {
          player.reset(position, yaw);
          springCamera.reset({position, yaw, pitch: 0.10});
        };
        for (let i = 0; i < 8; i++) await new Promise(requestAnimationFrame);
        probe.frames = [];
        probe.pose = () => {
          const state = player.getSnapshot();
          const stats = probe.vegetationStats();
          probe.frames.push({x: state.position.x, z: state.position.z, web: !!state.anchor,
            trees: stats.visibleTrees, ground: stats.visibleGround, clusters: stats.visibleClusters});
        };
      }, swing);
      const keys = swing ? ['Shift', 'w', 'Space', 'e'] : ['w'];
      for (const key of keys) await page.keyboard.down(key);
      await page.waitForTimeout(240);
      if (swing) await page.keyboard.up('Space');
      await page.waitForTimeout(1450);
      const mode = swing ? 'swing' : 'walk';
      await page.screenshot({path: path.join(outDir, mode + '_' + quality + '.jpg'), quality: 88});
      for (const key of keys) await page.keyboard.up(key);
      const frames = await page.evaluate(() => { probe.pose = null; return probe.frames; });
      const a = frames[0], b = frames.at(-1);
      const distance = Math.hypot(b.x - a.x, b.z - a.z);
      const range = key => [Math.min(...frames.map(f => f[key])), Math.max(...frames.map(f => f[key]))];
      const attached = frames.filter(f => f.web).length;
      console.log(JSON.stringify({quality, mode, metres: +distance.toFixed(1), frames: frames.length,
        attached, trees: range('trees'), ground: range('ground'), clusters: range('clusters')}));
      assert(distance > 2 && range('trees')[0] > 0);
      if (swing) assert(attached > 0 && b.z > 1050, 'Expected web attachment and a tile crossing');
    }
  }
}

async function main() {
  const bookmarks = vegetation ? path.join(__dirname, 'environment/vegetation_cameras.json')
    : bridges ? path.join(__dirname, 'environment/bridge_cameras.json')
    : districts ? path.join(__dirname, 'environment/district_cameras.json') : CAMERAS_PATH;
  const cameras = JSON.parse(fs.readFileSync(bookmarks, 'utf8')).filter(c =>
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
            vegetationReady: () => !!vegetationRenderer,
            vegetationStats: () => {
              const stats = vegetationRenderer.getStats();
              const pools = vegetationRenderer.group.children;
              const peak = prefix => Math.max(...pools.filter(m => prefix.test(m.name))
                .map(m => m.count / m.instanceMatrix.count));
              return { ...stats, treeUse: peak(/_l[0-3]$/), groundUse: peak(/^veg_g_/), clusterUse: peak(/clusters$/) };
            },
            streetStats: () => {
              const tilted = mesh => {
                let count = 0;
                const data = mesh.instanceMatrix.array;
                for (let i = 0; i < mesh.count; i++) {
                  if (Math.hypot(data[i * 16 + 4], data[i * 16 + 6]) > 0.001) count++;
                }
                return count;
              };
              const pools = envLighting.group.children[0];
              const crossings = streetPropRenderer.group.getObjectByName('prop_zebra_crossing');
              return {
                lights: pipeline.sharedUniforms.lightCount.value,
                pools: pools.count, tiltedPools: tilted(pools),
                crossings: crossings.count, tiltedCrossings: tilted(crossings),
              };
            },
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

    if (motion) await checkMovement(page);
    for (const cam of motion ? [] : cameras) {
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
          throw new Error(`No terrain beneath ${c.id} at (${x}, ${z}). Check the bookmark or specify an absolute elevation.`);
        };

        // Pre-stream the target tile first
        const pre = { x: c.x, y: 120, z: c.z };
        window.probe.pose = null;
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

      if (vegetation) {
        for (const quality of qualities) {
          const stats = await selectQuality(page, quality);
          console.log(JSON.stringify({ camera: cam.id, ...stats }));
          await page.screenshot({ path: path.join(outDir, cam.id + '_' + quality + '.jpg'), type: 'jpeg', quality: 88 });
        }
        continue;
      }
      if (seasonal || districts) {
        if (seasonal && cam === cameras[0]) {
          await page.evaluate(() => {
            window.probe.setSeason('summer');
            window.probe.pipeline.setNight(0);
          });
          await page.keyboard.press('v');
          await page.keyboard.press('n');
          await page.waitForFunction(() => {
            const { night, uSeason } = window.probe.pipeline.sharedUniforms;
            return night.value > 0 && night.value < 1 && uSeason.value.z > 0 && uSeason.value.z < 1;
          }, null, { timeout: 5000 });
          await page.keyboard.press('v');
          await page.keyboard.press('n');
          await page.waitForFunction(() => {
            const { night, uSeason } = window.probe.pipeline.sharedUniforms;
            return night.value === 0 && uSeason.value.w === 1;
          }, null, { timeout: 10000 });
        }
        for (const season of districts ? ['summer'] : ['spring', 'summer', 'autumn', 'winter']) {
          for (const night of [false, true]) {
            await page.evaluate(async ({ season, night }) => {
              window.probe.setSeason(season);
              window.probe.pipeline.setNight(night ? 1 : 0);
              for (let frame = 0; frame < 3; frame++) await new Promise(requestAnimationFrame);
            }, { season, night });
            if (districts && night) {
              const stats = await page.evaluate(() => window.probe.streetStats());
              assert(stats.lights > 0 && stats.lights <= 6 && stats.pools <= 320);
              console.log(cam.id, JSON.stringify(stats));
            }
            const name = `${cam.id}_${season}_${night ? 'night' : 'day'}.jpg`;
            await page.screenshot({ path: path.join(outDir, name), type: 'jpeg', quality: 88 });
            console.log(`Captured ${name}`);
          }
        }
        continue;
      }
      const filePath = path.join(outDir, `${cam.id}.jpg`);
      await page.screenshot({ path: filePath, type: 'jpeg', quality: 88 });
      console.log(`Captured ${filePath} (${cam.name})`);
    }
    if (errors.length) {
      console.warn('Warnings/errors during capture:', errors.slice(0, 10));
      process.exitCode = 1;
    }
  } finally {
    await browser.close();
  }
}

main().catch(err => {
  console.error(err);
  process.exitCode = 1;
});
