import assert from 'node:assert/strict';
import test from 'node:test';
import { setImmediate } from 'node:timers/promises';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  KPRK_MAGIC,
  KPRK_VERSION,
  KPRP_MAGIC,
  KPRP_VERSION,
  KRGD_MAGIC,
  KRGD_VERSION,
  KTRN_MAGIC,
  KTRN_VERSION,
  KVEG_MAGIC,
  KVEG_VERSION,
  QUALITY_ORDER,
  SEASON_ORDER,
} from '../../src/world/environment/EnvironmentTypes.ts';
import { parseVegetationBinary } from '../../src/world/environment/VegetationLoader.ts';
import { parsePropsBinary } from '../../src/world/environment/StreetPropLoader.ts';
import { parseParkedBinary } from '../../src/world/environment/ParkedVehicleLoader.ts';
import { EnvironmentStreamer } from '../../src/world/environment/EnvironmentStreamer.ts';
import { PropStreamer } from '../../src/world/environment/PropStreamer.ts';
import { ParkedVehicleStreamer } from '../../src/world/environment/ParkedVehicleStreamer.ts';
import { EnvironmentColliders } from '../../src/physics/EnvironmentColliders.ts';
import { VehicleColliders } from '../../src/physics/VehicleColliders.ts';
import {
  FLAG_SIGNAL_END,
  RoadGraph,
  parseRoadGraphBinary,
} from '../../src/world/traffic/RoadGraph.ts';
import { getSignalState } from '../../src/world/traffic/TrafficSignals.ts';
import { TrafficSimulation } from '../../src/world/traffic/TrafficSimulation.ts';
import {
  PublicTransportSimulation,
  parseTransitBinary,
} from '../../src/world/traffic/PublicTransport.ts';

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

function buildSampleKprp(originX = -1050, originZ = -1050) {
  const cellGrid = 10;
  const headerBytes = 32;
  const dirBytes = cellGrid * cellGrid * 8;
  const propCount = 2;
  const buf = new ArrayBuffer(headerBytes + dirBytes + propCount * 16);
  const view = new DataView(buf);
  view.setUint32(0, KPRP_MAGIC, true);
  view.setUint16(4, KPRP_VERSION, true);
  view.setUint16(6, cellGrid, true);
  view.setInt32(8, originX, true);
  view.setInt32(12, originZ, true);
  view.setUint32(16, propCount, true);
  view.setUint32(20, 1, true);
  view.setUint32(32, 0, true);
  view.setUint32(36, propCount, true);
  const off = headerBytes + dirBytes;
  // Prop 0: lamp_historic (kind 0, colliderRadius > 0)
  view.setFloat32(off, -950, true);
  view.setFloat32(off + 4, 12.0, true);
  view.setFloat32(off + 8, -920, true);
  view.setUint8(off + 12, 0);
  view.setUint8(off + 13, 64);
  view.setUint8(off + 14, 128);
  view.setUint8(off + 15, 200);
  // Prop 1: trash_bin (kind 1, colliderRadius == 0)
  view.setFloat32(off + 16, -948, true);
  view.setFloat32(off + 20, 12.0, true);
  view.setFloat32(off + 24, -919, true);
  view.setUint8(off + 28, 1);
  view.setUint8(off + 29, 0);
  view.setUint8(off + 30, 128);
  view.setUint8(off + 31, 50);
  return buf;
}

test('parses KPRP v1 binary, streams props, and only collides large props', async () => {
  const tile = parsePropsBinary('center', buildSampleKprp());
  assert.equal(tile.propCount, 2);
  assert.equal(tile.lampCount, 1);
  assert.equal(tile.propKind[0], 0);
  assert.equal(tile.propKind[1], 1);

  const loaded = new Set();
  const streamer = new PropStreamer(
    [{ id: 'center', minX: -1050, minZ: -1050, maxX: 1050, maxZ: 1050, url: '', bytes: 0, propCount: 2, lampCount: 1 }],
    {
      fetchTile: async (e) => parsePropsBinary(e.id, buildSampleKprp(e.minX, e.minZ)),
      onTileLoaded: (t) => loaded.add(t.id),
      onTileUnloaded: (id) => loaded.delete(id),
    },
  );
  streamer.update({ x: -950, y: 12, z: -920 });
  await setImmediate();
  await setImmediate();
  assert(loaded.has('center'));
  streamer.dispose();
  assert.equal(loaded.size, 0);

  const active = new Map();
  const fakePhysics = {
    registerStaticCylinderCollider(id) {
      active.set(id, true);
      return { chunkId: id, dispose: () => active.delete(id) };
    },
  };
  const colliders = new EnvironmentColliders(fakePhysics, { version: 1, species: [], ground: [] });
  colliders.setPropCatalog({
    version: 1,
    props: [
      { index: 0, id: 'lamp_historic', category: 'lighting', url: '', triangles: 10, cullDist: 500, isLamp: true, lightHeight: 5, lightWarmth: 1, colliderRadius: 0.2, colliderHeight: 5 },
      { index: 1, id: 'trash_bin', category: 'urban', url: '', triangles: 10, cullDist: 150, isLamp: false, lightHeight: 0, lightWarmth: 0, colliderRadius: 0, colliderHeight: 0 },
    ],
  });
  colliders.addPropTile(tile);
  colliders.update({ x: -948, y: 12, z: -918 });
  assert.equal(colliders.activePropCount, 1);
  colliders.removePropTile('center');
  assert.equal(colliders.activePropCount, 0);
  colliders.dispose();
});

