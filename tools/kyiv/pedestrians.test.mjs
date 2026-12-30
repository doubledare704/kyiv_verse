import test from 'node:test';
import { readFileSync } from 'node:fs';
import { TrafficSimulation } from '../../src/world/traffic/TrafficSimulation.ts';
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
  PED_MIN_SEPARATION,
  PLAYER_DODGE_MAX_OFFSET,
  PLAYER_DODGE_RADIUS,
  PedestrianSimulation,
  SIDEWALK_CURB_OFFSET,
  roadwayClearanceForRoadClass,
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
  assert.ok(expectedOffset >= 2.5 + SIDEWALK_CURB_OFFSET);
  const clearance = roadwayClearanceForRoadClass(1);
  // Lane points run north-to-south (0,10,-80) -> (0,10,80), so dir = (0, 0, +1).
  // Right-hand curb axis = (-dirZ, dirX) = (-1, 0), so all sidewalk pedestrians stay outside -clearance.
  for (const ped of active) {
    assert.equal(ped.kind, 'sidewalk');
    assert.equal(ped.sidewalkSide, 1);
    assert.ok(
      ped.speed >= PEDESTRIAN_MIN_SPEED && ped.speed <= PEDESTRIAN_MAX_SPEED,
      `speed ${ped.speed} out of range`,
    );
    assert.ok(
      ped.currPos.x <= -clearance && ped.currPos.x >= -(expectedOffset + 2.5),
      `expected right-curb offset in [${-(expectedOffset + 2.5)}, ${-clearance}], got ${ped.currPos.x}`,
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

test('never walks on oncoming or inner lanes of a 4-lane road', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('four_lane_tile', [
      { roadClass: 1, points: [[-1.75, 0, -80], [-1.75, 0, 80]] },
      { roadClass: 1, points: [[-5.0, 0, -80], [-5.0, 0, 80]] },
      { roadClass: 1, points: [[1.75, 0, 80], [1.75, 0, -80]] },
      { roadClass: 1, points: [[5.0, 0, 80], [5.0, 0, -80]] },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 5 });
  const playerPos = { x: 0, y: 0, z: 0 };

  for (let i = 0; i < 80; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, playerPos);
    for (const ped of sim.getAgents()) {
      if (!ped.active) continue;
      assert.ok(
        Math.abs(ped.currPos.x) > 5.0 + 2.5,
        `pedestrian walked inside 4-lane roadway at x=${ped.currPos.x}`,
      );
    }
  }
  assert.ok(sim.getActiveCount() > 0, 'should spawn pedestrians on outer sidewalks');
});

test('turns around at cross-street intersection instead of stepping onto asphalt', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('cross_street_tile', [
      { startHash: 1, endHash: 2, roadClass: 2, points: [[1.75, 0, -60], [1.75, 0, 60]] },
      { startHash: 3, endHash: 4, roadClass: 2, points: [[-60, 0, 0], [60, 0, 0]] },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 5 });
  const playerPos = { x: 0, y: 0, z: 25 };

  for (let i = 0; i < 200; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, playerPos);
    for (const ped of sim.getAgents()) {
      if (!ped.active) continue;
      if (Math.abs(ped.currPos.x) < 40) {
        assert.ok(
          Math.abs(ped.currPos.z) >= 2.5,
          `pedestrian entered cross-street roadway at (${ped.currPos.x}, ${ped.currPos.z})`,
        );
      }
    }
  }
  assert.ok(sim.getActiveCount() > 0, 'should keep pedestrians active on sidewalks');
});

