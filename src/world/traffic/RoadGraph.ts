import type { MutableVec3, Vec3 } from '../../physics/contracts.ts';
import { KRGD_MAGIC, KRGD_VERSION } from '../environment/EnvironmentTypes.ts';

export const FLAG_SIGNAL_END = 1 << 0;
export const FLAG_PHASE_EW = 1 << 1;
export const FLAG_BRIDGE = 1 << 2;
export const FLAG_ROUNDABOUT = 1 << 3;
/** The modeled carriageway reaches further out than the class default, so the footway starts later. */
export const FLAG_WIDE_ROADWAY = 1 << 4;

/** Poles that stand on the curb: pole x, z, then its mapped junction, which stays on the road centreline. */
const MOVED_POLES: readonly (readonly [number, number, number, number])[] = [
  // Volodymyrska / Prorizna
  [-746.65, -433.42, -738.89, -438.61],
  // Khreshchatyk, the same pairs as SIGNALS in tools/kyiv/khreshchatyk.py
  [166.19, -846.73, 171.84, -841.80],
  [196.91, -828.95, 193.40, -822.05],
  [152.63, -792.00, 148.33, -796.08],
  [-213.38, -331.07, -206.14, -329.09],
  [-196.14, -285.83, -203.48, -287.36],
  [-268.02, 47.23, -274.80, 50.43],
  [-289.99, 30.90, -280.44, 22.57],
  [-298.12, 238.78, -296.22, 234.59],
  [-307.31, 250.15, -306.60, 257.64],
  [-318.83, 286.00, -326.04, 283.94],
  [-339.77, 261.59, -332.49, 263.40],
  [-274.62, 235.80, -275.95, 241.83],
  [-332.62, 330.67, -338.29, 329.44],
  [-381.34, 446.15, -374.24, 448.24],
  [-338.99, 453.56, -339.23, 457.81],
  [-370.62, 468.04, -364.88, 464.91],
  [-375.93, 497.12, -379.30, 492.40],
  [-580.47, 615.04, -579.87, 621.48],
  [-583.71, 642.86, -587.57, 636.55],
  [-601.86, 627.93, -596.24, 624.66],
  [-647.24, 668.08, -642.68, 671.15],
  [-196.00, 330.44, -190.11, 329.69],
  [-201.22, 478.91, -199.41, 471.32],
  [-156.85, 487.68, -159.26, 488.89],
  [-155.30, 490.60, -163.74, 490.96],
  [-172.57, 521.99, -165.65, 519.38],
  [-181.20, 539.94, -176.08, 543.65],
  [-69.40, 577.10, -71.48, 579.35],
  [-81.70, 588.10, -77.89, 585.01],
  [-87.00, 602.80, -89.69, 598.89],
  [-120.87, 597.99, -113.76, 592.47],
];

export interface TrafficTileEntry {
  readonly curbDistanceDm?: string; // base64, one unsigned byte per lane
  readonly id: string;
  readonly minX: number;
  readonly minZ: number;
  readonly maxX: number;
  readonly maxZ: number;
  readonly url: string;
  readonly bytes: number;
  readonly laneCount: number;
  readonly pointCount: number;
  readonly signalCount: number;
}

export interface TrafficManifest {
  readonly version: number;
  readonly tileSize: number;
  readonly totalLanes: number;
  readonly totalPoints: number;
  readonly totalSignals: number;
  readonly totalBridgeLanes: number;
  readonly totalBytes: number;
  readonly classCounts: Readonly<Record<string, number>>;
  readonly tiles: readonly TrafficTileEntry[];
}

export interface ParsedRoadTile {
  readonly curbDistanceDm?: Uint8Array;
  readonly id: string;
  readonly originX: number;
  readonly originZ: number;
  readonly laneCount: number;
  readonly pointCount: number;
  readonly signalCount: number;
  readonly startHash: Uint32Array;
  readonly endHash: Uint32Array;
  readonly pointOffset: Uint32Array;
  readonly pointCountPerLane: Uint16Array;
  readonly lengthMeters: Float32Array;
  readonly roadClass: Uint8Array;
  readonly speedMs: Float32Array;
  readonly flags: Uint8Array;
  readonly laneIndex: Uint8Array;
  readonly midX: Float32Array;
  readonly midZ: Float32Array;
  readonly points: Float32Array; // length = pointCount * 3 (x, y, z)
  /** Cumulative arc length from lane start for each point index (length = pointCount). */
  readonly cumDist: Float32Array;
}

