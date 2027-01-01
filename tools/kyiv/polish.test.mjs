import assert from 'node:assert/strict';
import test from 'node:test';
import {
  BoxGeometry, BufferAttribute, Color, Group, Mesh, MeshStandardMaterial, PerspectiveCamera, Vector3, Vector4,
} from 'three';
import { chooseTreeLod, treeFits, includeGround } from '../../src/render/VegetationLod.ts';
import { ENVIRONMENT_QUALITY_PRESETS } from '../../src/world/environment/EnvironmentTypes.ts';
import { EnvironmentStreamer } from '../../src/world/environment/EnvironmentStreamer.ts';
import { SeasonBlend } from '../../src/render/SeasonBlend.ts';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { lampWarmth } from '../../src/render/StreetLighting.ts';
import { createStreetGrade } from '../../src/world/environment/StreetGrade.ts';

// Mirror Vite raw imports for GLSL and the signal audit.
const rawImports = registerHooks({
  load(url, context, nextLoad) {
    if (!/\.(vert|frag|csv)\?raw$/.test(url)) return nextLoad(url, context);
    const text = readFileSync(new URL(url), 'utf8');
    return { format: 'module', shortCircuit: true, source: `export default ${JSON.stringify(text)}` };
  },
});
const { EnvironmentLighting } = await import('../../src/render/EnvironmentLighting.ts');
const { StreetPropRenderer } = await import('../../src/render/StreetPropRenderer.ts');
const { VegetationRenderer } = await import('../../src/render/VegetationRenderer.ts');
const { PublicTransportRenderer } = await import('../../src/render/PublicTransportRenderer.ts');
const { bindGlbMaterials } = await import('../../src/render/materialBinder.ts');
rawImports.deregister();

test('season changes start from the displayed mix and converge to an exact endpoint', () => {
  const weights = new Vector4();
  const blend = new SeasonBlend(weights, 'summer');
  blend.set('autumn', true);
  blend.advance(0.75);
  assert.deepEqual(weights.toArray(), [0, 0.5, 0.5, 0]);
  blend.set('winter', true);
  blend.advance(0);
  assert.deepEqual(weights.toArray(), [0, 0.5, 0.5, 0]);
  blend.advance(0.75);
  assert.deepEqual(weights.toArray(), [0, 0.25, 0.25, 0.5]);
  assert.equal(blend.hideFlowers, false);
  blend.advance(2);
  assert.equal(blend.hideFlowers, true);
  blend.set('spring', true);
  blend.advance(0.1);
  assert.equal(blend.hideFlowers, false);
  blend.set('spring', false);
  assert.deepEqual(weights.toArray(), [1, 0, 0, 0]);
});

test('stationary lamps track dusk and dawn without rebuilding the instance buffer', () => {
  const uniforms = {
    night: { value: 0.1 }, lightCount: { value: 0 },
    lantern: { value: [new Vector4()] }, flare: { value: [new Vector4()] },
  };
  const lights = new EnvironmentLighting(uniforms, {
    props: [{ isLamp: true, lightHeight: 6, lightWarmth: 0.7 }],
  }, () => false);
  lights.addTile({
    id: 'lamp', propKind: [0], propScale: [1], propYaw: [0], propPos: [1, 2, 3],
    cells: [{ centerX: 0, centerZ: 0, propOffset: 0, propCount: 1 }],
  });
  lights.update(0, 0);
  const pool = lights.group.children[0];
  const version = pool.instanceMatrix.version;
  assert.equal(uniforms.lightCount.value, 1);
  for (const amount of [0.6, 1, 0.4]) {
    uniforms.night.value = amount;
    lights.update(0, 0);
    assert.equal(uniforms.flare.value[0].w, amount * 1.35);
    assert.equal(pool.instanceMatrix.version, version);
  }
  uniforms.night.value = 0;
  lights.update(0, 0);
  assert.equal(uniforms.lightCount.value, 0);
  assert.equal(pool.visible, false);
  lights.dispose();
});

