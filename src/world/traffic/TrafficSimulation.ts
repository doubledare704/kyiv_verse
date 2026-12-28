import type { MutableVec3, Vec3 } from '../../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
} from '../environment/EnvironmentTypes.ts';
import {
  FLAG_ROUNDABOUT,
  FLAG_SIGNAL_END,
  sampleLanePose,
  type LaneRef,
  type RoadGraph,
} from './RoadGraph.ts';
import { junctionKey, laneSignal } from './TrafficSignals.ts';

export const TRAFFIC_MAX_AGENTS = 260;
export const TRAFFIC_FIXED_DT = 0.05; // 20 Hz independent fixed step

const SPAWN_MIN_DIST = 90;
const SPAWN_MAX_DIST = 520;
const DESPAWN_DIST = 600;
const HEADWAY_MIN = 7.5;
const HEADWAY_TIME = 0.9;
const SIGNAL_LOOKAHEAD = 35;
const STUCK_TIMEOUT = 35;

// Cumulative vehicle selection weights matching catalog.json (0..9)
const VEH_CUM_WEIGHTS = [0.20, 0.41, 0.51, 0.67, 0.75, 0.81, 0.86, 0.90, 0.96, 1.0];

export interface TrafficAgent {
  active: boolean;
  laneRef: LaneRef | null;
  distAlongLane: number;
  speed: number;
  desiredSpeed: number;
  kind: number;
  colorIdx: number;
  braking: boolean;
  stuckTime: number;
  nextLane: LaneRef | null;
  clearing: number | null;
  priority: number;
  throughYaw: number;
  clearingYaw: number;
  indicator: -1 | 0 | 1;
  travel: number;
  prevTravel: number;
  readonly prevPos: MutableVec3;
  readonly currPos: MutableVec3;
  prevYaw: number;
  currYaw: number;
  prevPitch: number;
  currPitch: number;
}

function createAgent(): TrafficAgent {
  return {
    active: false,
    laneRef: null,
    distAlongLane: 0,
    speed: 0,
    desiredSpeed: 12,
    kind: 0,
    colorIdx: 0,
    braking: false,
    stuckTime: 0,
    nextLane: null,
    clearing: null,
    priority: 0,
    throughYaw: NaN,
    clearingYaw: NaN,
    indicator: 0,
    travel: 0,
    prevTravel: 0,
    prevPos: { x: 0, y: 0, z: 0 },
    currPos: { x: 0, y: 0, z: 0 },
    prevYaw: 0,
    currYaw: 0,
    prevPitch: 0,
    currPitch: 0,
  };
}

function lerpAngle(a: number, b: number, t: number): number {
  let diff = ((b - a + Math.PI) % (Math.PI * 2)) - Math.PI;
  if (diff < -Math.PI) diff += Math.PI * 2;
  return a + diff * t;
}

/**
 * Lightweight fixed-step (20 Hz) car-following traffic simulation over the resident RoadGraph.
 * Pre-allocated agent pool, per-lane leader lookup (no O(N^2)), zero per-frame allocations.
 */
export class TrafficSimulation {
  private readonly graph: RoadGraph;
  private readonly agents: TrafficAgent[] = [];
  private readonly laneBuckets = new Map<string, TrafficAgent[]>();
  private readonly rightOfWay = new Map<number, TrafficAgent>();
  private readonly entranceGap = new Map<string, number>();
  private readonly bucketPool: TrafficAgent[][] = [];
  private readonly activeBuckets: TrafficAgent[][] = [];

  private quality: EnvironmentQuality = 'high';
  private maxAgents = ENVIRONMENT_QUALITY_PRESETS.high.trafficMaxVehicles;
  private simTime = 0;
  private accumulator = 0;
  private activeCount = 0;
  private rngState = 0x1234abcd;

  private readonly scratchPos: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchDir: MutableVec3 = { x: 0, y: 0, z: -1 };
  private readonly scratchNextPos: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchNextDir: MutableVec3 = { x: 0, y: 0, z: -1 };

