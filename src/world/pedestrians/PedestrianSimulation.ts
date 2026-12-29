import type { MutableVec3, Vec3 } from '../../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
} from '../environment/EnvironmentTypes.ts';
import {
  sampleLanePose,
  type LaneRef,
  type ParsedRoadTile,
  type RoadGraph,
} from '../traffic/RoadGraph.ts';

export const PEDESTRIAN_MAX_AGENTS = 300;
export const PEDESTRIAN_FIXED_DT = 0.05; // 20 Hz independent fixed step
export const PEDESTRIAN_MIN_SPEED = 1.2;
export const PEDESTRIAN_MAX_SPEED = 1.7;
export const SIDEWALK_CURB_OFFSET = 2.4;
export const PLAYER_DODGE_RADIUS = 3.5;
export const PLAYER_DODGE_MAX_OFFSET = 1.15;
export const PLAYER_DODGE_MAX_VERTICAL = 8.0;

const SPAWN_MIN_DIST = 14;
const DESPAWN_PADDING = 65;
const STRIDE_RAD_PER_METER = 4.6;
const DODGE_LERP_RATE = 6.5;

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
  dodgeOffset: number;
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

/** Estimate single-lane width (m) by KRGD roadClass and add sidewalk curb offset. */
export function sidewalkOffsetForRoadClass(roadClass: number): number {
  const laneWidth = roadClass <= 1 ? 3.5 : roadClass === 2 ? 3.3 : 3.0;
  return laneWidth + SIDEWALK_CURB_OFFSET;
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
    dodgeOffset: 0,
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
    for (let i = 0; i < this.agents.length; i += 1) {
      const a = this.agents[i]!;
      if (!a.active) continue;

      a.prevPos.x = a.currPos.x;
      a.prevPos.y = a.currPos.y;
      a.prevPos.z = a.currPos.z;
      a.prevYaw = a.currYaw;
      a.prevWalkPhase = a.walkPhase;

      if (a.kind === 'plaza') {
        this.stepPlazaAgent(a, dt, playerPos, dodgeBlend);
      } else {
        this.stepSidewalkAgent(a, dt, playerPos, dodgeBlend);
      }
    }
  }

  private computePlayerDodgeTarget(
    px: number,
    py: number,
    pz: number,
    moveDirX: number,
    moveDirZ: number,
    playerPos: Vec3,
  ): number {
    const dy = Math.abs(playerPos.y - py);
    if (dy > PLAYER_DODGE_MAX_VERTICAL) return 0;
    const toPedX = px - playerPos.x;
    const toPedZ = pz - playerPos.z;
    const distSq = toPedX * toPedX + toPedZ * toPedZ;
    if (distSq > PLAYER_DODGE_RADIUS * PLAYER_DODGE_RADIUS) return 0;

    const dist = Math.sqrt(distSq);
    const strength = 1 - dist / PLAYER_DODGE_RADIUS;
    // Right-hand perpendicular to walking direction: (-dz, dx)
    const rightX = -moveDirZ;
    const rightZ = moveDirX;
    const sideDot = toPedX * rightX + toPedZ * rightZ;
    const awaySign = sideDot >= 0 ? 1 : -1;
    return awaySign * PLAYER_DODGE_MAX_OFFSET * (0.45 + 0.55 * strength);
  }

  private stepSidewalkAgent(
    a: PedestrianAgent,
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
    const stepDist = a.speed * dt;
    a.distAlongLane += a.direction * stepDist;

    if (a.direction === 1 && a.distAlongLane >= laneLen) {
      const next = this.pickContinuationLane(ref);
      if (next) {
        const overshoot = a.distAlongLane - laneLen;
        a.laneRef = next;
        a.distAlongLane = Math.min(overshoot, next.tile.lengthMeters[next.laneIdx]! * 0.9);
        a.lateralOffset = a.sidewalkSide * sidewalkOffsetForRoadClass(next.tile.roadClass[next.laneIdx]!);
      } else {
        // Dead end: reverse cleanly and walk back along the same sidewalk.
        a.distAlongLane = Math.max(0, laneLen - (a.distAlongLane - laneLen));
        a.direction = -1;
        a.lateralOffset = -a.lateralOffset;
      }
    } else if (a.direction === -1 && a.distAlongLane <= 0) {
      // Dead end at lane start: reverse cleanly back forward.
      a.distAlongLane = Math.min(laneLen, -a.distAlongLane);
      a.direction = 1;
      a.lateralOffset = -a.lateralOffset;
    }

    const activeRef = a.laneRef!;
    sampleLanePose(activeRef.tile, activeRef.laneIdx, a.distAlongLane, this.scratchPos, this.scratchDir);

    const moveX = this.scratchDir.x * a.direction;
    const moveZ = this.scratchDir.z * a.direction;
    const horizLen = Math.hypot(moveX, moveZ);
    const invH = horizLen > 1e-4 ? 1 / horizLen : 0;
    const dirX = horizLen > 1e-4 ? moveX * invH : 0;
    const dirZ = horizLen > 1e-4 ? moveZ * invH : -1;
    // Right perpendicular to walking direction
    const rightX = -dirZ;
    const rightZ = dirX;

    const baseX = this.scratchPos.x + rightX * a.lateralOffset;
    const baseZ = this.scratchPos.z + rightZ * a.lateralOffset;
    const targetDodge = this.computePlayerDodgeTarget(
      baseX,
      this.scratchPos.y,
      baseZ,
      dirX,
      dirZ,
      playerPos,
    );
    a.dodgeOffset += (targetDodge - a.dodgeOffset) * dodgeBlend;

    const totalLateral = a.lateralOffset + a.dodgeOffset;
    a.currPos.x = this.scratchPos.x + rightX * totalLateral;
    a.currPos.y = this.scratchPos.y;
    a.currPos.z = this.scratchPos.z + rightZ * totalLateral;
    // Humanoid geometry faces -Z forward (matches vehicle convention).
    a.currYaw = Math.atan2(-dirX, -dirZ);
    a.walkPhase += stepDist * STRIDE_RAD_PER_METER;
    a.strideAmp = Math.max(0.3, Math.min(1.0, a.speed / PEDESTRIAN_MAX_SPEED));
  }

  private stepPlazaAgent(
    a: PedestrianAgent,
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
      const targetDodge = this.computePlayerDodgeTarget(
        a.currPos.x,
        a.currPos.y,
        a.currPos.z,
        -Math.sin(a.currYaw),
        -Math.cos(a.currYaw),
        playerPos,
      );
      if (Math.abs(targetDodge) > 0.01) {
        const rightX = Math.cos(a.currYaw);
        const rightZ = -Math.sin(a.currYaw);
        const step = targetDodge * dodgeBlend * 0.5;
        a.currPos.x += rightX * step;
        a.currPos.z += rightZ * step;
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
    const targetDodge = this.computePlayerDodgeTarget(
      a.currPos.x,
      a.currPos.y,
      a.currPos.z,
      dirX,
      dirZ,
      playerPos,
    );
    a.dodgeOffset += (targetDodge - a.dodgeOffset) * dodgeBlend;
    const rightX = -dirZ;
    const rightZ = dirX;

    a.currPos.x += dirX * stepDist + rightX * a.dodgeOffset * dt * 2.4;
    a.currPos.z += dirZ * stepDist + rightZ * a.dodgeOffset * dt * 2.4;
    const sampledY = this.groundHeightFn ? this.groundHeightFn(a.currPos.x, a.currPos.z) : null;
    a.currPos.y = sampledY !== null ? sampledY : a.plazaGroundY;
    a.currYaw = Math.atan2(-dirX, -dirZ);
    a.walkPhase += stepDist * STRIDE_RAD_PER_METER;
    a.strideAmp += (Math.min(1, a.speed / PEDESTRIAN_MAX_SPEED) - a.strideAmp) * Math.min(1, dt * 8);
  }

  private pickNextPlazaTarget(a: PedestrianAgent, zone: PedestrianPlazaZone): void {
    const angle = this.rand() * Math.PI * 2;
    const radius = Math.sqrt(this.rand()) * zone.radius;
    a.plazaTargetX = zone.x + Math.cos(angle) * radius;
    a.plazaTargetZ = zone.z + Math.sin(angle) * radius;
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

  private findFreeSlot(): PedestrianAgent | undefined {
    for (let i = 0; i < this.agents.length; i += 1) {
      const a = this.agents[i]!;
      if (!a.active) return a;
    }
    return undefined;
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

      const slot = this.findFreeSlot();
      if (!slot) break;

      const angle = this.rand() * Math.PI * 2;
      const radius = Math.sqrt(this.rand()) * zone.radius;
      const sx = zone.x + Math.cos(angle) * radius;
      const sz = zone.z + Math.sin(angle) * radius;
      const groundY =
        (this.groundHeightFn ? this.groundHeightFn(sx, sz) : null) ??
        this.sampleNearbyLaneHeight(zone.x, zone.z);
      if (groundY === null) continue;

      slot.active = true;
      slot.kind = 'plaza';
      slot.laneRef = null;
      slot.distAlongLane = 0;
      slot.direction = 1;
      slot.sidewalkSide = 1;
      slot.lateralOffset = 0;
      slot.dodgeOffset = 0;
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
      const laneLen = tile.lengthMeters[laneIdx]!;
      if (laneLen < 12) continue;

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

      const direction: -1 | 1 = this.rand() < 0.5 ? 1 : -1;
      const sidewalkSide: -1 | 1 = this.rand() < 0.5 ? 1 : -1;
      const lateralOffset = sidewalkSide * sidewalkOffsetForRoadClass(tile.roadClass[laneIdx]!);

      const moveX = this.scratchDir.x * direction;
      const moveZ = this.scratchDir.z * direction;
      const horizLen = Math.hypot(moveX, moveZ);
      const dirX = horizLen > 1e-4 ? moveX / horizLen : 0;
      const dirZ = horizLen > 1e-4 ? moveZ / horizLen : -1;
      const rightX = -dirZ;
      const rightZ = dirX;

      const sx = this.scratchPos.x + rightX * lateralOffset;
      const sy = this.scratchPos.y;
      const sz = this.scratchPos.z + rightZ * lateralOffset;
      const spDx = sx - playerPos.x;
      const spDz = sz - playerPos.z;
      const spDistSq = spDx * spDx + spDz * spDz;
      if (spDistSq < minSq || spDistSq > maxSq) continue;

      const slot = this.findFreeSlot();
      if (!slot) return;

      const yaw = Math.atan2(-dirX, -dirZ);
      slot.active = true;
      slot.kind = 'sidewalk';
      slot.laneRef = ref;
      slot.distAlongLane = spawnDist;
      slot.direction = direction;
      slot.sidewalkSide = sidewalkSide;
      slot.lateralOffset = lateralOffset;
      slot.dodgeOffset = 0;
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

      this.activeCount += 1;
      spawned += 1;
    }
  }
}
