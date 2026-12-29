import test from 'node:test';
import assert from 'node:assert/strict';

import {
  ENVIRONMENT_QUALITY_PRESETS,
  KRGD_MAGIC,
  KRGD_VERSION,
} from '../../src/world/environment/EnvironmentTypes.ts';
import {
  RoadGraph,
  parseRoadGraphBinary,
} from '../../src/world/traffic/RoadGraph.ts';
import {
  PEDESTRIAN_FIXED_DT,
  PEDESTRIAN_MAX_AGENTS,
  PEDESTRIAN_MAX_SPEED,
  PEDESTRIAN_MIN_SPEED,
  PEDESTRIAN_PLAZA_ZONES,
  PLAYER_DODGE_MAX_OFFSET,
  PLAYER_DODGE_RADIUS,
  PedestrianSimulation,
  SIDEWALK_CURB_OFFSET,
  sidewalkOffsetForRoadClass,
} from '../../src/world/pedestrians/PedestrianSimulation.ts';

function buildTestRoadTile(id, lanes) {
  const pointCount = lanes.reduce((sum, lane) => sum + lane.points.length, 0);
  const laneBase = 32;
  const ptBase = laneBase + lanes.length * 28;
  const buf = new ArrayBuffer(ptBase + pointCount * 12);
  const view = new DataView(buf);

  view.setUint32(0, KRGD_MAGIC, true);
  view.setUint16(4, KRGD_VERSION, true);
  view.setInt32(8, 0, true);
  view.setInt32(12, 0, true);
  view.setUint32(16, lanes.length, true);
  view.setUint32(20, pointCount, true);
  view.setUint32(24, 0, true);

  let ptOffset = 0;
  for (let i = 0; i < lanes.length; i += 1) {
    const lane = lanes[i];
    const lo = laneBase + i * 28;
    const pts = lane.points;
    const mid = pts[Math.floor(pts.length / 2)];

    view.setUint32(lo, lane.startHash ?? (i * 2 + 1), true);
    view.setUint32(lo + 4, lane.endHash ?? (i * 2 + 2), true);
    view.setUint32(lo + 8, ptOffset, true);
    view.setUint16(lo + 12, pts.length, true);
    view.setUint16(lo + 14, 0, true); // recomputed from points
    view.setUint8(lo + 16, lane.roadClass ?? 1);
    view.setUint8(lo + 17, 50);
    view.setUint8(lo + 18, 0);
    view.setUint8(lo + 19, 0);
    view.setFloat32(lo + 20, mid[0], true);
    view.setFloat32(lo + 24, mid[2], true);

    for (let k = 0; k < pts.length; k += 1) {
      const po = ptBase + (ptOffset + k) * 12;
      view.setFloat32(po, pts[k][0], true);
      view.setFloat32(po + 4, pts[k][1], true);
      view.setFloat32(po + 8, pts[k][2], true);
    }
    ptOffset += pts.length;
  }

  return parseRoadGraphBinary(id, buf);
}

test('quality presets expose expected pedestrian count and distance limits', () => {
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.low.pedestrianMaxCount, 80);
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.medium.pedestrianMaxCount, 150);
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.high.pedestrianMaxCount, 220);
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.ultra.pedestrianMaxCount, 300);

  assert.equal(ENVIRONMENT_QUALITY_PRESETS.low.pedestrianMaxDist, 180);
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.medium.pedestrianMaxDist, 240);
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.high.pedestrianMaxDist, 300);
  assert.equal(ENVIRONMENT_QUALITY_PRESETS.ultra.pedestrianMaxDist, 360);
});

test('spawns sidewalk pedestrians offset laterally from road lanes with 1.2-1.7 m/s speed', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('center_test', [
      {
        roadClass: 1,
        points: [
          [0, 10, -80],
          [0, 10, 0],
          [0, 10, 80],
        ],
      },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 10 });
  const playerPos = { x: 0, y: 10, z: 0 };

  for (let i = 0; i < 40; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, playerPos);
  }

  const active = sim.getAgents().filter((a) => a.active);
  assert.ok(active.length > 0, 'should spawn sidewalk pedestrians');
  assert.ok(active.length <= ENVIRONMENT_QUALITY_PRESETS.low.pedestrianMaxCount);

  const expectedOffset = sidewalkOffsetForRoadClass(1);
  assert.ok(expectedOffset >= 3.0 + SIDEWALK_CURB_OFFSET);
  for (const ped of active) {
    assert.equal(ped.kind, 'sidewalk');
    assert.ok(
      ped.speed >= PEDESTRIAN_MIN_SPEED && ped.speed <= PEDESTRIAN_MAX_SPEED,
      `speed ${ped.speed} out of range`,
    );
    assert.ok(
      Math.abs(Math.abs(ped.currPos.x) - expectedOffset) < 0.05,
      `expected lateral offset ~${expectedOffset}, got ${ped.currPos.x}`,
    );
    assert.equal(ped.currPos.y, 10);
  }
});

