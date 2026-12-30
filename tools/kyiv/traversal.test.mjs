import assert from 'node:assert/strict';
import test from 'node:test';
import { SwingController } from '../../src/player/SwingController.ts';
import { PLAYER_TUNING } from '../../src/player/tuning.ts';

function makeInput(overrides = {}) {
  return {
    moveX: 0,
    moveY: 0,
    walk: false,
    run: false,
    jump: false,
    jumpDown: false,
    grip: false,
    gripDown: false,
    gripUp: false,
    dive: false,
    zip: false,
    zipDown: false,
    trickDown: false,
    pointerLocked: false,
    touchAiming: false,
    device: 'keyboard',
    ...overrides,
  };
}

function makeSimpleWorld({
  groundY = 0,
  roof = null, // { minX, maxX, minZ, maxZ, y }
} = {}) {
  const raycastInto = (origin, dir, maxDistance, out) => {
    let bestT = Infinity;
    let nx = 0;
    let ny = 1;
    let nz = 0;
    let tag = 'terrain';

    if (dir.y < -1e-6) {
      const t = (groundY - origin.y) / dir.y;
      if (t >= 0 && t <= maxDistance && t < bestT) {
        bestT = t;
        nx = 0;
        ny = 1;
        nz = 0;
        tag = 'terrain';
      }
      if (roof) {
        const rt = (roof.y - origin.y) / dir.y;
        if (rt >= 0 && rt <= maxDistance && rt < bestT) {
          const hx = origin.x + dir.x * rt;
          const hz = origin.z + dir.z * rt;
          if (hx >= roof.minX && hx <= roof.maxX && hz >= roof.minZ && hz <= roof.maxZ) {
            bestT = rt;
            nx = 0;
            ny = 1;
            nz = 0;
            tag = 'building';
          }
        }
      }
    }

    if (roof && dir.z < -1e-6) {
      const wt = (roof.maxZ - origin.z) / dir.z;
      if (wt >= 0 && wt <= maxDistance && wt < bestT) {
        const hx = origin.x + dir.x * wt;
        const hy = origin.y + dir.y * wt;
        if (hx >= roof.minX && hx <= roof.maxX && hy >= groundY && hy <= roof.y) {
          bestT = wt;
          nx = 0;
          ny = 0;
          nz = 1;
          tag = 'building';
        }
      }
    }

    if (!Number.isFinite(bestT)) return false;
    out.point.x = origin.x + dir.x * bestT;
    out.point.y = origin.y + dir.y * bestT;
    out.point.z = origin.z + dir.z * bestT;
    out.normal.x = nx;
    out.normal.y = ny;
    out.normal.z = nz;
    out.distance = bestT;
    out.surfaceTag = tag;
    return true;
  };

  return {
    async init() {},
    step() {},
    registerColliderChunk() {
      return { chunkId: 'mock', dispose() {} };
    },
    registerStaticCylinderCollider() {
      return { chunkId: 'mock', dispose() {} };
    },
    registerStaticCuboidCollider() {
      return { chunkId: 'mock', dispose() {} };
    },
    registerKinematicCuboidCollider() {
      return { chunkId: 'mock', setPose() {}, dispose() {} };
    },
    raycast(origin, dir, maxDistance) {
      const out = { point: { x: 0, y: 0, z: 0 }, normal: { x: 0, y: 1, z: 0 }, distance: 0, surfaceTag: 'terrain' };
      return raycastInto(origin, dir, maxDistance, out) ? out : null;
    },
    raycastInto,
    findSwingAnchor() {
      return null;
    },
    findSwingAnchorInto() {
      return false;
    },
    dispose() {},
  };
}

