// Called via env_profile.cjs endurance. Two identical, continuous circuits.
// Absolute heights keep this path independent of colliders still being streamed.
const assert = require('node:assert/strict');
const path = [
  ['Maidan', -60, 114, -560],
  ['Podil', -546, 85, -2226],
  ['Obolon', -106, 84, -5510],
  ['Pivnichnyi', 1000, 68, -5190],
  ['Left Bank', 7379, 112, 4782],
  ['Paton', 3600, 72, 2190],
  ['Holosiiv', -1050, 153, 6680],
  ['Khreshchatyk', -205, 120, -167],
];
path.push(path[0]);
const laps = 2;
const lapSeconds = 340;

module.exports = async function endurance(page, session, summary, resources) {
  const distance = [0];
  for (const [, x, y, z] of path.slice(1)) {
    const [, a, b, c] = path[distance.length - 1];
    distance.push(distance.at(-1) + Math.hypot(x - a, y - b, z - c));
  }
  await page.evaluate(([_, x, y, z]) => {
    probe.pose = () => {
      const position = { x, y, z };
      probe.player.reset(position, 0);
      probe.springCamera.reset({ position, yaw: 0, pitch: 0.2 });
    };
  }, path[0]);
  const settle = async () => {
    await page.waitForTimeout(1000);
    await page.waitForFunction(() => !probe.stream.pending.size);
    await page.evaluate(() => probe.waitEnvIdle());
  };
  await settle();
  const before = await resources(page, session);
  await page.exposeFunction('checkpoint', sample => console.log(JSON.stringify(sample)));
  const result = await page.evaluate(async ({ path, distance, lapSeconds, laps }) => {
    const { stream, player, springCamera, pipeline } = probe;
    const samples = [];
    const seen = new Set();
    const position = { x: 0, y: 0, z: 0 };
    const length = distance.at(-1);
    let yaw = 0;
    let start;
    let last;
    let next = 1;
    let lap = 1;
    probe.frames.length = 0;
    await new Promise(resolve => {
      probe.pose = t => {
        start ??= t;
        last = t;
        probe.recording = true;
        const seconds = (t - start) / 1000;
        const d = length * (seconds / lapSeconds - (lap - 1));
        const [, x, y, z] = path[next - 1];
        const [name, a, b, c] = path[next];
        const f = Math.min(1, (d - distance[next - 1]) / (distance[next] - distance[next - 1]));
        position.x = x + (a - x) * f;
        position.y = y + (b - y) * f;
        position.z = z + (c - z) * f;
        const turn = Math.atan2(x - a, z - c) - yaw;
        yaw += Math.atan2(Math.sin(turn), Math.cos(turn)) * 0.08;
        player.reset(position, yaw);
        springCamera.reset({ position, yaw, pitch: 0.23 });
        for (const chunk of stream.resident) seen.add(chunk.id);
        if (f < 1) return;
        const sample = {
          lap, name, seconds: +seconds.toFixed(2), frames: probe.frames.length,
          resident: stream.resident.size, pending: stream.pending.size,
          tiles: probe.getEnvStats().tiles, ...pipeline.renderer.info.memory,
          heapMB: +(performance.memory.usedJSHeapSize / 1e6).toFixed(1),
        };
        samples.push(sample);
        window.checkpoint(sample);
        if (++next < path.length) return;
        next = 1;
        if (++lap <= laps) return;
        probe.recording = false;
        probe.pose = () => {
          player.reset(position, yaw);
          springCamera.reset({ position, yaw, pitch: 0.23 });
        };
        resolve();
      };
    });
    return { samples, durationMs: Math.round(last - start), uniqueChunks: seen.size, frames: probe.frames };
  }, { path, distance, lapSeconds, laps });
  const { frames, ...report } = result;
  await page.evaluate(() => { probe.frames.length = 0; });
  await settle();
  const after = await resources(page, session);
  assert.equal(report.samples.length, laps * (path.length - 1));
  assert(report.durationMs >= laps * lapSeconds * 1000);
  assert(report.uniqueChunks > report.samples[0].resident);
  const split = report.samples[path.length - 2].frames;
  return { ...report, metres: Math.round(distance.at(-1) * laps), before, after,
    routes: { lap1: summary(frames.slice(0, split)), lap2: summary(frames.slice(split - 1)), total: summary(frames) } };
};
