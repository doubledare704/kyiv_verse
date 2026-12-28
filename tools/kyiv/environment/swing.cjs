// Against Vite dev: BASE_URL=http://127.0.0.1:5173/ node tools/kyiv/environment/swing.cjs [outDir] [route]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const out = process.argv[2] || 'docs/environment/phase8/gameplay';
const districts = [
  ['centre', -15, 990, 0],
  ['podil', -238, -1791, 0.7854],
  ['obolon', -270, -5570, 5.49779],
  ['leftbank', 7400, 4724, 0.7854],
  ['holosiiv', -1146, 6554, 1.5708],
];
// Launch beside the span, including from the world's solid water surface.
const bridges = [
  ['pivdennyi', 4170, 5494, 2.19889],
  ['darnytskyi', 4511, 3227, -0.1573],
  ['darnytsia_rail', 4213, 3217, 2.74889],
  ['paton', 3920, 1990, 4.31969],
  ['metro', 2960, 158, 4.86969],
  ['venetian', 3534, -360, 4.16239],
  ['rusanivka_metro', 4183, -302, -0.55],
  ['glass', 269, -1174, 2.59159],
  ['parkovyi', 704, -1340, 2.1208],
  ['havanskyi', 144, -2746, 2.98429],
  ['podilskyi', 780, -3006, 0.55],
  ['rybalskyi_rail', 1582, -4335, 1.80619],
  ['pivnichnyi', 740, -5104, 4.86969],
];

async function swing(page, [name, x, z, yaw], bridge) {
  // Preload at the bookmark, then reset once with the keys already held.
  await page.evaluate(({x, z, yaw}) => {
    probe.player.reset({x, y: 150, z}, yaw);
  }, {x, z, yaw});
  await page.waitForFunction(({x, z}) => Math.abs(probe.stream.x - x) < 75 &&
    Math.abs(probe.stream.z - z) < 75 && probe.ready(), {x, z});
  await page.evaluate(() => probe.loop.stop());
  for (const key of ['Shift', 'w', 'Space', 'e']) await page.keyboard.down(key);
  await page.evaluate(({x, z, yaw, bridge}) => {
    const { player, springCamera, physics, loop } = probe;
    const hit = physics.raycast({x, y: 300, z}, {x: 0, y: -1, z: 0}, 500);
    if (!hit) throw new Error('Missing launch surface');
    const position = {x, y: hit.point.y + 0.02, z};
    player.reset(position, yaw);
    springCamera.reset({position, yaw, pitch: 0.1});
    probe.bridge = bridge;
    probe.run = {start: position, surface: hit.surfaceTag, steps: 0, attached: 0, releases: 0,
      peakTension: 0, peakSpeed: 0};
    loop.start();
  }, {x, z, yaw, bridge});
  const until = tick => page.waitForFunction(n => probe.run.steps >= n, tick, {timeout: 5000});
  await until(12);
  await page.keyboard.up('Space');
  await until(38);
  await page.screenshot({path: path.join(out, name + '.jpg'), quality: 86});
  await until(95);
  await page.keyboard.up('e');
  await until(125);
  const result = await page.evaluate(() => {
    const run = probe.run;
    probe.run = null;
    run.end = {...probe.player.getSnapshot().position};
    run.metresXZ = Math.hypot(run.end.x - run.start.x, run.end.z - run.start.z);
    return run;
  });
  for (const key of ['Shift', 'w']) await page.keyboard.up(key);
  return result;
}

async function main() {
  fs.mkdirSync(out, {recursive: true});
  const browser = await chromium.launch({channel: 'chrome'});
  try {
    const page = await browser.newPage({viewport: {width: 1200, height: 750}});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', msg => {
      if (msg.type() === 'error' || /Failed to stream|unavailable:/.test(msg.text())) errors.push(msg.text());
    });
    await page.route('**/src/main.ts*', async route => {
      const response = await route.fetch();
      const code = await response.text();
      assert(code.includes('loop.start();'));
      await route.fulfill({response, body: code.replace('loop.start();', `
        const probe = window.probe = {player, springCamera, stream, physics, loop,
          ready: () => transitSim && !stream.pending.size &&
            [envStreamer, propStreamer, parkedStreamer, trafficStreamer].every(s => s.isIdle())};
        events.on('swing:attach', ({anchor}) => {
          if (!probe.run) return;
          probe.run.anchor = {...anchor};
          if (probe.bridge) {
            const collider = physics.chunkColliders.get('landmark_' + probe.bridge + ':0');
            const p = collider.projectPoint(anchor, false).point;
            probe.run.bridgeErrorM = Math.hypot(p.x - anchor.x, p.y - anchor.y, p.z - anchor.z);
          }
        });
        events.on('swing:release', () => { if (probe.run) probe.run.releases++; });
        const step = loop.callbacks.onFixedUpdate;
        loop.callbacks.onFixedUpdate = dt => {
          step(dt);
          const r = probe.run;
          if (!r) return;
          const snap = player.getSnapshot();
          r.steps++;
          if (snap.anchor && snap.mode === 'swing') r.attached++;
          r.peakTension = Math.max(r.peakTension, snap.tension);
          r.peakSpeed = Math.max(r.peakSpeed, snap.speed);
        };
        loop.start();`)});
    });
    await page.goto(process.env.BASE_URL || 'http://127.0.0.1:5173/');
    await page.waitForFunction(() => window.probe?.ready());
    const results = {};
    const failed = [];
    for (const route of [...districts, ...bridges]) {
      const [name] = route;
      if (process.argv[3] && process.argv[3] !== name) continue;
      const bridge = bridges.includes(route) ? name : null;
      const r = results[name] = await swing(page, route, bridge);
      console.log(name, r.attached, r.releases, r.metresXZ.toFixed(1), r.bridgeErrorM);
      if (!(r.attached >= 30 && r.releases > 0 && r.peakTension > 0 && r.metresXZ > 20 &&
        (!bridge || r.bridgeErrorM < 0.1))) failed.push(name);
    }
    assert(Object.keys(results).length > 0, 'Unknown route');
    const json = JSON.stringify(results, (_, v) => typeof v === 'number' ? +v.toFixed(4) : v, 2);
    fs.writeFileSync(path.join(out, (process.argv[3] || 'swings') + '.json'), json + '\n');
    assert.deepEqual(errors, []);
    assert.deepEqual(failed, []);
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
