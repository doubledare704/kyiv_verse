import assert from 'node:assert/strict';
import test from 'node:test';

const origin = { x: 0, y: 0, z: 0 };

test('decorative street chunks have a shorter preload and unload range than terrain', async () => {
  const { ChunkStream } = await import('../../src/world/ChunkStream.ts');
  const { setImmediate } = await import('node:timers/promises');
  const terrain = { id: 'grid_0_0', bounds: { min: origin, max: origin } };
  const street = { id: 'streets_grid_0_0', bounds: terrain.bounds };
  const loaded = new Set();
  const stream = new ChunkStream([terrain, street], origin, {
    async load(chunk) { loaded.add(chunk.id); },
    unload(id) { loaded.delete(id); },
  });
  await stream.start();
  for (const [x, visible] of [[1300, false], [600, true], [900, true], [1200, false]]) {
    stream.update({ ...origin, x });
    await setImmediate();
    assert.equal(loaded.has(street.id), visible);
    assert(loaded.has(terrain.id));
  }
  stream.dispose();
  assert.equal(loaded.size, 0);
});

test('every district has a registered street layer, with optional collision only for props', async () => {
  const { isWorldManifest } = await import('../../src/world/manifest.ts');
  const { readFileSync, existsSync } = await import('node:fs');
  const root = new URL('../../public/', import.meta.url);
  const manifest = JSON.parse(readFileSync(new URL('world/manifest.json', root)));
  assert(isWorldManifest(manifest));
  const ids = new Set(manifest.chunks.map(c => c.id));
  assert.equal(ids.size, manifest.chunks.length);
  for (const chunk of manifest.chunks) {
    if (chunk.id === 'center' || chunk.id.startsWith('grid_')) {
      assert(ids.has('streets_' + chunk.id), chunk.id);
    }
    if (chunk.id.startsWith('streets_')) {
      assert.equal(chunk.colliderUrl, null);
      const glb = readFileSync(new URL(chunk.visualUrl.slice(1), root));
      const doc = JSON.parse(glb.toString('utf8', 20, 20 + glb.readUInt32LE(12)));
      // Furniture, cars and zebra crossings already have independent streamers.
      for (const node of doc.nodes) assert.match(node.name, /^street_(paint|paving|parking_sign)$/);
    }
    for (const url of [chunk.visualUrl, chunk.colliderUrl]) {
      if (url !== null) assert(existsSync(new URL(url.slice(1), root)), url);
    }
  }
  manifest.chunks[0].colliderUrl = null;
  assert(!isWorldManifest(manifest));
});
