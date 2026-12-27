import type { Vec3 } from '../../physics/contracts.ts';
import type { ParkedTileEntry, ParsedParkedTile } from './EnvironmentTypes.ts';

const DEFAULT_LOAD_RADIUS = 1100;
const DEFAULT_UNLOAD_RADIUS = 1600;
const DEFAULT_MAX_PENDING = 2;

export interface ParkedStreamActions {
  fetchTile(entry: ParkedTileEntry): Promise<ParsedParkedTile>;
  onTileLoaded(tile: ParsedParkedTile, entry: ParkedTileEntry): void;
  onTileUnloaded(id: string): void;
}

export interface ParkedStreamerOptions {
  readonly loadRadius?: number;
  readonly unloadRadius?: number;
  readonly maxPending?: number;
}

function tileDistance(entry: ParkedTileEntry, x: number, z: number): number {
  return Math.hypot(
    Math.max(entry.minX - x, 0, x - entry.maxX),
    Math.max(entry.minZ - z, 0, z - entry.maxZ),
  );
}

/**
 * Streams per-tile parked vehicle binary files (`parked_<id>.bin`) with velocity
 * prefetch, unload hysteresis, capped concurrency, and clean disposal.
 */
export class ParkedVehicleStreamer {
  private readonly tiles: readonly ParkedTileEntry[];
  private readonly actions: ParkedStreamActions;
  private readonly loadRadius: number;
  private readonly unloadRadius: number;
  private readonly maxPending: number;

  private readonly resident = new Set<ParkedTileEntry>();
  private readonly pending = new Set<ParkedTileEntry>();
  private readonly retryAt = new Map<ParkedTileEntry, number>();

  private lastX = Infinity;
  private lastZ = Infinity;
  private prefX = 0;
  private prefZ = 0;
  private nextCheck = 0;
  private stopped = false;

  public constructor(
    tiles: readonly ParkedTileEntry[],
    actions: ParkedStreamActions,
    options: ParkedStreamerOptions = {},
  ) {
    this.tiles = tiles;
    this.actions = actions;
    this.loadRadius = options.loadRadius ?? DEFAULT_LOAD_RADIUS;
    this.unloadRadius = options.unloadRadius ?? DEFAULT_UNLOAD_RADIUS;
    this.maxPending = options.maxPending ?? DEFAULT_MAX_PENDING;
  }

  public get pendingCount(): number {
    return this.pending.size;
  }

  public get residentCount(): number {
    return this.resident.size;
  }

  public isIdle(): boolean {
    return this.pending.size === 0;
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
      const lookAhead = Math.min(260, speed * 4.0);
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
      let nearest: ParkedTileEntry | undefined;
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

  private async load(entry: ParkedTileEntry): Promise<void> {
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
        console.warn('Failed to stream parked vehicle tile', entry.id, error);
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