  public constructor(graph: RoadGraph, initialQuality: EnvironmentQuality = 'high') {
    this.graph = graph;
    this.quality = initialQuality;
    this.maxAgents = Math.min(
      TRAFFIC_MAX_AGENTS,
      ENVIRONMENT_QUALITY_PRESETS[initialQuality].trafficMaxVehicles,
    );
    for (let i = 0; i < TRAFFIC_MAX_AGENTS; i += 1) {
      this.agents.push(createAgent());
    }
  }

  public getQuality(): EnvironmentQuality {
    return this.quality;
  }

  public setQuality(quality: EnvironmentQuality): void {
    this.quality = quality;
    this.maxAgents = Math.min(
      TRAFFIC_MAX_AGENTS,
      ENVIRONMENT_QUALITY_PRESETS[quality].trafficMaxVehicles,
    );
  }

  public getAgents(): readonly TrafficAgent[] {
    return this.agents;
  }

  public getActiveCount(): number {
    return this.activeCount;
  }

  public getAlpha(): number {
    return Math.max(0, Math.min(1, this.accumulator / TRAFFIC_FIXED_DT));
  }

  public getSimTime(): number {
    return this.simTime;
  }

  public interpolatePose(
    agent: TrafficAgent,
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

  private rand(): number {
    let x = this.rngState;
    x ^= x << 13;
    x ^= x >>> 17;
    x ^= x << 5;
    this.rngState = x >>> 0;
    return (this.rngState & 0xffffff) / 0x1000000;
  }

  private pickVehicleKind(): number {
    const u = this.rand();
    for (let i = 0; i < VEH_CUM_WEIGHTS.length; i += 1) {
      if (u <= VEH_CUM_WEIGHTS[i]!) return i;
    }
    return 0;
  }

  public step(dt: number, playerPos: Vec3, overrideMaxAgents?: number): void {
    const clampedDt = Math.min(dt, 0.2);
    this.accumulator += clampedDt;
    const cap = overrideMaxAgents !== undefined
      ? Math.min(TRAFFIC_MAX_AGENTS, overrideMaxAgents)
      : this.maxAgents;

    while (this.accumulator >= TRAFFIC_FIXED_DT) {
      this.accumulator -= TRAFFIC_FIXED_DT;
      this.fixedStep(TRAFFIC_FIXED_DT, playerPos, cap);
    }
  }

  private fixedStep(dt: number, playerPos: Vec3, cap: number): void {
    this.simTime += dt;

    // 1. Rebuild per-lane ordered buckets (zero allocations by reusing arrays).
    for (let i = 0; i < this.activeBuckets.length; i += 1) {
      const b = this.activeBuckets[i]!;
      b.length = 0;
      this.bucketPool.push(b);
    }
    this.activeBuckets.length = 0;
    this.laneBuckets.clear();
    this.entranceGap.clear();

    const despawnSq = DESPAWN_DIST * DESPAWN_DIST;
    let count = 0;
    for (let i = 0; i < this.agents.length; i += 1) {
      const a = this.agents[i]!;
      if (!a.active) continue;
      const ref = a.laneRef;
      if (!ref || this.graph.getTileRefs(ref.tileId)?.[ref.laneIdx] !== ref) {
        a.active = false;
        a.laneRef = null;
        continue;
      }
      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > despawnSq || count >= cap) {
        a.active = false;
        a.laneRef = null;
        continue;
      }
      count += 1;
      let bucket = this.laneBuckets.get(ref.key);
      if (!bucket) {
        bucket = this.bucketPool.pop() ?? [];
        this.laneBuckets.set(ref.key, bucket);
        this.activeBuckets.push(bucket);
      }
      bucket.push(a);
      this.entranceGap.set(ref.key, Math.min(this.entranceGap.get(ref.key) ?? Infinity, a.distAlongLane));
    }
    this.activeCount = count;

    // 2. Spawn up to 4 new agents per tick until cap is reached.
    if (this.activeCount < cap && this.graph.tileCount > 0) {
      this.trySpawn(playerPos, Math.min(4, cap - this.activeCount));
    }

    this.assignPriority();

    // 3. Advance each active agent with car-following headway & traffic signal checks.
    for (let bi = 0; bi < this.activeBuckets.length; bi += 1) {
      const bucket = this.activeBuckets[bi]!;
      for (let idx = 0; idx < bucket.length; idx += 1) {
        const a = bucket[idx]!;
        const ref = a.laneRef;
        if (!ref) continue;
        const tile = ref.tile;
        const laneIdx = ref.laneIdx;
        const laneLen = tile.lengthMeters[laneIdx]!;

        // Save previous pose for interpolation
        a.prevPos.x = a.currPos.x;
        a.prevPos.y = a.currPos.y;
        a.prevPos.z = a.currPos.z;
        a.prevYaw = a.currYaw;
        a.prevPitch = a.currPitch;

        let targetSpeed = Math.min(a.desiredSpeed, tile.speedMs[laneIdx]!);
        let mustBrake = false;
        let clearance = Infinity;

        // Leader car-following on same lane
        if (idx + 1 < bucket.length) {
          const leader = bucket[idx + 1]!;
          const gap = leader.distAlongLane - a.distAlongLane;
          clearance = Math.max(0, gap - HEADWAY_MIN);
          const desiredGap = HEADWAY_MIN + a.speed * HEADWAY_TIME;
          if (gap < desiredGap) {
            targetSpeed = Math.min(targetSpeed, leader.speed * Math.max(0, (gap - 4.8) / desiredGap));
            mustBrake = true;
          }
        }

        // Red / yellow traffic signal at lane end
        const flags = tile.flags[laneIdx]!;
        const distToEnd = laneLen - a.distAlongLane;
        if (distToEnd < SIGNAL_LOOKAHEAD) {
          const exit = a.nextLane;
          const key = junctionKey(ref);
          // Green releases through and right movements together. Left turns still
          // yield to oncoming traffic. All movements retain the exit gap check.
          const winner = (flags & FLAG_SIGNAL_END) && a.indicator !== -1
            ? undefined : this.rightOfWay.get(key);
          const blocked = exit && (this.entranceGap.get(exit.key) ?? Infinity) < HEADWAY_MIN;
          if ((winner && winner !== a && !this.compatible(a, winner, key)) || blocked || this.shortLinkBlocked(exit)) {
            clearance = Math.min(clearance, Math.max(0, distToEnd - 4.5));
            targetSpeed = Math.min(targetSpeed, Math.sqrt(9 * clearance));
            mustBrake = true;
          }
          if (exit) {
            const room = this.entranceGap.get(exit.key) ?? Infinity;
            clearance = Math.min(clearance, Math.max(0, distToEnd + room - HEADWAY_MIN));
          }
        }
        const stoppingRange = Math.max(SIGNAL_LOOKAHEAD, a.speed ** 2 / 11.2 + 6);
        if ((flags & FLAG_SIGNAL_END) !== 0 && distToEnd < stoppingRange) {
          const sig = laneSignal(this.simTime, ref);
          if (sig === 'red' || (sig === 'yellow' && distToEnd > 8)) {
            clearance = Math.min(clearance, Math.max(0, distToEnd - 3.5));
            if (distToEnd < 16) {
              targetSpeed = Math.min(targetSpeed, Math.max(0, (distToEnd - 3.5) * 0.65));
              mustBrake = true;
            } else {
              targetSpeed = Math.min(targetSpeed, 6.0);
              mustBrake = true;
            }
          }
        }

        if (clearance < a.speed * dt + a.speed ** 2 / 11.2) {
          targetSpeed = Math.min(targetSpeed, Math.sqrt(11.2 * clearance));
          mustBrake = true;
        }

        // Smooth acceleration / braking
        const accel = targetSpeed >= a.speed ? 2.8 : -5.6;
        const nextSpeed = a.speed + accel * dt;
        a.speed = targetSpeed >= a.speed
          ? Math.min(targetSpeed, Math.max(0, nextSpeed))
          : Math.max(targetSpeed, Math.max(0, nextSpeed));
        a.speed = Math.min(a.speed, clearance / dt);
        a.braking = mustBrake && (a.speed < targetSpeed + 0.5 || accel < 0);

        if (a.speed < 0.35) {
          a.stuckTime += dt;
          if (a.stuckTime > STUCK_TIMEOUT && (a.desiredSpeed <= 0 || this.closedQueue(a))) {
            a.active = false;
            a.laneRef = null;
            this.activeCount -= 1;
            continue;
          }
        } else {
          a.stuckTime = 0;
        }

        a.prevTravel = a.travel;
        a.travel += a.speed * dt;
        a.distAlongLane += a.speed * dt;

        // Transition across intersection / tile boundary
        if (a.distAlongLane >= laneLen) {
          const overshoot = a.distAlongLane - laneLen;
          const next = a.nextLane;
          if (!next) {
            a.active = false;
            a.laneRef = null;
            this.activeCount -= 1;
            continue;
          }
          this.entranceGap.set(next.key, 0);
          a.clearing = junctionKey(ref);
          a.clearingYaw = a.throughYaw;
          a.laneRef = next;
          a.nextLane = null;
          a.indicator = 0;
          a.distAlongLane = Math.min(overshoot, next.tile.lengthMeters[next.laneIdx]! * 0.9);
        }

        const activeRef = a.laneRef!;
        sampleLanePose(activeRef.tile, activeRef.laneIdx, a.distAlongLane, this.scratchPos, this.scratchDir);
        a.currPos.x = this.scratchPos.x;
        a.currPos.y = this.scratchPos.y;
        a.currPos.z = this.scratchPos.z;
        // Vehicle GLBs face -Z forward, so yaw = atan2(-dx, -dz)
        a.currYaw = Math.atan2(-this.scratchDir.x, -this.scratchDir.z);
        a.currPitch = Math.asin(Math.max(-0.4, Math.min(0.4, this.scratchDir.y)));
      }
    }
  }