function buildSampleKprk(originX = -1050, originZ = -1050) {
  const cellGrid = 10;
  const headerBytes = 32;
  const dirBytes = cellGrid * cellGrid * 8;
  const count = 2;
  const buf = new ArrayBuffer(headerBytes + dirBytes + count * 20);
  const view = new DataView(buf);
  view.setUint32(0, KPRK_MAGIC, true);
  view.setUint16(4, KPRK_VERSION, true);
  view.setUint16(6, cellGrid, true);
  view.setInt32(8, originX, true);
  view.setInt32(12, originZ, true);
  view.setUint32(16, count, true);
  view.setUint32(20, 1, true); // lotCount
  view.setUint32(24, 1, true); // curbCount
  view.setUint32(32, 0, true);
  view.setUint32(36, count, true);
  const off = headerBytes + dirBytes;
  // Vehicle 0: sedan close to player
  view.setFloat32(off, -950, true);
  view.setFloat32(off + 4, 12.0, true);
  view.setFloat32(off + 8, -920, true);
  view.setUint16(off + 12, 16384, true);
  view.setInt8(off + 14, 12);
  view.setInt8(off + 15, -6);
  view.setUint8(off + 16, 1);
  view.setUint8(off + 17, 5);
  view.setUint8(off + 18, 1);
  // Vehicle 1: van far away (> 45m)
  view.setFloat32(off + 20, -860, true);
  view.setFloat32(off + 24, 12.0, true);
  view.setFloat32(off + 28, -920, true);
  view.setUint16(off + 32, 0, true);
  view.setInt8(off + 34, 0);
  view.setInt8(off + 35, 0);
  view.setUint8(off + 36, 9);
  view.setUint8(off + 37, 0);
  view.setUint8(off + 38, 0);
  return buf;
}

test('parses KPRK v1 binary, streams parked vehicles, and activates nearby cuboid colliders', async () => {
  const tile = parseParkedBinary('center', buildSampleKprk());
  assert.equal(tile.vehicleCount, 2);
  assert.equal(tile.lotCount, 1);
  assert.equal(tile.curbCount, 1);
  assert.equal(tile.kind[0], 1);
  assert.equal(tile.colorIdx[0], 5);
  assert.equal(tile.flags[0], 1);
  assert(Math.abs(tile.pitch[0]) > 0);

  const loaded = new Set();
  const streamer = new ParkedVehicleStreamer(
    [{ id: 'center', minX: -1050, minZ: -1050, maxX: 1050, maxZ: 1050, url: '', bytes: 0, vehicleCount: 2, lotCount: 1, curbCount: 1 }],
    {
      fetchTile: async (e) => parseParkedBinary(e.id, buildSampleKprk(e.minX, e.minZ)),
      onTileLoaded: (t) => loaded.add(t.id),
      onTileUnloaded: (id) => loaded.delete(id),
    },
  );
  streamer.update({ x: -950, y: 12, z: -920 });
  await setImmediate();
  await setImmediate();
  assert(loaded.has('center'));
  streamer.dispose();
  assert.equal(loaded.size, 0);

  const active = new Map();
  const fakePhysics = {
    registerStaticCylinderCollider(id) {
      return { chunkId: id, dispose: () => {} };
    },
    registerStaticCuboidCollider(id, _center, halfExtents, _yaw, options) {
      assert.equal(options?.surfaceTag, 'prop');
      assert(halfExtents.x > 0 && halfExtents.y > 0 && halfExtents.z > 0);
      active.set(id, true);
      return { chunkId: id, dispose: () => active.delete(id) };
    },
  };
  const colliders = new EnvironmentColliders(fakePhysics, { version: 1, species: [], ground: [] });
  colliders.setVehicleCatalog({
    version: 1,
    vehicles: Array.from({ length: 10 }, (_, i) => ({
      index: i, id: `v${i}`, category: 'passenger', length: 4.5, width: 1.8, height: 1.5, weight: 0.1, isTaxi: false,
      lod0: { url: '', triangles: 10 }, lod1: { url: '', triangles: 10 },
    })),
  });
  colliders.addParkedTile(tile);
  colliders.update({ x: -948, y: 12, z: -918 });
  assert.equal(colliders.activeVehicleCount, 1);
  // Move beyond 60m hysteresis
  colliders.update({ x: -1050, y: 12, z: -918 });
  assert.equal(colliders.activeVehicleCount, 0);
  // Reactivate then unload tile
  colliders.update({ x: -948, y: 12, z: -918 });
  assert.equal(colliders.activeVehicleCount, 1);
  colliders.removeParkedTile('center');
  assert.equal(colliders.activeVehicleCount, 0);
  colliders.dispose();
});

