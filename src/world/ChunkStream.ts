import type { Vec3 } from '../physics/contracts';
import type { DistrictChunkDescriptor } from './manifest';

const LOAD_RADIUS = 2400;
const UNLOAD_RADIUS = 3100;
const MAX_PENDING = 2;
const STREET_LOAD_RADIUS = 720;
const STREET_UNLOAD_RADIUS = 1050;

function outsideReleaseRange(chunk: DistrictChunkDescriptor, x: number, z: number): boolean {
  const radius = chunk.id.startsWith('streets_') ? STREET_UNLOAD_RADIUS : UNLOAD_RADIUS;
  return distance(chunk, x, z) > radius;
}

export interface ChunkActions {
  load(chunk: DistrictChunkDescriptor): Promise<void>;
  unload(id: string): void;
}

function distance(chunk: DistrictChunkDescriptor, x: number, z: number): number {
  const { min, max } = chunk.bounds;
  return Math.hypot(Math.max(min.x - x, 0, x - max.x), Math.max(min.z - z, 0, z - max.z));
}

/** Horizontal distance to a tile edge, in metres. Keep spawn resident for instant reset. */
export class ChunkStream {
  private readonly chunks: readonly DistrictChunkDescriptor[];
  private readonly actions: ChunkActions;
  private readonly resident = new Set<DistrictChunkDescriptor>();
  private readonly pending = new Set<DistrictChunkDescriptor>();
  private readonly pendingPromises = new Map<DistrictChunkDescriptor, Promise<void>>();
  private readonly retryAt = new Map<DistrictChunkDescriptor, number>();
  private readonly spawn: DistrictChunkDescriptor;
  private x = Infinity;
  private z = Infinity;
  private stopped = false;
  private nextCheck = 0;

  constructor(chunks: readonly DistrictChunkDescriptor[], spawn: Vec3, actions: ChunkActions) {
    this.chunks = chunks;
    this.actions = actions;
    const initial = chunks.find(c => distance(c, spawn.x, spawn.z) === 0);
    if (!initial) throw new Error('Spawn lies outside the world manifest');
    this.spawn = initial;
  }

  async start(): Promise<void> {
    await this.actions.load(this.spawn);
    this.resident.add(this.spawn);
  }

  /**
   * Immediately trigger streaming around `(x, z)` and wait until the primary
   * district chunk containing that point is resident (used by fast-travel).
   */
  async ensureLoadedAt(x: number, z: number): Promise<void> {
    if (this.stopped) return;
    this.x = Infinity;
    this.z = Infinity;
    this.nextCheck = 0;
    this.update({ x, y: 0, z });

    const target = this.chunks.find(
      (c) => !c.id.startsWith('streets_') && distance(c, x, z) === 0,
    );
    if (!target || this.resident.has(target)) return;

    const existing = this.pendingPromises.get(target);
    if (existing) {
      await existing;
      return;
    }

    this.pending.add(target);
    const task = this.load(target);
    this.pendingPromises.set(target, task);
    await task;
  }

  update(position: Vec3): void {
    if (this.stopped) return;
    const now = performance.now();
    if (Math.abs(position.x - this.x) < 75 && Math.abs(position.z - this.z) < 75 &&
        now < this.nextCheck) return;
    this.x = position.x;
    this.z = position.z;
    this.nextCheck = now + 2000;
    for (const chunk of this.resident) {
      if (chunk !== this.spawn && outsideReleaseRange(chunk, this.x, this.z)) {
        this.actions.unload(chunk.id);
        this.resident.delete(chunk);
      }
    }
    this.fill();
  }

  private fill(): void {
    const now = performance.now();
    while (!this.stopped && this.pending.size < MAX_PENDING) {
      let nearest: DistrictChunkDescriptor | undefined;
      let best = LOAD_RADIUS;
      for (const chunk of this.chunks) {
        if (this.resident.has(chunk) || this.pending.has(chunk) ||
            (this.retryAt.get(chunk) ?? 0) > now) continue;
        const d = distance(chunk, this.x, this.z);
        if (d >= STREET_LOAD_RADIUS && chunk.id.startsWith('streets_')) continue;
        if (d < best) {
          best = d;
          nearest = chunk;
        }
      }
      if (!nearest) return;
      this.pending.add(nearest);
      this.pendingPromises.set(nearest, this.load(nearest));
    }
  }

  private async load(chunk: DistrictChunkDescriptor): Promise<void> {
    try {
      await this.actions.load(chunk);
      this.retryAt.delete(chunk);
      if (this.stopped || outsideReleaseRange(chunk, this.x, this.z)) {
        this.actions.unload(chunk.id);
      } else {
        this.resident.add(chunk);
      }
    } catch (error) {
      if (!this.stopped) {
        console.warn('Failed to stream', chunk.id, error);
        this.retryAt.set(chunk, performance.now() + 10000);
      }
    } finally {
      this.pending.delete(chunk);
      this.pendingPromises.delete(chunk);
      this.fill();
    }
  }

  dispose(): void {
    this.stopped = true;
    for (const chunk of this.resident) this.actions.unload(chunk.id);
    this.resident.clear();
  }
}