export interface LaneRef {
  readonly tileId: string;
  readonly tile: ParsedRoadTile;
  readonly laneIdx: number;
  readonly key: string;
}

interface SignalApproach {
  readonly ref: LaneRef;
  readonly x: number;
  readonly z: number;
  readonly yaw: number;
}

function signalApproach(ref: LaneRef): SignalApproach {
  const { tile, laneIdx } = ref;
  const i = (tile.pointOffset[laneIdx]! + tile.pointCountPerLane[laneIdx]! - 1) * 3;
  const p = tile.points;
  const x = p[i]!;
  const z = p[i + 2]!;
  return { ref, x, z, yaw: Math.atan2(x - p[i - 3]!, z - p[i - 1]!) };
}

export function parseRoadGraphBinary(id: string, buffer: ArrayBuffer, encodedCurbs?: string): ParsedRoadTile {
  const view = new DataView(buffer);
  if (buffer.byteLength < 32) {
    throw new Error(`KRGD tile ${id} too short (${buffer.byteLength} bytes)`);
  }
  const magic = view.getUint32(0, true);
  if (magic !== KRGD_MAGIC) {
    throw new Error(`KRGD tile ${id} bad magic: 0x${magic.toString(16)}`);
  }
  const version = view.getUint16(4, true);
  if (version !== KRGD_VERSION) {
    throw new Error(`KRGD tile ${id} unsupported version: ${version}`);
  }
  const originX = view.getInt32(8, true);
  const originZ = view.getInt32(12, true);
  const laneCount = view.getUint32(16, true);
  const pointCount = view.getUint32(20, true);
  const signalCount = view.getUint32(24, true);

  const laneBase = 32;
  const ptBase = laneBase + laneCount * 28;
  const expected = ptBase + pointCount * 12;
  if (buffer.byteLength < expected) {
    throw new Error(`KRGD tile ${id} truncated: expected ${expected}, got ${buffer.byteLength}`);
  }

  const startHash = new Uint32Array(laneCount);
  const endHash = new Uint32Array(laneCount);
  const pointOffset = new Uint32Array(laneCount);
  const pointCountPerLane = new Uint16Array(laneCount);
  const lengthMeters = new Float32Array(laneCount);
  const roadClass = new Uint8Array(laneCount);
  const speedMs = new Float32Array(laneCount);
  const flags = new Uint8Array(laneCount);
  const laneIndex = new Uint8Array(laneCount);
  const midX = new Float32Array(laneCount);
  const midZ = new Float32Array(laneCount);

  for (let i = 0; i < laneCount; i += 1) {
    const o = laneBase + i * 28;
    startHash[i] = view.getUint32(o, true);
    endHash[i] = view.getUint32(o + 4, true);
    pointOffset[i] = view.getUint32(o + 8, true);
    pointCountPerLane[i] = view.getUint16(o + 12, true);
    lengthMeters[i] = view.getUint16(o + 14, true) * 0.1;
    roadClass[i] = view.getUint8(o + 16);
    speedMs[i] = view.getUint8(o + 17) / 3.6;
    flags[i] = view.getUint8(o + 18);
    laneIndex[i] = view.getUint8(o + 19);
    midX[i] = view.getFloat32(o + 20, true);
    midZ[i] = view.getFloat32(o + 24, true);
  }

  const points = new Float32Array(pointCount * 3);
  for (let i = 0; i < pointCount; i += 1) {
    const o = ptBase + i * 12;
    const p3 = i * 3;
    points[p3] = view.getFloat32(o, true);
    points[p3 + 1] = view.getFloat32(o + 4, true);
    points[p3 + 2] = view.getFloat32(o + 8, true);
  }

  // Precompute cumulative arc length along each lane for O(log N) / linear pose sampling.
  const cumDist = new Float32Array(pointCount);
  for (let i = 0; i < laneCount; i += 1) {
    const off = pointOffset[i]!;
    const cnt = pointCountPerLane[i]!;
    if (cnt === 0) continue;
    let acc = 0;
    cumDist[off] = 0;
    for (let k = 1; k < cnt; k += 1) {
      const a3 = (off + k - 1) * 3;
      const b3 = (off + k) * 3;
      const dx = points[b3]! - points[a3]!;
      const dy = points[b3 + 1]! - points[a3 + 1]!;
      const dz = points[b3 + 2]! - points[a3 + 2]!;
      acc += Math.sqrt(dx * dx + dy * dy + dz * dz);
      cumDist[off + k] = acc;
    }
    lengthMeters[i] = Math.max(acc, 0.1);
  }

  const curbDistanceDm = encodedCurbs === undefined
    ? undefined
    : Uint8Array.from(atob(encodedCurbs), (byte) => byte.charCodeAt(0));
  if (curbDistanceDm && curbDistanceDm.length !== laneCount) {
    throw new Error(`KRGD tile ${id} curb count does not match lane count`);
  }
  return {
    id,
    curbDistanceDm,
    originX,
    originZ,
    laneCount,
    pointCount,
    signalCount,
    startHash,
    endHash,
    pointOffset,
    pointCountPerLane,
    lengthMeters,
    roadClass,
    speedMs,
    flags,
    laneIndex,
    midX,
    midZ,
    points,
    cumDist,
  };
}