test('fixture temperature varies continuously from Podil to cooler avenues', () => {
  const fixture = 0.7;
  assert.ok(lampWarmth(-520, -2140, fixture) > fixture);
  assert.ok(lampWarmth(-200, -5800, fixture) < fixture);
  assert.ok(lampWarmth(7400, 4700, fixture) < lampWarmth(-1100, 6400, fixture));
  for (let x = -3000; x < 8000; x += 10) {
    for (const warmth of [0, 0.25, 0.7, 1]) {
      const value = lampWarmth(x, -2140, warmth);
      assert.ok(value >= 0 && value <= 1);
      assert.ok(Math.abs(value - lampWarmth(x + 1, -2140, warmth)) < 0.002);
    }
  }
});

test('single-arm light follows rotated fixture and pool resets on flat ground', () => {
  const uniforms = {
    night: { value: 1 }, lightCount: { value: 0 },
    lantern: { value: [new Vector4(), new Vector4()] },
    flare: { value: [new Vector4(), new Vector4()] },
  };
  const lights = new EnvironmentLighting(uniforms, {
    props: [{ id: 'lamp_avenue_single', isLamp: true, lightHeight: 9.3, lightWarmth: 0.25 }],
  }, (x, y, z, normal) => {
    if (x !== 0) return false;
    normal.set(0.1, Math.sqrt(0.99), 0);
    return true;
  });
  lights.addTile({
    id: 'avenue', propKind: [0, 0], propScale: [1, 1], propYaw: [Math.PI / 2, 0],
    propPos: [0, 2, 0, 30, 2, 0],
    cells: [{ centerX: 0, centerZ: 0, propOffset: 0, propCount: 2 }],
  });
  lights.update(0, 0);
  const [head] = uniforms.lantern.value;
  assert.equal(head.x, -2.45);
  assert.equal(head.y, 11.3);
  assert.equal(head.w, 1 / (26 * 26));
  const matrices = lights.group.children[0].instanceMatrix.array;
  assert.ok(matrices[13] > 2.38);
  assert.equal(matrices[20], 0);
  lights.removeTile('avenue');
  lights.update(0, 0);
  assert.equal(uniforms.lightCount.value, 0);
  lights.dispose();
});

test('crossing keeps its yaw on terrain and ignores steep or non-terrain hits', () => {
  let tag = 'terrain';
  let slope = 0.1;
  const grade = createStreetGrade({
    raycastInto(origin, down, reach, hit) {
      assert.equal(origin.y, 0.65);
      hit.surfaceTag = tag;
      hit.normal = { x: slope, y: Math.sqrt(1 - slope * slope), z: 0 };
      return true;
    },
  });
  const renderer = new StreetPropRenderer({
    catalog: { props: [{ id: 'zebra_crossing', category: 'traffic', cullDist: 260, isLamp: false }] },
    geometries: [new BoxGeometry()], dispose() {},
  }, {}, 'high', grade);
  const tile = {
    id: 'crossing', propKind: [0], propScale: [1], propYaw: [Math.PI / 2],
    propPos: [0, 0.2, -10], propColorVar: [100],
    cells: [{ centerX: 0, centerZ: 0, propOffset: 0, propCount: 1 }],
  };
  const camera = new PerspectiveCamera();
  for (const [surface, incline, expected] of [['terrain', 0.1, 0.1], ['terrain', 0.6, 0], ['prop', 0.1, 0]]) {
    tag = surface;
    slope = incline;
    renderer.addTile(tile);
    renderer.update(camera, null, 0);
    const mesh = renderer.group.children[0];
    assert.deepEqual(mesh.instanceMatrix.updateRanges, [{ start: 0, count: 16 }]);
    assert.deepEqual(mesh.geometry.getAttribute('aInstMeta').updateRanges, [{ start: 0, count: 4 }]);
    mesh.instanceMatrix.clearUpdateRanges();
    mesh.geometry.getAttribute('aInstMeta').clearUpdateRanges();
    const matrix = mesh.instanceMatrix.array;
    assert.ok(Math.abs(matrix[4] - expected) < 1e-6);
    assert.equal(matrix[2], -1);
  }
  renderer.removeTile(tile.id);
  renderer.addTile({ ...tile, id: 'center' });
  renderer.update(camera, null, 0);
  assert.ok(Math.abs(renderer.group.children[0].instanceMatrix.array[13] - 0.30) < 1e-6);
  renderer.dispose();
});