  // Trace only stationary queues. Never recycle a car just for waiting at a light.
  private closedQueue(start: TrafficAgent): boolean {
    let car = start;
    for (let i = 0; i < this.activeCount; i++) {
      const ref = car.laneRef;
      if (!ref || !car.active || car.stuckTime < STUCK_TIMEOUT ||
          ((ref.tile.flags[ref.laneIdx]! & FLAG_SIGNAL_END) !== 0 && car.stuckTime < 65)) return false;
      const lane = this.laneBuckets.get(ref.key)!;
      const leader = lane[lane.indexOf(car) + 1];
      if (leader) car = leader;
      else {
        const exit = car.nextLane;
        if (!exit || (this.entranceGap.get(exit.key) ?? Infinity) >= HEADWAY_MIN) return false;
        const blocker = this.laneBuckets.get(exit.key)?.[0];
        if (!blocker) return false;
        car = blocker;
      }
      if (car === start) return true;
    }
    return false;
  }

  private compatible(a: TrafficAgent, other: TrafficAgent, key: number): boolean {
    const clearing = other.clearing === key;
    const yaw = clearing ? other.clearingYaw : other.throughYaw;
    return !!a.nextLane && a.nextLane !== (clearing ? other.laneRef : other.nextLane) &&
      Math.abs(Math.cos(a.throughYaw - yaw)) > 0.98;
  }

