import assert from 'node:assert/strict';
import test from 'node:test';
import { setImmediate } from 'node:timers/promises';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  KVEG_MAGIC,
  KVEG_VERSION,
  QUALITY_ORDER,
  SEASON_ORDER,
} from '../../src/world/environment/EnvironmentTypes.ts';
import { parseVegetationBinary } from '../../src/world/environment/VegetationLoader.ts';
import { EnvironmentStreamer } from '../../src/world/environment/EnvironmentStreamer.ts';
import { EnvironmentColliders } from '../../src/physics/EnvironmentColliders.ts';

function buildSampleKveg(originX = -1050, originZ = -1050) {
  const cellGrid = 10;
  const cellCount = cellGrid * cellGrid;
  const headerBytes = 32;
  const dirBytes = cellCount * 24;
  const treeCount = 2;
  const groundCount = 1;
  const clusterCount = 1;
  const totalBytes = headerBytes + dirBytes + treeCount * 20 + groundCount * 16 + clusterCount * 16;

  const buf = new ArrayBuffer(totalBytes);
  const view = new DataView(buf);
  view.setUint32(0, KVEG_MAGIC, true);
  view.setUint16(4, KVEG_VERSION, true);
  view.setUint16(6, cellGrid, true);
  view.setInt32(8, originX, true);
  view.setInt32(12, originZ, true);
  view.setUint32(16, treeCount, true);
  view.setUint32(20, groundCount, true);
  view.setUint32(24, clusterCount, true);
  view.setUint32(28, 0, true);

  // Put all records into cell 0
  view.setUint32(32, 0, true);
  view.setUint32(36, treeCount, true);
  view.setUint32(40, 0, true);
  view.setUint32(44, groundCount, true);
  view.setUint32(48, 0, true);
  view.setUint32(52, clusterCount, true);

  const tOff = headerBytes + dirBytes;
  // Tree 0: chestnut v0 at (-950, 12.5, -920)
  view.setFloat32(tOff, -950, true);
  view.setFloat32(tOff + 4, 12.5, true);
  view.setFloat32(tOff + 8, -920, true);
  view.setUint16(tOff + 12, 32767, true);
  view.setUint16(tOff + 14, 16384, true);
  view.setUint8(tOff + 16, 0);
  view.setUint8(tOff + 17, 0);
  view.setUint8(tOff + 18, 128);
  view.setUint8(tOff + 19, 64);

  // Tree 1: pine v2
  view.setFloat32(tOff + 20, -900, true);
  view.setFloat32(tOff + 24, 14.0, true);
  view.setFloat32(tOff + 28, -900, true);
  view.setUint16(tOff + 32, 0, true);
  view.setUint16(tOff + 34, 32768, true);
  view.setUint8(tOff + 36, 6);
  view.setUint8(tOff + 37, 2);
  view.setUint8(tOff + 38, 200);
  view.setUint8(tOff + 39, 10);

  const gOff = tOff + treeCount * 20;
  view.setFloat32(gOff, -940, true);
  view.setFloat32(gOff + 4, 12.6, true);
  view.setFloat32(gOff + 8, -915, true);
  view.setUint8(gOff + 12, 3);
  view.setUint8(gOff + 13, 128);
  view.setUint8(gOff + 14, 128);
  view.setUint8(gOff + 15, 255);

  const cOff = gOff + groundCount * 16;
  view.setFloat32(cOff, -920, true);
  view.setFloat32(cOff + 4, 13.0, true);
  view.setFloat32(cOff + 8, -910, true);
  view.setUint8(cOff + 12, 128);
  view.setUint8(cOff + 13, 100);
  view.setUint8(cOff + 14, 1);
  view.setUint8(cOff + 15, 50);

  return buf;
}

test('parses valid KVEG v1 binary into typed SoA buffers', () => {
  const buf = buildSampleKveg();
  const tile = parseVegetationBinary('center', buf);
  assert.equal(tile.id, 'center');
  assert.equal(tile.treeCount, 2);
  assert.equal(tile.groundCount, 1);
  assert.equal(tile.clusterCount, 1);
  assert.equal(tile.cells.length, 100);
  assert.equal(tile.cells[0].treeCount, 2);
  assert.equal(tile.treePos[0], -950);
  assert.equal(tile.treePos[1], 12.5);
  assert.equal(tile.treeSpecies[1], 6);
  assert.equal(tile.treeVariant[1], 2);
  assert.equal(tile.groundKind[0], 3);
  assert.equal(tile.clusterType[0], 1);
});

