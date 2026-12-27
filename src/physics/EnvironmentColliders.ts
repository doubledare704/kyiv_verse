import type {
  ColliderChunkHandle,
  IPhysicsWorld,
  MutableVec3,
  Vec3,
} from './contracts.ts';
import type {
  ParsedParkedTile,
  ParsedPropTile,
  ParsedVegetationTile,
  PropCatalog,
  VehicleCatalog,
  VegetationCatalog,
} from '../world/environment/EnvironmentTypes.ts';

const ACTIVATE_RADIUS = 60;
const DEACTIVATE_RADIUS = 75;
const MAX_ACTIVE_TRUNKS = 180;
const PROP_ACTIVATE_RADIUS = 55;
const PROP_DEACTIVATE_RADIUS = 70;
const MAX_ACTIVE_PROPS = 120;
const VEHICLE_ACTIVATE_RADIUS = 45;
const VEHICLE_DEACTIVATE_RADIUS = 60;
const MAX_ACTIVE_VEHICLES = 60;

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
  private readonly propTiles = new Map<string, ParsedPropTile>();
  private readonly activeProps = new Map<string, ActiveTrunk>();
  private propRadii: readonly number[] = [];
  private propHeights: readonly number[] = [];
  private readonly parkedTiles = new Map<string, ParsedParkedTile>();
  private readonly activeVehicles = new Map<string, ActiveTrunk>();
  private vehHalfExtents: readonly Vec3[] = [];
  private readonly scratchCenter: MutableVec3 = { x: 0, y: 0, z: 0 };

  private lastX = Infinity;
  private lastZ = Infinity;

  public constructor(physics: IPhysicsWorld, catalog: VegetationCatalog) {
    this.physics = physics;
    this.trunkRadii = catalog.species.map((s) => s.trunkRadius);
    this.baseHeights = catalog.species.map((s) => s.baseHeight);
  }

  public setPropCatalog(catalog: PropCatalog): void {
    this.propRadii = catalog.props.map((p) => p.colliderRadius);
    this.propHeights = catalog.props.map((p) => p.colliderHeight);
  }

  public setVehicleCatalog(catalog: VehicleCatalog): void {
    this.vehHalfExtents = catalog.vehicles.map((v) => ({
      x: v.width * 0.48,
      y: v.height * 0.48,
      z: v.length * 0.48,
    }));
  }

  public get activeCount(): number {
    return this.active.size;
  }

  public get activePropCount(): number {
    return this.activeProps.size;
  }

  public get activeVehicleCount(): number {
    return this.activeVehicles.size;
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

  public addPropTile(tile: ParsedPropTile): void {
    this.propTiles.set(tile.id, tile);
    this.lastX = Infinity;
  }

  public removePropTile(tileId: string): void {
    this.propTiles.delete(tileId);
    for (const [key, item] of this.activeProps) {
      if (item.tileId === tileId) {
        item.handle.dispose();
        this.activeProps.delete(key);
      }
    }
  }

  public addParkedTile(tile: ParsedParkedTile): void {
    this.parkedTiles.set(tile.id, tile);
    this.lastX = Infinity;
  }

  public removeParkedTile(tileId: string): void {
    this.parkedTiles.delete(tileId);
    for (const [key, item] of this.activeVehicles) {
      if (item.tileId === tileId) {
        item.handle.dispose();
        this.activeVehicles.delete(key);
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

    // Large street props (poles, shelters, kiosks, metro pavilions, playground)
    const pDeactSq = PROP_DEACTIVATE_RADIUS * PROP_DEACTIVATE_RADIUS;
    for (const [key, item] of this.activeProps) {
      const dx = item.x - position.x;
      const dz = item.z - position.z;
      if (dx * dx + dz * dz > pDeactSq) {
        item.handle.dispose();
        this.activeProps.delete(key);
      }
    }
    if (this.activeProps.size < MAX_ACTIVE_PROPS && this.propRadii.length > 0) {
      const pActSq = PROP_ACTIVATE_RADIUS * PROP_ACTIVATE_RADIUS;
      for (const tile of this.propTiles.values()) {
        for (const cell of tile.cells) {
          if (cell.propCount === 0) continue;
          if (
            Math.abs(cell.centerX - position.x) > cellHalf + PROP_ACTIVATE_RADIUS ||
            Math.abs(cell.centerZ - position.z) > cellHalf + PROP_ACTIVATE_RADIUS
          ) {
            continue;
          }
          const end = cell.propOffset + cell.propCount;
          for (let i = cell.propOffset; i < end; i += 1) {
            if (this.activeProps.size >= MAX_ACTIVE_PROPS) return;
            const kind = tile.propKind[i] ?? 0;
            const rad = this.propRadii[kind] ?? 0;
            if (rad <= 0) continue;
            const p3 = i * 3;
            const x = tile.propPos[p3] ?? 0;
            const y = tile.propPos[p3 + 1] ?? 0;
            const z = tile.propPos[p3 + 2] ?? 0;
            const dx = x - position.x;
            const dz = z - position.z;
            if (dx * dx + dz * dz > pActSq) continue;
            const key = `${tile.id}:${i}`;
            if (this.activeProps.has(key)) continue;
            const halfH = Math.max(0.8, (this.propHeights[kind] ?? 2.5) * 0.5);
            this.scratchCenter.x = x;
            this.scratchCenter.y = y + halfH;
            this.scratchCenter.z = z;
            const handle = this.physics.registerStaticCylinderCollider(
              `env_prop:${key}`,
              this.scratchCenter,
              halfH,
              rad,
              { surfaceTag: 'prop' },
            );
            this.activeProps.set(key, { key, tileId: tile.id, x, z, handle });
          }
        }
      }
    }

    // Parked vehicles (oriented static cuboid colliders, 0–45 m, cap 60)
    const vDeactSq = VEHICLE_DEACTIVATE_RADIUS * VEHICLE_DEACTIVATE_RADIUS;
    for (const [key, item] of this.activeVehicles) {
      const dx = item.x - position.x;
      const dz = item.z - position.z;
      if (dx * dx + dz * dz > vDeactSq) {
        item.handle.dispose();
        this.activeVehicles.delete(key);
      }
    }
    if (this.activeVehicles.size < MAX_ACTIVE_VEHICLES && this.vehHalfExtents.length > 0) {
      const vActSq = VEHICLE_ACTIVATE_RADIUS * VEHICLE_ACTIVATE_RADIUS;
      for (const tile of this.parkedTiles.values()) {
        for (const cell of tile.cells) {
          if (cell.count === 0) continue;
          if (
            Math.abs(cell.centerX - position.x) > cellHalf + VEHICLE_ACTIVATE_RADIUS ||
            Math.abs(cell.centerZ - position.z) > cellHalf + VEHICLE_ACTIVATE_RADIUS
          ) {
            continue;
          }
          const end = cell.offset + cell.count;
          for (let i = cell.offset; i < end; i += 1) {
            if (this.activeVehicles.size >= MAX_ACTIVE_VEHICLES) return;
            const kind = tile.kind[i] ?? 0;
            const he = this.vehHalfExtents[kind];
            if (!he) continue;
            const p3 = i * 3;
            const x = tile.pos[p3] ?? 0;
            const y = tile.pos[p3 + 1] ?? 0;
            const z = tile.pos[p3 + 2] ?? 0;
            const dx = x - position.x;
            const dz = z - position.z;
            if (dx * dx + dz * dz > vActSq) continue;
            const key = `${tile.id}:${i}`;
            if (this.activeVehicles.has(key)) continue;
            this.scratchCenter.x = x;
            this.scratchCenter.y = y + he.y;
            this.scratchCenter.z = z;
            const handle = this.physics.registerStaticCuboidCollider(
              `env_veh:${key}`,
              this.scratchCenter,
              he,
              tile.yaw[i] ?? 0,
              { surfaceTag: 'prop' },
            );
            this.activeVehicles.set(key, { key, tileId: tile.id, x, z, handle });
          }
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
    for (const item of this.activeProps.values()) {
      item.handle.dispose();
    }
    this.activeProps.clear();
    this.propTiles.clear();
    for (const item of this.activeVehicles.values()) {
      item.handle.dispose();
    }
    this.activeVehicles.clear();
    this.parkedTiles.clear();
  }
}
