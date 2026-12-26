import type {
  MutableAnchorCandidate,
  MutableRaycastHit,
  MutableVec3,
  Vec3,
} from '../physics/contracts.ts';

export function createMutableVec3(x = 0, y = 0, z = 0): MutableVec3 {
  return { x, y, z };
}

export function createMutableRaycastHit(): MutableRaycastHit {
  return {
    point: createMutableVec3(),
    normal: createMutableVec3(0, 1, 0),
    distance: 0,
    surfaceTag: 'terrain',
  };
}

export function createMutableAnchorCandidate(): MutableAnchorCandidate {
  return {
    point: createMutableVec3(),
    normal: createMutableVec3(0, 1, 0),
    distance: 0,
    score: 0,
  };
}

export function setVec3(out: MutableVec3, x: number, y: number, z: number): MutableVec3 {
  out.x = x;
  out.y = y;
  out.z = z;
  return out;
}

export function copyVec3(out: MutableVec3, src: Vec3): MutableVec3 {
  out.x = src.x;
  out.y = src.y;
  out.z = src.z;
  return out;
}

export function addVec3(out: MutableVec3, a: Vec3, b: Vec3): MutableVec3 {
  out.x = a.x + b.x;
  out.y = a.y + b.y;
  out.z = a.z + b.z;
  return out;
}

export function subVec3(out: MutableVec3, a: Vec3, b: Vec3): MutableVec3 {
  out.x = a.x - b.x;
  out.y = a.y - b.y;
  out.z = a.z - b.z;
  return out;
}

export function addScaledVec3(out: MutableVec3, dir: Vec3, scale: number): MutableVec3 {
  out.x += dir.x * scale;
  out.y += dir.y * scale;
  out.z += dir.z * scale;
  return out;
}

export function scaleVec3(out: MutableVec3, scalar: number): MutableVec3 {
  out.x *= scalar;
  out.y *= scalar;
  out.z *= scalar;
  return out;
}

export function dotVec3(a: Vec3, b: Vec3): number {
  return a.x * b.x + a.y * b.y + a.z * b.z;
}

export function lengthSqVec3(v: Vec3): number {
  return v.x * v.x + v.y * v.y + v.z * v.z;
}

export function lengthVec3(v: Vec3): number {
  return Math.hypot(v.x, v.y, v.z);
}

export function flatLengthVec3(v: Vec3): number {
  return Math.hypot(v.x, v.z);
}

export function distanceVec3(a: Vec3, b: Vec3): number {
  return Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
}

export function normalizeVec3(out: MutableVec3): MutableVec3 {
  const len = Math.hypot(out.x, out.y, out.z);
  if (len > 1e-8) {
    const inv = 1 / len;
    out.x *= inv;
    out.y *= inv;
    out.z *= inv;
  } else {
    out.x = 0;
    out.y = 0;
    out.z = 0;
  }
  return out;
}

export function lerpVec3(out: MutableVec3, target: Vec3, t: number): MutableVec3 {
  out.x += (target.x - out.x) * t;
  out.y += (target.y - out.y) * t;
  out.z += (target.z - out.z) * t;
  return out;
}

export function clampLengthVec3(out: MutableVec3, maxLen: number): MutableVec3 {
  const lenSq = out.x * out.x + out.y * out.y + out.z * out.z;
  if (lenSq > maxLen * maxLen && lenSq > 1e-12) {
    const scale = maxLen / Math.sqrt(lenSq);
    out.x *= scale;
    out.y *= scale;
    out.z *= scale;
  }
  return out;
}

export function clamp(value: number, min: number, max: number): number {
  return value < min ? min : value > max ? max : value;
}

export function smoothstep(x: number, edge0: number, edge1: number): number {
  if (edge0 === edge1) return x < edge0 ? 0 : 1;
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

export function wrapAngle(angle: number): number {
  return Math.atan2(Math.sin(angle), Math.cos(angle));
}

export function approach(current: number, target: number, rate: number, dt: number): number {
  return target + (current - target) * Math.exp(-rate * dt);
}
