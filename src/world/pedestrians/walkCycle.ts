/**
 * Walking gait as a table of bone transforms, built once per body and sampled on the GPU.
 * Model space: +X the walker's right, +Y up, -Z forward. Legs are solved by inverse kinematics,
 * so a planted foot stays planted while the body advances.
 */

/** Gait radians advanced per metre walked; 2π is one cycle of two steps. */
export const STRIDE_RAD_PER_METER = 4.6;
export const WALK_CYCLE_METRES = (Math.PI * 2) / STRIDE_RAD_PER_METER;
export const WALK_FRAMES = 32;
/** Rows of the table: the walk frames, then the standing pose. */
export const WALK_ROWS = WALK_FRAMES + 1;
/** Bone order shared with tools/kyiv/blender/import_pedestrians.py. */
export const PEDESTRIAN_BONES = 11;
/** Three rows of four floats: one RGBA texel per row. */
export const FLOATS_PER_BONE = 12;

const BODY_BONE = 0;
const SIDE_BONES = {
  R: { upperArm: 1, foreArm: 2, thigh: 5, shin: 6, foot: 7, phase: 0 },
  L: { upperArm: 3, foreArm: 4, thigh: 8, shin: 9, foot: 10, phase: 0.5 },
} as const;

/** Share of the cycle a foot spends on the ground. */
export const STANCE_SHARE = 0.6;
const STRIKE_AHEAD = WALK_CYCLE_METRES * STANCE_SHARE * 0.47;
const HEEL_STRIKE_PITCH = 0.3;
const TOE_OFF_PITCH = 0.6;
const ROLL_ONTO_FLAT = 0.1;
const HEEL_RISE = 0.4;
const SWING_LIFT = 0.07;
const MIN_PELVIS_DROP = 0.015;
const ARM_SWING = 0.34;

export type Point3 = readonly [number, number, number];
export type JointName =
  | 'hipR' | 'kneeR' | 'ankleR' | 'heelR' | 'toeR' | 'shoulderR' | 'elbowR'
  | 'hipL' | 'kneeL' | 'ankleL' | 'heelL' | 'toeL' | 'shoulderL' | 'elbowL';
export type PedestrianJoints = Readonly<Record<JointName, Point3>>;

/** A point in the side view: forward (metres along -Z) and up. */
interface Planar {
  readonly forward: number;
  readonly up: number;
}

interface FootPose extends Planar {
  /** Radians, toe up positive. */
  readonly pitch: number;
}

function planar(p: Point3): Planar {
  return { forward: -p[2], up: p[1] };
}

function rotate(forward: number, up: number, angle: number): Planar {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  return { forward: forward * c - up * s, up: forward * s + up * c };
}

function smooth(t: number): number {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
}

/** Ankle position (forward relative to the hip) and foot pitch at a point of that leg's cycle. */
function footPose(joints: PedestrianJoints, side: 'R' | 'L', phase: number): FootPose {
  const ankle = planar(joints[`ankle${side}`]);
  const rest = ankle.forward - planar(joints[`hip${side}`]).forward;
  if (phase < STANCE_SHARE) {
    let pitch = 0;
    if (phase < ROLL_ONTO_FLAT) pitch = HEEL_STRIKE_PITCH * (1 - smooth(phase / ROLL_ONTO_FLAT));
    else if (phase > HEEL_RISE) pitch = -TOE_OFF_PITCH * smooth((phase - HEEL_RISE) / (STANCE_SHARE - HEEL_RISE));
    // The foot rolls about the heel on landing and about the toe on leaving.
    const pivot = planar(pitch > 0 ? joints[`heel${side}`] : joints[`toe${side}`]).forward - ankle.forward;
    const offset = rotate(-pivot, ankle.up, pitch);
    const under = rest + STRIKE_AHEAD - WALK_CYCLE_METRES * phase;
    return { forward: under + pivot + offset.forward, up: offset.up, pitch };
  }
  const t = (phase - STANCE_SHARE) / (1 - STANCE_SHARE);
  const from = footPose(joints, side, STANCE_SHARE - 1e-6);
  const to = footPose(joints, side, 0);
  // Hermite with ground speed at both ends: the foot leaves and lands without a jerk.
  const tangent = -WALK_CYCLE_METRES * (1 - STANCE_SHARE);
  const t2 = t * t;
  const t3 = t2 * t;
  const forward = (2 * t3 - 3 * t2 + 1) * from.forward + (t3 - 2 * t2 + t) * tangent
    + (-2 * t3 + 3 * t2) * to.forward + (t3 - t2) * tangent;
  return {
    forward,
    up: from.up + (to.up - from.up) * smooth(t) + SWING_LIFT * Math.sin(Math.PI * t) ** 2,
    pitch: from.pitch + (to.pitch - from.pitch) * smooth(t),
  };
}

