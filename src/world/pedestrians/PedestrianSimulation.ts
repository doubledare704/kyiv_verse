import type { MutableVec3, Vec3 } from '../../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
} from '../environment/EnvironmentTypes.ts';
import {
  FLAG_BRIDGE,
  FLAG_ROUNDABOUT,
  FLAG_WIDE_ROADWAY,
  sampleLanePose,
  type LaneRef,
  type ParsedRoadTile,
  type RoadGraph,
} from '../traffic/RoadGraph.ts';

export const PEDESTRIAN_MAX_AGENTS = 300;
export const PEDESTRIAN_FIXED_DT = 0.05; // 20 Hz independent fixed step
export const PEDESTRIAN_MIN_SPEED = 1.2;
export const PEDESTRIAN_MAX_SPEED = 1.7;
export const SIDEWALK_CURB_OFFSET = 1.0;
/** Steps from the class default over the wider carriageway, lamps and street trees of Khreshchatyk. */
const WIDE_ROADWAY_EXTRA = 4.5;
export const PLAYER_DODGE_RADIUS = 3.5;
export const PLAYER_DODGE_MAX_OFFSET = 1.15;
export const PLAYER_DODGE_MAX_VERTICAL = 8.0;
export const PED_AVOID_RADIUS = 1.8;
export const PED_MIN_SEPARATION = 0.78;
export const PED_AVOID_MAX_OFFSET = 0.9;
export const PED_SPAWN_MIN_SPACING = 1.8;

const SPAWN_MIN_DIST = 14;
const DESPAWN_PADDING = 65;
const STRIDE_RAD_PER_METER = 4.6;
const DODGE_LERP_RATE = 6.5;
const ROAD_GRID_CELL = 32;
const MIN_PEDESTRIAN_LANE_LENGTH = 16;
const MAX_CONTINUATION_GAP = 5.0;
const PLAZA_SPAWN_ATTEMPTS = 8;
const PLAZA_TARGET_ATTEMPTS = 8;

export interface PedestrianPlazaZone {
  readonly id: string;
  readonly x: number;
  readonly z: number;
  readonly radius: number;
  readonly targetCount: number;
}

/** Major Kyiv pedestrian plazas matching METRO_STATIONS world coordinates. */
export const PEDESTRIAN_PLAZA_ZONES: readonly PedestrianPlazaZone[] = [
  { id: 'maidan_nezalezhnosti', x: -35.4, z: -567.8, radius: 52, targetCount: 34 },
  { id: 'kontraktova_ploshcha', x: -602.3, z: -2237.6, radius: 52, targetCount: 30 },
];

export type PedestrianKind = 'sidewalk' | 'plaza';

export interface PedestrianAgent {
  active: boolean;
  kind: PedestrianKind;
  laneRef: LaneRef | null;
  distAlongLane: number;
  direction: -1 | 1;
  sidewalkSide: -1 | 1;
  lateralOffset: number;
  laneJitter: number;
  dodgeOffset: number;
  pedAvoidOffset: number;
  plazaIndex: number;
  plazaCenterX: number;
  plazaCenterZ: number;
  plazaGroundY: number;
  plazaTargetX: number;
  plazaTargetZ: number;
  plazaPause: number;
  speed: number;
  walkPhase: number;
  prevWalkPhase: number;
  strideAmp: number;
  heightScale: number;
  coatColorIdx: number;
  pantsColorIdx: number;
  readonly prevPos: MutableVec3;
  readonly currPos: MutableVec3;
  prevYaw: number;
  currYaw: number;
}

export interface PedestrianSimulationOptions {
  /** Optional terrain/road height sampler for plaza strollers. */
  groundHeightFn?: (x: number, z: number) => number | null;
  /** Optional override for minimum spawn distance from the player. */
  spawnMinDist?: number;
}

/** Lateral offset (m) from a lane centerline onto the right-hand outer sidewalk curb. */
export function sidewalkOffsetForRoadClass(roadClass: number): number {
  if (roadClass <= 1) return 2.6 + SIDEWALK_CURB_OFFSET; // 3.6 m (+1.75 m lane => 5.35 m from center)
  if (roadClass === 2) return 2.2 + SIDEWALK_CURB_OFFSET; // 3.2 m (+1.75 m lane => 4.95 m from center)
  if (roadClass === 3) return 1.8 + SIDEWALK_CURB_OFFSET; // 2.8 m (+1.75 m lane => 4.55 m from center)
  return 1.6 + SIDEWALK_CURB_OFFSET; // 2.6 m (+1.75 m lane => 4.35 m from center)
}

function sidewalkOffset(tile: ParsedRoadTile, laneIdx: number): number {
  const extra = (tile.flags[laneIdx]! & FLAG_WIDE_ROADWAY) !== 0 ? WIDE_ROADWAY_EXTRA : 0;
  return Math.max(
    sidewalkOffsetForRoadClass(tile.roadClass[laneIdx]!) + extra,
    (tile.curbDistanceDm?.[laneIdx] ?? 0) * 0.1 + SIDEWALK_CURB_OFFSET,
  );
}

/** Clearance half-width (m) around each lane centerline treated as active drivable roadway. */
export function roadwayClearanceForRoadClass(roadClass: number): number {
  if (roadClass <= 1) return 3.0;
  if (roadClass === 2) return 2.6;
  if (roadClass === 3) return 2.2;
  return 2.1;
}

function isPedestrianEligibleLane(tile: ParsedRoadTile, laneIdx: number): boolean {
  const rc = tile.roadClass[laneIdx]!;
  if (rc === 0) return false;
  const flags = tile.flags[laneIdx]!;
  if ((flags & (FLAG_ROUNDABOUT | FLAG_BRIDGE)) !== 0) return false;
  if (tile.lengthMeters[laneIdx]! < MIN_PEDESTRIAN_LANE_LENGTH) return false;
  return true;
}

function roadGridKey(cx: number, cz: number): number {
  return ((cx + 32768) << 16) | ((cz + 32768) & 0xffff);
}

