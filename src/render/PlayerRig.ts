import * as THREE from 'three';
import {
  WeaveKind,
  type RenderFrameSnapshot,
  type SurfaceBindingSpec,
} from './types.ts';

export type GeometryAttributeBinder = (
  geometry: THREE.BufferGeometry,
  spec: SurfaceBindingSpec,
) => void;

const SUIT_PRIMARY: SurfaceBindingSpec = {
  kind: WeaveKind.Cloth,
  glow: 0,
  grip: 1.0,
  defaultColor: [0.84, 0.14, 0.22],
};

const SUIT_SECONDARY: SurfaceBindingSpec = {
  kind: WeaveKind.Cloth,
  glow: 0,
  grip: 1.0,
  defaultColor: [0.11, 0.14, 0.34],
};

const SUIT_ACCENT: SurfaceBindingSpec = {
  kind: WeaveKind.Cloth,
  glow: 0,
  grip: 1.0,
  defaultColor: [0.09, 0.1, 0.14],
};

const EYE_LENS: SurfaceBindingSpec = {
  kind: WeaveKind.Light,
  glow: 0.35,
  grip: 1.0,
  defaultColor: [0.98, 0.99, 1.0],
};

interface ArmJoints {
  readonly shoulder: THREE.Group;
  readonly elbow: THREE.Group;
  readonly hand: THREE.Group;
  readonly wristAnchor: THREE.Object3D;
}

interface LegJoints {
  readonly hip: THREE.Group;
  readonly knee: THREE.Group;
  readonly foot: THREE.Group;
}

function damp(current: number, target: number, rate: number, dt: number): number {
  return current + (target - current) * (1 - Math.exp(-rate * dt));
}

function dampVec3(target: THREE.Vector3, tx: number, ty: number, tz: number, rate: number, dt: number): void {
  const k = 1 - Math.exp(-rate * dt);
  target.x += (tx - target.x) * k;
  target.y += (ty - target.y) * k;
  target.z += (tz - target.z) * k;
}

