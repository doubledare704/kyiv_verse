import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { MutableVec3, Vec3 } from '../../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  KTRN_MAGIC,
  KTRN_VERSION,
  type EnvironmentQuality,
  type TransitCatalog,
} from '../environment/EnvironmentTypes.ts';

export const TRANSIT_MAX_AGENTS = 80;
export const TRANSIT_FIXED_DT = 0.05; // 20 Hz independent fixed step
const STOP_DWELL_SEC = 6.0;
const SPAWN_RADIUS = 750;
const DESPAWN_RADIUS = 920;

export interface ParsedTransitRoutes {
  readonly routeCount: number;
  readonly pointCount: number;
  readonly stopCount: number;
  readonly pointOffset: Uint32Array;
  readonly pointCountPerRoute: Uint16Array;
  readonly stopOffset: Uint16Array;
  readonly stopCountPerRoute: Uint16Array;
  readonly routeNumber: Uint16Array;
  readonly mode: Uint8Array; // 0..5 matching transit catalog
  readonly lengthMeters: Float32Array;
  readonly loop: Uint8Array;
  readonly minX: Float32Array;
  readonly minZ: Float32Array;
  readonly maxX: Float32Array;
  readonly maxZ: Float32Array;
  readonly points: Float32Array;
  readonly cumDist: Float32Array;
  readonly stopDists: Float32Array;
}

export function parseTransitBinary(buffer: ArrayBuffer): ParsedTransitRoutes {
  const view = new DataView(buffer);
  if (buffer.byteLength < 32) {
    throw new Error(`KTRN buffer too short (${buffer.byteLength} bytes)`);
  }
  const magic = view.getUint32(0, true);
  if (magic !== KTRN_MAGIC) {
    throw new Error(`KTRN bad magic: 0x${magic.toString(16)}`);
  }
  const version = view.getUint16(4, true);
  if (version !== KTRN_VERSION) {
    throw new Error(`KTRN unsupported version: ${version}`);
  }
  const routeCount = view.getUint32(8, true);
  const pointCount = view.getUint32(12, true);
  const stopCount = view.getUint32(16, true);

  const routeBase = 32;
  const ptBase = routeBase + routeCount * 36;
  const stopBase = ptBase + pointCount * 12;
  const expected = stopBase + stopCount * 4;
  if (buffer.byteLength < expected) {
    throw new Error(`KTRN truncated: expected ${expected}, got ${buffer.byteLength}`);
  }

  const pointOffset = new Uint32Array(routeCount);
  const pointCountPerRoute = new Uint16Array(routeCount);
  const stopOffset = new Uint16Array(routeCount);
  const stopCountPerRoute = new Uint16Array(routeCount);
  const routeNumber = new Uint16Array(routeCount);
  const mode = new Uint8Array(routeCount);
  const lengthMeters = new Float32Array(routeCount);
  const minX = new Float32Array(routeCount);
  const minZ = new Float32Array(routeCount);
  const maxX = new Float32Array(routeCount);
  const maxZ = new Float32Array(routeCount);

  for (let i = 0; i < routeCount; i += 1) {
    const o = routeBase + i * 36;
    pointOffset[i] = view.getUint32(o, true);
    pointCountPerRoute[i] = view.getUint16(o + 4, true);
    stopOffset[i] = view.getUint16(o + 6, true);
    stopCountPerRoute[i] = view.getUint16(o + 8, true);
    routeNumber[i] = view.getUint16(o + 10, true);
    mode[i] = view.getUint8(o + 12);
    lengthMeters[i] = view.getFloat32(o + 16, true);
    minX[i] = view.getFloat32(o + 20, true);
    minZ[i] = view.getFloat32(o + 24, true);
    maxX[i] = view.getFloat32(o + 28, true);
    maxZ[i] = view.getFloat32(o + 32, true);
  }

  const points = new Float32Array(pointCount * 3);
  for (let i = 0; i < pointCount; i += 1) {
    const o = ptBase + i * 12;
    const p3 = i * 3;
    points[p3] = view.getFloat32(o, true);
    points[p3 + 1] = view.getFloat32(o + 4, true);
    points[p3 + 2] = view.getFloat32(o + 8, true);
  }

  const loop = new Uint8Array(routeCount);
  const cumDist = new Float32Array(pointCount);
  for (let r = 0; r < routeCount; r += 1) {
    const off = pointOffset[r]!;
    const cnt = pointCountPerRoute[r]!;
    if (cnt === 0) continue;
    let acc = 0;
    cumDist[off] = 0;
    for (let k = 1; k < cnt; k += 1) {
      const a3 = (off + k - 1) * 3;
      const b3 = (off + k) * 3;
      const dx = points[b3]! - points[a3]!;
      const dz = points[b3 + 2]! - points[a3 + 2]!;
      // KTRN v1 stop distances are planar projections, even on grades.
      acc += Math.hypot(dx, dz);
      cumDist[off + k] = acc;
    }
    lengthMeters[r] = Math.max(acc, 1);
    // A shared endpoint alone can also mean a return along the same road.
    const a = off * 3;
    const b = (off + cnt - 1) * 3;
    if (cnt > 3 && points[a] === points[b] && points[a + 1] === points[b + 1] && points[a + 2] === points[b + 2]) {
      const ax = points[a + 3]! - points[a]!;
      const az = points[a + 5]! - points[a + 2]!;
      const bx = points[b]! - points[b - 3]!;
      const bz = points[b + 2]! - points[b - 1]!;
      if (ax * bx + az * bz > 0.8 * Math.hypot(ax, az) * Math.hypot(bx, bz)) loop[r] = 1;
    }
  }

  const stopDists = new Float32Array(stopCount);
  for (let i = 0; i < stopCount; i += 1) {
    stopDists[i] = view.getFloat32(stopBase + i * 4, true);
  }

  return {
    routeCount,
    pointCount,
    stopCount,
    pointOffset,
    pointCountPerRoute,
    stopOffset,
    stopCountPerRoute,
    routeNumber,
    mode,
    lengthMeters, loop,
    minX,
    minZ,
    maxX,
    maxZ,
    points,
    cumDist,
    stopDists,
  };
}

