import assert from 'node:assert/strict';
import test from 'node:test';
import { setImmediate } from 'node:timers/promises';
import { ChunkStream } from '../../src/world/ChunkStream.ts';

const chunks = Array.from({length: 20}, (_, i) => ({
  id: String(i), bounds: { min: {x: i*2100-1050, z: -1050}, max: {x: i*2100+1050, z: 1050} },
}));
const origin = {x: 0, z: 0};

test('loads nearest squares, keeps spawn and evicts distant tiles on reset', async () => {
  const loaded = new Set();
  const stream = new ChunkStream(chunks, origin, {
    async load(c) {
      assert(!loaded.has(c.id));
      loaded.add(c.id);
    },
    unload(id) { assert(loaded.delete(id)); },
  });
  await stream.start();
  stream.update(origin);
  await setImmediate();
  assert.deepEqual([...loaded], ['0','1']);
  stream.update({x: 21000, z: 0});
  await setImmediate();
  assert.deepEqual(loaded, new Set(['0','9','10','11']));
  stream.update(origin);
  await setImmediate();
  assert.deepEqual([...loaded], ['0','1']);
  stream.dispose();
  assert.equal(loaded.size, 0);
});

test('caps outstanding requests and drops late completions', async () => {
  const pending = [];
  const removed = [];
  const stream = new ChunkStream(chunks, origin, {
    async load(c) {
      if (c.id !== '0') await new Promise(resolve => pending.push(resolve));
    },
    unload(id) { removed.push(id); },
  });
  await stream.start();
  stream.update({x: 21000, z: 0});
  assert.equal(pending.length, 2);
  stream.dispose();
  pending.forEach(resolve => resolve());
  await setImmediate();
  assert.equal(pending.length, 2);
  assert.deepEqual(removed, ['0','10','9']);
});