test('LOD changes stagger across tree seeds and resist camera jitter on every preset', () => {
  for (const p of Object.values(ENVIRONMENT_QUALITY_PRESETS)) {
    assert(p.treeLod2Dist < p.treeLod3Dist && p.treeLod3Dist < p.maxTreeDist);
    for (const [i, d] of [p.treeLod0Dist, p.treeLod1Dist, p.treeLod2Dist].entries()) {
      assert.equal(chooseTreeLod(d ** 2, 255, 0, p), i);
      assert.equal(chooseTreeLod(d ** 2, 255, 255, p), i + 1);
      assert.equal(chooseTreeLod((d * 1.02) ** 2, i, 128, p), i);
      assert.equal(chooseTreeLod((d * 0.98) ** 2, i + 1, 128, p), i + 1);
      assert.equal(chooseTreeLod((d * 1.1) ** 2, i, 128, p), i + 1);
    }
  }
});

test('collapsed tree meshes keep young variant height and spread', () => {
  const variants = Array.from({ length: 5 }, (_, i) => {
    const size = i === 3 ? 0.5 : 1;
    return Array.from({ length: 4 }, () => new BoxGeometry(size * 5, size * 12, size * 4));
  });
  const fits = treeFits(variants);
  assert.deepEqual(fits[3][3], { variant: 0, width: 0.5, height: 0.5 });
  assert.deepEqual(fits[3][0], { variant: 3, width: 1, height: 1 });
});

test('ground sampling follows preset fractions and retains lower quality selections', () => {
  const counts = [0, 0, 0];
  for (let i = 0; i < 10000; i++) {
    const selected = [0.35, 0.65, 1].map(d => includeGround(i, i % 256, d));
    if (selected[0]) assert(selected[1]);
    selected.forEach((show, j) => { if (show) counts[j]++; });
  }
  assert(Math.abs(counts[0] - 3500) < 100 && Math.abs(counts[1] - 6500) < 100);
  assert.equal(counts[2], 10000);
});

test('quality changes refresh distant vegetation while stationary', async () => {
  const streamer = new EnvironmentStreamer([
    { id: 'far', minX: 2500, maxX: 4600, minZ: 0, maxZ: 2100 },
  ], { fetchTile: async t => t, onTileLoaded() {}, onTileUnloaded() {} });
  const position = {x: 0, y: 0, z: 0};
  for (const [radius, expected] of [[1400, 0], [2600, 1], [1400, 0]]) {
    streamer.setCanopyRange(radius);
    streamer.update(position, 0, 0);
    await Promise.resolve();
    assert.equal(streamer.residentCount, expected);
  }
  streamer.dispose();
});