test('Web-Zip targets rooftop ledge ahead, pulls player, and Point-Launches on jump', () => {
  const world = makeSimpleWorld({
    groundY: 0,
    roof: { minX: -12, maxX: 12, minZ: -40, maxZ: -18, y: 10 },
  });
  const ctrl = new SwingController(world, { x: 0, y: 0, z: 0 }, Math.PI);

  // Aim slightly upward toward the building face at z = -18 (viewYaw = 0 => -Z)
  let snap = ctrl.step(1 / 60, makeInput(), 0, 0.25);
  assert.ok(snap.zipTarget !== null, 'expected zip target on rooftop ledge ahead');
  assert.ok(Math.abs(snap.zipTarget.y - 10) < 0.2, `expected rooftop snap y=10, got ${snap.zipTarget.y}`);

  // Trigger Web-Zip
  snap = ctrl.step(1 / 60, makeInput({ zip: true, zipDown: true }), 0, 0.25);
  assert.equal(snap.mode, 'zip');
  assert.ok(snap.anchor !== null, 'expected taut web line during zip');

  // Step until Point-Launch window opens and tap Jump
  let launched = false;
  for (let i = 0; i < 60; i += 1) {
    const tapJump = snap.zipPointLaunchReady;
    snap = ctrl.step(1 / 60, makeInput({ jump: tapJump, jumpDown: tapJump }), 0, 0.25);
    if (tapJump && snap.mode === 'jump') {
      launched = true;
      break;
    }
  }
  assert.equal(launched, true, 'expected Point-Launch on jump near arrival');
  assert.ok(snap.velocity.y >= PLAYER_TUNING.zip.pointLaunchLift - 1.5);
  assert.ok(snap.flow > 0, 'expected Point-Launch to grant flow bonus');
});

test('Web-Zip mid-air targets the roof the camera looks down at', () => {
  const world = makeSimpleWorld({
    groundY: 0,
    roof: { minX: -12, maxX: 12, minZ: -40, maxZ: -18, y: 10 },
  });
  const ctrl = new SwingController(world, { x: 0, y: 30, z: 0 }, Math.PI);
  // Positive camera pitch looks down.
  let snap;
  for (let i = 0; i < 12; i += 1) snap = ctrl.step(1 / 60, makeInput(), 0, 0.65);
  assert.equal(snap.mode, 'air');
  assert.ok(snap.zipTarget !== null, 'expected zip target on the roof below');
  assert.ok(Math.abs(snap.zipTarget.y - 10) < 0.2, `expected roof y=10, got ${snap.zipTarget.y}`);

  snap = ctrl.step(1 / 60, makeInput({ zip: true, zipDown: true }), 0, 0.65);
  assert.equal(snap.mode, 'zip');
  for (let i = 0; i < 60 && snap.mode === 'zip'; i += 1) snap = ctrl.step(1 / 60, makeInput(), 0, 0.65);
  assert.ok(Math.abs(snap.position.y - 10) < 0.3, `expected to land on the roof, got y=${snap.position.y}`);
});

test('Air tricks cycle, build combo + flow, and reset combo on landing', () => {
  const world = makeSimpleWorld({ groundY: 0 });
  const ctrl = new SwingController(world, { x: 0, y: 30, z: 0 }, Math.PI);

  // Prime airborne age
  let snap;
  for (let i = 0; i < 12; i += 1) {
    snap = ctrl.step(1 / 60, makeInput(), 0, 0);
  }
  assert.equal(snap.mode, 'air');

  // Start first air trick
  snap = ctrl.step(1 / 60, makeInput({ trickDown: true }), 0, 0);
  assert.ok(snap.trickKind !== null, 'expected trick to start mid-air');
  const firstTrick = snap.trickKind;

  // Complete trick
  for (let i = 0; i < 40; i += 1) {
    snap = ctrl.step(1 / 60, makeInput(), 0, 0);
    if (snap.trickKind === null) break;
  }
  assert.equal(snap.trickCombo, 1);
  assert.ok(snap.flow >= PLAYER_TUNING.trick.flowBonus * 0.8);

  // Second trick should cycle to a different kind
  for (let i = 0; i < 10; i += 1) {
    snap = ctrl.step(1 / 60, makeInput(), 0, 0);
  }
  snap = ctrl.step(1 / 60, makeInput({ trickDown: true }), 0, 0);
  assert.ok(snap.trickKind !== null && snap.trickKind !== firstTrick);
});

