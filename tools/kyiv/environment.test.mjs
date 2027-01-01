import assert from 'node:assert/strict';
import test from 'node:test';
import { Matrix4, Vector3 } from 'three';
import { readFileSync } from 'node:fs';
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
import { halveParkedTile, parseParkedBinary } from '../../src/world/environment/ParkedVehicleLoader.ts';
import { EnvironmentStreamer } from '../../src/world/environment/EnvironmentStreamer.ts';
import { PropStreamer } from '../../src/world/environment/PropStreamer.ts';
import { ParkedVehicleStreamer } from '../../src/world/environment/ParkedVehicleStreamer.ts';
import { EnvironmentColliders } from '../../src/physics/EnvironmentColliders.ts';
import { VehicleColliders } from '../../src/physics/VehicleColliders.ts';
import {
  FLAG_PHASE_EW,
  FLAG_ROUNDABOUT,
  FLAG_SIGNAL_END,
  RoadGraph,
  parseRoadGraphBinary,
} from '../../src/world/traffic/RoadGraph.ts';
import { PlatformClearance, tramPlatforms } from '../../src/world/traffic/TramPlatforms.ts';
import { TransitCorridors } from '../../src/render/TransitCorridors.ts';
import { cautionLens, getSignalState, laneSignal, mappedPoles, poleAudit } from '../../src/world/traffic/TrafficSignals.ts';
import { TrafficSimulation } from '../../src/world/traffic/TrafficSimulation.ts';
import {
  PublicTransportSimulation,
  sampleTramPose,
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
  for (let i = 0; i < 40 && !agent.dwellTimer; i++) {
    sim.step(0.05, { x: 250, y: 12, z: 0 }, 4);
  }
  assert.equal(agent.dist, 250);
  assert.equal(agent.routeNumber, 18);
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

test('signal binding respects phase, parallel lane identity, distance and streaming', () => {
  const graph = new RoadGraph();
  const tile = parseRoadGraphBinary('test', buildSampleKrgd());
  tile.flags.fill(FLAG_SIGNAL_END | FLAG_PHASE_EW);
  tile.endHash[0] = 0;
  tile.laneIndex[1] = 1;
  tile.endHash[1] = 0x77073096;
  graph.addTile(tile);
  const first = graph.matchSignal(250, 0, Math.PI / 2).ref;
  const second = graph.matchSignal(400, 5, Math.PI / 2).ref;
  assert.equal(graph.matchSignal(250, 7, 0), null);
  for (const [time, aspect] of [[0, 'red'], [24, 'green'], [44, 'yellow'], [47, 'red']]) {
    assert.equal(laneSignal(time, first), aspect);
    assert.equal(laneSignal(time, second), aspect);
    if (aspect !== 'red') assert.equal(laneSignal(time, first, true), 'red');
  }
  const revision = graph.signalRevision;
  graph.removeTile(tile.id);
  assert.notEqual(revision, graph.signalRevision);
  assert.equal(graph.matchSignal(250, 0, 0), null);
});

function setupQueue() {
  const tile = parseRoadGraphBinary('test', buildSampleKrgd());
  tile.flags[0] |= FLAG_PHASE_EW;
  tile.endHash[0] = tile.startHash[1] = 0;
  tile.points.set([250, 10, 150], 9); // eastbound to southbound
  const graph = new RoadGraph();
  graph.addTile(tile);
  const sim = new TrafficSimulation(graph);
  const [lead, tail] = sim.getAgents();
  const [approach, exit] = graph.getTileRefs(tile.id);
  for (const a of [lead, tail]) {
    Object.assign(a, { active: true, laneRef: approach, speed: 22, distAlongLane: a === lead ? 140 : 125 });
  }
  const tick = () => sim.step(0.05, { x: 200, y: 10, z: 0 }, 2);
  return { graph, sim, lead, tail, approach, exit, tick };
}

test('fast arrivals queue behind red, signal the committed turn and resume on green', () => {
  const { sim, lead, tail, approach, exit, tick } = setupQueue();
  for (let n = 0; n < 479; n++) {
    tick();
    assert.equal(laneSignal(sim.getSimTime(), approach), 'red');
    assert.equal(lead.laneRef, approach);
    assert.equal(lead.nextLane, exit);
    assert.equal(lead.indicator, 1);
    assert(lead.distAlongLane <= 146.5);
    assert(lead.distAlongLane - tail.distAlongLane >= 7.5 - 1e-5);
  }
  const travel = lead.travel;
  for (let n = 0; n < 100; n++) tick();
  assert.equal(lead.laneRef, exit);
  assert.equal(tail.laneRef, exit);
  assert.equal(lead.indicator, 0);
  assert(lead.travel > travel);
});

test('blocked exit enforces spacing and timeout frees permanently stuck slots', () => {
  const { lead, tail, approach, exit, tick } = setupQueue();
  approach.tile.flags[0] = 0;
  Object.assign(tail, { laneRef: exit, distAlongLane: 1, speed: 0, desiredSpeed: 0 });
  for (let n = 0; n < 650; n++) {
    tick();
    assert.equal(lead.laneRef, approach);
    assert(lead.distAlongLane <= 143.5);
  }
  let recovered = false;
  for (let n = 0; n < 70; n++) {
    tick();
    if (!tail.active) recovered = true;
  }
  assert(recovered);
});

test('planned turns are invalidated on tile replacement', () => {
  const { graph, lead, tick, approach } = setupQueue();
  tick();
  assert(lead.nextLane);
  graph.addTile(parseRoadGraphBinary(approach.tileId, buildSampleKrgd()));
  tick();
  assert(!lead.active || lead.laneRef.tile !== approach.tile);
});

test('KTRN stop projection stays planar on grades, including reverse arrivals', () => {
  const buf = buildSampleKtrn();
  new DataView(buf).setFloat32(68 + 16, 112, true);
  const routes = parseTransitBinary(buf);
  assert.equal(routes.lengthMeters[0], 500);
  const sim = new PublicTransportSimulation(routes, { transit: Array(6).fill({ cruiseMs: 9 }) });
  const pos = { x: 250, y: 62, z: 0 };
  sim.step(0.05, pos, 1);
  const a = sim.getAgents()[0];
  Object.assign(a, { dir: -1, dist: 271, speed: 9 });
  for (let n = 0; n < 150 && !a.dwellTimer; n++) sim.step(0.05, pos, 1);
  assert.equal(a.dist, 250);
  assert.equal(a.currPos.y, 62);
  assert.equal(a.dwellTimer, 6);
  for (let n = 0; n < 130; n++) sim.step(0.05, pos, 1);
  assert(a.dist < 250);
});

test('mapped rail and wire pairs follow route heights and cull away from camera', () => {
  for (const mode of [0, 2, 4, 5]) {
    const routes = parseTransitBinary(buildSampleKtrn());
    routes.mode[0] = mode;
    const corridors = new TransitCorridors(routes);
    corridors.update(250, 0, 360);
    assert.equal(corridors.rails.count, mode >= 4 ? 2 : 0);
    assert.equal(corridors.wires.count, mode === 2 ? 2 : 0);
    if (mode !== 0) {
      const transforms = (mode === 2 ? corridors.wires : corridors.rails).instanceMatrix.array;
      assert(Math.abs(transforms[13] - (mode === 2 ? 17.17 : 11.9575)) < 0.001);
      assert(Math.abs(transforms[30] - transforms[14] - (mode === 2 ? 0.64 : 1.524)) < 0.001);
    }
    corridors.update(2000, 0, 360);
    assert.equal(corridors.rails.count + corridors.wires.count, 0);
    corridors.dispose();
  }
});

test('released Kyiv graph clears queues without crossing red in three busy districts', () => {
  const world = new URL('../../public/world/', import.meta.url);
  const manifest = JSON.parse(readFileSync(new URL('traffic/manifest.json', world), 'utf8'));
  for (const [x, z] of [[-200, 0], [-545, -2226], [7600, 5150]]) {
    const graph = new RoadGraph();
    for (const t of manifest.tiles) {
      if (t.minX >= x + 900 || t.maxX <= x - 900 || t.minZ >= z + 900 || t.maxZ <= z - 900) continue;
      const data = readFileSync(new URL('..' + t.url, world));
      graph.addTile(parseRoadGraphBinary(t.id, new Uint8Array(data).buffer));
    }
    const sim = new TrafficSimulation(graph, 'ultra');
    const agents = sim.getAgents();
    const previous = Array(agents.length).fill(null);
    let crossings = 0;
    let peakStopped = 0;
    let longestWait = 0;
    for (let step = 0; step < 12000; step++) {
      sim.step(0.05, { x, y: 0, z });
      let stopped = 0;
      for (let i = 0; i < agents.length; i++) {
        const agent = agents[i];
        const before = previous[i];
        const after = previous[i] = agent.active ? agent.laneRef : null;
        if (after && agent.speed < 0.35) {
          stopped++;
          longestWait = Math.max(longestWait, agent.stuckTime);
        }
        if (!before || !after || before === after) continue;
        if (!(before.tile.flags[before.laneIdx] & FLAG_SIGNAL_END)) continue;
        // Distant agents can despawn and reuse their slot on a different road in one tick.
        if (before.tile.endHash[before.laneIdx] !== after.tile.startHash[after.laneIdx]) continue;
        crossings++;
        assert.notEqual(laneSignal(sim.getSimTime(), before), 'red', before.key);
        assert.equal(laneSignal(sim.getSimTime(), before, true), 'red', before.key);
      }
      peakStopped = Math.max(peakStopped, stopped);
      if (step === 3599) {
        assert(longestWait < 60, 'queue exceeded a cycle during the three-minute baseline');
        assert(crossings >= 40, 'traffic should keep flowing even on the least busy route');
      }
    }
    assert(peakStopped > 0 && peakStopped < sim.getActiveCount());
    assert(longestWait < 120, 'queue remained stationary for two signal cycles');
    assert(crossings >= 100, 'ten-minute run stalled');
    graph.dispose();
  }
});

test('released KTRN keeps tram and trolleybus spans short enough to follow road grades', () => {
  const bytes = readFileSync(new URL('../../public/world/traffic/transit_routes.bin', import.meta.url));
  const routes = parseTransitBinary(new Uint8Array(bytes).buffer);
  let tramCount = 0;
  for (let r = 0; r < routes.routeCount; r++) {
    if (routes.mode[r] < 4 && routes.mode[r] !== 2) continue;
    if (routes.mode[r] >= 4) tramCount++;
    const first = routes.pointOffset[r];
    const end = first + routes.pointCountPerRoute[r];
    for (let i = first + 1; i < end; i++) {
      assert(routes.cumDist[i] - routes.cumDist[i - 1] <= 6.01, `long span on route ${r}`);
    }
    const stopEnd = routes.stopOffset[r] + routes.stopCountPerRoute[r];
    for (let i = routes.stopOffset[r]; i < stopEnd; i++) {
      assert(routes.stopDists[i] <= routes.lengthMeters[r]);
    }
  }
  assert(tramCount > 0);
});

test('citywide signal bindings restore short approaches and reject adjacent cycle signals', () => {
  const graph = new RoadGraph();
  const world = new URL('../../public/world/', import.meta.url);
  const tiles = file => JSON.parse(readFileSync(new URL(file, world))).tiles;
  const binary = t => new Uint8Array(readFileSync(new URL('..' + t.url, world))).buffer;
  for (const t of tiles('traffic/manifest.json')) graph.addTile(parseRoadGraphBinary(t.id, binary(t)));
  let matched = 0;
  const classify = poleAudit(readFileSync(new URL('../../docs/environment/phase6d/signals.csv', import.meta.url), 'utf8'));
  const mapped = mappedPoles(readFileSync(new URL('../../src/world/traffic/movedSignals.csv', import.meta.url), 'utf8'));
  const counts = {};
  let unmatched = 0;
  for (const t of tiles('environment/props_manifest.json')) {
    const p = parsePropsBinary(t.id, binary(t));
    for (let i = 0; i < p.propCount; i++) {
      if (p.propKind[i] !== 5) continue;
      const [x, z] = mapped(p.propPos[i * 3], p.propPos[i * 3 + 2]);
      const status = classify(x, z);
      counts[status] = (counts[status] ?? 0) + 1;
      if (graph.matchSignal(x, z, p.propYaw[i])) {
        assert.equal(status, 'pending');
        matched++;
      }
      else unmatched++;
    }
  }
  assert.deepEqual(counts, { pending: 1410, service: 19, cycleway: 37, construction: 2, 'no public incoming lane': 8 });
  assert.equal(matched, 1410);
  assert.equal(graph.matchSignal(-746.65, -433.42, 0).ref.key,
    graph.matchSignal(-738.89, -438.61, 0).ref.key);
  assert.equal(unmatched, 66);
  const { ref } = graph.matchSignal(-324.46, -2964.53, 0);
  assert(ref.tile.lengthMeters[ref.laneIdx] < 6);
  assert.equal(graph.matchSignal(-3578.44, 1434.49, 0), null);
  graph.dispose();
});

function crossingFixture(roundabout = false) {
  const graph = new RoadGraph();
  const main = parseRoadGraphBinary('main', buildSampleKrgd());
  const side = parseRoadGraphBinary('side', buildSampleKrgd());
  side.points.set([250, 10, -150, 250, 10, 0, 250, 10, 0, 250, 10, 150]);
  main.flags[0] = 0;
  side.flags[0] = roundabout ? FLAG_ROUNDABOUT : 0;
  side.roadClass[0] = 4;
  graph.addTile(main);
  graph.addTile(side);
  const sim = new TrafficSimulation(graph);
  const [minor, major] = sim.getAgents();
  for (const a of [minor, major]) {
    const [inbound, outbound] = graph.getTileRefs(a === minor ? 'side' : 'main');
    Object.assign(a, { active: true, laneRef: inbound, nextLane: outbound, distAlongLane: 140, speed: 8 });
  }
  const tick = () => sim.step(0.05, { x: 250, y: 10, z: 0 }, 2);
  return { minor, major, tick };
}

test('a lower-class approach yields until a conflicting vehicle clears, then moves', () => {
  for (const roundabout of [false, true]) {
    const { minor, major, tick } = crossingFixture(roundabout);
    const [winner, waiting] = roundabout ? [minor, major] : [major, minor];
    let sawCrossing = false;
    let sawBrake = false;
    for (let i = 0; i < 120; i++) {
      tick();
      if (winner.laneRef.laneIdx === 0 || winner.distAlongLane < 6) {
        assert.equal(waiting.laneRef.laneIdx, 0);
        assert(waiting.distAlongLane <= 145.5);
        sawBrake ||= waiting.braking;
        sawCrossing ||= winner.laneRef.laneIdx === 1;
      }
    }
    assert(sawCrossing && sawBrake);
    assert.equal(waiting.laneRef.laneIdx, 1);
  }
});

test('short signal approach holds traffic upstream on red and releases on green', () => {
  const { lead, tail, approach, exit, tick } = setupQueue();
  approach.tile.flags[0] = 0;
  exit.tile.flags[1] = FLAG_SIGNAL_END | FLAG_PHASE_EW;
  exit.tile.endHash[1] = 0;
  exit.tile.lengthMeters[1] = 3;
  for (let i = 0; i < 470; i++) tick();
  assert.equal(lead.laneRef, approach);
  assert(lead.distAlongLane <= 145.5 && tail.distAlongLane <= lead.distAlongLane - 7.5);
  for (let i = 0; i < 80 && lead.laneRef === approach; i++) tick();
  assert.equal(lead.laneRef, exit);
});

test('tram platforms follow grade, avoid parallel tracks and trim around streamed metro entrances', () => {
  const r = parseTransitBinary(buildSampleKtrn());
  r.points[4] = 32;
  const pair = {
    ...r, routeCount: 2, mode: [4, 4], pointOffset: [0, 2], pointCountPerRoute: [2, 2],
    points: [...r.points, 0, 12, 4, 250, 22, 4, 500, 32, 4],
    minX: [0, 0], maxX: [500, 500], minZ: [0, 4], maxZ: [0, 4],
    stopCountPerRoute: [1, 0],
  };
  const platforms = tramPlatforms(pair);
  assert.equal(platforms.length, 1);
  const stop = platforms[0];
  assert.equal(stop.nz, -1);
  assert(!stop.reversible);
  const clearance = new PlatformClearance();
  const corridor = new TransitCorridors(r, platforms, clearance);
  corridor.update(250, 0, 300);
  const a = corridor.platforms.instanceMatrix.array;
  assert(Math.abs(Math.hypot(a[0], a[1]) - 14) < 1e-5);
  assert(Math.abs(a[1]) > 0.5);
  clearance.addTile({ id: 'entrance', propCount: 1, propKind: [15], propScale: [1], propPos: [255, 22, -3] });
  corridor.update(250, 0, 300);
  assert(a[12] < 250);
  assert.equal(corridor.boardingSide(250, 22, 0, -Math.PI / 2), -1);
  assert.equal(corridor.boardingSide(250, 22, 0, Math.PI / 2), 1);
  assert.equal(corridor.boardingSide(255, 22, 0, -Math.PI / 2), 0);
  corridor.addWheels(0, 250);
  assert.equal(corridor.wheels.count, 4);
  const w = corridor.wheels.instanceMatrix.array;
  for (let i = 0; i < 64; i += 16) {
    assert(Math.abs(w[i + 13] - 0.29 - (12 + 0.04 * w[i + 12])) < 1e-5);
    assert(Math.abs(Math.abs(w[i + 14]) - 0.762) < 1e-5);
  }
  assert(Math.hypot(a[0], a[1]) < 9);
  clearance.removeTile('entrance');
  corridor.update(250, 0, 300);
  assert.equal(a[12], 250);
  corridor.dispose();
});

test('both collector tips interpolate the rendered wire spans on a graded bend in either direction', () => {
  const r = parseTransitBinary(buildSampleKtrn());
  r.mode[0] = 2;
  r.points = [0, 12, 0, 10, 13, 0, 10, 15, 10];
  r.pointCountPerRoute[0] = 3;
  r.cumDist = [0, 10, 20];
  r.lengthMeters[0] = 20;
  const corridor = new TransitCorridors(r);
  corridor.update(0, 0, 300);
  const matrices = corridor.wires.instanceMatrix.array;
  assert.equal(corridor.wires.count, 4);
  for (const dir of [-1, 1]) {
    for (const side of [-1, 1]) {
      const tip = new Vector3();
      const distance = 15 + 4.4 * dir;
      const body = new Matrix4().makeRotationY(dir > 0 ? Math.PI : 0)
        .setPosition(10, 13 + (distance - 10) * 0.2, distance - 10);
      corridor.collector(0, distance, dir, side, body, tip);
      const span = dir * side === 1 ? 3 : 2;
      const local = tip.clone().applyMatrix4(new Matrix4().fromArray(matrices, span * 16).invert());
      assert(Math.abs(local.x) < 0.001 && Math.abs(local.y) < 0.001 && Math.abs(local.z) <= 0.5);
    }
  }
  corridor.dispose();
});

test('exclusive walk protects both axes and leaves clearance before traffic resumes', () => {
  const { approach } = setupQueue();
  for (let i = 0; i < 1200; i++) {
    const t = i / 20;
    const walk = laneSignal(t, approach, true);
    assert.equal(walk, t >= 48 && t < 56 ? 'green' : 'red');
    if (t >= 48) for (const axis of [0, 1]) assert.equal(getSignalState(t, axis, 0), 'red');
  }
  for (const status of ['pending', 'construction']) assert.equal(cautionLens(status, 0), -1);
  for (const status of ['service', 'cycleway', 'no public incoming lane']) {
    assert.equal(cautionLens(status, 0), 2);
    assert.equal(cautionLens(status, 0.6), -1);
  }
});

test('parallel through lanes can clear together', () => {
  const { minor, major } = crossingFixture();
  minor.laneRef.tile.points.set([100,10,4, 250,10,4, 250,10,4, 400,10,4]);
  major.laneRef.tile.points.set([100,10,0, 250,10,0, 250,10,0, 400,10,0]);
  for (const a of [minor, major]) a.laneRef.tile.endHash[0] = a.laneRef.tile.startHash[1];
  // Use distinct parity keys for the two lanes of one node.
  minor.laneRef.tile.laneIndex[0] = 1;
  minor.laneRef.tile.endHash[0] ^= 0x77073096;
  const graph = new RoadGraph();
  minor.laneRef.tile.startHash[1] = minor.laneRef.tile.endHash[0];
  for (const a of [minor, major]) {
    const tile = a.laneRef.tile;
    graph.addTile(tile);
  }
  const sim = new TrafficSimulation(graph);
  const pair = sim.getAgents().slice(0, 2);
  for (const [i, a] of pair.entries()) Object.assign(a, {
    active: true, laneRef: graph.getTileRefs(i ? 'main' : 'side')[0], distAlongLane: 140, speed: 8,
  });
  for (let i = 0; i < 24; i++) sim.step(0.05, { x: 250, y: 10, z: 0 }, 2);
  assert(pair.every(a => a.laneRef.laneIdx === 1));
});

test('red queues survive the former blanket timeout', () => {
  const q = setupQueue();
  q.lead.stuckTime = 36;
  q.lead.speed = 0;
  q.lead.distAlongLane = 146.5;
  q.tick();
  assert(q.lead.active);
});

test('terminal braking, stationary layover and departure respect mode and direction', () => {
  for (const mode of [0, 1, 2, 4, 5]) {
    const routes = parseTransitBinary(buildSampleKtrn());
    routes.mode[0] = mode;
    const sim = new PublicTransportSimulation(routes, { transit: Array(6).fill({ cruiseMs: 9 }) });
    const step = () => sim.step(0.05, { x: 400, y: 12, z: 0 }, 1);
    step();
    const a = sim.getAgents()[0];
    Object.assign(a, { dist: 455, speed: 9 });
    for (let i = 0; i < 250 && !a.terminalTime; i++) step();
    assert(a.terminalTime > 0 && a.speed === 0 && a.dir === 1);
    const d = a.dist;
    const yaw = a.currYaw;
    for (let i = 0; i < 100; i++) step();
    assert.equal(a.dist, d);
    assert.equal(a.currYaw === yaw, mode >= 4);
    for (let i = 0; i < 30; i++) step();
    assert(a.dist < d && a.dir === -1 && a.speed < 2);
  }
});

test('sagged contacts preserve rod length in both directions and supports cull', () => {
  const routes = parseTransitBinary(buildSampleKtrn());
  Object.assign(routes, {
    points: [0,12,0, 10,12,0, 20,12,0, 30,12,0],
    pointCountPerRoute: [4], cumDist: [0,10,20,30], lengthMeters: [30], mode: [2],
  });
  // One pole with an arm, and two with a cable between them.
  const poles = [0,12,5, 0,17.25,-0.65, 30,12,9, 30,17.25,-9, 30,12,-9, 30,17.25,-9];
  const c = new TransitCorridors(routes, [], undefined, new Float32Array(poles));
  c.update(15, 0, 100);
  assert.equal(c.supports.count, 5);
  for (const dir of [-1, 1]) for (const side of [-1, 1]) {
    const body = new Matrix4().makeRotationY(-dir * Math.PI / 2).setPosition(15, 12, 0);
    const tip = new Vector3();
    c.collector(0, 15, dir, side, body, tip);
    assert(tip.y < 17.07 && Math.abs(tip.z - dir * side * 0.32) < 1e-5);
    const base = new Vector3(side * 0.32, 3.32, -0.2).applyMatrix4(body);
    assert(Math.abs(tip.distanceTo(base) - Math.hypot(4.6, 1.85)) < 0.003);
  }
  c.update(1000, 0, 100);
  assert.equal(c.supports.count, 0);
  c.dispose();
});

test('blocked leaders reroute before timeout and a closed unsignalized cycle frees one slot', () => {
  const { graph, lead, tail, approach, exit, tick } = setupQueue();
  approach.tile.flags[0] = 0;
  const alternative = parseRoadGraphBinary('alternative', buildSampleKrgd());
  alternative.startHash[1] = 0;
  alternative.endHash[1] = 1234;
  graph.addTile(alternative);
  Object.assign(lead, { nextLane: exit, stuckTime: 11, speed: 0 });
  Object.assign(tail, { laneRef: exit, distAlongLane: 1, speed: 0, desiredSpeed: 0 });
  tick();
  assert.equal(lead.nextLane, graph.getTileRefs('alternative')[1]);
  const q = setupQueue();
  q.approach.tile.flags.fill(0);
  q.approach.tile.lengthMeters.fill(6);
  for (const a of [q.lead, q.tail]) Object.assign(a, {
    laneRef: a === q.lead ? q.approach : q.exit, nextLane: a === q.lead ? q.exit : q.approach,
    speed: 0, stuckTime: 36, distAlongLane: 1,
  });
  q.tick();
  assert.equal([q.lead, q.tail].filter(a => a.active).length, 1);
});

test('mapped loops continue through the seam and platform gaps stay explicit', () => {
  const bytes = readFileSync(new URL('../../public/world/traffic/transit_routes.bin', import.meta.url));
  const routes = parseTransitBinary(new Uint8Array(bytes).buffer);
  assert.equal(routes.loop.reduce((a, b) => a + b), 15);
  const platforms = tramPlatforms(routes);
  const corridor = new TransitCorridors(routes, platforms);
  const missing = [];
  for (let route = 0; route < routes.routeCount; route++) {
    if (routes.mode[route] < 4) continue;
    for (let i = 0; i < routes.stopCountPerRoute[route]; i++) {
      const d = routes.stopDists[routes.stopOffset[route] + i];
      const p = {}, dir = {};
      sampleTramPose(routes, route, d, p, dir, {});
      corridor.update(p.x, p.z, 80);
      if (!corridor.boardingSide(p.x, p.y, p.z, Math.atan2(-dir.x, -dir.z))) missing.push(route);
    }
  }
  assert.deepEqual(missing, [580]);
  corridor.dispose();

  const r = parseTransitBinary(buildSampleKtrn());
  r.loop[0] = 1;
  for (const dir of [-1, 1]) {
    const sim = new PublicTransportSimulation(r, { transit: Array(6).fill({ cruiseMs: 9 }) });
    const step = () => sim.step(0.05, { x: 250, y: 12, z: 0 }, 1);
    step();
    const a = sim.getAgents()[0];
    Object.assign(a, { dir, dist: dir > 0 ? 499.9 : 0.1, speed: 9 });
    step();
    assert.equal(a.dir, dir);
    assert.equal(a.terminalTime, 0);
    assert(Math.abs(a.dist - a.prevDist - dir * 0.45) < 1e-4);
    assert(dir > 0 ? a.dist < 1 : a.dist > 499);
  }
});

test('parked cars are halved per cell without mixing up records', () => {
  const column = (Type, values) => Type.from(values);
  const half = halveParkedTile({
    id: 't', originX: 0, originZ: 0, cellGrid: 1, vehicleCount: 5, lotCount: 0, curbCount: 5,
    cells: [{ offset: 0, count: 3 }, { offset: 3, count: 2 }],
    pos: column(Float32Array, [0, 0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4]),
    yaw: column(Float32Array, [0, 1, 2, 3, 4]), pitch: new Float32Array(5), roll: new Float32Array(5),
    kind: column(Uint8Array, [0, 1, 2, 3, 4]), colorIdx: new Uint8Array(5), flags: new Uint8Array(5),
  });
  assert.equal(half.vehicleCount, 3);
  assert.deepEqual(half.cells.map((c) => [c.offset, c.count]), [[0, 2], [2, 1]]);
  assert.deepEqual([...half.kind], [0, 2, 4]);
  assert.deepEqual([...half.pos], [0, 0, 0, 2, 2, 2, 4, 4, 4]);
});
