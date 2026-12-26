import type { Vec3 } from '../physics/contracts';

export interface GameEventMap {
  readonly 'swing:attach': { readonly anchor: Vec3; readonly ropeLength: number };
  readonly 'swing:release': { readonly speed: number; readonly upswingBoost: boolean };
  readonly 'player:land': { readonly impactSpeed: number };
  readonly 'player:wallrunStart': { readonly normal: Vec3 };
  readonly 'player:wallrunEnd': Record<string, never>;
  readonly 'world:chunkLoaded': { readonly chunkId: string };
  readonly 'world:chunkUnloaded': { readonly chunkId: string };
}

export type EventListener<TPayload> = (payload: TPayload) => void;

export class EventBus<TEvents extends { readonly [K in keyof TEvents]: unknown } = GameEventMap> {
  private readonly listeners = new Map<keyof TEvents, Set<EventListener<unknown>>>();

  public on<K extends keyof TEvents>(event: K, listener: EventListener<TEvents[K]>): () => void {
    let set = this.listeners.get(event);
    if (!set) {
      set = new Set<EventListener<unknown>>();
      this.listeners.set(event, set);
    }
    set.add(listener as EventListener<unknown>);
    return () => {
      this.off(event, listener);
    };
  }

  public off<K extends keyof TEvents>(event: K, listener: EventListener<TEvents[K]>): void {
    const set = this.listeners.get(event);
    if (!set) {
      return;
    }
    set.delete(listener as EventListener<unknown>);
    if (set.size === 0) {
      this.listeners.delete(event);
    }
  }

  public emit<K extends keyof TEvents>(event: K, payload: TEvents[K]): void {
    const set = this.listeners.get(event);
    if (!set) {
      return;
    }
    for (const listener of set) {
      (listener as EventListener<TEvents[K]>)(payload);
    }
  }

  public clear(): void {
    this.listeners.clear();
  }
}
