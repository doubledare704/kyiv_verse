import assert from 'node:assert/strict';
import test from 'node:test';
import { Bone, Group, MeshBasicMaterial, Quaternion, Vector3 } from 'three';
import { GameLoop } from '../../src/core/GameLoop.ts';
import { DEFAULT_CORE_CONFIG } from '../../src/core/config.ts';
import { SwingController } from '../../src/player/SwingController.ts';
import { PlayerRig } from '../../src/render/PlayerRig.ts';
import { SwingversePoseController } from '../../src/render/SwingversePoses.ts';
import { northRimAngle, worldToRadar } from '../../src/ui/Minimap.ts';
import {
  METRO_STATIONS,
  METRO_STATIONS_BY_LINE,
  findNearestMetroStation,
} from '../../src/world/metroStations.ts';

function makeSnapshot(overrides = {}) {
  return {
    time: 1.0,
    dt: 1 / 60,
    playerPosition: { x: 10, y: 20, z: -5 },
    playerVelocity: { x: 0, y: 0, z: 0 },
    playerYaw: Math.PI,
    playerPitch: 0,
    mode: 'ground',
    move: null,
    runSpeed: 0,
    modeAge: 0.2,
    wallNormal: null,
    flow: 0.4,
    hang: 0,
    releaseAge: 99,
    diving: false,
    landingImpact: 0,
    webActive: false,
    webAnchor: null,
    webTension: 0,
    webSlack: 0,
    webHand: 1,
    cameraPosition: { x: 10, y: 22, z: 1 },
    cameraLookAt: { x: 10, y: 21, z: -15 },
    cameraFov: 60,
    cameraRoll: 0,
    cameraYaw: 0,
    focusDistance: 20,
    ...overrides,
  };
}

function assertFiniteVec3(v, label) {
  assert.ok(Number.isFinite(v.x), `${label}.x should be finite`);
  assert.ok(Number.isFinite(v.y), `${label}.y should be finite`);
  assert.ok(Number.isFinite(v.z), `${label}.z should be finite`);
}

function assertFiniteJoints(rig, modeLabel) {
  const joints = [
    rig.root,
    rig.pelvis,
    rig.spine,
    rig.chest,
    rig.neck,
    rig.head,
    rig.leftArm.shoulder,
    rig.leftArm.elbow,
    rig.rightArm.shoulder,
    rig.rightArm.elbow,
    rig.leftLeg.hip,
    rig.leftLeg.knee,
    rig.leftLeg.foot,
    rig.rightLeg.hip,
    rig.rightLeg.knee,
    rig.rightLeg.foot,
  ];
  for (const j of joints) {
    assertFiniteVec3(j.position, `${modeLabel}:${j.name}.pos`);
    assertFiniteVec3(j.rotation, `${modeLabel}:${j.name}.rot`);
  }
}