export async function fetchTrafficManifest(url: string): Promise<TrafficManifest> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch traffic manifest: ${res.status}`);
  }
  return (await res.json()) as TrafficManifest;
}

export async function fetchRoadGraphTile(id: string, url: string, encodedCurbs?: string): Promise<ParsedRoadTile> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch road graph tile ${id}: ${res.status}`);
  }
  const buf = await res.arrayBuffer();
  return parseRoadGraphBinary(id, buf, encodedCurbs);
}

/**
 * Zero-allocation pose sampler along a directed lane polyline.
 */
export function sampleLanePose(
  tile: ParsedRoadTile,
  laneIdx: number,
  dist: number,
  outPos: MutableVec3,
  outDir: MutableVec3,
): void {
  const off = tile.pointOffset[laneIdx]!;
  const cnt = tile.pointCountPerLane[laneIdx]!;
  const pts = tile.points;
  const cum = tile.cumDist;
  const total = tile.lengthMeters[laneIdx]!;
  const d = dist <= 0 ? 0 : dist >= total ? total : dist;

  let seg = off;
  const last = off + cnt - 1;
  while (seg < last - 1 && cum[seg + 1]! < d) {
    seg += 1;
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

  const dx = bx - ax;
  const dy = by - ay;
  const dz = bz - az;
  const inv = 1 / Math.max(1e-4, Math.sqrt(dx * dx + dy * dy + dz * dz));
  outDir.x = dx * inv;
  outDir.y = dy * inv;
  outDir.z = dz * inv;
}

/**
 * Resident road graph across streamed tiles with cross-tile adjacency lookup.
 */
export class RoadGraph {
  private readonly tiles = new Map<string, ParsedRoadTile>();
  private readonly signals = new Map<string, SignalApproach[]>();
  private revision = 0;

  public get signalRevision(): number {
    return this.revision;
  }

  // KPRP poles sit on OSM nodes, KRGD endpoints are offset by up to 5 m.
  public matchSignal(x: number, z: number, yaw: number): SignalApproach | null {
    const moved = MOVED_POLES.find(([px, pz]) => Math.abs(x - px) < 0.02 && Math.abs(z - pz) < 0.02);
    if (moved) {
      x = moved[2];
      z = moved[3];
    }
    let best: SignalApproach | null = null;
    let score = Infinity;
    for (const approaches of this.signals.values()) {
      for (const approach of approaches) {
        const dx = approach.x - x;
        const dz = approach.z - z;
        const d2 = dx * dx + dz * dz;
        if (d2 > 26) continue;
        // KRGD v1 offset_polyline preserves these endpoint radii. KPRP
        // positions are rounded to centimetres. Reject adjacent cycle signals.
        const radius = Math.sqrt(d2);
        if (radius > 0.02 && Math.abs(radius - 1.6) > 0.02 &&
            Math.abs(radius - 1.65) > 0.02 && Math.abs(radius - 1.75) > 0.02 &&
            Math.abs(radius - 5) > 0.02) continue;
        const cost = d2 - 2 * Math.cos(approach.yaw - yaw);
        if (cost < score || (cost === score && best && approach.ref.key < best.ref.key)) {
          best = approach;
          score = cost;
        }
      }
    }
    return best;
  }

  private readonly outgoing = new Map<number, LaneRef[]>();
  private readonly refsByTile = new Map<string, LaneRef[]>();

  public get tileCount(): number {
    return this.tiles.size;
  }

  public hasTile(tileId: string): boolean {
    return this.tiles.has(tileId);
  }

  public getTiles(): IterableIterator<ParsedRoadTile> {
    return this.tiles.values();
  }

  public getOutgoing(nodeHash: number): readonly LaneRef[] | undefined {
    return this.outgoing.get(nodeHash);
  }

  public getTileRefs(tileId: string): readonly LaneRef[] | undefined {
    return this.refsByTile.get(tileId);
  }

  public addTile(tile: ParsedRoadTile): void {
    if (this.tiles.has(tile.id)) {
      this.removeTile(tile.id);
    }
    this.tiles.set(tile.id, tile);
    const refs: LaneRef[] = new Array<LaneRef>(tile.laneCount);
    for (let i = 0; i < tile.laneCount; i += 1) {
      const ref: LaneRef = {
        tileId: tile.id,
        tile,
        laneIdx: i,
        key: `${tile.id}:${i}`,
      };
      refs[i] = ref;
      const sh = tile.startHash[i]!;
      let list = this.outgoing.get(sh);
      if (!list) {
        list = [];
        this.outgoing.set(sh, list);
      }
      list.push(ref);
    }
    this.refsByTile.set(tile.id, refs);
    this.signals.set(tile.id, refs
      .filter(ref => tile.flags[ref.laneIdx]! & FLAG_SIGNAL_END)
      .map(signalApproach));
    this.revision++;
  }

  public removeTile(tileId: string): void {
    const refs = this.refsByTile.get(tileId);
    if (refs) {
      for (let i = 0; i < refs.length; i += 1) {
        const ref = refs[i]!;
        const sh = ref.tile.startHash[ref.laneIdx]!;
        const list = this.outgoing.get(sh);
        if (!list) continue;
        const idx = list.indexOf(ref);
        if (idx >= 0) {
          list.splice(idx, 1);
          if (list.length === 0) {
            this.outgoing.delete(sh);
          }
        }
      }
      this.refsByTile.delete(tileId);
    }
    this.tiles.delete(tileId);
    if (this.signals.delete(tileId)) this.revision++;
  }

  public dispose(): void {
    this.tiles.clear();
    this.outgoing.clear();
    this.refsByTile.clear();
    this.signals.clear();
    this.revision++;
  }
}

const DEFAULT_LOAD_RADIUS = 900;
const DEFAULT_UNLOAD_RADIUS = 1400;
const DEFAULT_MAX_PENDING = 2;

export interface TrafficStreamActions {
  fetchTile(entry: TrafficTileEntry): Promise<ParsedRoadTile>;
  onTileLoaded(tile: ParsedRoadTile, entry: TrafficTileEntry): void;
  onTileUnloaded(id: string): void;
}

function tileDistance(entry: TrafficTileEntry, x: number, z: number): number {
  return Math.hypot(
    Math.max(entry.minX - x, 0, x - entry.maxX),
    Math.max(entry.minZ - z, 0, z - entry.maxZ),
  );
}

/**
 * Streams per-tile road graph binary files (`road_<id>.bin`) with velocity prefetch and hysteresis.
 */
export class TrafficStreamer {
  private readonly tiles: readonly TrafficTileEntry[];
  private readonly actions: TrafficStreamActions;
  private readonly loadRadius: number;
  private readonly unloadRadius: number;
  private readonly maxPending: number;

  private readonly resident = new Set<TrafficTileEntry>();
  private readonly pending = new Set<TrafficTileEntry>();
  private readonly retryAt = new Map<TrafficTileEntry, number>();

  private lastX = Infinity;
  private lastZ = Infinity;
  private prefX = 0;
  private prefZ = 0;
  private nextCheck = 0;
  private stopped = false;

  public constructor(
    tiles: readonly TrafficTileEntry[],
    actions: TrafficStreamActions,
    options?: { loadRadius?: number; unloadRadius?: number; maxPending?: number },
  ) {
    this.tiles = tiles;
    this.actions = actions;
    this.loadRadius = options?.loadRadius ?? DEFAULT_LOAD_RADIUS;
    this.unloadRadius = options?.unloadRadius ?? DEFAULT_UNLOAD_RADIUS;
    this.maxPending = options?.maxPending ?? DEFAULT_MAX_PENDING;
  }

  public isIdle(): boolean {
    return this.pending.size === 0;
  }

  public get residentCount(): number {
    return this.resident.size;
  }

  public update(position: Vec3, velocityX = 0, velocityZ = 0): void {
    if (this.stopped) return;
    const now = performance.now();
    if (
      Math.abs(position.x - this.lastX) < 60 &&
      Math.abs(position.z - this.lastZ) < 60 &&
      now < this.nextCheck
    ) {
      return;
    }
    this.lastX = position.x;
    this.lastZ = position.z;
    const speed = Math.hypot(velocityX, velocityZ);
    if (speed > 2) {
      const lookAhead = Math.min(240, speed * 3.8);
      this.prefX = position.x + (velocityX / speed) * lookAhead;
      this.prefZ = position.z + (velocityZ / speed) * lookAhead;
    } else {
      this.prefX = position.x;
      this.prefZ = position.z;
    }
    this.nextCheck = now + 1000;

    for (const entry of this.resident) {
      if (
        tileDistance(entry, this.lastX, this.lastZ) > this.unloadRadius &&
        tileDistance(entry, this.prefX, this.prefZ) > this.unloadRadius
      ) {
        this.resident.delete(entry);
        this.actions.onTileUnloaded(entry.id);
      }
    }
    this.fill();
  }

  private fill(): void {
    const now = performance.now();
    while (!this.stopped && this.pending.size < this.maxPending) {
      let nearest: TrafficTileEntry | undefined;
      let best = this.loadRadius;
      for (const entry of this.tiles) {
        if (
          this.resident.has(entry) ||
          this.pending.has(entry) ||
          (this.retryAt.get(entry) ?? 0) > now
        ) {
          continue;
        }
        const d = Math.min(
          tileDistance(entry, this.lastX, this.lastZ),
          tileDistance(entry, this.prefX, this.prefZ),
        );
        if (d < best) {
          best = d;
          nearest = entry;
        }
      }
      if (!nearest) return;
      this.pending.add(nearest);
      void this.load(nearest);
    }
  }

  private async load(entry: TrafficTileEntry): Promise<void> {
    try {
      const tile = await this.actions.fetchTile(entry);
      this.retryAt.delete(entry);
      if (
        this.stopped ||
        (tileDistance(entry, this.lastX, this.lastZ) > this.unloadRadius &&
          tileDistance(entry, this.prefX, this.prefZ) > this.unloadRadius)
      ) {
        return;
      }
      this.resident.add(entry);
      this.actions.onTileLoaded(tile, entry);
    } catch (error) {
      if (!this.stopped) {
        console.warn('Failed to stream road graph tile', entry.id, error);
        this.retryAt.set(entry, performance.now() + 10000);
      }
    } finally {
      this.pending.delete(entry);
      this.fill();
    }
  }

  public dispose(): void {
    this.stopped = true;
    for (const entry of this.resident) {
      this.actions.onTileUnloaded(entry.id);
    }
    this.resident.clear();
  }
}