test('clusters fade individually inside one cell and only active buffer prefixes upload', () => {
  const renderer = new VegetationRenderer({
    catalog: { species: [], ground: [] }, treeGeometries: [], groundGeometries: [], dispose() {},
  }, { uSeason: { value: new Vector4() } });
  renderer.addTile({
    id: 'forest', treeCount: 0,
    cells: [{ centerX: 0, centerZ: -480, treeCount: 0, groundCount: 0, clusterCount: 3, clusterOffset: 0 }],
    clusterPos: [0, 0, -410, 0, 0, -480, 0, 0, -565], clusterRadius: [30, 30, 30],
    clusterHeight: [12, 12, 12], clusterType: [0, 0, 0], clusterColorVar: [20, 50, 60],
  });
  const camera = new PerspectiveCamera(65, 1, 0.1, 3000);
  renderer.update(camera);
  const pool = renderer.group.children[0];
  assert.equal(pool.count, 2);
  assert(pool.instanceMatrix.array[0] > 0 && pool.instanceMatrix.array[0] < pool.instanceMatrix.array[16]);
  assert.deepEqual(pool.instanceMatrix.updateRanges, [{ start: 0, count: 32 }]);
  assert.deepEqual(pool.geometry.getAttribute('aInstMeta').updateRanges, [{ start: 0, count: 8 }]);
  camera.position.z = 30;
  renderer.update(camera);
  assert.equal(pool.count, 3);
  assert.deepEqual(pool.instanceMatrix.updateRanges, [{ start: 0, count: 48 }]);
  renderer.removeTile('forest');
  renderer.update(camera);
  assert.equal(pool.visible, false);
  renderer.dispose();
});

test('audited poles ignore nearby lanes while streamed signals rebind with a static camera', () => {
  const props = Array.from({ length: 6 }, (_, i) => ({
    id: 'prop' + i, category: 'traffic', cullDist: 260, isLamp: false,
  }));
  const renderer = new StreetPropRenderer({
    catalog: { props }, geometries: props.map(() => new BoxGeometry()), dispose() {},
  }, {}, 'high');
  const camera = new PerspectiveCamera();
  camera.position.set(400, 0, -240);
  camera.updateMatrixWorld();
  renderer.addTile({
    id: 'test', propKind: [5, 5], propScale: [1, 1], propYaw: [0, 0],
    propPos: [400.74, 0, -253.95, 400, 0, -260], propColorVar: [100, 100],
    cells: [{ centerX: 400, centerZ: -250, propOffset: 0, propCount: 2 }],
  });
  const graph = {
    signalRevision: 0,
    matchSignal(x) {
      assert.equal(x, 400);
      if (this.signalRevision !== 1) return null;
      return { yaw: 0, ref: { laneIdx: 0, tile: { flags: [0], endHash: [0], laneIndex: [0] } } };
    },
  };
  const meta = renderer.group.children[5].geometry.getAttribute('aInstMeta');
  renderer.update(camera, graph, 0);
  assert.deepEqual([meta.getZ(0), meta.getZ(1)], [2, -1]);
  graph.signalRevision++;
  renderer.update(camera, graph, 0.6);
  assert.deepEqual([meta.getZ(0), meta.getZ(1)], [-1, 3]);
  renderer.update(camera, graph, 50);
  assert.deepEqual([meta.getZ(1), meta.getW(1)], [1, 1]);
  graph.signalRevision++;
  renderer.update(camera, graph, 50);
  assert.deepEqual([meta.getZ(1), meta.getW(1)], [-1, -1]);
  renderer.dispose();
});