test('PlayerRig updates all locomotion modes cleanly with finite transforms and valid wrists', () => {
  const mat = new MeshBasicMaterial();
  const rig = new PlayerRig(mat);
  const wrist = new Vector3();

  const modes = [
    ['idle', makeSnapshot({ mode: 'ground', runSpeed: 0 })],
    ['run', makeSnapshot({ mode: 'ground', runSpeed: 10, playerVelocity: { x: 0, y: 0, z: -10 } })],
    ['skid', makeSnapshot({ mode: 'ground', move: 'skid', runSpeed: 6 })],
    ['jump', makeSnapshot({ mode: 'jump', playerVelocity: { x: 0, y: 12, z: -8 } })],
    ['air_flip', makeSnapshot({ mode: 'air', releaseAge: 0.2, playerVelocity: { x: 0, y: 8, z: -22 } })],
    ['dive', makeSnapshot({ mode: 'air', diving: true, playerVelocity: { x: 0, y: -30, z: -18 } })],
    [
      'swing_left',
      makeSnapshot({
        mode: 'swing',
        webActive: true,
        webHand: 1,
        webTension: 0.85,
        webAnchor: { x: 25, y: 45, z: -30 },
        playerVelocity: { x: 5, y: 6, z: -24 },
      }),
    ],
    [
      'swing_right',
      makeSnapshot({
        mode: 'swing',
        webActive: true,
        webHand: -1,
        webTension: 0.7,
        webAnchor: { x: -10, y: 48, z: -28 },
        playerVelocity: { x: -4, y: -2, z: -22 },
      }),
    ],
    [
      'wall',
      makeSnapshot({
        mode: 'wall',
        move: 'wallrun',
        wallNormal: { x: 1, y: 0, z: 0 },
        playerVelocity: { x: 0, y: 3, z: -14 },
      }),
    ],
    [
      'climb_idle',
      makeSnapshot({
        mode: 'climb',
        move: 'wallclimb',
        wallNormal: { x: 0, y: 0, z: 1 },
        playerVelocity: { x: 0, y: 0, z: 0 },
      }),
    ],
    [
      'climb_crawl',
      makeSnapshot({
        mode: 'climb',
        move: 'wallclimb',
        wallNormal: { x: 0, y: 0, z: 1 },
        playerVelocity: { x: 0, y: 6, z: 0 },
      }),
    ],
    ['land', makeSnapshot({ mode: 'land', landingImpact: 16 })],
    ['roll', makeSnapshot({ mode: 'land', move: 'roll', landingImpact: 20 })],
  ];

  for (const [label, snap] of modes) {
    for (let step = 0; step < 5; step++) {
      rig.update({ ...snap, time: snap.time + step * (1 / 60) });
    }
    assertFiniteJoints(rig, label);

    rig.getWristWorldPosition(1, wrist);
    assertFiniteVec3(wrist, `${label}:leftWrist`);
    assert.ok(wrist.distanceTo(rig.root.position) < 2.5, `${label}:leftWrist close to player`);

    rig.getWristWorldPosition(-1, wrist);
    assertFiniteVec3(wrist, `${label}:rightWrist`);
    assert.ok(wrist.distanceTo(rig.root.position) < 2.5, `${label}:rightWrist close to player`);
  }

  // Verify active swing arm aims higher toward overhead anchor than idle
  rig.update(makeSnapshot({ mode: 'ground', runSpeed: 0 }));
  const idleWristY = rig.getWristWorldPosition(1, wrist).y;

  const swingSnap = makeSnapshot({
    mode: 'swing',
    webActive: true,
    webHand: 1,
    webTension: 0.9,
    webAnchor: { x: 10, y: 60, z: -25 },
    playerVelocity: { x: 0, y: 4, z: -20 },
  });
  for (let i = 0; i < 30; i++) {
    rig.update({ ...swingSnap, time: 2 + i * (1 / 60) });
  }
  const swingWristY = rig.getWristWorldPosition(1, wrist).y;
  assert.ok(
    swingWristY > idleWristY + 0.4,
    `expected swing wrist (${swingWristY}) to reach above idle wrist (${idleWristY})`,
  );

  rig.dispose();
  mat.dispose();
});

test('Minimap worldToRadar and northRimAngle match Kyiv North (-Z) and cameraYaw', () => {
  const out = { x: 0, y: 0 };

  // cameraYaw = 0 looks North (-Z): North is up (-y), East (+X) is right (+x)
  worldToRadar(0, -100, 0, 0, 0, 0.5, out);
  assert.ok(Math.abs(out.x) < 1e-9);
  assert.ok(Math.abs(out.y - -50) < 1e-9);

  worldToRadar(100, 0, 0, 0, 0, 0.5, out);
  assert.ok(Math.abs(out.x - 50) < 1e-9);
  assert.ok(Math.abs(out.y) < 1e-9);

  // cameraYaw = +PI/2 looks West (-X): West is up (-y), North (-Z) is right (+x)
  worldToRadar(-100, 0, 0, 0, Math.PI / 2, 0.5, out);
  assert.ok(Math.abs(out.x) < 1e-9);
  assert.ok(Math.abs(out.y - -50) < 1e-9);

  worldToRadar(0, -100, 0, 0, Math.PI / 2, 0.5, out);
  assert.ok(Math.abs(out.x - 50) < 1e-9);
  assert.ok(Math.abs(out.y) < 1e-9);

  // North rim badge angle: -PI/2 (top) at yaw=0, 0 (right) at yaw=+PI/2, +PI/2 (bottom) at yaw=PI
  assert.ok(Math.abs(northRimAngle(0) - -Math.PI / 2) < 1e-9);
  assert.ok(Math.abs(northRimAngle(Math.PI / 2) - 0) < 1e-9);
  assert.ok(Math.abs(Math.abs(northRimAngle(Math.PI)) - Math.PI / 2) < 1e-9);
});

