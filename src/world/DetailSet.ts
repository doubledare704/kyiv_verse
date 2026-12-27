import type { DetailLevel } from './manifest';

/** Metres before a level is needed. Covers a load at full swing speed. */
const PRELOAD = 130;
/** Metres past a level's range before its buffers are released. */
const RELEASE = 300;
/** Keeps a level on screen slightly longer than it takes to appear. */
const HYSTERESIS = 1.08;

export interface DetailActions<T> {
  load(url: string): Promise<T>;
  show(model: T, visible: boolean): void;
  dispose(model: T): void;
}

interface Slot<T> {
  readonly level: DetailLevel;
  model: T | null;
  requested: boolean;
}

/** Loads finer models on approach and always shows the finest one that is ready. */
export class DetailSet<T> {
  private readonly slots: Slot<T>[];
  private readonly far: T;
  private readonly actions: DetailActions<T>;
  private shown: T;
  private distance = Infinity;
  private stopped = false;

  constructor(levels: readonly DetailLevel[], far: T, actions: DetailActions<T>) {
    this.slots = levels.map(level => ({ level, model: null, requested: false }));
    this.far = far;
    this.shown = far;
    this.actions = actions;
  }

  update(distance: number): void {
    if (this.stopped) return;
    this.distance = distance;
    let best = this.far;
    for (const slot of this.slots) {
      const range = slot.level.distance;
      if (distance < range + PRELOAD) {
        if (!slot.requested) void this.request(slot);
      } else if (distance > range + RELEASE && slot.requested) {
        // A pending load sees the cleared flag and disposes its own result.
        slot.requested = false;
        if (slot.model !== null && slot.model !== this.shown) this.release(slot);
      }
      if (best === this.far && slot.model !== null &&
          distance < range * (slot.model === this.shown ? HYSTERESIS : 1)) {
        best = slot.model;
      }
    }
    if (best === this.shown) return;
    this.actions.show(this.shown, false);
    this.actions.show(best, true);
    this.shown = best;
    for (const slot of this.slots) {
      if (!slot.requested && slot.model !== null) this.release(slot);
    }
  }

  dispose(): void {
    this.stopped = true;
    for (const slot of this.slots) if (slot.model !== null) this.release(slot);
  }

  private release(slot: Slot<T>): void {
    if (slot.model !== null) this.actions.dispose(slot.model);
    slot.model = null;
  }

  private async request(slot: Slot<T>): Promise<void> {
    slot.requested = true;
    try {
      const model = await this.actions.load(slot.level.url);
      this.actions.show(model, false);
      if (this.stopped || !slot.requested || slot.model !== null) {
        this.actions.dispose(model);
        return;
      }
      slot.model = model;
      this.update(this.distance);
    } catch (error) {
      // Stay requested: retried only after the player leaves and returns.
      if (!this.stopped) console.warn('Failed to load detail', slot.level.url, error);
    }
  }
}