test('player dodge never pushes a sidewalk pedestrian onto the roadway', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('dodge_curb_tile', [
      { roadClass: 2, points: [[0, 0, -40], [0, 0, 40]] },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  sim.step(PEDESTRIAN_FIXED_DT, { x: 0, y: 0, z: 0 }, 1);
  const ped = sim.getAgents().find((a) => a.active);
  assert.ok(ped, 'pedestrian should spawn');

  // Lane points run +Z, so right-hand curb is -X. Place player on outer (building) side (-X).
  const outerPlayer = { x: ped.currPos.x - 1.5, y: ped.currPos.y, z: ped.currPos.z };
  const clearance = roadwayClearanceForRoadClass(2);

  for (let i = 0; i < 20; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, outerPlayer, 1);
    assert.ok(ped.dodgeOffset >= 0, `expected non-negative away-from-road dodge, got ${ped.dodgeOffset}`);
    assert.ok(
      Math.abs(ped.currPos.x) >= clearance,
      `pedestrian pushed into roadway clearance: x=${ped.currPos.x}`,
    );
  }
});

test('plaza strollers never spawn on or cross a bisecting road', () => {
  const maidan = PEDESTRIAN_PLAZA_ZONES.find((z) => z.id === 'maidan_nezalezhnosti');
  assert.ok(maidan, 'Maidan plaza zone missing');

  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('maidan_road_tile', [
      {
        roadClass: 1,
        points: [
          [maidan.x - 80, 22, maidan.z],
          [maidan.x + 80, 22, maidan.z],
        ],
      },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'ultra', {
    groundHeightFn: () => 22,
  });
  const clearance = roadwayClearanceForRoadClass(1);

  for (let i = 0; i < 100; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: maidan.x, y: 22, z: maidan.z });
    for (const ped of sim.getAgents()) {
      if (!ped.active || ped.kind !== 'plaza') continue;
      assert.ok(
        Math.abs(ped.currPos.z - maidan.z) >= clearance,
        `plaza stroller entered bisecting road at z=${ped.currPos.z} (road z=${maidan.z})`,
      );
    }
  }
  const plazaPeds = sim.getAgents().filter((a) => a.active && a.kind === 'plaza');
  assert.ok(plazaPeds.length >= 15, `expected Maidan strollers away from road, got ${plazaPeds.length}`);
});

test('oncoming sidewalk pedestrians avoid each other and never overlap', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('oncoming_tile', [
      { roadClass: 2, points: [[0, 0, -40], [0, 0, 40]] },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  sim.step(PEDESTRIAN_FIXED_DT, { x: 20, y: 0, z: 0 }, 2);
  // Step once more if needed so both slots are active
  for (let i = 0; i < 6 && sim.getActiveCount() < 2; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: 20, y: 0, z: 0 }, 2);
  }
  const active = sim.getAgents().filter((a) => a.active);
  assert.equal(active.length, 2, 'should have 2 active sidewalk pedestrians');

  const [a, b] = active;
  const base = sidewalkOffsetForRoadClass(2);
  a.direction = 1;
  a.distAlongLane = 32;
  a.speed = 1.5;
  a.lateralOffset = base;
  a.laneJitter = 0;
  a.dodgeOffset = 0;
  a.pedAvoidOffset = 0;
  a.currPos.x = -base;
  a.currPos.z = -8;
  a.prevPos.x = a.currPos.x;
  a.prevPos.z = a.currPos.z;

  b.direction = -1;
  b.distAlongLane = 48;
  b.speed = 1.5;
  b.lateralOffset = base;
  b.laneJitter = 0;
  b.dodgeOffset = 0;
  b.pedAvoidOffset = 0;
  b.currPos.x = -base;
  b.currPos.z = 8;
  b.prevPos.x = b.currPos.x;
  b.prevPos.z = b.currPos.z;

  const clearance = roadwayClearanceForRoadClass(2);
  for (let i = 0; i < 160; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: 25, y: 0, z: 0 }, 2);
    const dist = Math.hypot(a.currPos.x - b.currPos.x, a.currPos.z - b.currPos.z);
    assert.ok(
      dist >= PED_MIN_SEPARATION - 0.05,
      `oncoming pedestrians overlapped at tick ${i}: dist=${dist.toFixed(3)}`,
    );
    assert.ok(a.currPos.x <= -clearance, `ped A entered roadway at x=${a.currPos.x}`);
    assert.ok(b.currPos.x <= -clearance, `ped B entered roadway at x=${b.currPos.x}`);
  }
});