export async function fetchTransitRoutes(url: string): Promise<ParsedTransitRoutes> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch transit routes: ${res.status}`);
  }
  return parseTransitBinary(await res.arrayBuffer());
}

/** Six floats per pole, see tools/kyiv/environment/roadside.py. */
export async function fetchTrolleyPoles(url: string): Promise<Float32Array> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch trolley poles: ${res.status}`);
  }
  return new Float32Array(await res.arrayBuffer());
}

export interface TransitGeometrySet {
  readonly catalog: TransitCatalog;
  readonly lod0: readonly THREE.BufferGeometry[];
  readonly lod1: readonly THREE.BufferGeometry[];
  dispose(): void;
}

function extractTransitGeometry(root: THREE.Object3D, label: string): THREE.BufferGeometry {
  let found: THREE.BufferGeometry | null = null;
  root.traverse((obj) => {
    if (!found && obj instanceof THREE.Mesh && obj.geometry instanceof THREE.BufferGeometry) {
      found = obj.geometry;
    }
  });
  if (!found) {
    throw new Error(`No mesh geometry found in transit GLB: ${label}`);
  }
  const geom: THREE.BufferGeometry = found;
  if (!geom.getAttribute('_veh')) {
    const count = geom.getAttribute('position')?.count ?? 0;
    geom.setAttribute('_veh', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
  }
  return geom;
}

export class TransitLibraryLoader {
  private readonly draco = new DRACOLoader();
  private readonly gltf = new GLTFLoader();

  public constructor(dracoDecoderPath = '/draco/') {
    this.draco.setDecoderPath(dracoDecoderPath);
    this.gltf.setDRACOLoader(this.draco);
  }

  public async loadLibrary(catalogUrl: string): Promise<TransitGeometrySet> {
    const res = await fetch(catalogUrl);
    if (!res.ok) {
      throw new Error(`Failed to fetch transit catalog: ${res.status}`);
    }
    const catalog = (await res.json()) as TransitCatalog;
    const pairs = await Promise.all(
      catalog.transit.map(async (entry) => {
        const [g0, g1] = await Promise.all([
          this.gltf.loadAsync(entry.lod0.url),
          this.gltf.loadAsync(entry.lod1.url),
        ]);
        return {
          g0: extractTransitGeometry(g0.scene, entry.lod0.url),
          g1: extractTransitGeometry(g1.scene, entry.lod1.url),
        };
      }),
    );
    const lod0 = pairs.map((p) => p.g0);
    const lod1 = pairs.map((p) => p.g1);
    return {
      catalog,
      lod0,
      lod1,
      dispose() {
        for (const g of lod0) g.dispose();
        for (const g of lod1) g.dispose();
      },
    };
  }

  public dispose(): void {
    this.draco.dispose();
  }
}

export interface TransitAgent {
  active: boolean;
  routeIdx: number;
  routeNumber: number;
  mode: number;
  dist: number;
  prevDist: number;
  dir: 1 | -1;
  speed: number;
  cruiseSpeed: number;
  dwellTimer: number;
  terminalTime: number;
  lastStopIdx: number;
  braking: boolean;
  readonly prevPos: MutableVec3;
  readonly currPos: MutableVec3;
  prevYaw: number;
  currYaw: number;
  prevPitch: number;
  currPitch: number;
}

function createTransitAgent(): TransitAgent {
  return {
    active: false,
    routeIdx: -1,
    routeNumber: 0,
    mode: 0,
    dist: 0,
    prevDist: 0,
    dir: 1,
    speed: 0,
    cruiseSpeed: 9,
    dwellTimer: 0,
    terminalTime: 0,
    lastStopIdx: -1,
    braking: false,
    prevPos: { x: 0, y: 0, z: 0 },
    currPos: { x: 0, y: 0, z: 0 },
    prevYaw: 0,
    currYaw: 0,
    prevPitch: 0,
    currPitch: 0,
  };
}

export function routeDistance(routes: ParsedTransitRoutes, route: number, distance: number): number {
  const length = routes.lengthMeters[route]!;
  if (routes.loop[route]) return ((distance % length) + length) % length;
  return Math.max(0, Math.min(length, distance));
}

export function sampleRoutePose(
  routes: ParsedTransitRoutes,
  routeIdx: number,
  dist: number,
  dir: 1 | -1,
  outPos: MutableVec3,
  outDir: MutableVec3,
): void {
  const off = routes.pointOffset[routeIdx]!;
  const cnt = routes.pointCountPerRoute[routeIdx]!;
  const pts = routes.points;
  const cum = routes.cumDist;
  const d = routeDistance(routes, routeIdx, dist);

  let seg = off;
  let high = off + cnt - 1;
  while (high - seg > 1) {
    const mid = (seg + high) >>> 1;
    if (cum[mid]! < d) seg = mid;
    else high = mid;
  }
  const d0 = cum[seg]!;
  const d1 = cum[seg + 1]!;
  const span = Math.max(1e-4, d1 - d0);
  const t = Math.max(0, Math.min(1, (d - d0) / span));

  const a3 = seg * 3;
  const b3 = (seg + 1) * 3;
  const ax = pts[a3]!;
  const ay = pts[a3 + 1]!;
  const az = pts[a3 + 2]!;
  const bx = pts[b3]!;
  const by = pts[b3 + 1]!;
  const bz = pts[b3 + 2]!;

  outPos.x = ax + (bx - ax) * t;
  outPos.y = ay + (by - ay) * t;
  outPos.z = az + (bz - az) * t;

  const dx = (bx - ax) * dir;
  const dy = (by - ay) * dir;
  const dz = (bz - az) * dir;
  const inv = 1 / Math.max(1e-4, Math.sqrt(dx * dx + dy * dy + dz * dz));
  outDir.x = dx * inv;
  outDir.y = dy * inv;
  outDir.z = dz * inv;
}

// Use a bogie-to-bogie chord for the rigid centre section across grade breaks.
export function sampleTramPose(routes: ParsedTransitRoutes, route: number, distance: number,
  pos: MutableVec3, dir: MutableVec3, rear: MutableVec3): void {
  const reach = routes.mode[route] === 5 ? 3 : 4;
  sampleRoutePose(routes, route, distance - reach, 1, rear, dir);
  sampleRoutePose(routes, route, distance + reach, 1, pos, dir);
  const dx = pos.x - rear.x;
  const dy = pos.y - rear.y;
  const dz = pos.z - rear.z;
  const length = Math.hypot(dx, dy, dz);
  if (length > 0.001) {
    dir.x = dx / length;
    dir.y = dy / length;
    dir.z = dz / length;
  }
  pos.x = (pos.x + rear.x) / 2;
  pos.y = (pos.y + rear.y) / 2;
  pos.z = (pos.z + rear.z) / 2;
}

function lerpAngle(a: number, b: number, t: number): number {
  let diff = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (diff < -Math.PI) diff += Math.PI * 2;
  return a + diff * t;
}

/**
 * Fixed-step (20 Hz) Kyiv public transport simulation with stop deceleration,
 * 6 s dwell times, route turnaround, and zero per-frame allocations.
 */
export class PublicTransportSimulation {
  private readonly routes: ParsedTransitRoutes;
  private readonly cruiseByMode: readonly number[];
  private readonly agents: TransitAgent[] = [];
  private readonly routeOccupancy = new Map<number, number>();

  private maxAgents = ENVIRONMENT_QUALITY_PRESETS.high.transitMaxVehicles;
  private accumulator = 0;
  private activeCount = 0;
  private scanCursor = 0;

  private readonly scratchPos: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly rear = { x: 0, y: 0, z: 0 };
  private readonly scratchDir: MutableVec3 = { x: 0, y: 0, z: -1 };

  public constructor(
    routes: ParsedTransitRoutes,
    catalog: TransitCatalog,
    initialQuality: EnvironmentQuality = 'high',
  ) {
    this.routes = routes;
    this.cruiseByMode = catalog.transit.map((t) => t.cruiseMs);
    this.maxAgents = Math.min(
      TRANSIT_MAX_AGENTS,
      ENVIRONMENT_QUALITY_PRESETS[initialQuality].transitMaxVehicles,
    );
    for (let i = 0; i < TRANSIT_MAX_AGENTS; i += 1) {
      this.agents.push(createTransitAgent());
    }
  }

  public setQuality(quality: EnvironmentQuality): void {
    this.maxAgents = Math.min(
      TRANSIT_MAX_AGENTS,
      ENVIRONMENT_QUALITY_PRESETS[quality].transitMaxVehicles,
    );
  }

  public getAgents(): readonly TransitAgent[] {
    return this.agents;
  }

  public getActiveCount(): number {
    return this.activeCount;
  }

  public getAlpha(): number {
    return Math.max(0, Math.min(1, this.accumulator / TRANSIT_FIXED_DT));
  }

  public interpolatePose(
    agent: TransitAgent,
    alpha: number,
    outPos: MutableVec3,
  ): { yaw: number; pitch: number } {
    outPos.x = agent.prevPos.x + (agent.currPos.x - agent.prevPos.x) * alpha;
    outPos.y = agent.prevPos.y + (agent.currPos.y - agent.prevPos.y) * alpha;
    outPos.z = agent.prevPos.z + (agent.currPos.z - agent.prevPos.z) * alpha;
    return {
      yaw: lerpAngle(agent.prevYaw, agent.currYaw, alpha),
      pitch: agent.prevPitch + (agent.currPitch - agent.prevPitch) * alpha,
    };
  }

  public step(dt: number, playerPos: Vec3, overrideCap?: number): void {
    this.accumulator += Math.min(dt, 0.2);
    const cap = overrideCap !== undefined
      ? Math.min(TRANSIT_MAX_AGENTS, overrideCap)
      : this.maxAgents;
    while (this.accumulator >= TRANSIT_FIXED_DT) {
      this.accumulator -= TRANSIT_FIXED_DT;
      this.fixedStep(TRANSIT_FIXED_DT, playerPos, cap);
    }
  }

  private fixedStep(dt: number, playerPos: Vec3, cap: number): void {
    const r = this.routes;
    const despawnSq = DESPAWN_RADIUS * DESPAWN_RADIUS;

    // 1. Update active transit agents
    let count = 0;
    for (let i = 0; i < this.agents.length; i += 1) {
      const a = this.agents[i]!;
      if (!a.active) continue;

      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > despawnSq || count >= cap) {
        const prev = this.routeOccupancy.get(a.routeIdx) ?? 1;
        if (prev <= 1) this.routeOccupancy.delete(a.routeIdx);
        else this.routeOccupancy.set(a.routeIdx, prev - 1);
        a.active = false;
        continue;
      }
      count += 1;

      a.prevPos.x = a.currPos.x;
      a.prevPos.y = a.currPos.y;
      a.prevPos.z = a.currPos.z;
      a.prevYaw = a.currYaw;
      a.prevPitch = a.currPitch;

      a.prevDist = a.dist;

      // Trams change driving ends. Road vehicles turn slowly during layover.
      if (a.terminalTime > 0) {
        a.terminalTime = Math.max(0, a.terminalTime - dt);
        if (a.mode < 4) {
          sampleRoutePose(r, a.routeIdx, a.dist, a.dir, this.scratchPos, this.scratchDir);
          const t = Math.min(1, Math.max(0, (5 - a.terminalTime) / 4));
          const angle = Math.PI * t * t * (3 - 2 * t);
          a.currYaw = Math.atan2(-this.scratchDir.x, -this.scratchDir.z) + angle;
          a.currPitch = Math.asin(Math.max(-0.4, Math.min(0.4, this.scratchDir.y))) * Math.cos(angle);
        }
        if (!a.terminalTime) a.dir = a.dir === 1 ? -1 : 1;
        continue;
      }

      // Stop dwell
      if (a.dwellTimer > 0) {
        a.dwellTimer -= dt;
        a.speed = 0;
        a.braking = true;
        continue;
      }

      const routeLen = r.lengthMeters[a.routeIdx]!;
      const stopOff = r.stopOffset[a.routeIdx]!;
      const stopCnt = r.stopCountPerRoute[a.routeIdx]!;

      // Check upcoming stop along travel direction
      const inset = Math.min(routeLen / 2, a.mode === 5 ? 12 : a.mode === 4 ? 7 : a.mode === 2 ? 4.4 : 0);
      const terminal = a.dir === 1 ? routeLen - inset : inset;
      const loop = r.loop[a.routeIdx];
      const remaining = loop ? Infinity : Math.max(0, (terminal - a.dist) * a.dir);
      let targetSpeed = Math.min(a.cruiseSpeed, Math.sqrt(4.8 * remaining));
      let braking = targetSpeed < a.speed;
      for (let k = 0; k < stopCnt; k += 1) {
        const s = a.dir === 1 ? k : stopCnt - 1 - k;
        const sd = r.stopDists[stopOff + s]!;
        if (s === a.lastStopIdx) {
          const gap = Math.abs(sd - a.dist);
          if (gap < 1 || (loop && routeLen - gap < 1)) continue;
          a.lastStopIdx = -1;
        }
        let ahead = (sd - a.dist) * a.dir;
        if (loop && ahead < -0.01) ahead += routeLen;
        if (ahead >= -0.01 && ahead <= remaining + 0.01 && ahead < 42.0) {
          if (ahead <= Math.max(0.06, a.speed * dt)) {
            a.dist = sd;
            a.dwellTimer = STOP_DWELL_SEC;
            a.lastStopIdx = s;
            a.speed = 0;
            braking = true;
            targetSpeed = 0;
          } else {
            targetSpeed = Math.min(targetSpeed, Math.sqrt(4.8 * ahead));
            braking = true;
          }
          break;
        }
      }

      if (a.dwellTimer <= 0) {
        const accel = targetSpeed >= a.speed ? 1.8 : -3.4;
        const ns = a.speed + accel * dt;
        a.speed = targetSpeed >= a.speed
          ? Math.min(targetSpeed, Math.max(0, ns))
          : Math.max(targetSpeed, Math.max(0, ns));
      }
      a.braking = braking || a.speed < 0.2;
      a.dist += a.speed * a.dir * dt;

      if (loop) {
        const wrapped = routeDistance(r, a.routeIdx, a.dist);
        // Preserve the short interpolation path through the seam.
        if (Math.abs(wrapped - a.prevDist) > routeLen / 2) a.prevDist -= a.dir * routeLen;
        a.dist = wrapped;
      } else if ((terminal - a.dist) * a.dir <= 0.01) {
        a.dist = terminal;
        a.speed = 0;
        a.braking = true;
        a.terminalTime = STOP_DWELL_SEC;
        a.dwellTimer = 0;
      }

      if (a.mode >= 4) sampleTramPose(r, a.routeIdx, a.dist, this.scratchPos, this.scratchDir, this.rear);
      else sampleRoutePose(r, a.routeIdx, a.dist, a.dir, this.scratchPos, this.scratchDir);
      a.currPos.x = this.scratchPos.x;
      a.currPos.y = this.scratchPos.y;
      a.currPos.z = this.scratchPos.z;
      a.currYaw = Math.atan2(-this.scratchDir.x, -this.scratchDir.z);
      a.currPitch = Math.asin(Math.max(-0.4, Math.min(0.4, this.scratchDir.y)));
    }
    this.activeCount = count;

    // 2. Spawn on nearby routes
    if (this.activeCount < cap && r.routeCount > 0) {
      let spawned = 0;
      const checks = Math.min(r.routeCount, 120);
      for (let k = 0; k < checks && spawned < 3 && this.activeCount < cap; k += 1) {
        const ri = (this.scanCursor + k) % r.routeCount;
        // Skip routes already hosting a vehicle
        if ((this.routeOccupancy.get(ri) ?? 0) >= 1) continue;
        // AABB distance check
        const dx = Math.max(r.minX[ri]! - playerPos.x, 0, playerPos.x - r.maxX[ri]!);
        const dz = Math.max(r.minZ[ri]! - playerPos.z, 0, playerPos.z - r.maxZ[ri]!);
        if (dx * dx + dz * dz > SPAWN_RADIUS * SPAWN_RADIUS) continue;

        let slot: TransitAgent | undefined;
        for (let j = 0; j < this.agents.length; j += 1) {
          if (!this.agents[j]!.active) {
            slot = this.agents[j];
            break;
          }
        }
        if (!slot) break;

        const len = r.lengthMeters[ri]!;
        const startDist = len * (((ri * 0.37) % 0.8) + 0.1);
        const dir: 1 | -1 = ri % 2 === 0 ? 1 : -1;
        if (r.mode[ri]! >= 4) sampleTramPose(r, ri, startDist, this.scratchPos, this.scratchDir, this.rear);
        else sampleRoutePose(r, ri, startDist, dir, this.scratchPos, this.scratchDir);
        const pdx = this.scratchPos.x - playerPos.x;
        const pdz = this.scratchPos.z - playerPos.z;
        if (pdx * pdx + pdz * pdz > DESPAWN_RADIUS * DESPAWN_RADIUS) continue;

        const mode = r.mode[ri]!;
        const yaw = Math.atan2(-this.scratchDir.x, -this.scratchDir.z);
        const pitch = Math.asin(Math.max(-0.4, Math.min(0.4, this.scratchDir.y)));
        slot.active = true;
        slot.routeIdx = ri;
        slot.routeNumber = r.routeNumber[ri]!;
        slot.mode = mode;
        slot.dist = slot.prevDist = startDist;
        slot.dir = dir;
        slot.cruiseSpeed = this.cruiseByMode[mode] ?? 9;
        slot.speed = slot.cruiseSpeed * 0.8;
        slot.dwellTimer = slot.terminalTime = 0;
        slot.lastStopIdx = -1;
        slot.braking = false;
        slot.prevPos.x = this.scratchPos.x;
        slot.prevPos.y = this.scratchPos.y;
        slot.prevPos.z = this.scratchPos.z;
        slot.currPos.x = this.scratchPos.x;
        slot.currPos.y = this.scratchPos.y;
        slot.currPos.z = this.scratchPos.z;
        slot.prevYaw = yaw;
        slot.currYaw = yaw;
        slot.prevPitch = pitch;
        slot.currPitch = pitch;

        this.routeOccupancy.set(ri, 1);
        this.activeCount += 1;
        spawned += 1;
      }
      this.scanCursor = (this.scanCursor + checks) % r.routeCount;
    }
  }
}