function makeInput(overrides = {}) {
  return {
    moveX: 0,
    moveY: 0,
    jump: false,
    jumpDown: false,
    jumpUp: false,
    grip: false,
    gripDown: false,
    gripUp: false,
    run: false,
    walk: false,
    dive: false,
    pointerLocked: false,
    touchAiming: false,
    ...overrides,
  };
}

/**
 * Minimal mock IPhysicsWorld: flat ground at y=0, optional vertical building
 * wall at z = wallZ (normal pointing +Z) from y=0 to y=wallHeight.
 */
function makeWallPhysics({ wallZ = -1.0, wallHeight = 20 } = {}) {
  function raycastInto(origin, dir, maxDistance, out) {
    // Downward ground / rooftop probe
    if (dir.y < -0.9) {
      // Rooftop behind the wall
      if (origin.z <= wallZ && origin.y >= wallHeight) {
        const dist = origin.y - wallHeight;
        if (dist <= maxDistance) {
          out.point.x = origin.x;
          out.point.y = wallHeight;
          out.point.z = origin.z;
          out.normal.x = 0;
          out.normal.y = 1;
          out.normal.z = 0;
          out.distance = dist;
          out.surfaceTag = 'building';
          return true;
        }
      }
      // Ground plane at y=0
      if (origin.y >= 0) {
        const dist = origin.y;
        if (dist <= maxDistance) {
          out.point.x = origin.x;
          out.point.y = 0;
          out.point.z = origin.z;
          out.normal.x = 0;
          out.normal.y = 1;
          out.normal.z = 0;
          out.distance = dist;
          out.surfaceTag = 'terrain';
          return true;
        }
      }
      return false;
    }

    // Horizontal probe into wall at z = wallZ (facing -Z)
    if (dir.z < -0.5 && origin.z >= wallZ && origin.y >= 0 && origin.y <= wallHeight) {
      const dist = (origin.z - wallZ) / -dir.z;
      if (dist >= 0 && dist <= maxDistance) {
        out.point.x = origin.x + dir.x * dist;
        out.point.y = origin.y;
        out.point.z = wallZ;
        out.normal.x = 0;
        out.normal.y = 0;
        out.normal.z = 1;
        out.distance = dist;
        out.surfaceTag = 'building';
        return true;
      }
    }
    return false;
  }

  return {
    raycastInto,
    findSwingAnchorInto() {
      return false;
    },
  };
}

test('SwingController supports one mid-air double jump and refreshes on landing', () => {
  const dt = 1 / 60;
  const physics = makeWallPhysics({ wallZ: -100 }); // no wall nearby
  const ctrl = new SwingController(physics, { x: 0, y: 0, z: 0 });

  // First jump from ground
  let snap = ctrl.step(dt, makeInput({ jump: true, jumpDown: true }), 0, 0);
  assert.equal(snap.mode, 'jump');
  for (let i = 0; i < 15; i++) {
    snap = ctrl.step(dt, makeInput(), 0, 0);
  }
  const vyBeforeDouble = snap.velocity.y;
  assert.ok(!snap.grounded, 'player should be airborne');

  // Second jump (mid-air double jump)
  snap = ctrl.step(dt, makeInput({ jump: true, jumpDown: true }), 0, 0);
  assert.equal(snap.mode, 'jump');
  assert.ok(snap.velocity.y > vyBeforeDouble + 4, 'double jump should boost upward velocity');

  for (let i = 0; i < 15; i++) {
    snap = ctrl.step(dt, makeInput(), 0, 0);
  }
  const vyBeforeTriple = snap.velocity.y;

  // Third jump attempt in mid-air should be rejected
  snap = ctrl.step(dt, makeInput({ jump: true, jumpDown: true }), 0, 0);
  assert.ok(snap.velocity.y <= vyBeforeTriple, 'triple jump should not boost upward');

  // Fall back to ground and confirm double jump refreshes
  for (let i = 0; i < 240 && !snap.grounded; i++) {
    snap = ctrl.step(dt, makeInput(), 0, 0);
  }
  assert.ok(snap.grounded, 'player should land back on ground');

  snap = ctrl.step(dt, makeInput({ jump: true, jumpDown: true }), 0, 0);
  for (let i = 0; i < 15; i++) {
    snap = ctrl.step(dt, makeInput(), 0, 0);
  }
  const vyBeforeRefreshDouble = snap.velocity.y;
  snap = ctrl.step(dt, makeInput({ jump: true, jumpDown: true }), 0, 0);
  assert.ok(snap.velocity.y > vyBeforeRefreshDouble + 4, 'double jump should work again after landing');
});