function createAgent(): PedestrianAgent {
  return {
    active: false,
    kind: 'sidewalk',
    laneRef: null,
    distAlongLane: 0,
    direction: 1,
    sidewalkSide: 1,
    lateralOffset: 0,
    laneJitter: 0,
    dodgeOffset: 0,
    pedAvoidOffset: 0,
    plazaIndex: -1,
    plazaCenterX: 0,
    plazaCenterZ: 0,
    plazaGroundY: 0,
    plazaTargetX: 0,
    plazaTargetZ: 0,
    plazaPause: 0,
    speed: 1.4,
    walkPhase: 0,
    prevWalkPhase: 0,
    strideAmp: 1,
    heightScale: 1,
    coatColorIdx: 0,
    pantsColorIdx: 0,
    prevPos: { x: 0, y: 0, z: 0 },
    currPos: { x: 0, y: 0, z: 0 },
    prevYaw: 0,
    currYaw: 0,
  };
}

function lerpAngle(a: number, b: number, t: number): number {
  let diff = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (diff < -Math.PI) diff += Math.PI * 2;
  return a + diff * t;
}

/**
 * Lightweight fixed-step (20 Hz) sidewalk & plaza pedestrian simulation over the resident RoadGraph.
 * Pre-allocated agent pool, cached tile list, zero per-frame allocations in hot loops.
 */
export class PedestrianSimulation {
  private readonly graph: RoadGraph;
  private readonly agents: PedestrianAgent[] = [];
  private readonly groundHeightFn: ((x: number, z: number) => number | null) | undefined;
  private readonly spawnMinDist: number;
  private readonly cachedTiles: ParsedRoadTile[] = [];
  private cachedTileRev = -1;
  private readonly plazaCounts = new Int32Array(PEDESTRIAN_PLAZA_ZONES.length);
  private readonly activeIndices: number[] = [];
  private readonly roadGrid = new Map<number, number[]>();
  private readonly segAx: number[] = [];
  private readonly segAz: number[] = [];
  private readonly segBx: number[] = [];
  private readonly segBz: number[] = [];
  private readonly segClearSq: number[] = [];

  private quality: EnvironmentQuality = 'high';
  private maxAgents = ENVIRONMENT_QUALITY_PRESETS.high.pedestrianMaxCount;
  private maxDist = ENVIRONMENT_QUALITY_PRESETS.high.pedestrianMaxDist;
  private simTime = 0;
  private accumulator = 0;
  private activeCount = 0;
  private rngState = 0x5f3759df;

  private readonly scratchPos: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchDir: MutableVec3 = { x: 0, y: 0, z: -1 };
  private readonly scratchNextPos: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchNextDir: MutableVec3 = { x: 0, y: 0, z: -1 };

  public constructor(
    graph: RoadGraph,
    initialQuality: EnvironmentQuality = 'high',
    options?: PedestrianSimulationOptions,
  ) {
    this.graph = graph;
    this.groundHeightFn = options?.groundHeightFn;
    this.spawnMinDist = options?.spawnMinDist ?? SPAWN_MIN_DIST;
    this.setQuality(initialQuality);
    for (let i = 0; i < PEDESTRIAN_MAX_AGENTS; i += 1) {
      this.agents.push(createAgent());
    }
  }

  public getQuality(): EnvironmentQuality {
    return this.quality;
  }

  public setQuality(quality: EnvironmentQuality): void {
    this.quality = quality;
    const preset = ENVIRONMENT_QUALITY_PRESETS[quality];
    this.maxAgents = Math.min(PEDESTRIAN_MAX_AGENTS, preset.pedestrianMaxCount);
    this.maxDist = preset.pedestrianMaxDist;
  }

  public getAgents(): readonly PedestrianAgent[] {
    return this.agents;
  }

  public getActiveCount(): number {
    return this.activeCount;
  }

  public getMaxDist(): number {
    return this.maxDist;
  }

  public getAlpha(): number {
    return Math.max(0, Math.min(1, this.accumulator / PEDESTRIAN_FIXED_DT));
  }

  public getSimTime(): number {
    return this.simTime;
  }

  public interpolatePose(
    agent: PedestrianAgent,
    alpha: number,
    outPos: MutableVec3,
  ): { yaw: number; walkPhase: number; strideAmp: number } {
    outPos.x = agent.prevPos.x + (agent.currPos.x - agent.prevPos.x) * alpha;
    outPos.y = agent.prevPos.y + (agent.currPos.y - agent.prevPos.y) * alpha;
    outPos.z = agent.prevPos.z + (agent.currPos.z - agent.prevPos.z) * alpha;
    return {
      yaw: lerpAngle(agent.prevYaw, agent.currYaw, alpha),
      walkPhase: agent.prevWalkPhase + (agent.walkPhase - agent.prevWalkPhase) * alpha,
      strideAmp: agent.strideAmp,
    };
  }

  private rand(): number {
    let x = this.rngState;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.rngState = x >>> 0;
    return (this.rngState & 0xffffff) / 0x1000000;
  }

  private syncTileCache(): void {
    const rev = this.graph.signalRevision;
    if (rev === this.cachedTileRev) return;
    this.cachedTileRev = rev;
    this.cachedTiles.length = 0;
    for (const tile of this.graph.getTiles()) {
      this.cachedTiles.push(tile);
    }
    this.rebuildRoadGrid();
    // Newly streamed cross streets can invalidate a previously safe sidewalk or plaza.
    for (const a of this.agents) {
      if (a.active && this.isPointOnRoadway(a.currPos.x, a.currPos.z)) {
        a.active = false;
        a.laneRef = null;
      }
    }
  }

