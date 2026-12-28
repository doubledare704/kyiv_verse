import assert from 'node:assert/strict';
import test from 'node:test';
import { MeshBasicMaterial, Vector3 } from 'three';
import { PlayerRig } from '../../src/render/PlayerRig.ts';
import { northRimAngle, worldToRadar } from '../../src/ui/Minimap.ts';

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