test('Dnipro water-skim bounces player upward instead of sticking to river surface', () => {
  const world = makeSimpleWorld({ groundY: 0 });
  const ctrl = new SwingController(world, { x: 0, y: 5, z: 0 }, Math.PI);
  ctrl.setWaterLevel(PLAYER_TUNING.water.levelY);

  let bounced = false;
  for (let i = 0; i < 90; i += 1) {
    const snap = ctrl.step(1 / 60, makeInput({ moveY: 1, dive: true }), 0, 0);
    if (snap.waterSkimAge < 0.05 && snap.velocity.y > 5) {
      bounced = true;
      break;
    }
  }
  assert.equal(bounced, true, 'expected upward water-skim bounce on Dnipro surface');
});

test('World-edge soft bounds raise warning, clamp position, and redirect outward velocity', () => {
  const world = makeSimpleWorld({ groundY: 0 });
  const ctrl = new SwingController(world, { x: 900, y: 20, z: 0 }, -Math.PI / 2);
  ctrl.setWorldBounds({ minX: -1000, maxX: 1000, minZ: -1000, maxZ: 1000 });

  // Inside inset edge (maxX - 220 = 780) -> should clamp to 780 and push inward (-X)
  const snap = ctrl.step(1 / 60, makeInput({ moveX: 1 }), 0, 0);
  assert.ok(snap.position.x <= 780.01, `expected clamped x <= 780, got ${snap.position.x}`);
  assert.ok(snap.velocity.x <= -PLAYER_TUNING.bounds.pushBackSpeed + 0.1);
  assert.ok(snap.boundaryWarning > 0.9, `expected boundaryWarning near 1, got ${snap.boundaryWarning}`);
});

test('a car that drives into the player does not hide the street below', async () => {
  const { RapierWorld } = await import('../../src/physics/RapierWorld.ts');
  const world = new RapierWorld();
  await world.init();
  world.registerColliderChunk('street', new Float32Array([-50, 0, -50, -50, 0, 50, 50, 0, 50, 50, 0, -50]),
    new Uint32Array([0, 1, 2, 0, 2, 3]), { surfaceTag: 'terrain' });
  world.registerKinematicCuboidCollider('car', { x: 0, y: 0.8, z: 0 }, { x: 1, y: 0.7, z: 2 }, 0);
  world.step(1 / 60);
  const hit = world.raycast({ x: 0, y: 0.45, z: 0 }, { x: 0, y: -1, z: 0 }, 1);
  assert.equal(hit?.surfaceTag, 'terrain');
  assert.equal(hit.normal.y, 1);
  world.dispose();
});

test('Sprinting off a pavement kerb stays on foot and keeps the multiplier', () => {
  const world = makeSimpleWorld({
    groundY: 0,
    roof: { minX: -12, maxX: 12, minZ: -5, maxZ: 5, y: 0.45 },
  });
  const ctrl = new SwingController(world, { x: 0, y: 0.45, z: 0 }, Math.PI);
  const sprint = makeInput({ moveY: 1, run: true });

  let snap = ctrl.getSnapshot();
  for (let i = 0; i < 60 && snap.position.z > -10; i += 1) {
    snap = ctrl.step(1 / 60, sprint, 0, 0);
    assert.equal(snap.mode, 'ground', `left the ground at z=${snap.position.z.toFixed(2)}`);
  }
  assert.ok(snap.position.z < -5, 'expected to run past the kerb');
  assert.equal(snap.position.y, 0);
  assert.ok(snap.sprintMultiplier >= PLAYER_TUNING.sprint.tier2Multiplier);
});