test('SwingController sticks to building walls, climbs, clings, wall-jumps, and mantles', () => {
  const dt = 1 / 60;
  const physics = makeWallPhysics({ wallZ: -1.0, wallHeight: 6.0 });
  const ctrl = new SwingController(physics, { x: 0, y: 0, z: -0.2 });

  // Run straight into the wall to stick and climb
  let snap = ctrl.getSnapshot();
  for (let i = 0; i < 40 && snap.mode !== 'wallclimb'; i++) {
    snap = ctrl.step(dt, makeInput({ moveY: 1, run: true }), 0, 0);
  }
  assert.equal(snap.mode, 'wallclimb', 'player should enter wallclimb on vertical building wall');
  assert.ok(snap.wallNormal !== null, 'wallNormal should be populated during wallclimb');

  // Cling motionless when no input is held
  for (let i = 0; i < 10; i++) {
    snap = ctrl.step(dt, makeInput(), 0, 0);
  }
  const clingY = snap.position.y;
  assert.equal(snap.mode, 'wallclimb', 'player should remain clinging on wall');
  assert.ok(Math.abs(snap.velocity.y) < 1e-6, 'cling velocity.y should be zero');

  // Climb upward
  for (let i = 0; i < 15; i++) {
    snap = ctrl.step(dt, makeInput({ moveY: 1 }), 0, 0);
  }
  assert.ok(snap.position.y > clingY + 0.8, 'player should climb upward along wall');

  // Jump off wall
  const prevZ = snap.position.z;
  snap = ctrl.step(dt, makeInput({ jump: true, jumpDown: true }), 0, 0);
  assert.equal(snap.mode, 'jump', 'Space should kick off wall into jump');
  assert.ok(snap.velocity.z > 5, 'wall-jump should push player outward along wallNormal (+Z)');
  assert.ok(snap.velocity.y > 10, 'wall-jump should kick upward');

  // Mantle onto rooftop test on a fresh climb
  ctrl.reset({ x: 0, y: 4.5, z: -0.5 }, Math.PI);
  for (let i = 0; i < 80; i++) {
    snap = ctrl.step(dt, makeInput({ moveY: 1, run: true }), 0, 0);
    if (snap.position.y >= 5.9 && snap.position.z < -1.0) break;
  }
  assert.ok(snap.position.y >= 5.9, `expected player to mantle onto roof (y=${snap.position.y})`);
  assert.ok(snap.position.z < -1.0, `expected player past wall edge onto roof (z=${snap.position.z})`);
  assert.ok(Number.isFinite(prevZ));
});

function buildSyntheticSkeleton(isAPose) {
  const root = new Group();
  const makeBone = (name, parent, x, y, z) => {
    const b = new Bone();
    b.name = name;
    b.position.set(x, y, z);
    parent.add(b);
    return b;
  };
  const bRoot = makeBone('root', root, 0, 0, 0);
  const hip = makeBone('hip', bRoot, 0, 0.95, 0);
  const sp1 = makeBone('spine_01', hip, 0, 0.14, 0);
  const sp2 = makeBone('spine_02', sp1, 0, 0.14, 0);
  const sp3 = makeBone('spine_03', sp2, 0, 0.14, 0);
  const neck = makeBone('neck', sp3, 0, 0.14, 0);
  makeBone('head', neck, 0, 0.12, 0);

  for (const s of [1, -1]) {
    const k = s > 0 ? '_l' : '_r';
    const sh = makeBone(`shoulder${k}`, sp3, s * 0.06, 0.08, 0);
    const ua = makeBone(`upperarm${k}`, sh, s * 0.12, 0, 0);
    const dy = isAPose ? -0.19 : 0;
    const dx = isAPose ? s * 0.19 : s * 0.27;
    const la = makeBone(`lowerarm${k}`, ua, dx, dy, 0);
    makeBone(`hand${k}`, la, dx, dy, 0);

    const ul = makeBone(`upperleg${k}`, hip, s * 0.1, -0.04, 0);
    const ll = makeBone(`lowerleg${k}`, ul, 0, -0.43, 0);
    const ft = makeBone(`foot${k}`, ll, 0, -0.42, 0);
    makeBone(`ball${k}`, ft, 0, -0.06, 0.14);
  }
  root.updateMatrixWorld(true);
  return root;
}