  private rebuildRoadGrid(): void {
    this.roadGrid.clear();
    this.segAx.length = 0;
    this.segAz.length = 0;
    this.segBx.length = 0;
    this.segBz.length = 0;
    this.segClearSq.length = 0;

    for (let ti = 0; ti < this.cachedTiles.length; ti += 1) {
      const tile = this.cachedTiles[ti]!;
      const pts = tile.points;
      for (let li = 0; li < tile.laneCount; li += 1) {
        // Keep a shoulder inside the walking line for separation and player avoidance.
        const clear = Math.max(roadwayClearanceForRoadClass(tile.roadClass[li]!), sidewalkOffset(tile, li) - 0.6);
        const off = tile.pointOffset[li]!;
        const cnt = tile.pointCountPerLane[li]!;
        for (let k = 0; k < cnt - 1; k += 1) {
          const a3 = (off + k) * 3;
          const b3 = (off + k + 1) * 3;
          const ax = pts[a3]!;
          const az = pts[a3 + 2]!;
          const bx = pts[b3]!;
          const bz = pts[b3 + 2]!;
          this.addRoadSegment(ax, az, bx, bz, clear);
        }
        // Cars interpolate between offset lane endpoints as they turn.
        const exits = this.graph.getOutgoing(tile.endHash[li]!);
        if (!exits || cnt < 2) continue;
        const end = (off + cnt - 1) * 3;
        for (const exit of exits) {
          const start = exit.tile.pointOffset[exit.laneIdx]! * 3;
          const bx = exit.tile.points[start]!;
          const bz = exit.tile.points[start + 2]!;
          const gap = Math.hypot(bx - pts[end]!, bz - pts[end + 2]!);
          if (gap > 0.1 && gap <= 11) this.addRoadSegment(pts[end]!, pts[end + 2]!, bx, bz, 2.1);
        }
      }
    }
  }

  private addRoadSegment(ax: number, az: number, bx: number, bz: number, clear: number): void {
    const segIdx = this.segAx.length;
    this.segAx.push(ax);
    this.segAz.push(az);
    this.segBx.push(bx);
    this.segBz.push(bz);
    this.segClearSq.push(clear * clear);

    const minCx = Math.floor((Math.min(ax, bx) - clear) / ROAD_GRID_CELL);
    const maxCx = Math.floor((Math.max(ax, bx) + clear) / ROAD_GRID_CELL);
    const minCz = Math.floor((Math.min(az, bz) - clear) / ROAD_GRID_CELL);
    const maxCz = Math.floor((Math.max(az, bz) + clear) / ROAD_GRID_CELL);
    for (let cx = minCx; cx <= maxCx; cx += 1) {
      for (let cz = minCz; cz <= maxCz; cz += 1) {
        const key = roadGridKey(cx, cz);
        let bucket = this.roadGrid.get(key);
        if (!bucket) {
          bucket = [];
          this.roadGrid.set(key, bucket);
        }
        bucket.push(segIdx);
      }
    }
  }

  /** The far footway of a wide road can lie well above or below its lanes on a slope. */
  private sidewalkHeight(tile: ParsedRoadTile, laneIdx: number, x: number, laneY: number, z: number): number {
    if ((tile.flags[laneIdx]! & FLAG_WIDE_ROADWAY) === 0) return laneY;
    const y = this.groundHeightFn?.(x, z) ?? laneY;
    return Math.abs(y - laneY) < 2 ? y : laneY;
  }

  private isPointOnRoadway(x: number, z: number): boolean {
    if (this.segAx.length === 0) return false;
    const cx = Math.floor(x / ROAD_GRID_CELL);
    const cz = Math.floor(z / ROAD_GRID_CELL);
    // Each segment is already indexed into every cell intersecting its expanded bounds.
    const bucket = this.roadGrid.get(roadGridKey(cx, cz));
    if (!bucket) return false;
    for (let bi = 0; bi < bucket.length; bi += 1) {
      const i = bucket[bi]!;
      const ax = this.segAx[i]!;
      const az = this.segAz[i]!;
      const abx = this.segBx[i]! - ax;
      const abz = this.segBz[i]! - az;
      const apx = x - ax;
      const apz = z - az;
      const lenSq = abx * abx + abz * abz;
      let t = lenSq > 1e-6 ? (apx * abx + apz * abz) / lenSq : 0;
      if (t < 0) t = 0;
      else if (t > 1) t = 1;
      const qx = ax + abx * t - x;
      const qz = az + abz * t - z;
      if (qx * qx + qz * qz < this.segClearSq[i]!) {
        return true;
      }
    }
    return false;
  }

  private crossesRoadway(from: Vec3, x: number, z: number): boolean {
    if (this.isPointOnRoadway(x, z)) return true;
    const dx = x - from.x;
    const dz = z - from.z;
    // Ordinary 20 Hz steps are short. A change of tangent or lane can span several metres.
    const steps = Math.ceil(Math.hypot(dx, dz) / 0.35);
    for (let i = 1; i < steps; i += 1) {
      if (this.isPointOnRoadway(from.x + dx * i / steps, from.z + dz * i / steps)) return true;
    }
    return false;
  }

  public step(dt: number, playerPos: Vec3, overrideMaxAgents?: number): void {
    const clampedDt = Math.min(dt, 0.2);
    this.accumulator += clampedDt;
    const cap = overrideMaxAgents !== undefined
      ? Math.min(PEDESTRIAN_MAX_AGENTS, overrideMaxAgents)
      : this.maxAgents;

    while (this.accumulator >= PEDESTRIAN_FIXED_DT) {
      this.accumulator -= PEDESTRIAN_FIXED_DT;
      this.fixedStep(PEDESTRIAN_FIXED_DT, playerPos, cap);
    }
  }

  private fixedStep(dt: number, playerPos: Vec3, cap: number): void {
    this.simTime += dt;
    this.syncTileCache();
    this.plazaCounts.fill(0);

    const despawnDist = this.maxDist + DESPAWN_PADDING;
    const despawnSq = despawnDist * despawnDist;
    let count = 0;
    this.activeIndices.length = 0;

    // 1. Validate & despawn distant or unloaded agents.
    for (let i = 0; i < this.agents.length; i += 1) {
      const a = this.agents[i]!;
      if (!a.active) continue;

      if (a.kind === 'sidewalk') {
        const ref = a.laneRef;
        if (!ref || this.graph.getTileRefs(ref.tileId)?.[ref.laneIdx] !== ref) {
          a.active = false;
          a.laneRef = null;
          continue;
        }
      }

      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > despawnSq || count >= cap) {
        a.active = false;
        a.laneRef = null;
        continue;
      }

      if (a.kind === 'plaza' && a.plazaIndex >= 0 && a.plazaIndex < this.plazaCounts.length) {
        this.plazaCounts[a.plazaIndex] = (this.plazaCounts[a.plazaIndex] ?? 0) + 1;
      }
      this.activeIndices.push(i);
      count += 1;
    }
    this.activeCount = count;