test('both transit LODs feed independent section directions to the articulation shader', () => {
  const routes = {
    routeCount: 1, pointOffset: [0], pointCountPerRoute: [3], mode: [5], loop: [0],
    minX: [0], minZ: [0], maxX: [30], maxZ: [30], lengthMeters: [60],
    points: [0,0,0, 30,0,0, 30,3,30], cumDist: [0,30,60],
  };
  const transit = Array.from({ length: 6 }, (_, i) => ({ id: 't' + i, length: 20 }));
  const geom = new BoxGeometry();
  geom.setAttribute('_veh', new BufferAttribute(new Float32Array(geom.attributes.position.count * 2), 2));
  const lib = { catalog: { transit }, lod0: transit.map(() => geom), lod1: transit.map(() => geom), dispose() {} };
  const original = globalThis.document;
  let renderer;
  try {
    globalThis.document = { createElement: () => ({ getContext: () => null }) };
    renderer = new PublicTransportRenderer(lib, routes, [], undefined, {});
  } finally {
    if (original === undefined) delete globalThis.document;
    else globalThis.document = original;
  }
  const camera = new PerspectiveCamera();
  for (const mode of [1, 5]) for (const lod of [0, 1]) {
    camera.position.z = lod * 200;
    const agent = { active: true, mode, routeIdx: 0, routeNumber: 1, dist: 30, prevDist: 30, dir: 1 };
    renderer.update({
      getAgents: () => [agent], getAlpha: () => 1,
      interpolatePose: () => ({ yaw: 0, pitch: 0 }),
    }, camera, 0);
    const mesh = renderer.group.getObjectByName('transit_t' + mode + '_lod' + lod);
    assert.equal(mesh.count, 1);
    const front = new Vector3().fromBufferAttribute(mesh.geometry.getAttribute('aLeftContact'), 0);
    const rear = new Vector3().fromBufferAttribute(mesh.geometry.getAttribute('aRightContact'), 0);
    assert(Math.abs(front.length() - 1) < 1e-6 && Math.abs(rear.length() - 1) < 1e-6);
    assert(front.dot(rear) < 0.3 && front.y < 0);
  }
  renderer.dispose();
  geom.dispose();
});

test('landmark material slots share one draw and keep their colors, other meshes stay apart', () => {
  const slot = (color, landmark) => {
    const geometry = new BoxGeometry();
    if (landmark) geometry.setAttribute('_facade', new BufferAttribute(new Float32Array(24 * 4), 4));
    return new Mesh(geometry, new MeshStandardMaterial({ name: 'landmark_paint_test', color }));
  };
  const root = new Group().add(slot(0xff0000, true), slot(0x0000ff, true), slot(0x00ff00, false));
  const materials = bindGlbMaterials(root, {});
  assert.equal(root.children.length, 2);
  assert.equal(materials.length, 2);
  const joined = root.children[0].geometry;
  assert.equal(joined.getAttribute('position').count, 48);
  assert.equal(joined.index.count, 72);
  assert.deepEqual([...joined.getAttribute('color').array.slice(0, 3)].map(Math.round), [1, 0, 0]);
  assert.deepEqual([...joined.getAttribute('color').array.slice(72, 75)].map(Math.round), [0, 0, 1]);
});

test('center lawns and water get their own colors and ground layers keep a depth order', () => {
  const slots = ['game_terrain', 'terrain', 'game_park', 'park', 'game_water', 'game_road'];
  const root = new Group().add(...slots.map((name) =>
    new Mesh(new BoxGeometry(), new MeshStandardMaterial({ name, color: new Color(0.8, 0.8, 0.8) }))));
  const materials = bindGlbMaterials(root, {});
  assert.deepEqual(materials.map((m) => m.polygonOffset ? m.polygonOffsetUnits : 0), [8, 8, 4, 4, 0, 0]);
  const color = (i) => [...root.children[i].geometry.getAttribute('color').array.slice(0, 3)];
  const [parkR, parkG, parkB] = color(2);
  assert(parkG > parkR && parkG > parkB, 'lawns are green');
  const [waterR, , waterB] = color(4);
  assert(waterB > waterR, 'water is blue');
});