test('SwingversePoseController produces finite normalized quaternions for T-pose and A-pose rigs', () => {
  for (const [label, isAPose] of [['T-pose', false], ['A-pose', true]]) {
    const model = buildSyntheticSkeleton(isAPose);
    const ctrl = new SwingversePoseController(model);
    assert.ok(ctrl.isValid, `${label} skeleton should be recognized as valid`);

    const poses = [
      ['swing', makeSnapshot({ mode: 'swing', webActive: true, webHand: 1, webTension: 0.85, webAnchor: { x: 20, y: 45, z: -25 }, playerVelocity: { x: 4, y: 5, z: -24 } })],
      ['dive', makeSnapshot({ mode: 'air', diving: true, playerVelocity: { x: 0, y: -38, z: -20 } })],
      ['air', makeSnapshot({ mode: 'air', releaseAge: 0.4, playerVelocity: { x: 2, y: 8, z: -22 } })],
      ['climb', makeSnapshot({ mode: 'climb', move: 'wallclimb', wallNormal: { x: 0, y: 0, z: 1 }, playerVelocity: { x: 0, y: 5.5, z: 0 } })],
    ];

    for (const [poseName, snap] of poses) {
      for (let i = 0; i < 6; i++) {
        ctrl.update({ ...snap, time: 1 + i * (1 / 60), modeAge: i * (1 / 60) });
      }
      model.traverse((obj) => {
        if (obj instanceof Bone) {
          const q = obj.quaternion;
          assert.ok(Number.isFinite(q.x) && Number.isFinite(q.y) && Number.isFinite(q.z) && Number.isFinite(q.w), `${label}:${poseName}:${obj.name} finite quat`);
          const len = Math.hypot(q.x, q.y, q.z, q.w);
          assert.ok(Math.abs(len - 1) < 0.01, `${label}:${poseName}:${obj.name} unit quat (len=${len})`);
        }
      });
    }
  }
});

test('SwingversePoseController propagates parent poses cleanly through intermediate bones', () => {
  const buildWithIntermediates = () => {
    const root = new Group();
    const makeBone = (name, parent, x, y, z) => {
      const b = new Bone();
      b.name = name;
      b.position.set(x, y, z);
      parent.add(b);
      return b;
    };
    const bRoot = makeBone('root', root, 0, 0, 0);
    const hip = makeBone('hip', bRoot, 0, 0.95, 0);
    const pelvis = makeBone('CC_Base_Pelvis', hip, 0, 0, 0);
    const sp1 = makeBone('spine_01', hip, 0, 0.14, 0);
    const sp2 = makeBone('spine_02', sp1, 0, 0.14, 0);
    const sp3 = makeBone('spine_03', sp2, 0, 0.14, 0);
    const sp4 = makeBone('spine_04', sp3, 0, 0, 0);
    const sp5 = makeBone('spine_05', sp4, 0, 0, 0);
    const neck = makeBone('neck', sp5, 0, 0.14, 0);
    makeBone('head', neck, 0, 0.12, 0);

    for (const s of [1, -1]) {
      const k = s > 0 ? '_l' : '_r';
      const sh = makeBone(`shoulder${k}`, sp5, s * 0.06, 0.08, 0);
      const ua = makeBone(`upperarm${k}`, sh, s * 0.12, 0, 0);
      const la = makeBone(`lowerarm${k}`, ua, s * 0.27, 0, 0);
      makeBone(`hand${k}`, la, s * 0.27, 0, 0);

      const ul = makeBone(`upperleg${k}`, pelvis, s * 0.1, -0.04, 0);
      const ll = makeBone(`lowerleg${k}`, ul, 0, -0.43, 0);
      const ft = makeBone(`foot${k}`, ll, 0, -0.42, 0);
      makeBone(`ball${k}`, ft, 0, -0.06, 0.14);
    }
    root.updateMatrixWorld(true);
    return root;
  };

  const baseModel = buildSyntheticSkeleton(false);
  const extraModel = buildWithIntermediates();
  const baseCtrl = new SwingversePoseController(baseModel);
  const extraCtrl = new SwingversePoseController(extraModel);
  assert.ok(baseCtrl.isValid && extraCtrl.isValid);

  const findWorldQuat = (root, name) => {
    root.updateMatrixWorld(true);
    let found = null;
    root.traverse((obj) => {
      if (obj instanceof Bone && obj.name === name) {
        found = obj.getWorldQuaternion(new Quaternion());
      }
    });
    assert.ok(found, `missing bone ${name}`);
    return found;
  };

  const modes = [
    ['swing', makeSnapshot({ mode: 'swing', webActive: true, webHand: 1, webTension: 0.85, webAnchor: { x: 20, y: 45, z: -25 }, playerVelocity: { x: 4, y: 5, z: -24 } })],
    ['dive', makeSnapshot({ mode: 'air', diving: true, playerVelocity: { x: 0, y: -38, z: -20 } })],
  ];

  for (const [modeName, snap] of modes) {
    baseCtrl.update(snap);
    extraCtrl.update(snap);
    for (const boneName of ['upperleg_l', 'upperarm_l']) {
      const qa = findWorldQuat(baseModel, boneName);
      const qb = findWorldQuat(extraModel, boneName);
      const dot = Math.abs(qa.x * qb.x + qa.y * qb.y + qa.z * qb.z + qa.w * qb.w);
      assert.ok(
        1 - dot < 1e-4,
        `${modeName}:${boneName} world quat mismatch with intermediate bones (dot=${dot})`,
      );
    }
  }
});