  private shortLinkBlocked(exit: LaneRef | null): boolean {
    return !!exit && exit.tile.lengthMeters[exit.laneIdx]! < 6 &&
      (exit.tile.flags[exit.laneIdx]! & FLAG_SIGNAL_END) !== 0 &&
      laneSignal(this.simTime, exit) !== 'green';
  }

  private planTurn(a: TrafficAgent, ref: LaneRef): void {
    const { tile, laneIdx } = ref;
    const laneLen = tile.lengthMeters[laneIdx]!;
    const plan = a.nextLane;
    let detour: LaneRef | null = null;
    if (plan && a.stuckTime >= 10 && (this.entranceGap.get(plan.key) ?? Infinity) < HEADWAY_MIN) {
      const options = this.graph.getOutgoing(tile.endHash[laneIdx]!);
      if (options) for (const option of options) {
        if (option.tile.endHash[option.laneIdx] === tile.startHash[laneIdx] ||
            this.shortLinkBlocked(option) || (this.entranceGap.get(option.key) ?? Infinity) < HEADWAY_MIN) continue;
        detour = option;
        break;
      }
    }
    if (detour || !plan || this.graph.getTileRefs(plan.tileId)?.[plan.laneIdx] !== plan) {
      const next = detour ?? this.pickNextLane(ref);
      a.nextLane = next;
      a.indicator = 0;
      a.throughYaw = NaN;
      if (next) {
        sampleLanePose(tile, laneIdx, laneLen, this.scratchPos, this.scratchDir);
        sampleLanePose(next.tile, next.laneIdx, 0, this.scratchNextPos, this.scratchNextDir);
        const cross = this.scratchDir.x * this.scratchNextDir.z -
          this.scratchDir.z * this.scratchNextDir.x;
        if (this.scratchDir.x * this.scratchNextDir.x + this.scratchDir.z * this.scratchNextDir.z > 0.98) {
          a.throughYaw = Math.atan2(this.scratchDir.x, this.scratchDir.z);
        }
        if (Math.abs(cross) > 0.42) a.indicator = cross > 0 ? 1 : -1;
      }
    }
  }