    // 2. Spawn up to 6 pedestrians per tick to populate smoothly without spikes.
    if (this.activeCount < cap) {
      let budget = Math.min(6, cap - this.activeCount);
      budget -= this.trySpawnPlazaStrollers(playerPos, budget);
      if (budget > 0 && this.cachedTiles.length > 0) {
        this.trySpawnSidewalkPedestrians(playerPos, budget);
      }
    }

    // 3. Advance all active pedestrians.
    const dodgeBlend = Math.min(1, dt * DODGE_LERP_RATE);
    for (let ai = 0; ai < this.activeIndices.length; ai += 1) {
      const idx = this.activeIndices[ai]!;
      const a = this.agents[idx]!;
      if (!a.active) continue;

      a.prevPos.x = a.currPos.x;
      a.prevPos.y = a.currPos.y;
      a.prevPos.z = a.currPos.z;
      a.prevYaw = a.currYaw;
      a.prevWalkPhase = a.walkPhase;

      if (a.kind === 'plaza') {
        this.stepPlazaAgent(a, idx, dt, playerPos, dodgeBlend);
      } else {
        this.stepSidewalkAgent(a, idx, dt, playerPos, dodgeBlend);
      }
    }

    // 4. Hard separation pass so pedestrians never clip through each other.
    this.resolvePedestrianOverlaps();
  }

  private computePlayerDodgeTarget(
    px: number,
    py: number,
    pz: number,
    rightX: number,
    rightZ: number,
    playerPos: Vec3,
    awayOnly: boolean,
  ): number {
    const dy = Math.abs(playerPos.y - py);
    if (dy > PLAYER_DODGE_MAX_VERTICAL) return 0;
    const toPedX = px - playerPos.x;
    const toPedZ = pz - playerPos.z;
    const distSq = toPedX * toPedX + toPedZ * toPedZ;
    if (distSq > PLAYER_DODGE_RADIUS * PLAYER_DODGE_RADIUS) return 0;

    const dist = Math.sqrt(distSq);
    const strength = 1 - dist / PLAYER_DODGE_RADIUS;
    const sideDot = toPedX * rightX + toPedZ * rightZ;
    const magnitude = PLAYER_DODGE_MAX_OFFSET * (0.45 + 0.55 * strength);
    if (awayOnly) {
      // Sidewalk pedestrians only step further away from the road curb toward buildings.
      return magnitude;
    }
    const awaySign = sideDot >= 0 ? 1 : -1;
    return awaySign * magnitude;
  }

  private hasNearbyPedestrian(x: number, y: number, z: number, minDist: number): boolean {
    const minDistSq = minDist * minDist;
    for (let ai = 0; ai < this.activeIndices.length; ai += 1) {
      const other = this.agents[this.activeIndices[ai]!]!;
      if (!other.active) continue;
      if (Math.abs(other.currPos.y - y) > 2.0) continue;
      const dx = other.currPos.x - x;
      const dz = other.currPos.z - z;
      if (dx * dx + dz * dz < minDistSq) return true;
    }
    return false;
  }

  private resolvePedestrianOverlaps(): void {
    const minSep = PED_MIN_SEPARATION;
    const minSepSq = minSep * minSep;
    const n = this.activeIndices.length;
    for (let i = 0; i < n; i += 1) {
      const a = this.agents[this.activeIndices[i]!]!;
      if (!a.active) continue;
      for (let j = i + 1; j < n; j += 1) {
        const b = this.agents[this.activeIndices[j]!]!;
        if (!b.active) continue;
        if (Math.abs(a.currPos.y - b.currPos.y) > 2.0) continue;
        const dx = a.currPos.x - b.currPos.x;
        const dz = a.currPos.z - b.currPos.z;
        const dSq = dx * dx + dz * dz;
        if (dSq >= minSepSq) continue;

        const dist = Math.sqrt(dSq);
        let nx = 0;
        let nz = 0;
        if (dist > 1e-4) {
          nx = dx / dist;
          nz = dz / dist;
        } else {
          nx = Math.cos(a.currYaw);
          nz = -Math.sin(a.currYaw);
        }
        const push = 0.5 * (minSep - dist) + 0.01;
        const ax1 = a.currPos.x + nx * push;
        const az1 = a.currPos.z + nz * push;
        const bx1 = b.currPos.x - nx * push;
        const bz1 = b.currPos.z - nz * push;
        const aBlocked = this.isPointOnRoadway(ax1, az1);
        const bBlocked = this.isPointOnRoadway(bx1, bz1);

        if (!aBlocked && !bBlocked) {
          a.currPos.x = ax1;
          a.currPos.z = az1;
          b.currPos.x = bx1;
          b.currPos.z = bz1;
        } else if (aBlocked && !bBlocked) {
          const bx2 = b.currPos.x - nx * push * 2;
          const bz2 = b.currPos.z - nz * push * 2;
          if (!this.isPointOnRoadway(bx2, bz2)) {
            b.currPos.x = bx2;
            b.currPos.z = bz2;
          }
        } else if (!aBlocked && bBlocked) {
          const ax2 = a.currPos.x + nx * push * 2;
          const az2 = a.currPos.z + nz * push * 2;
          if (!this.isPointOnRoadway(ax2, az2)) {
            a.currPos.x = ax2;
            a.currPos.z = az2;
          }
        }
      }
    }
  }

  private stepSidewalkAgent(
    a: PedestrianAgent,
    selfIdx: number,
    dt: number,
    playerPos: Vec3,
    dodgeBlend: number,
  ): void {
    const ref = a.laneRef;
    if (!ref) {
      a.active = false;
      return;
    }

    const tile = ref.tile;
    const laneIdx = ref.laneIdx;
    const laneLen = tile.lengthMeters[laneIdx]!;
    const prevDist = a.distAlongLane;
    const prevOffset = a.lateralOffset;

    // Peek current lane frame so we can yield to slower pedestrians directly ahead
    // and compute lateral avoidance before advancing distAlongLane.
    sampleLanePose(tile, laneIdx, a.distAlongLane, this.scratchPos, this.scratchDir);
    const curHLen = Math.hypot(this.scratchDir.x, this.scratchDir.z);
    const curInv = curHLen > 1e-4 ? 1 / curHLen : 0;
    const curDirX = curHLen > 1e-4 ? this.scratchDir.x * curInv : 0;
    const curDirZ = curHLen > 1e-4 ? this.scratchDir.z * curInv : -1;
    const curRightX = -curDirZ;
    const curRightZ = curDirX;
    const curMoveX = curDirX * a.direction;
    const curMoveZ = curDirZ * a.direction;

    let effectiveSpeed = a.speed;
    let targetPedAvoid = 0;
    const avoidSq = PED_AVOID_RADIUS * PED_AVOID_RADIUS;
    for (let ai = 0; ai < this.activeIndices.length; ai += 1) {
      const otherIdx = this.activeIndices[ai]!;
      if (otherIdx === selfIdx) continue;
      const b = this.agents[otherIdx]!;
      if (!b.active) continue;
      if (Math.abs(b.currPos.y - a.currPos.y) > 2.0) continue;
      const toSelfX = a.currPos.x - b.currPos.x;
      const toSelfZ = a.currPos.z - b.currPos.z;
      const dSq = toSelfX * toSelfX + toSelfZ * toSelfZ;
      if (dSq >= avoidSq) continue;

      const latDot = toSelfX * curRightX + toSelfZ * curRightZ;
      const aheadDist = -(toSelfX * curMoveX + toSelfZ * curMoveZ);
      if (aheadDist > -0.4) {
        const dist = Math.sqrt(dSq);
        const strength = 1 - dist / PED_AVOID_RADIUS;
        let pushSign: number;
        if (Math.abs(latDot) < 0.08) {
          pushSign = a.direction === 1 ? -1 : 1;
        } else {
          pushSign = latDot >= 0 ? 1 : -1;
        }
        targetPedAvoid += pushSign * strength * PED_AVOID_MAX_OFFSET;

        if (
          aheadDist > 0 &&
          aheadDist < 1.4 &&
          Math.abs(latDot) < 0.65 &&
          b.kind === 'sidewalk' &&
          b.direction === a.direction &&
          b.laneRef === a.laneRef
        ) {
          effectiveSpeed = Math.min(effectiveSpeed, b.speed * 0.92);
        }
      }
    }
    if (targetPedAvoid < -0.55) targetPedAvoid = -0.55;
    else if (targetPedAvoid > PED_AVOID_MAX_OFFSET) targetPedAvoid = PED_AVOID_MAX_OFFSET;

    const stepDist = effectiveSpeed * dt;
    a.distAlongLane += a.direction * stepDist;

    if (a.direction === 1 && a.distAlongLane >= laneLen) {
      const next = this.pickContinuationLane(ref);
      let transitioned = false;
      if (next && isPedestrianEligibleLane(next.tile, next.laneIdx)) {
        const nextBaseOffset = sidewalkOffset(next.tile, next.laneIdx);
        sampleLanePose(next.tile, next.laneIdx, 0, this.scratchNextPos, this.scratchNextDir);
        const nhLen = Math.hypot(this.scratchNextDir.x, this.scratchNextDir.z);
        const nInv = nhLen > 1e-4 ? 1 / nhLen : 0;
        const nDirX = nhLen > 1e-4 ? this.scratchNextDir.x * nInv : 0;
        const nDirZ = nhLen > 1e-4 ? this.scratchNextDir.z * nInv : -1;
        let nextOffset = nextBaseOffset + a.laneJitter;
        let nextEntryX = this.scratchNextPos.x - nDirZ * nextOffset;
        let nextEntryZ = this.scratchNextPos.z + nDirX * nextOffset;
        if (this.isPointOnRoadway(nextEntryX, nextEntryZ)) {
          nextOffset = nextBaseOffset;
          nextEntryX = this.scratchNextPos.x - nDirZ * nextOffset;
          nextEntryZ = this.scratchNextPos.z + nDirX * nextOffset;
        }
        const gap = Math.hypot(nextEntryX - a.currPos.x, nextEntryZ - a.currPos.z);
        if (gap <= MAX_CONTINUATION_GAP && !this.isPointOnRoadway(nextEntryX, nextEntryZ)) {
          const overshoot = a.distAlongLane - laneLen;
          a.laneRef = next;
          a.distAlongLane = Math.min(overshoot, next.tile.lengthMeters[next.laneIdx]! * 0.9);
          a.sidewalkSide = 1;
          a.lateralOffset = nextOffset;
          transitioned = true;
        }
      }
      if (!transitioned) {
        // Dead end or non-contiguous intersection: reverse cleanly on the same outer sidewalk.
        a.distAlongLane = Math.max(0, laneLen - (a.distAlongLane - laneLen));
        a.direction = -1;
      }
    } else if (a.direction === -1 && a.distAlongLane <= 0) {
      // Dead end at lane start: reverse cleanly back forward on the same outer sidewalk.
      a.distAlongLane = Math.min(laneLen, -a.distAlongLane);
      a.direction = 1;
    }

    const activeRef = a.laneRef!;
    sampleLanePose(activeRef.tile, activeRef.laneIdx, a.distAlongLane, this.scratchPos, this.scratchDir);

    // Compute right-hand curb axis from the directed lane tangent (independent of walk direction).
    const laneHorizLen = Math.hypot(this.scratchDir.x, this.scratchDir.z);
    const laneInvH = laneHorizLen > 1e-4 ? 1 / laneHorizLen : 0;
    const laneDirX = laneHorizLen > 1e-4 ? this.scratchDir.x * laneInvH : 0;
    const laneDirZ = laneHorizLen > 1e-4 ? this.scratchDir.z * laneInvH : -1;
    const laneRightX = -laneDirZ;
    const laneRightZ = laneDirX;

    const moveX = laneDirX * a.direction;
    const moveZ = laneDirZ * a.direction;

    const baseX = this.scratchPos.x + laneRightX * a.lateralOffset;
    const baseZ = this.scratchPos.z + laneRightZ * a.lateralOffset;
    const targetDodge = this.computePlayerDodgeTarget(
      baseX,
      this.scratchPos.y,
      baseZ,
      laneRightX,
      laneRightZ,
      playerPos,
      true,
    );
    a.dodgeOffset += (targetDodge - a.dodgeOffset) * dodgeBlend;
    if (a.dodgeOffset < 0) a.dodgeOffset = 0;

    a.pedAvoidOffset += (targetPedAvoid - a.pedAvoidOffset) * dodgeBlend;

    let totalLateral = a.lateralOffset + a.dodgeOffset + a.pedAvoidOffset;
    let candX = this.scratchPos.x + laneRightX * totalLateral;
    let candZ = this.scratchPos.z + laneRightZ * totalLateral;

    if (this.crossesRoadway(a.currPos, candX, candZ)) {
      if (a.pedAvoidOffset < 0) {
        a.pedAvoidOffset = 0;
        totalLateral = a.lateralOffset + a.dodgeOffset;
        candX = this.scratchPos.x + laneRightX * totalLateral;
        candZ = this.scratchPos.z + laneRightZ * totalLateral;
      }
      if (this.crossesRoadway(a.currPos, candX, candZ)) {
        a.dodgeOffset = 0;
        a.pedAvoidOffset = 0;
        candX = baseX;
        candZ = baseZ;
        if (this.crossesRoadway(a.currPos, candX, candZ)) {
          // Sidewalk reached a cross-street roadway band: turn around at the curb corner.
          a.direction = a.direction === 1 ? -1 : 1;
          a.laneRef = ref;
          a.lateralOffset = prevOffset;
          a.distAlongLane = prevDist;
          a.currPos.x = a.prevPos.x;
          a.currPos.y = a.prevPos.y;
          a.currPos.z = a.prevPos.z;
          a.currYaw = Math.atan2(-(laneDirX * a.direction), -(laneDirZ * a.direction));
          a.walkPhase += stepDist * STRIDE_RAD_PER_METER;
          a.strideAmp = Math.max(0.3, Math.min(1.0, effectiveSpeed / PEDESTRIAN_MAX_SPEED));
          return;
        }
      }
    }

    a.currPos.x = candX;
    a.currPos.y = this.sidewalkHeight(activeRef.tile, activeRef.laneIdx, candX, this.scratchPos.y, candZ);
    a.currPos.z = candZ;
    // Humanoid geometry faces -Z forward (matches vehicle convention).
    a.currYaw = Math.atan2(-moveX, -moveZ);
    a.walkPhase += stepDist * STRIDE_RAD_PER_METER;
    a.strideAmp = Math.max(0.3, Math.min(1.0, effectiveSpeed / PEDESTRIAN_MAX_SPEED));
  }

  private stepPlazaAgent(
    a: PedestrianAgent,
    selfIdx: number,
    dt: number,
    playerPos: Vec3,
    dodgeBlend: number,
  ): void {
    const zone = PEDESTRIAN_PLAZA_ZONES[a.plazaIndex];
    if (!zone) {
      a.active = false;
      return;
    }

    if (a.plazaPause > 0) {
      a.plazaPause -= dt;
      a.strideAmp += (0.05 - a.strideAmp) * Math.min(1, dt * 6);
      const rightX = Math.cos(a.currYaw);
      const rightZ = -Math.sin(a.currYaw);
      const targetDodge = this.computePlayerDodgeTarget(
        a.currPos.x,
        a.currPos.y,
        a.currPos.z,
        rightX,
        rightZ,
        playerPos,
        false,
      );
      if (Math.abs(targetDodge) > 0.01) {
        const step = targetDodge * dodgeBlend * 0.5;
        const candX = a.currPos.x + rightX * step;
        const candZ = a.currPos.z + rightZ * step;
        if (!this.crossesRoadway(a.currPos, candX, candZ)) {
          a.currPos.x = candX;
          a.currPos.z = candZ;
        }
      }
      return;
    }

    const toTx = a.plazaTargetX - a.currPos.x;
    const toTz = a.plazaTargetZ - a.currPos.z;
    const dist = Math.hypot(toTx, toTz);
    if (dist < 1.2) {
      this.pickNextPlazaTarget(a, zone);
      a.plazaPause = 0.8 + this.rand() * 2.8;
      return;
    }

    const dirX = toTx / dist;
    const dirZ = toTz / dist;
    const stepDist = Math.min(dist, a.speed * dt);
    const rightX = -dirZ;
    const rightZ = dirX;
    const targetDodge = this.computePlayerDodgeTarget(
      a.currPos.x,
      a.currPos.y,
      a.currPos.z,
      rightX,
      rightZ,
      playerPos,
      false,
    );
    a.dodgeOffset += (targetDodge - a.dodgeOffset) * dodgeBlend;

    let repX = 0;
    let repZ = 0;
    const avoidSq = PED_AVOID_RADIUS * PED_AVOID_RADIUS;
    for (let ai = 0; ai < this.activeIndices.length; ai += 1) {
      const otherIdx = this.activeIndices[ai]!;
      if (otherIdx === selfIdx) continue;
      const b = this.agents[otherIdx]!;
      if (!b.active) continue;
      if (Math.abs(b.currPos.y - a.currPos.y) > 2.0) continue;
      const dx = a.currPos.x - b.currPos.x;
      const dz = a.currPos.z - b.currPos.z;
      const dSq = dx * dx + dz * dz;
      if (dSq >= avoidSq || dSq < 1e-6) continue;
      const d = Math.sqrt(dSq);
      const strength = 1 - d / PED_AVOID_RADIUS;
      repX += (dx / d) * strength;
      repZ += (dz / d) * strength;
    }

    const nextX = a.currPos.x + dirX * stepDist + rightX * a.dodgeOffset * dt * 2.4 + repX * dt * 1.4;
    const nextZ = a.currPos.z + dirZ * stepDist + rightZ * a.dodgeOffset * dt * 2.4 + repZ * dt * 1.4;
    if (this.crossesRoadway(a.currPos, nextX, nextZ)) {
      a.currPos.x = a.prevPos.x;
      a.currPos.y = a.prevPos.y;
      a.currPos.z = a.prevPos.z;
      a.dodgeOffset = 0;
      this.pickNextPlazaTarget(a, zone);
      a.plazaPause = 0.5 + this.rand() * 1.0;
      return;
    }

    a.currPos.x = nextX;
    a.currPos.z = nextZ;
    const sampledY = this.groundHeightFn ? this.groundHeightFn(a.currPos.x, a.currPos.z) : null;
    a.currPos.y = sampledY !== null ? sampledY : a.plazaGroundY;
    a.currYaw = Math.atan2(-dirX, -dirZ);
    a.walkPhase += stepDist * STRIDE_RAD_PER_METER;
    a.strideAmp += (Math.min(1, a.speed / PEDESTRIAN_MAX_SPEED) - a.strideAmp) * Math.min(1, dt * 8);
  }

  private pickNextPlazaTarget(a: PedestrianAgent, zone: PedestrianPlazaZone): void {
    for (let attempt = 0; attempt < PLAZA_TARGET_ATTEMPTS; attempt += 1) {
      const angle = this.rand() * Math.PI * 2;
      const radius = Math.sqrt(this.rand()) * zone.radius;
      const tx = zone.x + Math.cos(angle) * radius;
      const tz = zone.z + Math.sin(angle) * radius;
      const mx = 0.5 * (a.currPos.x + tx);
      const mz = 0.5 * (a.currPos.z + tz);
      if (!this.isPointOnRoadway(tx, tz) && !this.isPointOnRoadway(mx, mz)) {
        a.plazaTargetX = tx;
        a.plazaTargetZ = tz;
        return;
      }
    }
    a.plazaTargetX = a.currPos.x;
    a.plazaTargetZ = a.currPos.z;
  }

  private pickContinuationLane(current: LaneRef): LaneRef | null {
    const endHash = current.tile.endHash[current.laneIdx]!;
    const options = this.graph.getOutgoing(endHash);
    if (!options || options.length === 0) return null;

    sampleLanePose(
      current.tile,
      current.laneIdx,
      current.tile.lengthMeters[current.laneIdx]!,
      this.scratchPos,
      this.scratchDir,
    );

    let best: LaneRef | null = null;
    let bestScore = -2;
    for (let i = 0; i < options.length; i += 1) {
      const cand = options[i]!;
      if (cand.tile.lengthMeters[cand.laneIdx]! < 8) continue;
      sampleLanePose(cand.tile, cand.laneIdx, 0, this.scratchNextPos, this.scratchNextDir);
      const dot =
        this.scratchDir.x * this.scratchNextDir.x +
        this.scratchDir.z * this.scratchNextDir.z;
      const score = dot + (this.rand() - 0.5) * 0.4;
      if (score > bestScore) {
        bestScore = score;
        best = cand;
      }
    }
    return best;
  }

  private findFreeSlotIndex(): number {
    for (let i = 0; i < this.agents.length; i += 1) {
      if (!this.agents[i]!.active) return i;
    }
    return -1;
  }

  private sampleNearbyLaneHeight(x: number, z: number): number | null {
    let bestDistSq = 180 * 180;
    let bestY: number | null = null;
    for (let ti = 0; ti < this.cachedTiles.length; ti += 1) {
      const tile = this.cachedTiles[ti]!;
      for (let li = 0; li < tile.laneCount; li += 1) {
        const dx = tile.midX[li]! - x;
        const dz = tile.midZ[li]! - z;
        const dSq = dx * dx + dz * dz;
        if (dSq < bestDistSq) {
          bestDistSq = dSq;
          bestY = tile.points[tile.pointOffset[li]! * 3 + 1]!;
        }
      }
    }
    return bestY;
  }

  private trySpawnPlazaStrollers(playerPos: Vec3, budget: number): number {
    if (budget <= 0) return 0;
    let spawned = 0;
    const maxDistSq = this.maxDist * this.maxDist;

    for (let zi = 0; zi < PEDESTRIAN_PLAZA_ZONES.length && spawned < budget; zi += 1) {
      const zone = PEDESTRIAN_PLAZA_ZONES[zi]!;
      const dx = zone.x - playerPos.x;
      const dz = zone.z - playerPos.z;
      if (dx * dx + dz * dz > maxDistSq) continue;
      if ((this.plazaCounts[zi] ?? 0) >= zone.targetCount) continue;

      const slotIdx = this.findFreeSlotIndex();
      if (slotIdx < 0) break;
      const slot = this.agents[slotIdx]!;

      let sx = 0;
      let sz = 0;
      let groundY = 0;
      let foundSpot = false;
      for (let attempt = 0; attempt < PLAZA_SPAWN_ATTEMPTS; attempt += 1) {
        const angle = this.rand() * Math.PI * 2;
        const radius = Math.sqrt(this.rand()) * zone.radius;
        const cx = zone.x + Math.cos(angle) * radius;
        const cz = zone.z + Math.sin(angle) * radius;
        if (this.isPointOnRoadway(cx, cz)) continue;
        const gy =
          (this.groundHeightFn ? this.groundHeightFn(cx, cz) : null) ??
          this.sampleNearbyLaneHeight(zone.x, zone.z);
        if (gy === null) continue;
        if (this.hasNearbyPedestrian(cx, gy, cz, PED_SPAWN_MIN_SPACING)) continue;
        sx = cx;
        sz = cz;
        groundY = gy;
        foundSpot = true;
        break;
      }
      if (!foundSpot) continue;

      slot.active = true;
      slot.kind = 'plaza';
      slot.laneRef = null;
      slot.distAlongLane = 0;
      slot.direction = 1;
      slot.sidewalkSide = 1;
      slot.lateralOffset = 0;
      slot.laneJitter = 0;
      slot.dodgeOffset = 0;
      slot.pedAvoidOffset = 0;
      slot.plazaIndex = zi;
      slot.plazaCenterX = zone.x;
      slot.plazaCenterZ = zone.z;
      slot.plazaGroundY = groundY;
      slot.plazaPause = this.rand() * 1.4;
      slot.speed = PEDESTRIAN_MIN_SPEED + this.rand() * (PEDESTRIAN_MAX_SPEED - PEDESTRIAN_MIN_SPEED);
      slot.walkPhase = this.rand() * Math.PI * 2;
      slot.prevWalkPhase = slot.walkPhase;
      slot.strideAmp = 0.85;
      slot.heightScale = 0.90 + this.rand() * 0.18;
      slot.coatColorIdx = Math.floor(this.rand() * 12);
      slot.pantsColorIdx = Math.floor(this.rand() * 6);
      slot.prevPos.x = sx;
      slot.prevPos.y = groundY;
      slot.prevPos.z = sz;
      slot.currPos.x = sx;
      slot.currPos.y = groundY;
      slot.currPos.z = sz;
      this.pickNextPlazaTarget(slot, zone);
      const yaw = Math.atan2(-(slot.plazaTargetX - sx), -(slot.plazaTargetZ - sz));
      slot.prevYaw = yaw;
      slot.currYaw = yaw;

      this.plazaCounts[zi] = (this.plazaCounts[zi] ?? 0) + 1;
      this.activeIndices.push(slotIdx);
      this.activeCount += 1;
      spawned += 1;
    }

    return spawned;
  }

  private trySpawnSidewalkPedestrians(playerPos: Vec3, budget: number): void {
    const minSq = this.spawnMinDist * this.spawnMinDist;
    const maxSq = this.maxDist * this.maxDist;
    let spawned = 0;

    for (let attempt = 0; attempt < 28 && spawned < budget; attempt += 1) {
      const tile = this.cachedTiles[Math.floor(this.rand() * this.cachedTiles.length)]!;
      if (tile.laneCount === 0) continue;
      const laneIdx = Math.floor(this.rand() * tile.laneCount);
      if (!isPedestrianEligibleLane(tile, laneIdx)) continue;
      const laneLen = tile.lengthMeters[laneIdx]!;

      const mx = tile.midX[laneIdx]!;
      const mz = tile.midZ[laneIdx]!;
      const dmx = mx - playerPos.x;
      const dmz = mz - playerPos.z;
      const dSq = dmx * dmx + dmz * dmz;
      if (dSq > maxSq) continue;

      const ref = this.graph.getTileRefs(tile.id)?.[laneIdx];
      if (!ref) continue;

      const spawnDist = this.rand() * laneLen;
      sampleLanePose(tile, laneIdx, spawnDist, this.scratchPos, this.scratchDir);

      // Always place on the right-hand outer sidewalk curb of the directed lane.
      const laneHorizLen = Math.hypot(this.scratchDir.x, this.scratchDir.z);
      const laneInvH = laneHorizLen > 1e-4 ? 1 / laneHorizLen : 0;
      const laneDirX = laneHorizLen > 1e-4 ? this.scratchDir.x * laneInvH : 0;
      const laneDirZ = laneHorizLen > 1e-4 ? this.scratchDir.z * laneInvH : -1;
      const laneRightX = -laneDirZ;
      const laneRightZ = laneDirX;

      const direction: -1 | 1 = this.rand() < 0.5 ? 1 : -1;
      const sidewalkSide: -1 | 1 = 1;
      const baseOffset = sidewalkOffset(tile, laneIdx);
      let laneJitter = direction === 1 ? 0.05 + this.rand() * 0.40 : 0.75 + this.rand() * 0.50;
      let lateralOffset = baseOffset + laneJitter;

      let sx = this.scratchPos.x + laneRightX * lateralOffset;
      let sz = this.scratchPos.z + laneRightZ * lateralOffset;
      if (this.isPointOnRoadway(sx, sz)) {
        laneJitter = 0;
        lateralOffset = baseOffset;
        sx = this.scratchPos.x + laneRightX * lateralOffset;
        sz = this.scratchPos.z + laneRightZ * lateralOffset;
        if (this.isPointOnRoadway(sx, sz)) continue;
      }
      const sy = this.sidewalkHeight(tile, laneIdx, sx, this.scratchPos.y, sz);
      if (this.hasNearbyPedestrian(sx, sy, sz, PED_SPAWN_MIN_SPACING)) continue;
      const spDx = sx - playerPos.x;
      const spDz = sz - playerPos.z;
      const spDistSq = spDx * spDx + spDz * spDz;
      if (spDistSq < minSq || spDistSq > maxSq) continue;

      const slotIdx = this.findFreeSlotIndex();
      if (slotIdx < 0) return;
      const slot = this.agents[slotIdx]!;

      const yaw = Math.atan2(-(laneDirX * direction), -(laneDirZ * direction));
      slot.active = true;
      slot.kind = 'sidewalk';
      slot.laneRef = ref;
      slot.distAlongLane = spawnDist;
      slot.direction = direction;
      slot.sidewalkSide = sidewalkSide;
      slot.lateralOffset = lateralOffset;
      slot.laneJitter = laneJitter;
      slot.dodgeOffset = 0;
      slot.pedAvoidOffset = 0;
      slot.plazaIndex = -1;
      slot.plazaPause = 0;
      slot.speed = PEDESTRIAN_MIN_SPEED + this.rand() * (PEDESTRIAN_MAX_SPEED - PEDESTRIAN_MIN_SPEED);
      slot.walkPhase = this.rand() * Math.PI * 2;
      slot.prevWalkPhase = slot.walkPhase;
      slot.strideAmp = Math.max(0.3, Math.min(1.0, slot.speed / PEDESTRIAN_MAX_SPEED));
      slot.heightScale = 0.90 + this.rand() * 0.18;
      slot.coatColorIdx = Math.floor(this.rand() * 12);
      slot.pantsColorIdx = Math.floor(this.rand() * 6);
      slot.prevPos.x = sx;
      slot.prevPos.y = sy;
      slot.prevPos.z = sz;
      slot.currPos.x = sx;
      slot.currPos.y = sy;
      slot.currPos.z = sz;
      slot.prevYaw = yaw;
      slot.currYaw = yaw;

      this.activeIndices.push(slotIdx);
      this.activeCount += 1;
      spawned += 1;
    }
  }
}