function dampEuler(
  euler: THREE.Euler,
  tx: number,
  ty: number,
  tz: number,
  rate: number,
  dt: number,
): void {
  const k = 1 - Math.exp(-rate * dt);
  euler.x += (tx - euler.x) * k;
  euler.y += (ty - euler.y) * k;
  euler.z += (tz - euler.z) * k;
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

function createNoopBinder(): GeometryAttributeBinder {
  return () => {};
}

/**
 * Articulated ~1.76 m tall Spider-Verse-style player character rig with a
 * procedural animation state machine driven strictly by `RenderFrameSnapshot`.
 * Local convention: origin at feet, +Y up, +Z forward, +X left, -X right.
 * Zero per-frame heap allocations in `update()`.
 */
export class PlayerRig {
  readonly root: THREE.Group;
  readonly pelvis: THREE.Group;
  readonly spine: THREE.Group;
  readonly chest: THREE.Group;
  readonly neck: THREE.Group;
  readonly head: THREE.Group;
  readonly leftArm: ArmJoints;
  readonly rightArm: ArmJoints;
  readonly leftLeg: LegJoints;
  readonly rightLeg: LegJoints;

  private readonly material: THREE.Material;
  private readonly bindAttrs: GeometryAttributeBinder;
  private readonly geometries: THREE.BufferGeometry[] = [];

  private stridePhase = 0;
  private currentLeanX = 0;
  private currentLeanZ = 0;
  private rollSpinAngle = 0;
  private flipSpinAngle = 0;
  private wasRolling = false;
  private wasFlipping = false;

  // Reusable scratch math objects (zero per-frame allocations)
  private readonly scratchAnchorLocal = new THREE.Vector3();
  private readonly scratchShoulderWorld = new THREE.Vector3();
  private readonly scratchToAnchor = new THREE.Vector3();
  private readonly scratchChestInvQuat = new THREE.Quaternion();
  private readonly scratchAimQuat = new THREE.Quaternion();
  private readonly scratchDown = new THREE.Vector3(0, -1, 0);
  private readonly scratchEuler = new THREE.Euler(0, 0, 0, 'XYZ');

  constructor(material: THREE.Material, bindAttrs?: GeometryAttributeBinder) {
    this.material = material;
    this.bindAttrs = bindAttrs ?? createNoopBinder();

    this.root = new THREE.Group();
    this.root.name = 'kyiv_player_rig';

    this.pelvis = new THREE.Group();
    this.pelvis.name = 'pelvis';
    this.pelvis.position.set(0, 0.96, 0);
    this.root.add(this.pelvis);

    // Pelvis / hips block
    this.addMesh(
      this.pelvis,
      new THREE.CapsuleGeometry(0.14, 0.12, 5, 10),
      SUIT_SECONDARY,
      0,
      0.01,
      0,
    ).rotation.z = Math.PI / 2;

    // Waist belt accent
    this.addMesh(
      this.pelvis,
      new THREE.CylinderGeometry(0.155, 0.15, 0.055, 12),
      SUIT_ACCENT,
      0,
      0.075,
      0,
    );

    // Spine -> Chest
    this.spine = new THREE.Group();
    this.spine.name = 'spine';
    this.spine.position.set(0, 0.09, 0);
    this.pelvis.add(this.spine);

    // Abdomen (tapered navy sides + slightly proud crimson center stripe to avoid z-fighting)
    this.addMesh(
      this.spine,
      new THREE.CylinderGeometry(0.142, 0.122, 0.2, 12),
      SUIT_SECONDARY,
      0,
      0.1,
      0,
    );
    this.addMesh(
      this.spine,
      new THREE.BoxGeometry(0.12, 0.205, 0.16),
      SUIT_PRIMARY,
      0,
      0.1,
      0.085,
    );

    this.chest = new THREE.Group();
    this.chest.name = 'chest';
    this.chest.position.set(0, 0.21, 0);
    this.spine.add(this.chest);

    // Upper ribcage
    const ribcage = this.addMesh(
      this.chest,
      new THREE.CapsuleGeometry(0.175, 0.16, 6, 12),
      SUIT_PRIMARY,
      0,
      0.13,
      0,
    );
    ribcage.scale.set(1.16, 1.0, 0.8);

    // Sculpted shoulder caps
    for (const side of [1, -1] as const) {
      const cap = this.addMesh(
        this.chest,
        new THREE.SphereGeometry(0.088, 10, 8),
        SUIT_PRIMARY,
        side * 0.225,
        0.225,
        0,
      );
      cap.scale.set(1.05, 0.9, 0.95);
    }

    // Front and back spider emblems (dark diamond + splayed legs)
    this.buildEmblem(this.chest, 0.13, 0.15, 1);
    this.buildEmblem(this.chest, 0.13, -0.145, -1);

    // Neck & Head
    this.neck = new THREE.Group();
    this.neck.name = 'neck';
    this.neck.position.set(0, 0.285, 0.01);
    this.chest.add(this.neck);

    this.addMesh(
      this.neck,
      new THREE.CylinderGeometry(0.055, 0.065, 0.1, 8),
      SUIT_PRIMARY,
      0,
      0.04,
      0,
    );

    this.head = new THREE.Group();
    this.head.name = 'head';
    this.head.position.set(0, 0.155, 0.015);
    this.neck.add(this.head);

    const skull = this.addMesh(
      this.head,
      new THREE.SphereGeometry(0.125, 14, 12),
      SUIT_PRIMARY,
      0,
      0.01,
      0,
    );
    skull.scale.set(0.9, 1.08, 0.98);

    // Angular luminous white eye lenses with dark rims (facing +Z)
    for (const side of [1, -1] as const) {
      const rim = this.addMesh(
        this.head,
        new THREE.BoxGeometry(0.058, 0.04, 0.024),
        SUIT_ACCENT,
        side * 0.046,
        0.022,
        0.105,
      );
      rim.rotation.set(-0.08, side * 0.34, side * 0.32);

      const lens = this.addMesh(
        this.head,
        new THREE.BoxGeometry(0.044, 0.028, 0.022),
        EYE_LENS,
        side * 0.046,
        0.022,
        0.112,
      );
      lens.rotation.set(-0.08, side * 0.34, side * 0.32);
    }

    // Arms: +X = left (hand = +1), -X = right (hand = -1)
    this.leftArm = this.buildArm(1, 'left');
    this.rightArm = this.buildArm(-1, 'right');

    // Legs: +X = left, -X = right
    this.leftLeg = this.buildLeg(1, 'left');
    this.rightLeg = this.buildLeg(-1, 'right');
  }

  private buildEmblem(parent: THREE.Group, y: number, z: number, facing: 1 | -1): void {
    const emblem = new THREE.Group();
    emblem.position.set(0, y, z);
    emblem.rotation.y = facing === 1 ? 0 : Math.PI;
    parent.add(emblem);

    this.addMesh(emblem, new THREE.BoxGeometry(0.05, 0.075, 0.015), SUIT_ACCENT, 0, 0, 0);
    for (const sx of [1, -1] as const) {
      const upper = this.addMesh(
        emblem,
        new THREE.BoxGeometry(0.075, 0.016, 0.012),
        SUIT_ACCENT,
        sx * 0.045,
        0.032,
        0,
      );
      upper.rotation.z = sx * 0.65;

      const lower = this.addMesh(
        emblem,
        new THREE.BoxGeometry(0.08, 0.016, 0.012),
        SUIT_ACCENT,
        sx * 0.048,
        -0.028,
        0,
      );
      lower.rotation.z = -sx * 0.72;
    }
  }

  private buildArm(side: 1 | -1, label: string): ArmJoints {
    const shoulder = new THREE.Group();
    shoulder.name = `${label}_shoulder`;
    shoulder.position.set(side * 0.245, 0.215, 0);
    this.chest.add(shoulder);

    // Upper arm (navy underside + crimson cap)
    this.addMesh(
      shoulder,
      new THREE.CapsuleGeometry(0.055, 0.21, 4, 8),
      SUIT_SECONDARY,
      0,
      -0.145,
      0,
    );

    const elbow = new THREE.Group();
    elbow.name = `${label}_elbow`;
    elbow.position.set(0, -0.285, 0);
    shoulder.add(elbow);

    // Forearm (crimson glove)
    this.addMesh(
      elbow,
      new THREE.CapsuleGeometry(0.046, 0.2, 4, 8),
      SUIT_PRIMARY,
      0,
      -0.135,
      0,
    );

    const hand = new THREE.Group();
    hand.name = `${label}_hand`;
    hand.position.set(0, -0.265, 0);
    elbow.add(hand);

    this.addMesh(hand, new THREE.SphereGeometry(0.048, 8, 6), SUIT_PRIMARY, 0, -0.025, 0.01);

    const wristAnchor = new THREE.Object3D();
    wristAnchor.name = `${label}_wrist_anchor`;
    wristAnchor.position.set(0, -0.015, 0.045);
    hand.add(wristAnchor);

    return { shoulder, elbow, hand, wristAnchor };
  }

  private buildLeg(side: 1 | -1, label: string): LegJoints {
    const hip = new THREE.Group();
    hip.name = `${label}_hip`;
    hip.position.set(side * 0.115, -0.02, 0);
    this.pelvis.add(hip);

    // Thigh (navy)
    this.addMesh(hip, new THREE.CapsuleGeometry(0.078, 0.31, 4, 10), SUIT_SECONDARY, 0, -0.21, 0);

    const knee = new THREE.Group();
    knee.name = `${label}_knee`;
    knee.position.set(0, -0.43, 0);
    hip.add(knee);

    // Shin (crimson boot)
    this.addMesh(knee, new THREE.CapsuleGeometry(0.062, 0.31, 4, 10), SUIT_PRIMARY, 0, -0.2, 0);

    const foot = new THREE.Group();
    foot.name = `${label}_foot`;
    foot.position.set(0, -0.43, 0);
    knee.add(foot);

    const boot = this.addMesh(
      foot,
      new THREE.BoxGeometry(0.105, 0.075, 0.21),
      SUIT_PRIMARY,
      0,
      -0.02,
      0.045,
    );
    boot.position.y = -0.025;

    return { hip, knee, foot };
  }

  private addMesh(
    parent: THREE.Object3D,
    geometry: THREE.BufferGeometry,
    spec: SurfaceBindingSpec,
    x: number,
    y: number,
    z: number,
  ): THREE.Mesh {
    this.bindAttrs(geometry, spec);
    this.geometries.push(geometry);
    const mesh = new THREE.Mesh(geometry, this.material);
    mesh.position.set(x, y, z);
    parent.add(mesh);
    return mesh;
  }

  /**
   * Updates all joint transforms from an immutable `RenderFrameSnapshot`.
   * Zero per-frame heap allocations.
   */
  update(snapshot: RenderFrameSnapshot): void {
    const dt = clamp(snapshot.dt, 0.001, 0.05);
    const speed3 = Math.hypot(
      snapshot.playerVelocity.x,
      snapshot.playerVelocity.y,
      snapshot.playerVelocity.z,
    );
    const planarSpeed = snapshot.runSpeed ?? Math.hypot(
      snapshot.playerVelocity.x,
      snapshot.playerVelocity.z,
    );
    const mode = snapshot.mode;
    const move = snapshot.move ?? null;
    const modeAge = snapshot.modeAge ?? 0;
    const releaseAge = snapshot.releaseAge ?? 99;
    const hang = snapshot.hang ?? 0;
    const diving = snapshot.diving;

    this.root.position.set(
      snapshot.playerPosition.x,
      snapshot.playerPosition.y,
      snapshot.playerPosition.z,
    );

    // Target body lean & orientation
    let targetLeanX = 0;
    let targetLeanZ = 0;
    let pelvisX = 0;
    let pelvisY = 0.96;
    let pelvisZ = 0;
    let pelvisRotX = 0;
    let pelvisRotY = 0;
    let pelvisRotZ = 0;
    let spineRotX = 0;
    let spineRotY = 0;
    let chestRotX = 0;
    let chestRotY = 0;
    let headRotX = 0;
    let headRotY = 0;

    // Default neutral athletic arm/leg targets (Euler XYZ)
    let lShX = 0.1;
    let lShY = 0;
    let lShZ = 0.16;
    let lElX = -0.3;
    let rShX = 0.1;
    let rShY = 0;
    let rShZ = -0.16;
    let rElX = -0.3;

    let lHipX = 0.08;
    let lHipZ = 0.04;
    let lKneeX = 0.18;
    let lFootX = -0.12;
    let rHipX = -0.08;
    let rHipZ = -0.04;
    let rKneeX = 0.18;
    let rFootX = -0.12;

    const isRolling = mode === 'land' && move === 'roll';
    const isFlipping = mode === 'air' && !diving && releaseAge < 0.62 && speed3 > 8;

    if (isRolling) {
      if (!this.wasRolling) {
        this.rollSpinAngle = 0;
      }
      this.rollSpinAngle = Math.min(Math.PI * 2, this.rollSpinAngle + dt * 11.5);
    } else {
      this.rollSpinAngle = 0;
    }
    this.wasRolling = isRolling;

    if (isFlipping) {
      if (!this.wasFlipping) {
        this.flipSpinAngle = 0;
      }
      this.flipSpinAngle = Math.min(Math.PI * 2, this.flipSpinAngle + dt * 10.2);
    } else {
      this.flipSpinAngle = 0;
    }
    this.wasFlipping = isFlipping;

    if (diving) {
      // Steep head-first plunge, arms swept tightly back, legs trailing
      const flutter = Math.sin(snapshot.time * 18) * 0.08;
      targetLeanX = 1.24;
      pelvisY = 0.96;
      spineRotX = 0.14;
      chestRotX = 0.1;
      headRotX = -0.75;
      lShX = 2.65;
      lShZ = 0.28 + flutter * 0.4;
      lElX = -0.25;
      rShX = 2.65;
      rShZ = -0.28 - flutter * 0.4;
      rElX = -0.25;
      lHipX = 0.12 + flutter;
      lKneeX = 0.15;
      lFootX = 0.4;
      rHipX = 0.12 - flutter;
      rKneeX = 0.18;
      rFootX = 0.4;
    } else if (mode === 'swing') {
      // Dynamic swinging pose: lean into velocity, legs tuck on upswing, free arm counterbalances
      const tension = snapshot.webTension;
      const rising = snapshot.playerVelocity.y > 0.5;
      targetLeanX = clamp(0.18 + speed3 * 0.011 + (rising ? -0.1 : 0.12), -0.1, 0.58);
      targetLeanZ = clamp(-snapshot.webHand * (0.14 + tension * 0.18), -0.35, 0.35);
      pelvisY = 0.98;
      pelvisRotX = rising ? -0.18 : 0.15;
      spineRotX = 0.12;
      chestRotY = -snapshot.webHand * 0.18;
      headRotX = -0.22;

      const tuck = rising ? 1.0 : 0.35;
      lHipX = -0.55 - tuck * 0.45;
      lKneeX = 0.85 + tuck * 0.65;
      lFootX = 0.2;
      rHipX = -0.35 - tuck * 0.3;
      rKneeX = 0.6 + tuck * 0.55;
      rFootX = 0.25;

      // Free arm sweeps out for counterbalance
      if (snapshot.webHand === 1) {
        rShX = 0.45;
        rShZ = -0.85;
        rElX = -0.5;
      } else {
        lShX = 0.45;
        lShZ = 0.85;
        lElX = -0.5;
      }
    } else if (mode === 'climb') {
      // Spider-Man wall-climb / wall-cling pose (facing into the wall along +Z)
      if (speed3 < 0.35) {
        const breathe = Math.sin(snapshot.time * 2.4);
        pelvisZ = 0.12;
        pelvisY = 0.94 + breathe * 0.01;
        spineRotX = -0.1;
        chestRotX = -0.05;
        headRotX = -0.35;
        lHipX = -0.92;
        lHipZ = 0.52;
        lKneeX = 1.45;
        lFootX = -0.45;
        rHipX = -0.82;
        rHipZ = -0.52;
        rKneeX = 1.38;
        rFootX = -0.45;
        lShX = -2.05;
        lShZ = 0.62;
        lElX = -0.68;
        rShX = -1.92;
        rShZ = -0.62;
        rElX = -0.72;
      } else {
        this.stridePhase += dt * (4.2 + clamp(speed3 * 0.75, 0, 7.5));
        const s = Math.sin(this.stridePhase);
        pelvisZ = 0.12;
        pelvisY = 0.94 + Math.abs(Math.cos(this.stridePhase)) * 0.03;
        pelvisRotZ = s * 0.08;
        spineRotX = -0.1;
        chestRotY = -s * 0.16;
        headRotX = -0.35;
        // Diagonal opposite limbs advance together
        lHipX = -0.85 + s * 0.48;
        lHipZ = 0.46;
        lKneeX = 1.25 - s * 0.45;
        lFootX = -0.4;
        rHipX = -0.85 - s * 0.48;
        rHipZ = -0.46;
        rKneeX = 1.25 + s * 0.45;
        rFootX = -0.4;
        lShX = -1.95 + s * 0.55;
        lShZ = 0.58;
        lElX = -0.65 - Math.max(0, -s) * 0.45;
        rShX = -1.95 - s * 0.55;
        rShZ = -0.58;
        rElX = -0.65 - Math.max(0, s) * 0.45;
      }
    } else if (mode === 'wall') {
      // Rapid high-knee wall-run banked away from the wall normal
      this.stridePhase += dt * (11 + clamp(speed3 * 0.45, 0, 8));
      const s = Math.sin(this.stridePhase);
      targetLeanX = 0.28;
      if (snapshot.wallNormal) {
        const rightX = Math.cos(snapshot.playerYaw);
        const rightZ = -Math.sin(snapshot.playerYaw);
        const sideDot = snapshot.wallNormal.x * rightX + snapshot.wallNormal.z * rightZ;
        targetLeanZ = clamp(sideDot * 0.48, -0.5, 0.5);
      } else {
        targetLeanZ = 0.32;
      }
      pelvisY = 0.96 + Math.abs(Math.cos(this.stridePhase)) * 0.05;
      spineRotX = 0.18;
      chestRotY = -s * 0.2;
      headRotX = -0.2;
      lHipX = -0.35 + s * 0.8;
      lKneeX = Math.max(0.2, 0.7 - s * 0.65);
      rHipX = -0.35 - s * 0.8;
      rKneeX = Math.max(0.2, 0.7 + s * 0.65);
      lShX = -s * 0.85;
      lShZ = 0.3;
      lElX = -1.1;
      rShX = s * 0.85;
      rShZ = -0.3;
      rElX = -1.1;
    } else if (mode === 'land') {
      const impactScale = clamp(snapshot.landingImpact / 18, 0.25, 1.0);
      if (isRolling) {
        // 360-degree tucked forward somersault
        pelvisY = 0.58 + Math.sin(this.rollSpinAngle * 0.5) * 0.12;
        pelvisRotX = this.rollSpinAngle;
        spineRotX = 0.55;
        chestRotX = 0.35;
        headRotX = 0.35;
        lHipX = -1.35;
        lKneeX = 1.95;
        rHipX = -1.35;
        rKneeX = 1.95;
        lShX = -0.95;
        lShZ = 0.28;
        lElX = -1.4;
        rShX = -0.95;
        rShZ = -0.28;
        rElX = -1.4;
      } else {
        // Classic 3-point superhero landing crouch
        pelvisY = 0.96 - impactScale * 0.38;
        spineRotX = 0.38 + impactScale * 0.25;
        chestRotX = 0.2;
        headRotX = -0.45;
        lHipX = -1.05 - impactScale * 0.25;
        lKneeX = 1.35 + impactScale * 0.35;
        lFootX = -0.3;
        rHipX = -0.45 - impactScale * 0.2;
        rKneeX = 1.1 + impactScale * 0.35;
        rFootX = -0.3;
        rShX = -0.85;
        rShZ = -0.15;
        rElX = -0.25;
        lShX = 0.35;
        lShZ = 0.65;
        lElX = -0.7;
      }
    } else if (mode === 'jump') {
      // Explosive upward knee drive + reaching arms
      targetLeanX = 0.16;
      pelvisY = 1.0;
      spineRotX = -0.06;
      chestRotX = -0.08;
      headRotX = -0.15;
      lHipX = -0.95;
      lKneeX = 1.35;
      rHipX = 0.3;
      rKneeX = 0.45;
      lShX = -1.25;
      lShZ = 0.45;
      lElX = -0.55;
      rShX = 0.55;
      rShZ = -0.5;
      rElX = -0.85;
    } else if (mode === 'air') {
      if (isFlipping) {
        // Smooth tucked front-flip immediately after a swing release
        pelvisRotX = this.flipSpinAngle;
        spineRotX = 0.42;
        chestRotX = 0.3;
        headRotX = 0.25;
        lHipX = -1.2;
        lKneeX = 1.85;
        rHipX = -1.2;
        rKneeX = 1.85;
        lShX = -0.85;
        lShZ = 0.35;
        lElX = -1.3;
        rShX = -0.85;
        rShZ = -0.35;
        rElX = -1.3;
      } else {
        // Acrobatic float at apex -> open falling brace on descent
        const ascending = snapshot.playerVelocity.y > 0.5;
        const floatBlend = clamp(hang + (ascending ? 0.5 : 0), 0, 1);
        targetLeanX = ascending ? 0.14 : -0.1;
        spineRotX = ascending ? 0.12 : -0.08;
        headRotX = ascending ? -0.1 : 0.12;
        lHipX = -0.38 - floatBlend * 0.42;
        lKneeX = 0.55 + floatBlend * 0.7;
        rHipX = -0.12 - floatBlend * 0.25;
        rKneeX = 0.35 + floatBlend * 0.45;
        lShX = ascending ? -0.6 : -0.35;
        lShZ = 0.65 + (1 - floatBlend) * 0.35;
        lElX = -0.65;
        rShX = ascending ? 0.3 : -0.35;
        rShZ = -0.65 - (1 - floatBlend) * 0.35;
        rElX = -0.65;
      }
    } else if (move === 'skid') {
      // Braking slide: low center of mass, front leg braced, torso leaned back
      pelvisY = 0.78;
      targetLeanX = -0.32;
      spineRotX = -0.12;
      headRotX = 0.28;
      lHipX = -0.85;
      lKneeX = 0.35;
      lFootX = 0.35;
      rHipX = 0.3;
      rKneeX = 0.95;
      lShX = -0.35;
      lShZ = 0.95;
      lElX = -0.45;
      rShX = -0.2;
      rShZ = -0.95;
      rElX = -0.45;
    } else if (planarSpeed >= 0.4) {
      // Walk / Run / Sprint cycle scaled by horizontal speed
      const runFactor = clamp((planarSpeed - 0.4) / 11.6, 0, 1);
      this.stridePhase += dt * (4.6 + runFactor * 8.2);
      const s = Math.sin(this.stridePhase);
      const c = Math.cos(this.stridePhase);

      targetLeanX = 0.08 + runFactor * 0.28;
      pelvisY = 0.94 + Math.abs(c) * (0.025 + runFactor * 0.045);
      pelvisRotY = -s * (0.08 + runFactor * 0.14);
      spineRotX = 0.08 + runFactor * 0.12;
      spineRotY = s * (0.1 + runFactor * 0.16);
      chestRotY = s * (0.08 + runFactor * 0.12);
      headRotX = -0.12 - runFactor * 0.12;

      const legAmp = 0.42 + runFactor * 0.52;
      lHipX = -s * legAmp;
      lKneeX = 0.18 + Math.max(0, s) * (0.45 + runFactor * 0.65);
      lFootX = -lHipX * 0.25;
      rHipX = s * legAmp;
      rKneeX = 0.18 + Math.max(0, -s) * (0.45 + runFactor * 0.65);
      rFootX = -rHipX * 0.25;

      const armAmp = 0.38 + runFactor * 0.6;
      lShX = s * armAmp;
      lShZ = 0.14 + runFactor * 0.1;
      lElX = -0.38 - runFactor * 0.65 - Math.max(0, -s) * 0.3;
      rShX = -s * armAmp;
      rShZ = -0.14 - runFactor * 0.1;
      rElX = -0.38 - runFactor * 0.65 - Math.max(0, s) * 0.3;
    } else {
      // Athletic idle stance with subtle breathing & weight shift
      const breathe = Math.sin(snapshot.time * 2.1);
      const shift = Math.sin(snapshot.time * 0.85) * 0.015;
      pelvisX = shift;
      pelvisY = 0.935 + breathe * 0.008;
      pelvisRotZ = -shift * 1.4;
      spineRotX = 0.05 + breathe * 0.018;
      chestRotX = breathe * 0.02;
      headRotY = Math.sin(snapshot.time * 0.55) * 0.08;
      lHipX = -0.12;
      lHipZ = 0.09;
      lKneeX = 0.22;
      lFootX = -0.1;
      rHipX = 0.06;
      rHipZ = -0.09;
      rKneeX = 0.18;
      rFootX = -0.12;
      lShX = 0.08;
      lShZ = 0.2 + breathe * 0.02;
      lElX = -0.45;
      rShX = 0.04;
      rShZ = -0.2 - breathe * 0.02;
      rElX = -0.45;
    }

    // Smooth root orientation and joint rotations
    const poseRate = mode === 'land' && modeAge < 0.1 ? 26 : 14;
    this.currentLeanX = damp(this.currentLeanX, targetLeanX, 12, dt);
    this.currentLeanZ = damp(this.currentLeanZ, targetLeanZ, 12, dt);
    this.root.rotation.set(this.currentLeanX, snapshot.playerYaw, this.currentLeanZ, 'YXZ');

    dampVec3(this.pelvis.position, pelvisX, pelvisY, pelvisZ, poseRate, dt);
    dampEuler(this.pelvis.rotation, pelvisRotX, pelvisRotY, pelvisRotZ, poseRate, dt);
    dampEuler(this.spine.rotation, spineRotX, spineRotY, 0, poseRate, dt);
    dampEuler(this.chest.rotation, chestRotX, chestRotY, 0, poseRate, dt);
    dampEuler(this.head.rotation, headRotX, headRotY, 0, poseRate, dt);

    dampEuler(this.leftLeg.hip.rotation, lHipX, 0, lHipZ, poseRate, dt);
    dampEuler(this.leftLeg.knee.rotation, lKneeX, 0, 0, poseRate, dt);
    dampEuler(this.leftLeg.foot.rotation, lFootX, 0, 0, poseRate, dt);

    dampEuler(this.rightLeg.hip.rotation, rHipX, 0, rHipZ, poseRate, dt);
    dampEuler(this.rightLeg.knee.rotation, rKneeX, 0, 0, poseRate, dt);
    dampEuler(this.rightLeg.foot.rotation, rFootX, 0, 0, poseRate, dt);

    // Update non-aimed arms first
    const aimLeft = mode === 'swing' && snapshot.webActive && snapshot.webAnchor !== null && snapshot.webHand === 1;
    const aimRight = mode === 'swing' && snapshot.webActive && snapshot.webAnchor !== null && snapshot.webHand === -1;

    if (!aimLeft) {
      dampEuler(this.leftArm.shoulder.rotation, lShX, lShY, lShZ, poseRate, dt);
      dampEuler(this.leftArm.elbow.rotation, lElX, 0, 0, poseRate, dt);
    }
    if (!aimRight) {
      dampEuler(this.rightArm.shoulder.rotation, rShX, rShY, rShZ, poseRate, dt);
      dampEuler(this.rightArm.elbow.rotation, rElX, 0, 0, poseRate, dt);
    }

    // Refresh world matrices so aiming & wrist attachment are exact this frame
    this.root.updateMatrixWorld(true);

    if ((aimLeft || aimRight) && snapshot.webAnchor !== null) {
      const arm = aimLeft ? this.leftArm : this.rightArm;
      arm.shoulder.getWorldPosition(this.scratchShoulderWorld);
      this.scratchToAnchor.set(
        snapshot.webAnchor.x - this.scratchShoulderWorld.x,
        snapshot.webAnchor.y - this.scratchShoulderWorld.y,
        snapshot.webAnchor.z - this.scratchShoulderWorld.z,
      );
      if (this.scratchToAnchor.lengthSq() > 0.0001) {
        this.scratchToAnchor.normalize();
        this.chest.getWorldQuaternion(this.scratchChestInvQuat).invert();
        this.scratchAnchorLocal.copy(this.scratchToAnchor).applyQuaternion(this.scratchChestInvQuat).normalize();
        // Arm points along local -Y at identity rotation
        this.scratchAimQuat.setFromUnitVectors(this.scratchDown, this.scratchAnchorLocal);
        this.scratchEuler.setFromQuaternion(this.scratchAimQuat, 'XYZ');
        dampEuler(
          arm.shoulder.rotation,
          this.scratchEuler.x,
          this.scratchEuler.y,
          this.scratchEuler.z,
          24,
          dt,
        );
        dampEuler(arm.elbow.rotation, -0.14, 0, 0, 22, dt);
        this.root.updateMatrixWorld(true);
      }
    }
  }

  getWristWorldPosition(hand: -1 | 1, out: THREE.Vector3): THREE.Vector3 {
    const arm = hand === -1 ? this.rightArm : this.leftArm;
    return arm.wristAnchor.getWorldPosition(out);
  }

  dispose(): void {
    for (const geom of this.geometries) {
      geom.dispose();
    }
    this.geometries.length = 0;
  }
}