  // Rank lane leaders before moving anyone, so iteration order cannot decide a merge.
  private assignPriority(): void {
    this.rightOfWay.clear();
    for (const bucket of this.activeBuckets) {
      if (bucket.length > 1) bucket.sort((a, b) => a.distAlongLane - b.distAlongLane);
      for (const a of bucket) {
        const ref = a.laneRef!;
        // A short connector's next yield line can precede the usual clearance.
        const clearAt = Math.min(6, Math.max(1, ref.tile.lengthMeters[ref.laneIdx]! - 4.5));
        if (a.distAlongLane >= clearAt) a.clearing = null;
        if (a.clearing !== null) this.rightOfWay.set(a.clearing, a);
        if (ref.tile.lengthMeters[ref.laneIdx]! - a.distAlongLane < SIGNAL_LOOKAHEAD) {
          this.planTurn(a, ref);
        }
      }
    }
    for (const bucket of this.activeBuckets) {
      const a = bucket[bucket.length - 1]!;
      const ref = a.laneRef!;
      const { tile, laneIdx } = ref;
      const flags = tile.flags[laneIdx]!;
      const remaining = tile.lengthMeters[laneIdx]! - a.distAlongLane;
      if (remaining > 18 || !a.nextLane || this.shortLinkBlocked(a.nextLane) ||
          (this.entranceGap.get(a.nextLane.key) ?? Infinity) < HEADWAY_MIN) continue;
      if (flags & FLAG_SIGNAL_END) {
        const signal = laneSignal(this.simTime, ref);
        if (signal === 'red' || (signal === 'yellow' && remaining > 8)) continue;
      }
      const key = junctionKey(ref);
      const other = this.rightOfWay.get(key);
      if (other?.clearing === key) continue;
      // Protect committed vehicles, then circulating traffic. Waiting offsets road class.
      const committed = remaining < 4.5 ? 100 : 0;
      const circulating = flags & FLAG_ROUNDABOUT ? 20 : 0;
      const leftTurn = a.indicator === -1 ? (flags & FLAG_SIGNAL_END ? 50 : 0.4) : 0;
      a.priority = committed + circulating + Math.min(30, a.stuckTime) - leftTurn
        - tile.roadClass[laneIdx]! * 0.5 - remaining / Math.max(3, a.speed);
      if (!other || a.priority > other.priority ||
          (a.priority === other.priority && ref.key < other.laneRef!.key)) {
        this.rightOfWay.set(key, a);
      }
    }
  }