/** How far the hips must sink for a straight leg to reach its ankle. */
function requiredDrop(joints: PedestrianJoints, side: 'R' | 'L', foot: FootPose): number {
  const hip = planar(joints[`hip${side}`]);
  const knee = planar(joints[`knee${side}`]);
  const ankle = planar(joints[`ankle${side}`]);
  const reach = (Math.hypot(knee.forward - hip.forward, knee.up - hip.up)
    + Math.hypot(ankle.forward - knee.forward, ankle.up - knee.up)) * 0.998;
  return hip.up - foot.up - Math.sqrt(Math.max(0, reach * reach - foot.forward * foot.forward));
}

/** Rotation about the lateral axis that carries `rest` to `now`. */
function writeBone(out: Float32Array, offset: number, angle: number, rest: Planar, now: Planar): void {
  const c = Math.cos(angle);
  const s = Math.sin(angle);
  const restZ = -rest.forward;
  out.set([
    1, 0, 0, 0,
    0, c, -s, now.up - (c * rest.up - s * restZ),
    0, s, c, -now.forward - (s * rest.up + c * restZ),
  ], offset);
}

function writeWalkRow(joints: PedestrianJoints, phase: number, out: Float32Array, row: number): void {
  const bone = (index: number) => row + index * FLOATS_PER_BONE;
  const feet = {
    R: footPose(joints, 'R', phase),
    L: footPose(joints, 'L', (phase + SIDE_BONES.L.phase) % 1),
  };
  const drop = Math.max(MIN_PELVIS_DROP, requiredDrop(joints, 'R', feet.R), requiredDrop(joints, 'L', feet.L));
  const sink = (p: Planar): Planar => ({ forward: p.forward, up: p.up - drop });
  writeBone(out, bone(BODY_BONE), 0, { forward: 0, up: 0 }, { forward: 0, up: -drop });

  for (const side of ['R', 'L'] as const) {
    const bones = SIDE_BONES[side];
    const hip = planar(joints[`hip${side}`]);
    const knee = planar(joints[`knee${side}`]);
    const ankle = planar(joints[`ankle${side}`]);
    const thigh = Math.hypot(knee.forward - hip.forward, knee.up - hip.up);
    const shin = Math.hypot(ankle.forward - knee.forward, ankle.up - knee.up);

    const pelvis = sink(hip);
    const target = { forward: hip.forward + feet[side].forward, up: feet[side].up };
    const dForward = target.forward - pelvis.forward;
    const dUp = target.up - pelvis.up;
    const span = Math.min(thigh + shin - 1e-4, Math.max(Math.abs(thigh - shin) + 1e-4, Math.hypot(dForward, dUp)));
    // Angles from straight down, forward positive; the knee always bends forward.
    const thighAngle = Math.atan2(dForward, -dUp)
      + Math.acos((thigh * thigh + span * span - shin * shin) / (2 * thigh * span));
    const newKnee = {
      forward: pelvis.forward + thigh * Math.sin(thighAngle),
      up: pelvis.up - thigh * Math.cos(thighAngle),
    };
    const shinAngle = Math.atan2(target.forward - newKnee.forward, newKnee.up - target.up);
    writeBone(out, bone(bones.thigh), thighAngle - Math.atan2(knee.forward - hip.forward, hip.up - knee.up), hip, pelvis);
    writeBone(out, bone(bones.shin), shinAngle - Math.atan2(ankle.forward - knee.forward, knee.up - ankle.up), knee, newKnee);
    writeBone(out, bone(bones.foot), feet[side].pitch, ankle, target);

    // Each arm swings against the leg on its own side.
    const swing = -ARM_SWING * Math.cos(Math.PI * 2 * (phase + bones.phase));
    const shoulder = planar(joints[`shoulder${side}`]);
    const elbow = planar(joints[`elbow${side}`]);
    const newShoulder = sink(shoulder);
    const upper = rotate(elbow.forward - shoulder.forward, elbow.up - shoulder.up, swing);
    writeBone(out, bone(bones.upperArm), swing, shoulder, newShoulder);
    writeBone(out, bone(bones.foreArm), swing + 0.1 + Math.max(0, swing) * 0.8, elbow, {
      forward: newShoulder.forward + upper.forward,
      up: newShoulder.up + upper.up,
    });
  }
}

export function buildWalkTable(joints: PedestrianJoints): Float32Array {
  const rowFloats = PEDESTRIAN_BONES * FLOATS_PER_BONE;
  const table = new Float32Array(WALK_ROWS * rowFloats);
  for (let frame = 0; frame < WALK_FRAMES; frame += 1) {
    writeWalkRow(joints, frame / WALK_FRAMES, table, frame * rowFloats);
  }
  for (let bone = 0; bone < PEDESTRIAN_BONES; bone += 1) {
    table.set([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], WALK_FRAMES * rowFloats + bone * FLOATS_PER_BONE);
  }
  return table;
}
