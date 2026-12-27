import assert from 'node:assert/strict';
import test from 'node:test';
import { setImmediate } from 'node:timers/promises';
import { DetailSet } from '../../src/world/DetailSet.ts';

const levels = [{ url: 'near', distance: 150 }, { url: 'mid', distance: 500 }];

function harness() {
  const waiting = new Map();
  const alive = new Set(['far']);
  const visible = new Set(['far']);
  const loads = [];
  const set = new DetailSet(levels, 'far', {
    load(url) {
      loads.push(url);
      return new Promise((resolve, reject) => waiting.set(url, {
        resolve() { alive.add(url); visible.add(url); resolve(url); }, reject,
      }));
    },
    show(model, on) { visible[on ? 'add' : 'delete'](model); },
    dispose(model) { alive.delete(model); visible.delete(model); },
  });
  return { set, waiting, alive, visible, loads };
}

test('shows the finest ready level without gaps or repeated loads', async () => {
  const h = harness();
  h.set.update(1000);
  assert.deepEqual(h.loads, []);
  h.set.update(100);
  h.set.update(90);
  assert.deepEqual(h.loads, ['near', 'mid']);
  assert.deepEqual([...h.visible], ['far']);
  h.waiting.get('mid').resolve();
  await setImmediate();
  assert.deepEqual([...h.visible], ['mid']);
  h.waiting.get('near').resolve();
  await setImmediate();
  assert.deepEqual([...h.visible], ['near']);
  h.set.update(158);
  assert.deepEqual([...h.visible], ['near'], 'hysteresis holds the near level');
  h.set.update(200);
  assert.deepEqual([...h.visible], ['mid']);
  assert(h.alive.has('near'));
  h.set.update(460);
  assert(!h.alive.has('near'), 'far-off detail is released');
  h.set.update(2000);
  assert.deepEqual([...h.alive], ['far']);
  assert.deepEqual([...h.visible], ['far']);
});

test('drops late, abandoned and failed loads', async t => {
  t.mock.method(console, 'warn', () => {});
  const h = harness();
  h.set.update(100);
  h.set.update(2000);
  h.waiting.get('near').resolve();
  h.waiting.get('mid').reject(new Error('offline'));
  await setImmediate();
  assert.deepEqual([...h.alive], ['far']);
  h.set.update(100);
  assert.deepEqual(h.loads, ['near', 'mid', 'near', 'mid']);
  h.set.dispose();
  h.waiting.get('near').resolve();
  h.waiting.get('mid').resolve();
  await setImmediate();
  assert.deepEqual([...h.alive], ['far']);
});