function buildSampleKrgd(originX = -1050, originZ = -1050) {
  const laneCount = 2;
  const pointCount = 4;
  const buf = new ArrayBuffer(32 + laneCount * 28 + pointCount * 12);
  const view = new DataView(buf);
  view.setUint32(0, KRGD_MAGIC, true);
  view.setUint16(4, KRGD_VERSION, true);
  view.setUint16(6, 0, true);
  view.setInt32(8, originX, true);
  view.setInt32(12, originZ, true);
  view.setUint32(16, laneCount, true);
  view.setUint32(20, pointCount, true);
  view.setUint32(24, 1, true); // signalCount

  // Lane 0: node 10 -> node 20 (signalized at end), 150 m along +X
  let o = 32;
  view.setUint32(o, 10, true);
  view.setUint32(o + 4, 20, true);
  view.setUint32(o + 8, 0, true);
  view.setUint16(o + 12, 2, true);
  view.setUint16(o + 14, 1500, true);
  view.setUint8(o + 16, 1); // primary
  view.setUint8(o + 17, 50); // 50 km/h
  view.setUint8(o + 18, FLAG_SIGNAL_END);
  view.setUint8(o + 19, 0);
  view.setFloat32(o + 20, 175, true);
  view.setFloat32(o + 24, 0, true);

  // Lane 1: node 20 -> node 10 (loop back for continuous handoff)
  o = 32 + 28;
  view.setUint32(o, 20, true);
  view.setUint32(o + 4, 10, true);
  view.setUint32(o + 8, 2, true);
  view.setUint16(o + 12, 2, true);
  view.setUint16(o + 14, 1500, true);
  view.setUint8(o + 16, 1);
  view.setUint8(o + 17, 50);
  view.setUint8(o + 18, 0);
  view.setUint8(o + 19, 0);
  view.setFloat32(o + 20, 325, true);
  view.setFloat32(o + 24, 0, true);

  const pBase = 32 + laneCount * 28;
  const coords = [
    [100, 10, 0],
    [250, 10, 0],
    [250, 10, 0],
    [400, 10, 0],
  ];
  for (let i = 0; i < coords.length; i += 1) {
    const [x, y, z] = coords[i];
    view.setFloat32(pBase + i * 12, x, true);
    view.setFloat32(pBase + i * 12 + 4, y, true);
    view.setFloat32(pBase + i * 12 + 8, z, true);
  }
  return buf;
}

test('parses KRGD v1 road graph, cycles signals, simulates traffic and kinematic colliders', () => {
  const tile = parseRoadGraphBinary('center', buildSampleKrgd());
  assert.equal(tile.laneCount, 2);
  assert.equal(tile.pointCount, 4);
  assert.equal(tile.signalCount, 1);
  assert(Math.abs(tile.lengthMeters[0] - 150) < 0.01);

  // Signal phases are deterministic and cycle through green/yellow/red
  assert.equal(getSignalState(0, 0, 0), 'green');
  assert.equal(getSignalState(21, 0, 0), 'yellow');
  assert.equal(getSignalState(23.5, 0, 0), 'red');
  assert.equal(getSignalState(24, 1, 0), 'green');

  const graph = new RoadGraph();
  graph.addTile(tile);
  const sim = new TrafficSimulation(graph, 'high');
  // Player at (0, 10, 0): lane midpoints are 175m and 325m away (inside 90..520m spawn band)
  sim.step(1.5, { x: 0, y: 10, z: 0 }, 8);
  assert(sim.getActiveCount() > 0, 'traffic simulation should spawn agents');

  // VehicleColliders activates kinematic cuboids near moving agents and disposes when far
  let poseUpdates = 0;
  const active = new Map();
  const fakePhysics = {
    registerKinematicCuboidCollider(id) {
      active.set(id, true);
      return {
        chunkId: id,
        setPose() { poseUpdates += 1; },
        dispose() { active.delete(id); },
      };
    },
  };
  const vColliders = new VehicleColliders(fakePhysics, {
    version: 1,
    vehicles: Array.from({ length: 10 }, (_, i) => ({
      index: i, id: `v${i}`, category: 'passenger', length: 4.5, width: 1.8, height: 1.5, weight: 0.1, isTaxi: false,
      lod0: { url: '', triangles: 10 }, lod1: { url: '', triangles: 10 },
    })),
  });

  const firstActive = sim.getAgents().find((a) => a.active);
  assert(firstActive);
  vColliders.update(sim, { x: firstActive.currPos.x, y: firstActive.currPos.y, z: firstActive.currPos.z });
  assert(vColliders.activeCount >= 1);
  vColliders.update(sim, { x: firstActive.currPos.x, y: firstActive.currPos.y, z: firstActive.currPos.z });
  assert(poseUpdates >= 1);
  // Move far away (> 70m) -> dispose
  vColliders.update(sim, { x: 5000, y: 10, z: 5000 });
  assert.equal(vColliders.activeCount, 0);
  vColliders.dispose();
  graph.dispose();
});