test('faster trailing pedestrian never clips through slower pedestrian ahead', () => {
  const graph = new RoadGraph();
  graph.addTile(
    buildTestRoadTile('trailing_tile', [
      { roadClass: 2, points: [[0, 0, -40], [0, 0, 40]] },
    ]),
  );

  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  for (let i = 0; i < 8 && sim.getActiveCount() < 2; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: 20, y: 0, z: 0 }, 2);
  }
  const active = sim.getAgents().filter((a) => a.active);
  assert.equal(active.length, 2);

  const [leader, trailer] = active;
  const base = sidewalkOffsetForRoadClass(2);
  leader.direction = 1;
  leader.distAlongLane = 36;
  leader.speed = 1.2;
  leader.lateralOffset = base;
  leader.laneJitter = 0;
  leader.dodgeOffset = 0;
  leader.pedAvoidOffset = 0;
  leader.currPos.x = -base;
  leader.currPos.z = -4;

  trailer.direction = 1;
  trailer.distAlongLane = 33.5;
  trailer.speed = 1.7;
  trailer.lateralOffset = base;
  trailer.laneJitter = 0;
  trailer.dodgeOffset = 0;
  trailer.pedAvoidOffset = 0;
  trailer.currPos.x = -base;
  trailer.currPos.z = -6.5;

  for (let i = 0; i < 120; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: 25, y: 0, z: 0 }, 2);
    const dist = Math.hypot(leader.currPos.x - trailer.currPos.x, leader.currPos.z - trailer.currPos.z);
    assert.ok(
      dist >= PED_MIN_SEPARATION - 0.05,
      `trailing pedestrian clipped leader at tick ${i}: dist=${dist.toFixed(3)}`,
    );
  }
});

test('walkers stand on the footway of a sloped street, not at the height of its lanes', () => {
  const graph = new RoadGraph();
  graph.addTile(buildTestRoadTile('slope', [{ roadClass: 2, points: [[0, 10, -90], [0, 10, 90]] }]));
  const footway = (x) => 9.8 - x * 0.06;
  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0, groundHeightFn: footway });
  for (let i = 0; i < 40; i++) sim.step(PEDESTRIAN_FIXED_DT, { x: 0, y: 10, z: 0 });
  const walkers = sim.getAgents().filter((a) => a.active);
  assert.ok(walkers.length > 0);
  for (const a of walkers) assert.ok(Math.abs(a.currPos.y - footway(a.currPos.x)) < 1e-6);
});

test('plaza strollers maintain personal separation in a dense crowd', () => {
  const maidan = PEDESTRIAN_PLAZA_ZONES.find((z) => z.id === 'maidan_nezalezhnosti');
  assert.ok(maidan);
  const graph = new RoadGraph();
  const sim = new PedestrianSimulation(graph, 'ultra', {
    groundHeightFn: () => 22,
  });

  for (let i = 0; i < 80; i += 1) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: maidan.x, y: 22, z: maidan.z });
    const plaza = sim.getAgents().filter((a) => a.active && a.kind === 'plaza');
    for (let p = 0; p < plaza.length; p += 1) {
      for (let q = p + 1; q < plaza.length; q += 1) {
        const dist = Math.hypot(
          plaza[p].currPos.x - plaza[q].currPos.x,
          plaza[p].currPos.z - plaza[q].currPos.z,
        );
        assert.ok(
          dist >= PED_MIN_SEPARATION - 0.05,
          `plaza strollers overlapped at tick ${i}: dist=${dist.toFixed(3)}`,
        );
      }
    }
  }
  assert.ok(sim.getActiveCount() >= 25, 'should spawn dense Maidan crowd');
});

