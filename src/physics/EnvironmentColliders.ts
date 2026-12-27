import type {
  ColliderChunkHandle,
  IPhysicsWorld,
  MutableVec3,
  Vec3,
} from './contracts.ts';
import type {
  ParsedVegetationTile,
  VegetationCatalog,
} from '../world/environment/EnvironmentTypes.ts';

const ACTIVATE_RADIUS = 60;
const DEACTIVATE_RADIUS = 75;
const MAX_ACTIVE_TRUNKS = 180;

interface ActiveTrunk {
  readonly key: string;
  readonly tileId: string;
  readonly x: number;
  readonly z: number;
  readonly handle: ColliderChunkHandle;
}

/**
 * Maintains lightweight static Rapier cylinder colliders ONLY for mature tree trunks
 * near the player (0–60 m, hysteresis unload > 75 m). Zero colliders for leaves,
 * shrubs, grass, or flowers.
 */
export class EnvironmentColliders {
  private readonly physics: IPhysicsWorld;
  private readonly trunkRadii: readonly number[];
  private readonly baseHeights: readonly number[];
  private readonly tiles = new Map<string, ParsedVegetationTile>();
  private readonly active = new Map<string, ActiveTrunk>();
  private readonly scratchCenter: MutableVec3 = { x: 0, y: 0, z: 0 };

  private lastX = Infinity;
  private lastZ = Infinity;

  public constructor(physics: IPhysicsWorld, catalog: VegetationCatalog) {
    this.physics = physics;
    this.trunkRadii = catalog.species.map((s) => s.trunkRadius);
    this.baseHeights = catalog.species.map((s) => s.baseHeight);
  }

  public get activeCount(): number {
    return this.active.size;
  }

  public addTile(tile: ParsedVegetationTile): void {
    this.tiles.set(tile.id, tile);
    this.lastX = Infinity;
  }

  public removeTile(tileId: string): void {
    this.tiles.delete(tileId);
    for (const [key, item] of this.active) {
      if (item.tileId === tileId) {
        item.handle.dispose();
        this.active.delete(key);
      }
    }
  }

  public update(position: Vec3): void {
    if (
      Math.abs(position.x - this.lastX) < 6 &&
      Math.abs(position.z - this.lastZ) < 6
    ) {
      return;
    }
    this.lastX = position.x;
    this.lastZ = position.z;

    const deactSq = DEACTIVATE_RADIUS * DEACTIVATE_RADIUS;
    for (const [key, item] of this.active) {
      const dx = item.x - position.x;
      const dz = item.z - position.z;
      if (dx * dx + dz * dz > deactSq) {
        item.handle.dispose();
        this.active.delete(key);
      }
    }

    if (this.active.size >= MAX_ACTIVE_TRUNKS) return;

    const actSq = ACTIVATE_RADIUS * ACTIVATE_RADIUS;
    const cellHalf = 105;

    for (const tile of this.tiles.values()) {
      for (const cell of tile.cells) {
        if (cell.treeCount === 0) continue;
        const cx = Math.abs(cell.centerX - position.x);
        const cz = Math.abs(cell.centerZ - position.z);
        if (cx > cellHalf + ACTIVATE_RADIUS || cz > cellHalf + ACTIVATE_RADIUS) continue;

        const end = cell.treeOffset + cell.treeCount;
        for (let i = cell.treeOffset; i < end; i += 1) {
          if (this.active.size >= MAX_ACTIVE_TRUNKS) return;
          const variant = tile.treeVariant[i] ?? 0;
          // Skip young saplings (variants 3, 4) for smoother street swinging feel.
          if (variant >= 3) continue;
          const p3 = i * 3;
          const x = tile.treePos[p3] ?? 0;
          const y = tile.treePos[p3 + 1] ?? 0;
          const z = tile.treePos[p3 + 2] ?? 0;
          const dx = x - position.x;
          const dz = z - position.z;
          if (dx * dx + dz * dz > actSq) continue;

          const key = `${tile.id}:${i}`;
          if (this.active.has(key)) continue;

          const sp = tile.treeSpecies[i] ?? 0;
          const scale = tile.treeScale[i] ?? 1;
          const baseRad = this.trunkRadii[sp] ?? 0.35;
          const baseH = this.baseHeights[sp] ?? 13.0;
          const trunkH = Math.min(8.5, baseH * scale * 0.48);
          const halfH = Math.max(1.2, trunkH * 0.5);
          const radius = Math.max(0.18, baseRad * scale * 0.92);

          this.scratchCenter.x = x;
          this.scratchCenter.y = y + halfH;
          this.scratchCenter.z = z;

          const handle = this.physics.registerStaticCylinderCollider(
            `env_trunk:${key}`,
            this.scratchCenter,
            halfH,
            radius,
            { surfaceTag: 'prop' },
          );
          this.active.set(key, { key, tileId: tile.id, x, z, handle });
        }
      }
    }
  }

  public dispose(): void {
    for (const item of this.active.values()) {
      item.handle.dispose();
    }
    this.active.clear();
    this.tiles.clear();
  }
}