test('rejects invalid KVEG magic and truncated buffers', () => {
  const bad = new ArrayBuffer(32);
  assert.throws(() => parseVegetationBinary('bad', bad), /bad magic/);
  const truncated = buildSampleKveg().slice(0, 120);
  assert.throws(() => parseVegetationBinary('trunc', truncated), /truncated/);
});

test('EnvironmentStreamer prefetches nearest tiles, unloads distant tiles, and disposes cleanly', async () => {
  const tiles = [
    { id: 't0', minX: -1050, minZ: -1050, maxX: 1050, maxZ: 1050, url: '', bytes: 0, treeCount: 0, groundCount: 0, clusterCount: 0 },
    { id: 't1', minX: 1050, minZ: -1050, maxX: 3150, maxZ: 1050, url: '', bytes: 0, treeCount: 0, groundCount: 0, clusterCount: 0 },
    { id: 't2', minX: 5250, minZ: -1050, maxX: 7350, maxZ: 1050, url: '', bytes: 0, treeCount: 0, groundCount: 0, clusterCount: 0 },
  ];
  const loaded = new Set();
  const unloaded = [];
  const streamer = new EnvironmentStreamer(tiles, {
    async fetchTile(e) {
      return parseVegetationBinary(e.id, buildSampleKveg(e.minX, e.minZ));
    },
    onTileLoaded(tile) {
      assert(!loaded.has(tile.id));
      loaded.add(tile.id);
    },
    onTileUnloaded(id) {
      loaded.delete(id);
      unloaded.push(id);
    },
  }, { loadRadius: 1500, unloadRadius: 2200, maxPending: 2 });

  streamer.update({ x: 0, y: 50, z: 0 }, 30, 0);
  await setImmediate();
  await setImmediate();
  assert(loaded.has('t0'));
  assert(loaded.has('t1'));

  streamer.update({ x: 6000, y: 50, z: 0 }, 0, 0);
  await setImmediate();
  await setImmediate();
  assert(loaded.has('t2'));
  assert(!loaded.has('t0'));

  streamer.dispose();
  assert.equal(loaded.size, 0);
  assert(unloaded.includes('t2'));
});

test('season and quality presets cover all required modes', () => {
  assert.deepEqual(SEASON_ORDER, ['spring', 'summer', 'autumn', 'winter']);
  assert.deepEqual(QUALITY_ORDER, ['low', 'medium', 'high', 'ultra']);
  for (const q of QUALITY_ORDER) {
    const cfg = ENVIRONMENT_QUALITY_PRESETS[q];
    assert(cfg.treeLod0Dist < cfg.treeLod1Dist);
    assert(cfg.treeLod1Dist < cfg.treeLod2Dist);
    assert(cfg.treeLod2Dist < cfg.maxTreeDist);
  }
});

test('EnvironmentColliders activates nearby mature trunks and disposes on leave/unload', () => {
  const registered = new Map();
  const disposed = [];
  const fakePhysics = {
    registerStaticCylinderCollider(id, center, halfHeight, radius, options) {
      assert.equal(options?.surfaceTag, 'prop');
      assert(halfHeight > 0 && radius > 0);
      registered.set(id, { center, halfHeight, radius });
      return {
        chunkId: id,
        dispose() {
          registered.delete(id);
          disposed.push(id);
        },
      };
    },
  };
  const fakeCatalog = {
    version: 1,
    species: Array.from({ length: 10 }, (_, i) => ({
      index: i, id: `sp${i}`, uk: '', evergreen: false, baseHeight: 14, crownRadius: 5, trunkRadius: 0.4, variants: [],
    })),
    ground: [],
  };
  const colliders = new EnvironmentColliders(fakePhysics, fakeCatalog);
  const tile = parseVegetationBinary('center', buildSampleKveg());
  colliders.addTile(tile);

  // Near tree 0 (-950, 12.5, -920)
  colliders.update({ x: -945, y: 14, z: -918 });
  assert.equal(colliders.activeCount, 2);

  // Move far away (> 75m hysteresis)
  colliders.update({ x: 0, y: 14, z: 0 });
  assert.equal(colliders.activeCount, 0);
  assert.equal(disposed.length, 2);

  // Reactivate then unload tile
  colliders.update({ x: -945, y: 14, z: -918 });
  assert.equal(colliders.activeCount, 2);
  colliders.removeTile('center');
  assert.equal(colliders.activeCount, 0);
  colliders.dispose();
});