  private pickNextLane(current: LaneRef): LaneRef | null {
    const endHash = current.tile.endHash[current.laneIdx]!;
    const options = this.graph.getOutgoing(endHash);
    if (!options || options.length === 0) return null;
    if (options.length === 1) return options[0]!;

    // Prefer straightest continuation relative to current lane exit direction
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
      sampleLanePose(cand.tile, cand.laneIdx, 0, this.scratchNextPos, this.scratchNextDir);
      const dot =
        this.scratchDir.x * this.scratchNextDir.x +
        this.scratchDir.z * this.scratchNextDir.z;
      const score = dot + (this.rand() - 0.5) * 0.35;
      if (score > bestScore) {
        bestScore = score;
        best = cand;
      }
    }
    return best;
  }

  private trySpawn(playerPos: Vec3, budget: number): void {
    const tiles = Array.from(this.graph.getTiles());
    if (tiles.length === 0) return;

    const minSq = SPAWN_MIN_DIST * SPAWN_MIN_DIST;
    const maxSq = SPAWN_MAX_DIST * SPAWN_MAX_DIST;
    let spawned = 0;

    for (let attempt = 0; attempt < 24 && spawned < budget; attempt += 1) {
      const tile = tiles[Math.floor(this.rand() * tiles.length)]!;
      if (tile.laneCount === 0) continue;
      const laneIdx = Math.floor(this.rand() * tile.laneCount);
      const rc = tile.roadClass[laneIdx]!;
      // Weight toward major roads/avenues over quiet residential streets
      if (rc >= 4 && this.rand() < 0.72) continue;

      const mx = tile.midX[laneIdx]!;
      const mz = tile.midZ[laneIdx]!;
      const dx = mx - playerPos.x;
      const dz = mz - playerPos.z;
      const dSq = dx * dx + dz * dz;
      if (dSq < minSq || dSq > maxSq) continue;

      const laneLen = tile.lengthMeters[laneIdx]!;
      if (laneLen < 12) continue;

      const ref = this.graph.getTileRefs(tile.id)![laneIdx]!;
      const key = ref.key;
      const existing = this.laneBuckets.get(key);
      const spawnDist = this.rand() * (laneLen * 0.65);
      if (existing) {
        let tooClose = false;
        for (let k = 0; k < existing.length; k += 1) {
          const car = existing[k]!;
          if (Math.abs(car.distAlongLane - spawnDist) < 12 ||
              (car.distAlongLane < spawnDist && car.speed < 0.35)) {
            tooClose = true;
            break;
          }
        }
        if (tooClose) continue;
      }

      // Find free slot in pool
      let slot: TrafficAgent | undefined;
      for (let i = 0; i < this.agents.length; i += 1) {
        if (!this.agents[i]!.active) {
          slot = this.agents[i];
          break;
        }
      }
      if (!slot) return;

      sampleLanePose(tile, laneIdx, spawnDist, this.scratchPos, this.scratchDir);
      const yaw = Math.atan2(-this.scratchDir.x, -this.scratchDir.z);
      const pitch = Math.asin(Math.max(-0.4, Math.min(0.4, this.scratchDir.y)));
      const kind = this.pickVehicleKind();

      slot.active = true;
      slot.laneRef = ref;
      slot.distAlongLane = spawnDist;
      slot.desiredSpeed = tile.speedMs[laneIdx]! * (0.78 + this.rand() * 0.28);
      slot.speed = slot.desiredSpeed * 0.65;
      slot.kind = kind;
      slot.colorIdx = kind === 7 ? 15 : Math.floor(this.rand() * 15);
      slot.braking = false;
      slot.stuckTime = 0;
      slot.nextLane = null;
      slot.clearing = null;
      slot.throughYaw = NaN;
      slot.indicator = 0;
      slot.travel = slot.prevTravel = 0;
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

      if (existing) {
        existing.push(slot);
      } else {
        const b = this.bucketPool.pop() ?? [];
        b.push(slot);
        this.laneBuckets.set(key, b);
        this.activeBuckets.push(b);
      }
      this.entranceGap.set(key, Math.min(this.entranceGap.get(key) ?? Infinity, spawnDist));
      this.activeCount += 1;
      spawned += 1;
    }
  }
}