test('mapped road widths protect broad carriageways and newly streamed intersections', () => {
  const graph = new RoadGraph();
  const boulevard = buildTestRoadTile('boulevard', [
    { roadClass: 1, points: [[0, 0, -90], [0, 0, 90]] },
  ]);
  boulevard.curbDistanceDm = Uint8Array.of(82);
  graph.addTile(boulevard);
  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  const player = { x: 0, y: 0, z: 0 };
  for (let i = 0; i < 20; i++) sim.step(PEDESTRIAN_FIXED_DT, player);
  const walker = sim.getAgents().find(a => a.active);
  assert.ok(walker);
  const crossing = walker.currPos.z;
  const side = buildTestRoadTile('side', [
    { startHash: 4, endHash: 5, roadClass: 2, points: [[-80, 0, crossing], [80, 0, crossing]] },
  ]);
  side.curbDistanceDm = Uint8Array.of(60);
  graph.addTile(side);
  for (let i = 0; i < 150; i++) {
    sim.step(PEDESTRIAN_FIXED_DT, player);
    assert.ok(sim.getActiveCount() > 0);
    for (const a of sim.getAgents()) {
      if (!a.active) continue;
      for (const pose of [a.prevPos, a.currPos]) {
        assert.ok(Math.abs(pose.x) > 8.2);
        assert.ok(Math.abs(pose.z - crossing) > 6);
      }
    }
  }
});

test('pedestrians stay clear of the path joining offset lanes during a car turn', () => {
  const graph = new RoadGraph();
  graph.addTile(buildTestRoadTile('turn', [
    { startHash: 1, endHash: 2, roadClass: 1, points: [[-60, 0, -5], [0, 0, -5]] },
    { startHash: 2, endHash: 3, roadClass: 1, points: [[-5, 0, 0], [-5, 0, 60]] },
  ]));
  const sim = new PedestrianSimulation(graph, 'low', { spawnMinDist: 0 });
  for (let i = 0; i < 200; i++) {
    sim.step(PEDESTRIAN_FIXED_DT, { x: 0, y: 0, z: 0 });
    for (const a of sim.getAgents()) {
      if (!a.active) continue;
      const { x, z } = a.currPos;
      const t = Math.min(1, Math.max(0, (z + 5 - x) / 10));
      assert.ok(Math.hypot(x + 5 * t, z + 5 - 5 * t) >= 2.1);
    }
  }
  assert.ok(sim.getActiveCount() > 0);
});

test('Zvirynetska pedestrians stay clear of moving traffic on released lanes', () => {
  const root = new URL('../../public/', import.meta.url);
  const manifest = JSON.parse(readFileSync(new URL('world/traffic/manifest.json', root)));
  const graph = new RoadGraph();
  for (const entry of manifest.tiles) {
    assert.equal(atob(entry.curbDistanceDm).length, entry.laneCount, entry.id);
    if (entry.id !== 'grid_1_1' && entry.id !== 'grid_0_1') continue;
    const buffer = new Uint8Array(readFileSync(new URL(entry.url.slice(1), root))).buffer;
    const tile = parseRoadGraphBinary(entry.id, buffer, entry.curbDistanceDm);
    assert.ok(tile.curbDistanceDm.some(dm => dm > 40));
    graph.addTile(tile);
  }
  const pedestrians = new PedestrianSimulation(graph, 'high');
  const traffic = new TrafficSimulation(graph, 'high');
  const position = { x: 1390, y: 66, z: 2994 };
  let encounters = 0;
  for (let tick = 0; tick < 300; tick++) {
    traffic.step(PEDESTRIAN_FIXED_DT, position);
    pedestrians.step(PEDESTRIAN_FIXED_DT, position);
    const moving = traffic.getAgents().filter(car => car.active && car.speed > 1);
    for (const ped of pedestrians.getAgents()) {
      if (!ped.active) continue;
      const { x, y, z } = ped.currPos;
      for (const car of moving) {
        const dx = car.currPos.x - x;
        const dz = car.currPos.z - z;
        if (Math.abs(car.currPos.y - y) > 3 || dx * dx + dz * dz > 64) continue;
        encounters++;
        assert.ok(dx * dx + dz * dz >= 4, 'pedestrian within 2 m of a moving car center');
      }
    }
  }
  assert.ok(encounters > 0);
});