test('SwingController multi-tier Shift sprint ramps x2/x3/x5 on jogSpeed, decays in 0.5s, resets on jump, and boosts jump', () => {
  const dt = 1 / 60;
  const physics = makeWallPhysics({ wallZ: -5000 });
  const ctrl = new SwingController(physics, { x: 0, y: 0, z: 0 });
  const runInput = makeInput({ moveY: 1, run: true });

  // Measure baseline jump lift at tier 1
  const baseJumpSnap = ctrl.step(dt, makeInput({ moveY: 1, jump: true, jumpDown: true }), 0, 0);
  const baseLift = baseJumpSnap.velocity.y;
  ctrl.reset({ x: 0, y: 0, z: 0 }, Math.PI);

  // Hold Shift + W for 1.5s -> still tier 1 (charging)
  let snap = ctrl.getSnapshot();
  for (let i = 0; i < 90; i++) {
    snap = ctrl.step(dt, runInput, 0, 0);
  }
  assert.equal(snap.sprintTier, 1);
  assert.ok(snap.sprintCharge > 0.7 && snap.sprintCharge < 0.8);

  // 2.2s total -> tier 2 (x2 jogSpeed = 15.2 m/s)
  for (let i = 0; i < 42; i++) {
    snap = ctrl.step(dt, runInput, 0, 0);
  }
  assert.equal(snap.sprintTier, 2);
  assert.ok(snap.sprintMultiplier > 1.8 && snap.sprintMultiplier <= 2.01);

  // 5.2s total -> tier 3 (x3 jogSpeed = 22.8 m/s)
  for (let i = 0; i < 180; i++) {
    snap = ctrl.step(dt, runInput, 0, 0);
  }
  assert.equal(snap.sprintTier, 3);
  assert.ok(snap.sprintMultiplier > 2.8 && snap.sprintMultiplier <= 3.01);

  // 10.2s total -> tier 4 (x5 jogSpeed = 38.0 m/s)
  for (let i = 0; i < 300; i++) {
    snap = ctrl.step(dt, runInput, 0, 0);
  }
  assert.equal(snap.sprintTier, 4);
  assert.ok(snap.sprintMultiplier > 4.7 && snap.sprintMultiplier <= 5.01);
  assert.ok(snap.runSpeed > 34, `expected near 38 m/s at x5 (got ${snap.runSpeed})`);

  // Release Shift -> smooth decay over 0.5s
  snap = ctrl.step(dt, makeInput({ moveY: 1 }), 0, 0);
  assert.ok(snap.sprintMultiplier > 3.5, 'should still be decaying right after release');
  for (let i = 0; i < 32; i++) {
    snap = ctrl.step(dt, makeInput({ moveY: 1 }), 0, 0);
  }
  assert.equal(snap.sprintTier, 1);
  assert.ok(Math.abs(snap.sprintMultiplier - 1) < 1e-3, 'should finish decaying after 0.5s');

  // Re-charge to tier 2 and jump: should give bigger lift and reset tier immediately
  for (let i = 0; i < 150; i++) {
    snap = ctrl.step(dt, runInput, 0, 0);
  }
  assert.equal(snap.sprintTier, 2);
  const boostedJump = ctrl.step(dt, makeInput({ moveY: 1, run: true, jump: true, jumpDown: true }), 0, 0);
  assert.ok(boostedJump.velocity.y > baseLift + 1.5, `expected boosted jump (${boostedJump.velocity.y}) > base (${baseLift})`);
  assert.equal(boostedJump.sprintTier, 1, 'jump should reset sprint tier');
  assert.equal(boostedJump.sprintMultiplier, 1, 'jump should reset sprint multiplier');
});

