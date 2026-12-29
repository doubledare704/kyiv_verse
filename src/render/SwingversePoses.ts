/**
 * Procedural swinging, flying/diving, and wall-crawling pose engine ported
 * from `earthtojake/swingverse` (MIT):
 *   - `src/player/movement.js` (skeleton bind solver + 2-bone leg IK)
 *   - `src/player/acrobat.js` (`swing()`, `plunge()`, `wall()`, `plant()`, `pull()`)
 *   - `src/player/hang.js` (4 aerial crest-to-descent shapes)
 *   - `src/player/coast.js` (high-speed forward release glide curve)
 *
 * Generalized to level both A-pose (Carla) and T-pose (Nathan, Manuel, Sophia)
 * Renderpeople rest skeletons dynamically from their bind matrices.
 */

import * as THREE from 'three';
import type { RenderFrameSnapshot } from './types.ts';

const D = Math.PI / 180;
const PI = Math.PI;
const TAU = Math.PI * 2;
const X_AXIS = new THREE.Vector3(1, 0, 0);
const Y_AXIS = new THREE.Vector3(0, 1, 0);
const Z_AXIS = new THREE.Vector3(0, 0, 1);

const clamp = THREE.MathUtils.clamp;
const sat = (x: number): number => clamp(x, 0, 1);
const mix = (a: number, b: number, t: number): number => a + (b - a) * t;
const smooth = (edge0: number, edge1: number, x: number): number => {
  const t = sat((x - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
};

const pitchQ = (deg: number): THREE.Quaternion =>
  new THREE.Quaternion().setFromAxisAngle(X_AXIS, deg * D);
const yawQ = (deg: number): THREE.Quaternion =>
  new THREE.Quaternion().setFromAxisAngle(Y_AXIS, deg * D);
const rollQ = (deg: number): THREE.Quaternion =>
  new THREE.Quaternion().setFromAxisAngle(Z_AXIS, deg * D);
const aimEuler = (pitchRad: number, yawRad: number, rollRad: number): THREE.Quaternion =>
  new THREE.Quaternion().setFromEuler(new THREE.Euler(pitchRad, yawRad, rollRad, 'YXZ'));

const sideKey = (side: 1 | -1): '_l' | '_r' => (side > 0 ? '_l' : '_r');

const DIGITS: readonly (readonly [string, number, number, number])[] = [
  ['index', -0.035, 0.88, -5],
  ['middle', 0.045, 0.945, -1],
  ['ring', 0.121, 0.955, 3],
  ['pinky', 0.07, 0.946, 8],
  ['thumb', 0.012, 0.267, 4],
];
const KNUCKLES: readonly number[] = [0, 30, 62, 40];

const PRESS_FINGERS: Readonly<Record<string, readonly [number, number, number]>> = {
  index: [0, -4, -8],
  middle: [1, -10, -13],
  ring: [2, -13, -17],
  pinky: [8, -5, -10],
};

// Aerial hang shapes from `hang.js`: [torso, backLeg, frontLeg, nearArm, farArm]
type HangShapePair = readonly [
  readonly [
    readonly [number, number, number, number, number, number],
    readonly [number, number, number, number, number, number],
    readonly [number, number, number, number, number, number],
    readonly [number, number, number, number, number, number, number],
    readonly [number, number, number, number, number, number, number],
  ],
  readonly [
    readonly [number, number, number, number, number, number],
    readonly [number, number, number, number, number, number],
    readonly [number, number, number, number, number, number],
    readonly [number, number, number, number, number, number, number],
    readonly [number, number, number, number, number, number, number],
  ],
];

const HANG_SHAPES: readonly HangShapePair[] = [
  // Arch
  [
    [
      [-16, 13, 12, -13, -15, -10],
      [-27, 13, 6, 31, 34, 5],
      [68, 24, 46, 112, 10, -7],
      [152, 38, 8, 22, 0.03, 16, -17],
      [-48, 58, 4, 24, 0.05, 11, -13],
    ],
    [
      [9, 7, 7, 6, -9, 10],
      [-12, 12, 6, 44, 29, 5],
      [50, 20, 30, 90, 14, -6],
      [104, 46, 8, 24, 0.06, 14, -14],
      [-36, 52, 5, 24, 0.08, 10, -12],
    ],
  ],
  // Hurdle
  [
    [
      [21, -6, -13, 7, -21, -4],
      [-47, 9, 5, 71, 31, 4],
      [86, 11, 10, 24, 6, -5],
      [74, 27, 16, 41, 0.31, 14, -6],
      [-56, 42, 7, 27, 0.22, 9, -13],
    ],
    [
      [30, -4, -8, 9, -12, 8],
      [-24, 11, 6, 52, 28, 4],
      [66, 14, 12, 57, 11, -6],
      [48, 34, 13, 36, 0.22, 13, -9],
      [-42, 46, 6, 26, 0.16, 9, -13],
    ],
  ],
  // Float
  [
    [
      [-9, -14, 8, 14, 10, -17],
      [22, 14, 10, 24, 17, 4],
      [80, 30, 40, 96, 7, -6],
      [30, 128, 5, 13, 0.04, 13, -19],
      [-30, 38, 3, 17, 0.06, 9, -15],
    ],
    [
      [6, -8, 6, 12, 7, 2],
      [20, 13, 8, 36, 22, 4],
      [60, 24, 24, 84, 10, -6],
      [16, 92, 7, 19, 0.07, 12, -15],
      [-23, 44, 5, 21, 0.09, 9, -13],
    ],
  ],
  // Star
  [
    [
      [4, 23, -9, -4, 13, -6],
      [-9, 44, 8, 12, 27, 6],
      [21, 48, 12, 31, 19, -7],
      [38, 112, 3, 9, 0.02, 18, -12],
      [-17, 96, 3, 12, 0.03, 12, -15],
    ],
    [
      [14, 12, -5, 4, 8, 6],
      [-11, 21, 7, 36, 26, 5],
      [42, 22, 12, 72, 13, -6],
      [22, 81, 6, 18, 0.05, 15, -13],
      [-24, 74, 4, 19, 0.07, 10, -13],
    ],
  ],
];

function curve6(
  u: number,
  k0: number,
  k1: number,
  k2: number,
  k3: number,
  k4: number,
  k5: number,
): number {
  const keys = [k0, k1, k2, k3, k4, k5];
  const x = clamp(u, 0, 1) * 5;
  const i = Math.min(4, Math.floor(x));
  const t = x - i;
  const p = keys[i]!;
  const q = keys[i + 1]!;
  const before = i > 0 ? 0.5 * (q - keys[i - 1]!) : 0;
  const after = i < 4 ? 0.5 * (keys[i + 2]! - p) : 0;
  return mix(p, q, t * t * (3 - 2 * t)) + t * (1 - t) * ((1 - t) * before - t * after);
}

function stroke(angle: number, speed: number): number {
  const s = clamp(speed, -1.5, 1.5);
  return Math.sin(angle) + 0.16 * s * Math.sin(2 * angle);
}

interface JointData {
  readonly name: string;
  readonly bone: THREE.Object3D;
  readonly parent: JointData | null;
  /** Rest position in model space (meters, feet at y=0, +Z forward). */
  readonly p: THREE.Vector3;
  /** Rest rotation in model space. */
  readonly q: THREE.Quaternion;
  /** Parent object's rest rotation in model space (captures non-bone Armature rotation). */
  readonly parentWorldQuat: THREE.Quaternion;
  /** Inverse of `parentWorldQuat`. */
  readonly parentWorldQuatInv: THREE.Quaternion;
  /** Current posed rotation in model space. */
  readonly goal: THREE.Quaternion;
  /** Original local rest quaternion (for Mixamo restore / finger curling). */
  readonly restLocalQuat: THREE.Quaternion;
  /** Original local rest position (for hip / toe restore). */
  readonly restLocalPos: THREE.Vector3;
  /** Frame stamp of the last pose/propagation pass that updated `goal`. */
  posedStamp: number;
}

interface ArmRestData {
  readonly upper: number;
  readonly fore: number;
  readonly level: THREE.Quaternion;
  readonly bend: THREE.Quaternion;
  readonly clavicle: THREE.Vector3;
  readonly socket: THREE.Vector3;
}

interface LegIkSolver {
  readonly side: 1 | -1;
  readonly socket: THREE.Vector3;
  readonly reach: number;
  solve(
    start: THREE.Vector3,
    end: THREE.Vector3,
    yawRad: number,
    pitchRad: number,
    bendRad: number,
    kneeRad: number,
  ): void;
}

function canonicalName(rawName: string): string {
  const markers = [
    'root',
    'hip',
    'spine_01',
    'spine_02',
    'spine_03',
    'neck',
    'head',
    'shoulder_l',
    'upperarm_l',
    'lowerarm_l',
    'hand_l',
    'shoulder_r',
    'upperarm_r',
    'lowerarm_r',
    'hand_r',
    'upperleg_l',
    'lowerleg_l',
    'foot_l',
    'ball_l',
    'upperleg_r',
    'lowerleg_r',
    'foot_r',
    'ball_r',
  ];
  for (const m of markers) {
    if (rawName === m || rawName.endsWith(`_${m}`)) return m;
  }
  for (const [digit] of DIGITS) {
    for (const sfx of ['_l', '_r']) {
      for (let j = 1; j <= 3; j++) {
        const key = `${digit}_0${j}${sfx}`;
        if (rawName === key || rawName.endsWith(`_${key}`)) return key;
      }
    }
  }
  return rawName;
}

/**
 * Ported procedural pose controller for swinging, flying/diving, and wall
 * crawling on Renderpeople-compatible `SkinnedMesh` skeletons.
 */
export class SwingversePoseController {
  private readonly joints = new Map<string, JointData>();
  private readonly boneList: JointData[] = [];
  private readonly arms = new Map<1 | -1, ArmRestData>();
  private readonly legs: LegIkSolver[] = [];
  private readonly valid: boolean;

  private readonly chest = new THREE.Quaternion();
  private readonly shoulderPos = new THREE.Vector3();
  private readonly pelvisPos = new THREE.Vector3();

  // Persistent animation state
  private swingStyle = 0;
  private diveStyle = 0;
  private hangShape = 0;
  private lastMode = '';
  private wasDiving = false;
  private wasWebActive = false;
  private lastYaw = 0;
  private bank = 0;
  private diveAge = 0;
  private carried = 0;
  private climbCycle = 0;
  private variation = 0.37;
  private leadFoot: 1 | -1 = 1;
  private frameStamp = 0;

  // Scratch vectors & quaternions reused across frames
  private readonly scratchAnchorLocal = new THREE.Vector3();
  private readonly scratchLine = new THREE.Vector3();
  private readonly scratchMat4 = new THREE.Matrix4();
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchHipOffset = new THREE.Vector3();
  private readonly scratchPrevQuats = new Map<string, THREE.Quaternion>();

  constructor(modelRoot: THREE.Object3D) {
    modelRoot.updateMatrixWorld(true);
    const rootInv = modelRoot.matrixWorld.clone().invert();
    const tmpScale = new THREE.Vector3();
    const tmpWorld = new THREE.Matrix4();

    // Collect bones in hierarchy order so parents are always added before children
    const boneByObj = new Map<THREE.Object3D, JointData>();
    const visit = (obj: THREE.Object3D): void => {
      if (obj instanceof THREE.Bone) {
        const name = canonicalName(obj.name);
        tmpWorld.multiplyMatrices(rootInv, obj.matrixWorld);
        const p = new THREE.Vector3();
        const q = new THREE.Quaternion();
        tmpWorld.decompose(p, q, tmpScale);
        const parentWorldQuat = new THREE.Quaternion();
        if (obj.parent && obj.parent !== modelRoot) {
          tmpWorld.multiplyMatrices(rootInv, obj.parent.matrixWorld);
          tmpWorld.decompose(new THREE.Vector3(), parentWorldQuat, tmpScale);
        }
        const parentWorldQuatInv = parentWorldQuat.clone().invert();
        let parent: JointData | null = null;
        let cur = obj.parent;
        while (cur) {
          const found = boneByObj.get(cur);
          if (found) {
            parent = found;
            break;
          }
          cur = cur.parent;
        }
        const jd: JointData = {
          name,
          bone: obj,
          parent,
          p,
          q,
          parentWorldQuat,
          parentWorldQuatInv,
          goal: q.clone(),
          restLocalQuat: obj.quaternion.clone(),
          restLocalPos: obj.position.clone(),
          posedStamp: 0,
        };
        boneByObj.set(obj, jd);
        this.boneList.push(jd);
        if (!this.joints.has(name)) {
          this.joints.set(name, jd);
        }
        this.scratchPrevQuats.set(name, obj.quaternion.clone());
      }
      for (const child of obj.children) {
        visit(child);
      }
    };
    visit(modelRoot);

    const required = [
      'hip',
      'spine_01',
      'spine_03',
      'neck',
      'head',
      'shoulder_l',
      'upperarm_l',
      'lowerarm_l',
      'hand_l',
      'shoulder_r',
      'upperarm_r',
      'lowerarm_r',
      'hand_r',
      'upperleg_l',
      'lowerleg_l',
      'foot_l',
      'ball_l',
      'upperleg_r',
      'lowerleg_r',
      'foot_r',
      'ball_r',
    ];
    this.valid = required.every((n) => this.joints.has(n));
    if (!this.valid) {
      return;
    }

    // Build dynamic arm rest leveling (handles both A-pose Carla and T-pose Nathan/Manuel/Sophia)
    for (const side of [1, -1] as const) {
      const k = sideKey(side);
      const uBone = this.joints.get(`upperarm${k}`)!;
      const lBone = this.joints.get(`lowerarm${k}`)!;
      const hBone = this.joints.get(`hand${k}`)!;
      const sBone = this.joints.get(`shoulder${k}`)!;
      const sp3 = this.joints.get('spine_03')!;

      const upper = lBone.p.clone().sub(uBone.p);
      const fore = hBone.p.clone().sub(lBone.p);
      const upperLen = Math.max(0.05, upper.length());
      const foreLen = Math.max(0.05, fore.length());

      // Rest arm angle away from straight down (-Y) toward +/-X
      const downAngle = Math.atan2(upper.x * side, -upper.y);
      const level = rollQ(-side * (downAngle / D));
      const foreZRatio = clamp(fore.z / foreLen, -0.95, 0.95);
      const bend = pitchQ(Math.asin(foreZRatio) / D).multiply(level.clone());

      this.arms.set(side, {
        upper: upperLen,
        fore: foreLen,
        level,
        bend,
        clavicle: sBone.p.clone().sub(sp3.p),
        socket: uBone.p.clone().sub(sBone.p),
      });
    }

    // Build 2-bone analytical leg IK solvers (`movement.js` lines 40–82)
    for (const side of [1, -1] as const) {
      const k = sideKey(side);
      const thigh = this.joints.get(`upperleg${k}`)!;
      const shin = this.joints.get(`lowerleg${k}`)!;
      const foot = this.joints.get(`foot${k}`)!;
      const ball = this.joints.get(`ball${k}`)!;
      const hip = this.joints.get('hip')!;

      const A = thigh.p;
      const B = shin.p;
      const C = foot.p;
      const upper = Math.max(0.05, A.distanceTo(B));
      const lower = Math.max(0.05, B.distanceTo(C));

      const segmentRest = (a: THREE.Vector3, b: THREE.Vector3): THREE.Quaternion => {
        const dir = b.clone().sub(a).normalize();
        const axis = Z_AXIS.clone().cross(dir);
        if (axis.lengthSq() < 1e-6) axis.set(1, 0, 0);
        axis.normalize();
        const basis = new THREE.Matrix4().makeBasis(
          axis,
          dir.clone().negate(),
          axis.clone().cross(dir).negate(),
        );
        return new THREE.Quaternion().setFromRotationMatrix(basis).invert();
      };

      const upRest = segmentRest(A, B);
      const downRest = segmentRest(B, C);
      const socket = A.clone().sub(hip.p);

      this.legs.push({
        side,
        socket,
        reach: upper + lower,
        solve: (start, end, yawRad, pitchRad, bendRad, kneeRad) => {
          const axis = end.clone().sub(start);
          const d = clamp(axis.length(), 0.05, upper + lower - 0.005);
          axis.normalize();
          const along = (upper * upper - lower * lower + d * d) / (2 * d);
          const bendAxis = new THREE.Vector3(Math.sin(kneeRad), 0, Math.cos(kneeRad))
            .cross(axis)
            .normalize();
          const perp = Math.sqrt(Math.max(0, upper * upper - along * along));
          const offset = axis.clone().cross(bendAxis).multiplyScalar(perp);
          const kneePos = start.clone().addScaledVector(axis, along).add(offset);

          const orient = (jointName: string, a: THREE.Vector3, b: THREE.Vector3, rest: THREE.Quaternion): void => {
            const y = a.clone().sub(b).normalize();
            const z = bendAxis.clone().cross(y);
            const m = new THREE.Matrix4().makeBasis(bendAxis, y, z);
            this.pose(jointName, new THREE.Quaternion().setFromRotationMatrix(m).multiply(rest));
          };

          orient(`upperleg${k}`, start, kneePos, upRest);
          orient(`lowerleg${k}`, kneePos, end, downRest);
          const sole = aimEuler(pitchRad, yawRad, 0);
          const toe = aimEuler(pitchRad - bendRad, yawRad, 0);
          this.pose(`foot${k}`, sole);
          this.pose(`ball${k}`, toe);
          // Restore ball offset safely so it stays attached to foot
          ball.bone.position.copy(ball.restLocalPos);
        },
      });
    }
  }

  get isValid(): boolean {
    return this.valid;
  }

  /** Save the current bone quaternions before computing a new procedural pose. */
  snapshotCurrentPose(): void {
    for (const jd of this.boneList) {
      const q = this.scratchPrevQuats.get(jd.name);
      if (q) q.copy(jd.bone.quaternion);
    }
  }

  /** Blend all posed bones from their saved pose toward the newly computed pose. */
  blendFromSnapshot(weight: number): void {
    const w = clamp(weight, 0, 1);
    if (w >= 0.999) return;
    for (const jd of this.boneList) {
      const prev = this.scratchPrevQuats.get(jd.name);
      if (prev) {
        this.scratchQuat.copy(prev).slerp(jd.bone.quaternion, w);
        jd.bone.quaternion.copy(this.scratchQuat);
      }
    }
  }

  /** Restore rest local positions modified by procedural poses (hip/ball) for Mixamo playback. */
  restoreRestPositions(): void {
    const hip = this.joints.get('hip');
    if (hip) hip.bone.position.copy(hip.restLocalPos);
    for (const sfx of ['_l', '_r']) {
      const ball = this.joints.get(`ball${sfx}`);
      if (ball) ball.bone.position.copy(ball.restLocalPos);
    }
  }

  private resolveParentGoal(jd: JointData): THREE.Quaternion {
    if (jd.posedStamp === this.frameStamp) {
      return jd.goal;
    }
    jd.bone.quaternion.copy(jd.restLocalQuat);
    if (jd.parent) {
      jd.goal.copy(this.resolveParentGoal(jd.parent)).multiply(jd.restLocalQuat);
    } else {
      jd.goal.copy(jd.parentWorldQuat).multiply(jd.restLocalQuat);
    }
    jd.posedStamp = this.frameStamp;
    return jd.goal;
  }

  private pose(name: string, rotation: THREE.Quaternion): void {
    const jd = this.joints.get(name);
    if (!jd) return;
    jd.goal.copy(rotation).multiply(jd.q);
    jd.posedStamp = this.frameStamp;
    if (jd.parent) {
      this.scratchQuat.copy(this.resolveParentGoal(jd.parent)).invert().multiply(jd.goal);
      jd.bone.quaternion.copy(this.scratchQuat);
    } else {
      jd.bone.quaternion.copy(jd.parentWorldQuatInv).multiply(jd.goal);
    }
  }

  private offset(from: string, to: string): THREE.Vector3 {
    const a = this.joints.get(from);
    const b = this.joints.get(to);
    if (!a || !b) return new THREE.Vector3();
    return b.p.clone().sub(a.p);
  }

  private spine(
    hipQ: THREE.Quaternion,
    shouldersQ: THREE.Quaternion,
    headQ: THREE.Quaternion,
  ): void {
    this.chest.copy(shouldersQ);
    this.pose('hip', hipQ);
    const hasSp2 = this.joints.has('spine_02');
    const low = hipQ.clone().slerp(this.chest, hasSp2 ? 0.36 : 0.5);
    this.pose('spine_01', low);
    if (hasSp2) {
      const mid = hipQ.clone().slerp(this.chest, 0.76);
      this.pose('spine_02', mid);
      this.pose('spine_03', this.chest);
      this.shoulderPos
        .copy(this.pelvisPos)
        .add(this.offset('hip', 'spine_01').applyQuaternion(hipQ))
        .add(this.offset('spine_01', 'spine_02').applyQuaternion(low))
        .add(this.offset('spine_02', 'spine_03').applyQuaternion(mid));
    } else {
      this.pose('spine_03', this.chest);
      this.shoulderPos
        .copy(this.pelvisPos)
        .add(this.offset('hip', 'spine_01').applyQuaternion(hipQ))
        .add(this.offset('spine_01', 'spine_03').applyQuaternion(low));
    }
    this.pose('neck', this.chest.clone().slerp(headQ, 0.61));
    this.pose('head', headQ);
  }

  private leg(
    side: 1 | -1,
    frame: THREE.Quaternion,
    lift: number,
    open: number,
    out: number,
    knee: number,
    point: number,
    bank = 0,
  ): void {
    const k = sideKey(side);
    const thigh = frame
      .clone()
      .multiply(yawQ(side * out))
      .multiply(pitchQ(-lift))
      .multiply(rollQ(side * open));
    const shin = thigh.clone().multiply(pitchQ(knee));
    const ankle = shin.clone().multiply(pitchQ(point)).multiply(rollQ(side * bank));
    this.pose(`upperleg${k}`, thigh);
    this.pose(`lowerleg${k}`, shin);
    this.pose(`foot${k}`, ankle);
    this.pose(`ball${k}`, ankle);
  }

  private fingers(side: 1 | -1, grip: number): void {
    const k = sideKey(side);
    for (const [digit, open, closed, spread] of DIGITS) {
      const curl = mix(open, closed, grip);
      for (let j = 1; j <= 3; j++) {
        const jd = this.joints.get(`${digit}_0${j}${k}`);
        if (!jd) continue;
        jd.bone.quaternion.copy(jd.restLocalQuat).multiply(rollQ(curl * KNUCKLES[j]!));
        if (j === 1) {
          jd.bone.quaternion.multiply(yawQ((1 - sat(grip)) * spread));
        }
      }
    }
  }

  private clavicle(side: 1 | -1, lift: number, reach: number): THREE.Vector3 {
    const k = sideKey(side);
    const arm = this.arms.get(side)!;
    const axis = this.chest.clone().multiply(yawQ(-side * reach)).multiply(rollQ(side * lift));
    this.pose(`shoulder${k}`, axis);
    return arm.clavicle
      .clone()
      .applyQuaternion(this.chest)
      .add(this.shoulderPos)
      .add(arm.socket.clone().applyQuaternion(axis));
  }

  private elbow(
    side: 1 | -1,
    axis: THREE.Quaternion,
    bendDeg: number,
    grip: number,
    twist: number,
    wrist: number,
    flat: THREE.Quaternion | null = null,
    away = 0,
  ): void {
    const k = sideKey(side);
    const arm = this.arms.get(side)!;
    this.pose(`upperarm${k}`, axis.clone().multiply(arm.level));
    const fore = axis.clone().multiply(pitchQ(-bendDeg));
    this.pose(`lowerarm${k}`, fore.clone().multiply(arm.bend));
    const hand = flat
      ? flat.clone()
      : fore.clone().multiply(yawQ(-side * twist)).multiply(pitchQ(-wrist));
    if (away) hand.multiply(rollQ(side * away));
    this.pose(`hand${k}`, hand.multiply(arm.bend));
    this.fingers(side, grip);
  }

  private arm(
    side: 1 | -1,
    lift: number,
    open: number,
    cross: number,
    bendDeg: number,
    grip: number,
    twist: number,
    wrist: number,
  ): void {
    this.clavicle(side, 0.15 * open + 0.114 * Math.max(lift, 0) - 3, 10 * Math.sin(lift * D));
    const axis = this.chest
      .clone()
      .multiply(pitchQ(-lift))
      .multiply(rollQ(side * open))
      .multiply(yawQ(-side * cross));
    this.elbow(side, axis, bendDeg, grip, twist, wrist);
  }

  /** Pulls the active web hand straight toward the local-space anchor (`acrobat.js` lines 125–139). */
  private pull(side: 1 | -1, anchorLocal: THREE.Vector3, bendDeg: number): void {
    const arm = this.arms.get(side)!;
    const start = this.clavicle(side, 29 - 0.156 * bendDeg, 13);
    const line = anchorLocal
      .clone()
      .sub(start)
      .normalize()
      .applyQuaternion(this.chest.clone().invert());
    const forward = Math.max(0.13, line.z);
    const down = Math.atan2(forward, -line.y) / D;
    const reach = mix(
      down,
      clamp(180 - Math.atan2(line.z, Math.max(0.12, line.y)) / D, 100, 208),
      smooth(-0.1, 0.18, line.y),
    );
    const open = Math.asin(clamp(line.x * side, 0.097, 0.964)) / D;
    const arc = Math.atan2(
      arm.fore * Math.sin(bendDeg * D),
      arm.upper + arm.fore * Math.cos(bendDeg * D),
    ) / D;
    const axis = this.chest
      .clone()
      .multiply(pitchQ(-reach))
      .multiply(rollQ(side * open))
      .multiply(yawQ(-side * 57))
      .multiply(pitchQ(arc));
    this.elbow(side, axis, bendDeg, 1.41 + 0.06 * smooth(13, 54, bendDeg), 16, -10, null, 16);
  }

  /** Plants the hand palm-flat onto a vertical wall (`acrobat.js` lines 722–757). */
  private plant(side: 1 | -1, target: THREE.Vector3, release: number): void {
    const arm = this.arms.get(side)!;
    const ray = target.clone().sub(this.clavicle(side, 13, 28));
    const maxReach = arm.upper + arm.fore;
    const span = Math.sqrt(Math.max(0.003, (maxReach - 0.007) ** 2 - ray.x * ray.x - ray.z * ray.z));
    const straight = 0.64 * span;
    const extra = Math.max(0.001, span - straight);
    const middle = clamp(ray.y, -straight, straight);
    ray.y = middle + extra * Math.tanh((ray.y - middle) / extra);

    const length = clamp(ray.length(), 0.15, maxReach - 0.007);
    ray.normalize();
    const pole = new THREE.Vector3(side, -0.15, -1.42);
    const x = ray.clone().cross(pole).normalize();
    const y = ray.clone().negate();
    this.scratchMat4.makeBasis(x, y, x.clone().cross(y));
    const axis = new THREE.Quaternion().setFromRotationMatrix(this.scratchMat4);
    const cosBend = clamp(
      (length * length - arm.upper * arm.upper - arm.fore * arm.fore) / (2 * arm.upper * arm.fore),
      -1,
      1,
    );
    const bend = Math.acos(cosBend);
    axis.multiply(pitchQ(Math.atan2(arm.fore * Math.sin(bend), arm.upper + arm.fore * Math.cos(bend)) / D));

    this.scratchMat4.makeBasis(
      new THREE.Vector3(0, 0, -side),
      new THREE.Vector3(0, -1, 0),
      new THREE.Vector3(-side, 0, 0),
    );
    const palm = new THREE.Quaternion().setFromRotationMatrix(this.scratchMat4);
    palm.premultiply(pitchQ(15 + 6 * release));
    palm.premultiply(rollQ(-side * (8 + 18 * release)));
    this.elbow(side, axis, bend / D, -0.18 + 0.25 * release, 0, 0, palm);

    const k = sideKey(side);
    const weight = 1 - release;
    const thumb = this.joints.get(`thumb_01${k}`);
    if (thumb) thumb.bone.quaternion.multiply(yawQ(-20 * weight));
    for (const [name, angles] of Object.entries(PRESS_FINGERS)) {
      for (let i = 0; i < 3; i++) {
        const jd = this.joints.get(`${name}_0${i + 1}${k}`);
        if (jd) jd.bone.quaternion.multiply(rollQ(angles[i]! * weight));
      }
    }
  }

  /** Computes and applies the active `swingverse` procedural pose. */
  update(snapshot: RenderFrameSnapshot): void {
    if (!this.valid) return;

    this.frameStamp += 1;
    const dt = clamp(snapshot.dt, 0.001, 0.05);
    const mode = snapshot.mode;
    const yawRate = Math.atan2(
      Math.sin(snapshot.playerYaw - this.lastYaw),
      Math.cos(snapshot.playerYaw - this.lastYaw),
    ) / dt;
    this.lastYaw = snapshot.playerYaw;
    this.bank += (clamp(yawRate * 0.18, -1, 1) - this.bank) * (1 - Math.exp(-9 * dt));

    // Rotate variation styles cleanly on transitions
    if (snapshot.webActive && !this.wasWebActive) {
      this.swingStyle = (this.swingStyle + 1) % 4;
      this.variation = (this.variation + 0.37) % 1;
      this.leadFoot = this.leadFoot === 1 ? -1 : 1;
    }
    this.wasWebActive = snapshot.webActive;

    if (snapshot.diving && !this.wasDiving) {
      this.diveStyle = (this.diveStyle + 1) % 5;
      this.diveAge = 0;
    }
    if (snapshot.diving) {
      this.diveAge += dt;
    } else {
      this.diveAge = 0;
    }
    this.wasDiving = snapshot.diving;

    if (mode === 'air' && this.lastMode !== 'air') {
      this.hangShape = (this.hangShape + 1) % HANG_SHAPES.length;
    }

    const load = snapshot.webTension;
    this.carried += (load - this.carried) * (1 - Math.exp(-6.5 * dt));

    if (snapshot.diving) {
      this.drawPlunge(snapshot);
    } else if (mode === 'swing') {
      this.drawSwing(snapshot);
    } else if (mode === 'climb') {
      this.drawWallClimb(snapshot, dt, this.lastMode !== 'climb');
    } else {
      this.drawAirFlight(snapshot);
    }

    // Apply pelvis local position offset on hip bone (scaled to character height
    // and transformed from modelRoot space into hip's parent local space).
    const hip = this.joints.get('hip');
    if (hip) {
      const yScale = Math.max(0.5, hip.p.y) / 0.94;
      this.scratchHipOffset.set(
        this.pelvisPos.x * 0.4,
        (this.pelvisPos.y - 0.92) * 0.65 * yScale,
        this.pelvisPos.z * 0.5,
      );
      if (hip.parent) {
        this.scratchQuat.copy(this.resolveParentGoal(hip.parent)).invert();
        this.scratchHipOffset.applyQuaternion(this.scratchQuat);
      } else {
        this.scratchHipOffset.applyQuaternion(hip.parentWorldQuatInv);
      }
      hip.bone.position.copy(hip.restLocalPos).add(this.scratchHipOffset);
    }

    this.lastMode = mode;
  }

  private drawSwing(snapshot: RenderFrameSnapshot): void {
    const h = snapshot.webHand;
    const vx = snapshot.playerVelocity.x;
    const vy = snapshot.playerVelocity.y;
    const vz = snapshot.playerVelocity.z;
    const speedLen = Math.hypot(vx, vy, vz);
    const age = snapshot.modeAge ?? 0;

    if (snapshot.webAnchor) {
      this.scratchAnchorLocal
        .set(
          snapshot.webAnchor.x - snapshot.playerPosition.x,
          snapshot.webAnchor.y - snapshot.playerPosition.y,
          snapshot.webAnchor.z - snapshot.playerPosition.z,
        )
        .applyAxisAngle(Y_AXIS, -snapshot.playerYaw);
    } else {
      this.scratchAnchorLocal.set(h * 4, 18, 16);
    }
    this.scratchLine.copy(this.scratchAnchorLocal).sub(new THREE.Vector3(0, 1.27, 0)).normalize();

    const line = this.scratchLine;
    const catchUp = smooth(0.04, 0.31, age);
    const load = snapshot.webTension;
    const up = smooth(-4, 22, vy);
    const speed = smooth(7, 43, speedLen);
    const snap = Math.sin(PI * sat(age / 0.49));
    const tight = smooth(0.13, 0.9, this.carried);
    const jerk = sat((load - this.carried) * 2.38);
    const hang = smooth(0.19, 0.59, age) * (1 - tight);
    const pass = smooth(0.59, -0.31, line.z);
    const crest = tight * smooth(-2, 14, vy) * smooth(0.42, -0.26, line.z);
    const foot = this.leadFoot;
    const arc = Math.sin(PI * pass);
    const sweep = smooth(0.04, 0.43, age);
    const accent = this.variation * 2 - 1;
    const tail = Math.sin(age * 4.1 + this.variation * PI);
    const depth = smooth(0.9, 0.26, line.y);

    let lean = line.z * 48 - 10 * up + 8 * (1 - catchUp) + 12 * hang - 12 * crest;
    let bankIn = 7 + 8 * hang - 5 * tight + 11 * crest;
    let twist = 16 + 7 * snap - 12 * hang - 27 * crest;
    let turn = 10 - 8 * pass + 6 * hang;
    let fold = 4 + 13 * snap + 7 * up - 5 * jerk;
    let bend = 13 + 17 * (1 - load) + 20 * snap - 9 * hang + 20 * crest;
    let longLift = -14 + 20 * pass + 5 * tail - 9 * hang + 12 * crest;
    let longKnee = 12 + 11 * snap + 29 * (1 - pass) - 13 * hang;
    let longOpen = 13 + 7 * speed;
    let longToe = 28;
    let shortLift = 66 + 13 * catchUp + 16 * snap - 6 * pass - 48 * hang + 14 * tight - 17 * crest;
    let shortKnee = 125 + 13 * snap - 35 * pass + 6 * tail - 27 * crest;
    let shortOpen = 16 + 8 * hang;
    let shortToe = 4 + 19 * pass;
    let reach = -49 - 6 * snap + 6 * tail - 9 * hang + 64 * crest;
    let spread = 63 + 10 * up + 9 * (1 - catchUp) - 9 * hang + 10 * tight - 21 * crest;
    let elbow = 19 + 20 * snap + 10 * hang + 16 * crest;
    let cross = 12 - 13 * hang + 6 * crest;

    switch (this.swingStyle) {
      case 1: {
        // Fast low pendulum
        const draw = sweep * (1 - crest);
        lean += 10 * draw - 6 * pass;
        twist -= 11 * draw;
        bankIn += 5 + 3 * accent;
        longLift = -16 + 16 * pass - 4 * tail;
        longKnee = 14 + 19 * (1 - sweep) + 7 * hang;
        longOpen = 7 + 6 * snap;
        shortLift = 35 - 20 * draw + 23 * pass + 10 * snap;
        shortKnee = 68 - 17 * draw - 24 * pass + 19 * snap;
        shortOpen = 10 + 15 * pass;
        shortToe = 29;
        reach = -52 + 8 * tail + 33 * crest;
        spread = 39 + 13 * hang - 14 * tight + 29 * crest;
        elbow = 18 + 15 * jerk + 9 * snap;
        bend -= 7 * sweep;
        break;
      }
      case 2: {
        // Knees gather together, outside leg kicks through
        const tuck = smooth(0.01, 0.33, age) * (1 - smooth(0.18, 0.76, pass));
        const kick = smooth(0.19, 0.77, pass);
        lean -= 8 * tuck + 10 * kick;
        fold += 19 * tuck + 6 * arc;
        twist += 8 * snap;
        turn -= 14 * kick;
        longLift = 5 + 72 * tuck + 12 * kick;
        longKnee = 68 + 68 * tuck - 41 * kick;
        longOpen = 17 + 7 * tuck;
        shortLift = 75 + 23 * tuck + 17 * arc;
        shortKnee = 134 - 87 * kick - 7 * jerk;
        shortOpen = 19 + 6 * arc;
        shortToe = 5 + 17 * kick;
        reach = -33 + 37 * kick;
        spread = 45 + 20 * arc + 17 * kick;
        elbow = 87 - 51 * kick - 24 * hang;
        cross = 6 + 25 * kick;
        bend += 16 * tuck;
        break;
      }
      case 3: {
        // Running exchange under the strand
        const switchLeg = smooth(0.1, 0.64, age) * smooth(0.73, 0.18, line.z);
        const drive = this.leadFoot === h ? switchLeg : 1 - switchLeg;
        turn = 17 - 35 * drive;
        twist = 29 - 48 * drive + 8 * snap;
        bankIn += 9 * drive;
        fold += 6 * arc;
        longLift = -8 + 93 * drive;
        shortLift = 90 - 99 * drive;
        longKnee = 35 + 84 * drive - 21 * pass + 8 * snap;
        shortKnee = 126 - 75 * drive - 23 * pass;
        longOpen = 9 + 13 * drive;
        shortOpen = 21 - 9 * drive;
        longToe = 24 - 19 * drive;
        shortToe = 7 + 16 * drive;
        reach = -41 + 104 * drive;
        spread = 62 - 14 * drive;
        elbow = 27 + 44 * drive;
        cross = 9 + 18 * drive;
        bend += 10 * arc;
        break;
      }
      default:
        break;
    }

    const tilt = clamp(-15 * line.x - h * (bankIn + 5 * accent) - 13 * this.bank, -48, 48);
    lean = clamp(lean + accent * 5 - 5 * jerk, -55, 65);
    const base = rollQ(tilt).multiply(pitchQ(lean));
    const hipQ = base.clone().multiply(yawQ(h * turn)).multiply(rollQ(h * (4 - 7 * jerk)));
    const backQ = base.clone().multiply(pitchQ(fold)).multiply(yawQ(-h * twist));

    // Keep room on the loaded shoulder when swinging straight overhead
    const local = line.clone().applyQuaternion(backQ.clone().invert());
    const room = 0.132 - Math.asin(clamp(h * local.x, -1, 1));
    if (room > 0) {
      const right = new THREE.Vector3(0, -h * local.z, h * local.y).normalize();
      backQ.multiply(new THREE.Quaternion().setFromAxisAngle(right, Math.min(0.84, room)));
    }
    const gaze = h * (5 + 16 * (1 - catchUp) + 8 * hang - 23 * crest) + 15 * this.bank;
    const headQ = pitchQ(clamp(lean * 0.36 - 11 * up, -26, 16))
      .multiply(yawQ(gaze))
      .multiply(rollQ(0.48 * tilt));

    this.pelvisPos.set(
      -h * (0.037 + 0.026 * depth),
      0.866 + 0.049 * catchUp - 0.055 * snap - 0.048 * jerk,
      -0.06 * line.z,
    );
    this.spine(hipQ, backQ, headQ);
    this.leg(
      foot,
      base,
      Math.min(109, longLift - 8 * jerk),
      longOpen,
      7,
      Math.max(8, longKnee + 9 * jerk),
      longToe,
      5,
    );
    this.leg(
      (foot === 1 ? -1 : 1) as 1 | -1,
      base,
      Math.min(116, shortLift),
      shortOpen,
      22,
      Math.min(137, shortKnee + 8 * jerk),
      shortToe,
      -8,
    );
    this.arm(
      (h === 1 ? -1 : 1) as 1 | -1,
      reach - 6 * jerk,
      spread + 6 * accent,
      cross,
      elbow,
      0.12 + 0.12 * jerk,
      14,
      -17 + 9 * tail,
    );
    this.pull(h, this.scratchAnchorLocal, clamp(bend - 7 * jerk + 4 * accent, 9, 65));
  }

  /** Head-first diving / plunging (`acrobat.js` lines 596–634). */
  private drawPlunge(snapshot: RenderFrameSnapshot): void {
    const h = this.leadFoot;
    const vx = snapshot.playerVelocity.x;
    const vy = snapshot.playerVelocity.y;
    const vz = snapshot.playerVelocity.z;
    const run = Math.hypot(vx, vz);
    const high = smooth(11, 49, -vy);
    const turn = smooth(0.12, 0.86, Math.abs(this.bank));
    const spread = smooth(3, 36, run);
    const sweep = Math.sin(PI * sat(this.diveAge / 0.58));
    const unwind = high * smooth(0.48, 1.48, this.diveAge);
    const breathe = Math.sin(3.5 * this.diveAge + this.variation * PI);
    const trail = Math.sin(3.5 * this.diveAge + this.variation * PI - 0.64);
    const angle = Math.atan2(Math.max(0, -vy), Math.max(8, run)) / D;

    const spear = this.diveStyle === 0 ? 1 : 0;
    const split = this.diveStyle === 1 ? 1 : 0;
    const tuck = this.diveStyle === 2 ? 1 - 0.64 * unwind : 0;
    const glide = this.diveStyle === 3 ? 1 : 0;
    const spiral = this.diveStyle === 4 ? 1 : 0;

    const lean = clamp(88 + angle - 14 * (1 - high) + 11 * tuck + 2 * breathe, 87, 166);
    const tilt =
      h * (9 + 14 * this.variation + 31 * spiral - 13 * split + 8 * sweep + 6 * breathe) -
      29 * this.bank;
    const base = rollQ(tilt).multiply(pitchQ(lean));
    const hipQ = base.clone().multiply(yawQ(h * (-8 + 24 * glide + 11 * tuck)));
    const backQ = base
      .clone()
      .multiply(yawQ(h * (9 + 16 * spiral - 28 * glide)))
      .multiply(pitchQ(4 + 12 * tuck - 6 * spread));
    const headQ = rollQ(tilt * 0.77)
      .multiply(pitchQ(lean - 41 + 8 * tuck))
      .multiply(yawQ(13 * this.bank));

    this.pelvisPos.set(-h * 0.047, 0.954 - 0.055 * sweep, -0.116 + 0.086 * high);
    this.spine(hipQ, backQ, headQ);
    this.leg(
      h,
      base,
      -7 + 34 * tuck + 46 * split,
      6 + 9 * turn + 8 * glide,
      7,
      17 + 14 * sweep + 46 * tuck + 61 * split + 7 * trail,
      28 - 11 * split,
      5,
    );
    this.leg(
      (h === 1 ? -1 : 1) as 1 | -1,
      base,
      9 + 18 * spiral + 13 * glide + 44 * tuck - 22 * split,
      9 + 13 * spiral + 7 * glide,
      13,
      37 + 27 * spiral + 54 * tuck - 21 * split + 14 * sweep - 8 * trail,
      24 - 17 * tuck,
      -6,
    );
    this.arm(
      h,
      -28 + 166 * spear + 65 * glide - 18 * split,
      18 + 49 * glide + 18 * turn + 15 * sweep + 21 * spiral + 7 * trail,
      13 + 16 * spear,
      17 + 22 * tuck,
      0.056,
      16,
      -12,
    );
    this.arm(
      (h === 1 ? -1 : 1) as 1 | -1,
      -44 + 122 * spiral + 28 * glide + 11 * tuck,
      23 + 48 * glide + 13 * turn + 12 * sweep + 18 * split - 9 * trail,
      14,
      18 + 26 * split + 22 * tuck,
      0.12,
      11,
      -8,
    );
  }

  /** Spider-Verse aerial hang + forward coasting glide (`hang.js` + `coast.js`). */
  private drawAirFlight(snapshot: RenderFrameSnapshot): void {
    const h = snapshot.webHand;
    const vx = snapshot.playerVelocity.x;
    const vy = snapshot.playerVelocity.y;
    const vz = snapshot.playerVelocity.z;
    const planar = Math.hypot(vx, vz);
    const releaseAge = snapshot.releaseAge ?? 99;

    // Right after a fast swing release, blend in `coast.js`'s heroic forward glide
    if (releaseAge < 1.35 && planar > 14) {
      const s = h;
      const body = clamp(releaseAge / 1.35, 0, 1);
      const step = clamp(body - 0.04, 0, 1);
      const push = clamp(body + 0.04, 0, 1);
      const pull = clamp(body - 0.02, 0, 1);

      const cant = s * curve6(body, 16, 38, 4, -43, -15, 12) - 17 * this.bank;
      const turn = s * curve6(body, -13, 18, 34, 6, -31, -8);
      const lean = curve6(body, 24, 15, 39, 55, 67, 70);
      const hinge = curve6(step, 12, -7, 12, 40, 59, 60);
      const twist = s * curve6(step, 13, -12, 9, 29, -8, -3);

      const base = rollQ(cant * 0.74).multiply(pitchQ(hinge)).multiply(yawQ(0.62 * twist));
      const hipQ = base.clone().multiply(yawQ(0.38 * twist));
      const chestQ = rollQ(cant).multiply(pitchQ(lean)).multiply(yawQ(turn + 12 * this.bank));
      const headQ = rollQ(0.48 * cant)
        .multiply(pitchQ(lean * 0.65 - 21))
        .multiply(yawQ(0.55 * turn + 16 * this.bank));

      this.pelvisPos.set(
        s * curve6(body, -0.03, 0.052, -0.021, -0.07, -0.024, -0.02),
        curve6(body, 0.9, 0.914, 0.849, 0.942, 0.911, 0.89),
        curve6(body, -0.064, 0.012, -0.074, -0.142, -0.117, -0.16),
      );
      this.spine(hipQ, chestQ, headQ);
      this.leg(
        s,
        base,
        curve6(step, 28, 81, 95, -11, -9, 7),
        curve6(step, 18, 27, 16, 10, 22, 17),
        16,
        curve6(step, 76, 126, 113, 31, 19, 31),
        curve6(step, 16, 5, 8, 25, 34, 28),
        5,
      );
      this.leg(
        (s === 1 ? -1 : 1) as 1 | -1,
        base,
        curve6(step, 79, 24, -8, 72, 77, 44),
        curve6(step, 19, 16, 25, 33, 18, 24),
        13,
        curve6(step, 105, 43, 22, 117, 84, 89),
        curve6(step, 11, 27, 33, 17, 6, 13),
        -8,
      );
      this.arm(
        s,
        curve6(push, 128, 96, 23, -51, -36, -13),
        curve6(push, 54, 78, 55, 56, 87, 78),
        curve6(push, 18, 4, 15, -4, 21, 9),
        curve6(pull, 14, 11, 78, 31, 12, 20),
        0.09,
        21,
        curve6(pull, -11, -18, 14, 7, -19, -12),
      );
      this.arm(
        (s === 1 ? -1 : 1) as 1 | -1,
        curve6(pull, -32, -42, 69, 137, 36, -45),
        curve6(pull, 67, 62, 81, 53, 83, 71),
        curve6(pull, 11, -9, 4, 21, 5, 17),
        curve6(body, 29, 24, 42, 19, 12, 26),
        0.14,
        16,
        curve6(step, -13, -21, 3, -9, -23, -11),
      );
      return;
    }

    // Standard `hang.js` crest-to-descent aerial shape
    const z = this.variation * 2 - 1;
    const [crest, fall] = HANG_SHAPES[this.hangShape % HANG_SHAPES.length]!;
    const drop = smooth(-1.5, -13, vy);
    const breath = Math.sin(2.3 * snapshot.time + 3 * this.variation);
    const send = smooth(-3, -12, vy);
    const walk = Math.sin(5 * snapshot.time + 6 * this.variation);
    const live = 1 - 0.6 * send;

    const lerpRow = <T extends readonly number[]>(a: T, b: T): number[] =>
      a.map((v, i) => mix(v, b[i]!, drop));

    const torso = lerpRow(crest[0], fall[0]);
    const back = lerpRow(crest[1], fall[1]);
    const front = lerpRow(crest[2], fall[2]);
    const near = lerpRow(crest[3], fall[3]);
    const far = lerpRow(crest[4], fall[4]);

    const lay = smooth(25, 70, planar);
    const lean = torso[0]! + 4 * z + 2 * breath + 2.5 * walk * live + 30 * lay;
    const cant = h * (torso[1]! + 3 * z + 9 * (1 - send)) - 21 * this.bank;
    const round = h * (12 + 24 * (1 - drop)) * (1 - send);
    const base = yawQ(round).multiply(rollQ(cant)).multiply(pitchQ(lean));
    const hipQ = base.clone().multiply(yawQ(h * torso[2]!));
    const chestQ = base
      .clone()
      .multiply(pitchQ(torso[3]!))
      .multiply(yawQ(h * (torso[4]! + 16 * send) + 13 * this.bank));
    const headQ = rollQ(0.4 * cant)
      .multiply(pitchQ(0.45 * lean + torso[5]! + 9 * send))
      .multiply(yawQ(-h * (9 + 13 * send) + 17 * this.bank));

    this.pelvisPos.set(-h * 0.025, 0.93 + 0.02 * breath, -0.04 * lay);
    this.spine(hipQ, chestQ, headQ);
    this.leg(
      (h === 1 ? -1 : 1) as 1 | -1,
      base,
      back[0]! + 6 * walk * live,
      back[1]!,
      back[2]!,
      back[3]!,
      back[4]!,
      back[5]!,
    );
    this.leg(
      h,
      base,
      front[0]! - 6 * walk * live,
      front[1]!,
      front[2]!,
      front[3]!,
      front[4]!,
      front[5]!,
    );
    this.arm(h, near[0]!, near[1]!, near[2]!, near[3]!, near[4]!, near[5]!, near[6]!);
    this.arm(
      (h === 1 ? -1 : 1) as 1 | -1,
      far[0]!,
      far[1]!,
      far[2]!,
      far[3]!,
      far[4]!,
      far[5]!,
      far[6]!,
    );
  }

  /** Spider-Man wall crawling & clinging (`acrobat.js` lines 914–1025 + `plant()`). */
  private drawWallClimb(snapshot: RenderFrameSnapshot, dt: number, first: boolean): void {
    const vy = snapshot.playerVelocity.y;
    const vx = snapshot.playerVelocity.x;
    const vz = snapshot.playerVelocity.z;
    const speed3 = Math.hypot(vx, vy, vz);
    const cross = snapshot.wallNormal
      ? clamp(
          (-vx * snapshot.wallNormal.z + vz * snapshot.wallNormal.x) / 6,
          -1,
          1,
        )
      : 0;

    const across = smooth(5.7, 0.2, Math.abs(vy));
    const stride = mix(0.129, 0.296, across);
    const reachSide = mix(0.103, 0.313, across);
    const high = smooth(6, 14, Math.abs(vy));
    const rate = TAU * (2.55 + 0.42 * high + 0.04 * Math.abs(cross) + 0.158 * this.variation);

    if (first) {
      this.climbCycle = (this.leadFoot > 0 ? 0 : PI) + 1.21 * (this.variation - 0.5);
    } else if (speed3 >= 0.25) {
      const dir = vy < -0.25 ? -1 : 1;
      this.climbCycle += dir * rate * dt * clamp(speed3 / 5.5, 0.45, 1.5);
    }

    const drive = Math.sin(this.climbCycle);
    const press = Math.cos(this.climbCycle);
    const sweep = Math.sin(this.climbCycle + 0.31);
    const pull = Math.cos(this.climbCycle + 0.31);
    const accent = Math.cos(this.climbCycle * 2);
    const absorb = 1 - smooth(0.036, 0.254, snapshot.modeAge ?? 1);
    const reachIn = 0.13 * smooth(0.137, 0.076, snapshot.modeAge ?? 1);
    const low = 0.084 * absorb;
    const tilt = -6 * cross;

    const hipQ = rollQ(tilt + 6 * drive).multiply(pitchQ(11)).multiply(yawQ(-14 * drive));
    const backQ = rollQ(tilt - 7 * drive)
      .multiply(pitchQ(22 + 6 * absorb + 2.7 * accent))
      .multiply(yawQ(15 * drive));
    const headQ = rollQ(0.45 * tilt)
      .multiply(pitchQ(-31 + 9 * absorb - 8 * high))
      .multiply(yawQ(21 * cross - 6 * drive));

    this.pelvisPos.set(
      0.034 * drive - 0.056 * press,
      0.874 - low + 0.024 * accent,
      -0.134 - 0.042 * absorb - 0.019 * accent,
    );
    this.spine(hipQ, backQ, headQ);

    for (const leg of this.legs) {
      const side = leg.side;
      const push = side * press;
      const arc = Math.asin(clamp(side * drive, -1, 1));
      const lead = push > 0 ? side * drive : stroke(arc, Math.min(1.47, vy / (0.332 * rate)));
      const step = push > 0 ? side * drive : stroke(arc, 6 / (stride * rate));
      const start = leg.socket.clone().applyQuaternion(hipQ).add(this.pelvisPos);
      const lift = Math.max(0, push) ** 2;
      const angle = side * (0.155 + 0.203 * lift);
      const rock = (-50 - 14 * lead + 43 * lift) * D;
      const x = side * (0.223 + 0.079 * lift) + stride * cross * step;
      const y = 0.523 - low + (0.332 - 0.171 * across) * lead - 0.044 * lift;
      const z = 0.349 - 0.305 * lift;
      const end = new THREE.Vector3(x, y, z);
      const dx = end.x - start.x;
      const dz = end.z - start.z;
      const down = Math.sqrt(Math.max(0.012, (leg.reach - 0.014) ** 2 - dx * dx - dz * dz));
      end.y = Math.max(start.y - down, end.y);
      leg.solve(start, end, angle, rock, 0, side * (1.05 + 0.088 * lead - 0.35 * lift + 0.114 * Math.abs(cross)));

      const aHand = Math.asin(clamp(-side * sweep, -1, 1));
      const free = Math.max(0, -side * pull) ** 2;
      const rise = free
        ? -side * sweep
        : stroke(aHand, Math.min(1.366 - 0.23 * Math.abs(cross), vy / (0.347 * rate)));
      const slide = free ? -side * sweep : stroke(aHand, 6 / (reachSide * rate));
      const span = 0.276 + 0.125 * free;
      const point = new THREE.Vector3(
        side * span + reachSide * cross * slide,
        1.354 - low + (0.347 - 0.182 * across) * rise,
        0.294 - 0.107 * free - reachIn,
      );
      this.plant(side, point, free);
    }
  }
}
