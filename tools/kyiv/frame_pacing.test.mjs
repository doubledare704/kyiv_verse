import assert from 'node:assert/strict';
import test from 'node:test';
import { refreshesPerFrame } from '../../src/core/FramePacer.ts';
import { GameLoop } from '../../src/core/GameLoop.ts';

/** Runs the real loop on a display of `hz` and returns the gaps between rendered frames. */
function frameGaps(t, hz, jitterMs = 0, seconds = 10) {
  let tick = null;
  let now = 0;
  t.mock.method(performance, 'now', () => now);
  globalThis.requestAnimationFrame = callback => { tick = callback; return 1; };
  globalThis.cancelAnimationFrame = () => {};
  const gaps = [];
  let last = null;
  const loop = new GameLoop({
    onFixedUpdate() {},
    onRender() {
      if (last !== null && now > 1000) gaps.push(now - last);
      last = now;
    },
  });
  loop.start();
  for (let i = 1; i < hz * seconds; i++) {
    now = i * 1000 / hz + Math.sin(i * 12.9898) * jitterMs;
    tick(now);
  }
  loop.stop();
  t.mock.restoreAll();
  delete globalThis.requestAnimationFrame;
  delete globalThis.cancelAnimationFrame;
  return gaps;
}

test('renders a whole fraction of every common refresh rate at 60 FPS or more', t => {
  for (const [hz, fps] of [[60, 60], [75, 75], [90, 90], [100, 100], [120, 60], [144, 72], [165, 82.5], [240, 60]]) {
    assert.equal(hz / refreshesPerFrame(1000 / hz, 60), fps);
    const gaps = frameGaps(t, hz);
    assert.ok(gaps.every(gap => Math.abs(gap - 1000 / fps) < 0.01), `${hz} Hz is uneven`);
  }
});

test('an early or late timestamp never drops a frame', t => {
  for (const hz of [59.94, 60, 75, 120, 144, 165]) {
    const gaps = frameGaps(t, hz, 1, 30);
    const expected = 1000 / (hz / refreshesPerFrame(1000 / hz, 60));
    assert.ok(Math.max(...gaps) < expected + 2.01, `${hz} Hz dropped a frame: ${Math.max(...gaps)} ms`);
  }
});

test('an unfocused window still renders at about 15 FPS', () => {
  assert.equal(60 / refreshesPerFrame(1000 / 60, 15), 15);
  assert.equal(144 / refreshesPerFrame(1000 / 144, 15), 16);
});