test('Kyiv Metro catalog contains all 52 unique stations in Ukrainian and supports nearest lookup', () => {
  assert.equal(METRO_STATIONS.length, 52);
  assert.equal(METRO_STATIONS_BY_LINE.red.length, 18);
  assert.equal(METRO_STATIONS_BY_LINE.blue.length, 18);
  assert.equal(METRO_STATIONS_BY_LINE.green.length, 16);

  const ids = new Set();
  for (const s of METRO_STATIONS) {
    assert.ok(!ids.has(s.id), `duplicate station id ${s.id}`);
    ids.add(s.id);
    assert.ok(s.nameUk.length > 0);
    assert.ok(Number.isFinite(s.x) && Number.isFinite(s.z));
  }

  const zoloti = METRO_STATIONS.find((s) => s.id === 'zoloti_vorota');
  assert.ok(zoloti);
  assert.equal(zoloti.nameUk, 'Золоті ворота');
  assert.equal(zoloti.line, 'green');
  assert.equal(findNearestMetroStation(-782.15, -341.51, 2)?.station, zoloti);
  assert.equal(findNearestMetroStation(-813.5, -390.9, 2)?.station, zoloti);

  const near = findNearestMetroStation(zoloti.x + 10, zoloti.z - 5, 24);
  assert.ok(near);
  assert.equal(near.station.id, 'zoloti_vorota');
  assert.ok(Math.abs(near.distance - Math.hypot(10, -5)) < 1e-6);

  assert.equal(findNearestMetroStation(zoloti.x + 100, zoloti.z + 100, 24), null);
});

test('GameLoop caps 120 Hz ticks to ~60 Hz renders when maxFps is 60', () => {
  const prevRaf = globalThis.requestAnimationFrame;
  const prevCaf = globalThis.cancelAnimationFrame;
  let queued = null;
  globalThis.requestAnimationFrame = (cb) => {
    queued = cb;
    return 1;
  };
  globalThis.cancelAnimationFrame = () => {
    queued = null;
  };

  try {
    let renders = 0;
    const loop = new GameLoop(
      {
        onFixedUpdate() {},
        onRender() {
          renders += 1;
        },
      },
      { ...DEFAULT_CORE_CONFIG, maxFps: 60 },
    );
    loop.start();
    const start = performance.now();
    // Simulate 120 frames at 120 Hz (8.333 ms apart = 1 second)
    for (let i = 1; i <= 120; i++) {
      const cb = queued;
      assert.ok(cb, 'expected queued rAF callback');
      cb(start + i * (1000 / 120));
    }
    loop.stop();
    assert.ok(renders >= 55 && renders <= 65, `expected ~60 renders at 120 Hz input, got ${renders}`);
  } finally {
    globalThis.requestAnimationFrame = prevRaf;
    globalThis.cancelAnimationFrame = prevCaf;
  }
});