test('cars parked behind Khreshchatyk 25 and 27 stand level on the forecourt, the drive and the yard', () => {
  const raw = readFileSync(new URL('../../public/world/environment/parked_center.bin', import.meta.url));
  const first = 32 + 8 * raw.readUInt16LE(6) ** 2;
  const levels = { forecourt: [], drive: [], yard: [] };
  for (let at = first; at < raw.length; at += 20) {
    // Along the facade of number 25 (u) and from it towards the street (w).
    const [x, z] = [raw.readFloatLE(at) + 154.8, raw.readFloatLE(at + 8) - 24.5];
    const [u, w] = [(x * -12.2 + z * 55) / 56.337, (x * -55 - z * 12.2) / 56.337];
    const place = u > -12 && u < 68 && w > 0 && w < 9.5 ? 'forecourt' : u > -45 && u < 68 && w > 33 && w < 42 ? 'drive' : u > 112 && u < 123 && w > 43 && w < 57 ? 'yard' : null;
    if (!place) continue;
    assert.ok(Math.abs(raw.readInt8(at + 14)) <= 2 && Math.abs(raw.readInt8(at + 15)) <= 2, `tilted at ${u}, ${w}`);
    levels[place].push(raw.readFloatLE(at + 4));
  }
  for (const [place, height] of [['forecourt', 82.0], ['drive', 72.6], ['yard', 60.1]]) {
    assert.ok(levels[place].length > (place === 'yard' ? 2 : 4), place);
    for (const y of levels[place]) assert.ok(Math.abs(y - height) < 0.1, `${place} ${y}`);
  }
});

test('trolleybus poles and street furniture stand beside every lane', () => {
  const traffic = new URL('../../public/world/traffic/', import.meta.url);
  const read = (name) => readFileSync(new URL(name, traffic));
  const raw = read('trolley_poles.bin');
  const poles = new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
  const cells = new Map();
  for (let i = 0; i < poles.length; i += 6) {
    const height = poles[i + 4] - poles[i + 1];
    assert.ok(height > 3 && height < 8, `pole of ${height} m`);
    const key = `${Math.floor(poles[i] / 10)},${Math.floor(poles[i + 2] / 10)}`;
    cells.set(key, [...(cells.get(key) ?? []), i]);
  }
  assert.ok(poles.length / 6 > 5000);
  const posts = [...poles];
  const environment = new URL('../environment/', traffic);
  for (const { id } of JSON.parse(readFileSync(new URL('props_manifest.json', environment))).tiles) {
    const raw = readFileSync(new URL(`props_${id}.bin`, environment));
    for (let k = 0, at = 32 + 8 * raw.readUInt16LE(6) ** 2; k < raw.readUInt32LE(16); k++, at += 16) {
      if (raw[at + 12] === 12) continue; // zebra
      const [x, z] = [raw.readFloatLE(at), raw.readFloatLE(at + 8)];
      const key = `${Math.floor(x / 10)},${Math.floor(z / 10)}`;
      cells.set(key, [...(cells.get(key) ?? []), posts.length]);
      posts.push(x, 0, z, 0, 0, 0);
    }
  }
  const blocked = new Set();
  for (const { id } of JSON.parse(read('manifest.json')).tiles) {
    const road = read(`road_${id}.bin`);
    const count = road.readUInt32LE(16);
    for (let k = 0; k < count; k++) {
      const first = 32 + 28 * count + 12 * road.readUInt32LE(32 + 28 * k + 8);
      for (let n = 1; n < road.readUInt16LE(32 + 28 * k + 12); n++) {
        const [ax, az, bx, bz] = [first + 12 * n - 12, first + 12 * n - 4, first + 12 * n, first + 12 * n + 8].map((o) => road.readFloatLE(o));
        const length = Math.hypot(bx - ax, bz - az) || 1;
        for (let d = 0; d <= length; d += 2) {
          const [x, z] = [ax + (bx - ax) * d / length, az + (bz - az) * d / length];
          for (const u of [-1.4, 1.4]) for (const v of [-1.4, 1.4]) {
            for (const i of cells.get(`${Math.floor((x + u) / 10)},${Math.floor((z + v) / 10)}`) ?? []) {
              if (Math.hypot(posts[i] - x, posts[i + 2] - z) < 1) blocked.add(i);
            }
          }
        }
      }
    }
  }
  assert.deepEqual([...blocked].map((i) => [posts[i], posts[i + 2]]), []);
});