function buildSampleKtrn() {
  const routeCount = 1;
  const pointCount = 2;
  const stopCount = 1;
  const buf = new ArrayBuffer(32 + routeCount * 36 + pointCount * 12 + stopCount * 4);
  const view = new DataView(buf);
  view.setUint32(0, KTRN_MAGIC, true);
  view.setUint16(4, KTRN_VERSION, true);
  view.setUint16(6, 0, true);
  view.setUint32(8, routeCount, true);
  view.setUint32(12, pointCount, true);
  view.setUint32(16, stopCount, true);

  // Route 0: 500 m along +X, tram_classic (mode 4), 1 stop at 250 m
  const ro = 32;
  view.setUint32(ro, 0, true);
  view.setUint16(ro + 4, 2, true);
  view.setUint16(ro + 6, 0, true);
  view.setUint16(ro + 8, 1, true);
  view.setUint16(ro + 10, 18, true);
  view.setUint8(ro + 12, 4);
  view.setFloat32(ro + 16, 500, true);
  view.setFloat32(ro + 20, 0, true);
  view.setFloat32(ro + 24, 0, true);
  view.setFloat32(ro + 28, 500, true);
  view.setFloat32(ro + 32, 0, true);

  const pb = 32 + 36;
  view.setFloat32(pb, 0, true);
  view.setFloat32(pb + 4, 12, true);
  view.setFloat32(pb + 8, 0, true);
  view.setFloat32(pb + 12, 500, true);
  view.setFloat32(pb + 16, 12, true);
  view.setFloat32(pb + 20, 0, true);

  const sb = pb + 24;
  view.setFloat32(sb, 250, true);
  return buf;
}

test('parses KTRN v1 transit binary, simulates stop dwell, and activates kinematic transit colliders', () => {
  const parsed = parseTransitBinary(buildSampleKtrn());
  assert.equal(parsed.routeCount, 1);
  assert.equal(parsed.mode[0], 4);
  assert.equal(parsed.stopCount, 1);
  assert(Math.abs(parsed.lengthMeters[0] - 500) < 0.01);

  const catalog = {
    version: 1,
    transit: Array.from({ length: 6 }, (_, i) => ({
      index: i, id: `t${i}`, mode: 'tram', length: 14, width: 2.5, height: 3.6, cruiseMs: 9.0,
      lod0: { url: '', triangles: 10 }, lod1: { url: '', triangles: 10 },
    })),
  };
  const sim = new PublicTransportSimulation(parsed, catalog, 'high');
  sim.step(0.2, { x: 100, y: 12, z: 0 }, 4);
  assert.equal(sim.getActiveCount(), 1);
  const agent = sim.getAgents().find((a) => a.active);
  assert(agent);

  // Move agent near stop to confirm dwell & braking
  agent.dir = 1;
  agent.dist = 248;
  agent.speed = 3;
  agent.lastStopIdx = -1;
  sim.step(0.5, { x: 250, y: 12, z: 0 }, 4);
  assert(agent.dwellTimer > 0 && agent.braking, 'transit vehicle should dwell and brake at stop');

  const active = new Map();
  const fakePhysics = {
    registerKinematicCuboidCollider(id) {
      active.set(id, true);
      return { chunkId: id, setPose() {}, dispose: () => active.delete(id) };
    },
  };
  const vc = new VehicleColliders(fakePhysics, { version: 1, vehicles: [] });
  vc.setTransitCatalog(catalog);
  vc.updateTransit(sim, { x: agent.currPos.x, y: agent.currPos.y, z: agent.currPos.z });
  assert.equal(vc.activeTransitCount, 1);
  vc.updateTransit(sim, { x: 5000, y: 12, z: 5000 });
  assert.equal(vc.activeTransitCount, 0);
  vc.dispose();
});