test('SwingversePoseController preserves non-bone Armature rotation during wall climb', () => {
  const modelRoot = new Group();
  const armature = new Group();
  armature.name = 'Armature';
  // Same +90° X rotation present on FBX-exported skeletons like spider_gwen.glb
  armature.quaternion.setFromAxisAngle(new Vector3(1, 0, 0), Math.PI / 2);
  modelRoot.add(armature);

  const mkBone = (name, parent, pos, quat = null) => {
    const b = new Bone();
    b.name = name;
    b.position.set(pos[0], pos[1], pos[2]);
    if (quat) b.quaternion.set(quat[0], quat[1], quat[2], quat[3]);
    parent.add(b);
    return b;
  };

  // Root bone undoes Armature's +90° X rotation so hip/spine sit upright in modelRoot space
  const rootInvX = new Quaternion().setFromAxisAngle(new Vector3(1, 0, 0), -Math.PI / 2);
  const rootBone = mkBone('root', armature, [0, 0, 0], [rootInvX.x, rootInvX.y, rootInvX.z, rootInvX.w]);
  const hip = mkBone('hip', rootBone, [0, 0.94, 0]);
  const sp1 = mkBone('spine_01', hip, [0, 0.14, 0]);
  const sp2 = mkBone('spine_02', sp1, [0, 0.14, 0]);
  const sp3 = mkBone('spine_03', sp2, [0, 0.14, 0]);
  const neck = mkBone('neck', sp3, [0, 0.12, 0]);
  mkBone('head', neck, [0, 0.14, 0]);

  for (const s of [1, -1]) {
    const k = s > 0 ? '_l' : '_r';
    const sh = mkBone(`shoulder${k}`, sp3, [s * 0.08, 0.06, 0]);
    const ua = mkBone(`upperarm${k}`, sh, [s * 0.11, 0, 0]);
    const la = mkBone(`lowerarm${k}`, ua, [s * 0.28, 0, 0]);
    mkBone(`hand${k}`, la, [s * 0.26, 0, 0]);

    const ul = mkBone(`upperleg${k}`, hip, [s * 0.1, -0.04, 0]);
    const ll = mkBone(`lowerleg${k}`, ul, [0, -0.44, 0]);
    const ft = mkBone(`foot${k}`, ll, [0, -0.44, 0]);
    mkBone(`ball${k}`, ft, [0, -0.02, 0.14]);
  }

  modelRoot.updateMatrixWorld(true);
  const ctrl = new SwingversePoseController(modelRoot);
  assert.equal(ctrl.isValid, true);

  ctrl.update(
    makeSnapshot({
      mode: 'climb',
      move: 'wallclimb',
      wallNormal: { x: 0, y: 0, z: -1 },
      playerYaw: 0,
      playerVelocity: { x: 0, y: 5, z: 0 },
      modeAge: 0.4,
    }),
  );
  modelRoot.updateMatrixWorld(true);

  const hipPos = new Vector3();
  const sp3Pos = new Vector3();
  hip.getWorldPosition(hipPos);
  sp3.getWorldPosition(sp3Pos);
  const spineDir = sp3Pos.sub(hipPos).normalize();
  assert.ok(
    spineDir.y > 0.7,
    `expected upright spine while wall climbing (y > 0.7), got (${spineDir.x.toFixed(3)}, ${spineDir.y.toFixed(3)}, ${spineDir.z.toFixed(3)})`,
  );
});

test('SwingController snaps yaw squarely into wall on first wall-climb frame', () => {
  const physics = makeWallPhysics({ wallZ: -1.0, wallHeight: 20 });
  // Start facing ~60° away from the wall normal (-Z) while pressing into it
  const ctrl = new SwingController(physics, { x: 0, y: 0, z: -0.35 }, Math.PI * 0.35);
  // Press forward toward -Z (viewYaw = 0 => forward = (0, 0, -1))
  const input = makeInput({ moveY: 1 });

  let climbed = false;
  for (let i = 0; i < 30; i += 1) {
    const snap = ctrl.step(1 / 60, input, 0, 0);
    if (snap.mode === 'wallclimb') {
      climbed = true;
      assert.ok(snap.wallNormal, 'expected wallNormal on wallclimb');
      const expectedYaw = Math.atan2(-snap.wallNormal.x, -snap.wallNormal.z);
      const err = Math.abs(Math.atan2(Math.sin(snap.yaw - expectedYaw), Math.cos(snap.yaw - expectedYaw)));
      assert.ok(err < 0.01, `expected instant yaw alignment (<0.01 rad), got ${err.toFixed(4)} rad`);
      break;
    }
  }
  assert.equal(climbed, true, 'expected player to enter wallclimb from ground');

  // Also test air entry
  const airCtrl = new SwingController(physics, { x: 0, y: 5, z: -0.35 }, Math.PI * 0.4);
  let airClimbed = false;
  for (let i = 0; i < 30; i += 1) {
    const snap = airCtrl.step(1 / 60, input, 0, 0);
    if (snap.mode === 'wallclimb') {
      airClimbed = true;
      assert.ok(snap.wallNormal, 'expected wallNormal on air wallclimb');
      const expectedYaw = Math.atan2(-snap.wallNormal.x, -snap.wallNormal.z);
      const err = Math.abs(Math.atan2(Math.sin(snap.yaw - expectedYaw), Math.cos(snap.yaw - expectedYaw)));
      assert.ok(err < 0.01, `expected instant air yaw alignment (<0.01 rad), got ${err.toFixed(4)} rad`);
      break;
    }
  }
  assert.equal(airClimbed, true, 'expected player to enter wallclimb from air');
});