test('reverses cleanly at dead ends without despawning', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('dead_end_tile', [
      {
        startHash: 100,
        endHash: 200,
        roadClass: 2,
        points: [
          [0, 5, 0],
          [0, 5, 16],
        ],
      },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  const playerPos = { x: 25, y: 5, z: 8 };

  for (let i = 0; i < 10; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, playerPos, 1);
  }

  const ped = sim.getAgents().find((a) => a.active);
  assert.ok(ped, 'pedestrian should be spawned');
  const initialDir = ped.direction;
  let reversed = false;

  // At >=1.2 m/s, 16 m lane takes <= 13.4 s (268 ticks at 20 Hz).
  for (let i = 0; i < 340; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, playerPos, 1);
    assert.ok(ped.active, 'pedestrian should not despawn at dead end');
    assert.ok(ped.distAlongLane >= 0 && ped.distAlongLane <= 16.01);
    if (ped.direction !== initialDir) {
      reversed = true;
      break;
    }
  }

  assert.ok(reversed, 'pedestrian should reverse direction at dead end');
});

test('gently steps aside when player lands within 3.5 m', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('dodge_tile', [
      {
        roadClass: 1,
        points: [
          [0, 0, -40],
          [0, 0, 40],
        ],
      },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  sim.step(PEDESTRIAN_FIXED_DT, { x: 0, y: 0, z: 0 }, 1);
  const ped = sim.getAgents().find((a) => a.active);
  assert.ok(ped, 'pedestrian should spawn');

  const baseLateral = ped.lateralOffset;
  const nearPlayer = { x: ped.currPos.x, y: ped.currPos.y, z: ped.currPos.z };
  assert.ok(PLAYER_DODGE_RADIUS === 3.5);

  for (let i = 0; i < 12; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, nearPlayer, 1);
  }

  assert.ok(
    Math.abs(ped.dodgeOffset) > 0.25 && Math.abs(ped.dodgeOffset) <= PLAYER_DODGE_MAX_OFFSET + 0.05,
    `expected dodge offset, got ${ped.dodgeOffset}`,
  );
  assert.equal(ped.lateralOffset, baseLateral);

  // Move player far away and verify pedestrian smoothly returns.
  const farPlayer = { x: ped.currPos.x + 25, y: 0, z: ped.currPos.z };
  for (let i = 0; i < 30; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, farPlayer, 1);
  }
  assert.ok(Math.abs(ped.dodgeOffset) < 0.05, `expected dodge to settle near 0, got ${ped.dodgeOffset}`);
});

test('spawns concentrated plaza strollers on Maidan and Kontraktova Square', () => {
  const graph = new RoadGraph();
  const sim = new PedestrianSimulation(graph, 'ultra', {
    groundHeightFn: () => 22,
  });

  const maidan = PEDESTRIAN_PLAZA_ZONES.find((z) => z.id === 'maidan_nezalezhnosti');
  const kontraktova = PEDESTRIAN_PLAZA_ZONES.find((z) => z.id === 'kontraktova_ploshcha');
  assert.ok(maidan, 'Maidan plaza zone missing');
  assert.ok(kontraktova, 'Kontraktova plaza zone missing');

  for (let i = 0; i < 40; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: maidan.x, y: 22, z: maidan.z });
  }
  const maidanPeds = sim.getAgents().filter((a) => a.active && a.kind === 'plaza');
  assert.ok(maidanPeds.length >= 20, `expected concentrated Maidan crowd, got ${maidanPeds.length}`);
  for (const p of maidanPeds) {
    const d = Math.hypot(p.currPos.x - maidan.x, p.currPos.z - maidan.z);
    assert.ok(d <= maidan.radius + 5, `Maidan stroller drifted too far: ${d}`);
    assert.equal(p.currPos.y, 22);
  }

  for (let i = 0; i < 40; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: kontraktova.x, y: 22, z: kontraktova.z });
  }
  const kontraktovaPeds = sim.getAgents().filter((a) => a.active && a.kind === 'plaza');
  assert.ok(
    kontraktovaPeds.length >= 20,
    `expected concentrated Kontraktova crowd, got ${kontraktovaPeds.length}`,
  );
  assert.ok(sim.getActiveCount() <= PEDESTRIAN_MAX_AGENTS);
});
