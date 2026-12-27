import type {
  IPhysicsWorld,
  KinematicColliderHandle,
  MutableVec3,
  Vec3,
} from './contracts.ts';
import type {
  TransitCatalog,
  VehicleCatalog,
} from '../world/environment/EnvironmentTypes.ts';
import type { PublicTransportSimulation } from '../world/traffic/PublicTransport.ts';
import type { TrafficSimulation } from '../world/traffic/TrafficSimulation.ts';

const ACTIVATE_RADIUS = 55;
const DEACTIVATE_RADIUS = 70;
const MAX_ACTIVE_COLLIDERS = 24;
const TRANSIT_ACTIVATE_RADIUS = 60;
const TRANSIT_DEACTIVATE_RADIUS = 75;
const MAX_ACTIVE_TRANSIT = 8;

interface ActiveVehicleCollider {
  readonly agentIdx: number;
  readonly halfY: number;
  readonly handle: KinematicColliderHandle;
}

/**
 * Maintains lightweight Rapier kinematic cuboid colliders ONLY for moving traffic
 * vehicles close to the player (0–55 m, hysteresis > 70 m, cap 24).
 */
export class VehicleColliders {
  private readonly physics: IPhysicsWorld;
  private readonly halfExtents: readonly Vec3[];
  private readonly active = new Map<number, ActiveVehicleCollider>();
  private readonly activeTransit = new Map<number, ActiveVehicleCollider>();
  private transitHalfExtents: readonly Vec3[] = [];
  private readonly scratchCenter: MutableVec3 = { x: 0, y: 0, z: 0 };

  public constructor(physics: IPhysicsWorld, catalog: VehicleCatalog) {
    this.physics = physics;
    this.halfExtents = catalog.vehicles.map((v) => ({
      x: v.width * 0.48,
      y: v.height * 0.48,
      z: v.length * 0.48,
    }));
  }

  public setTransitCatalog(catalog: TransitCatalog): void {
    this.transitHalfExtents = catalog.transit.map((t) => ({
      x: t.width * 0.48,
      y: t.height * 0.48,
      z: t.length * 0.48,
    }));
  }

  public get activeCount(): number {
    return this.active.size;
  }

  public get activeTransitCount(): number {
    return this.activeTransit.size;
  }

  public update(sim: TrafficSimulation, playerPos: Vec3): void {
    const agents = sim.getAgents();
    const deactSq = DEACTIVATE_RADIUS * DEACTIVATE_RADIUS;
    const actSq = ACTIVATE_RADIUS * ACTIVATE_RADIUS;

    // 1. Update active poses and remove despawned or out-of-range agents.
    for (const [idx, item] of this.active) {
      const a = agents[idx];
      if (!a || !a.active) {
        item.handle.dispose();
        this.active.delete(idx);
        continue;
      }
      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > deactSq) {
        item.handle.dispose();
        this.active.delete(idx);
        continue;
      }
      item.handle.setPose(a.currPos.x, a.currPos.y + item.halfY, a.currPos.z, a.currYaw);
    }

    if (this.active.size >= MAX_ACTIVE_COLLIDERS) return;

    // 2. Activate nearby moving vehicles up to cap.
    for (let i = 0; i < agents.length; i += 1) {
      if (this.active.size >= MAX_ACTIVE_COLLIDERS) return;
      if (this.active.has(i)) continue;
      const a = agents[i]!;
      if (!a.active) continue;
      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > actSq) continue;
      const he = this.halfExtents[a.kind];
      if (!he) continue;
      this.scratchCenter.x = a.currPos.x;
      this.scratchCenter.y = a.currPos.y + he.y;
      this.scratchCenter.z = a.currPos.z;
      const handle = this.physics.registerKinematicCuboidCollider(
        `traffic_veh:${i}`,
        this.scratchCenter,
        he,
        a.currYaw,
        { surfaceTag: 'prop' },
      );
      this.active.set(i, { agentIdx: i, halfY: he.y, handle });
    }
  }

  public updateTransit(sim: PublicTransportSimulation, playerPos: Vec3): void {
    if (this.transitHalfExtents.length === 0) return;
    const agents = sim.getAgents();
    const deactSq = TRANSIT_DEACTIVATE_RADIUS * TRANSIT_DEACTIVATE_RADIUS;
    const actSq = TRANSIT_ACTIVATE_RADIUS * TRANSIT_ACTIVATE_RADIUS;

    for (const [idx, item] of this.activeTransit) {
      const a = agents[idx];
      if (!a || !a.active) {
        item.handle.dispose();
        this.activeTransit.delete(idx);
        continue;
      }
      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > deactSq) {
        item.handle.dispose();
        this.activeTransit.delete(idx);
        continue;
      }
      item.handle.setPose(a.currPos.x, a.currPos.y + item.halfY, a.currPos.z, a.currYaw);
    }

    if (this.activeTransit.size >= MAX_ACTIVE_TRANSIT) return;
    for (let i = 0; i < agents.length; i += 1) {
      if (this.activeTransit.size >= MAX_ACTIVE_TRANSIT) return;
      if (this.activeTransit.has(i)) continue;
      const a = agents[i]!;
      if (!a.active) continue;
      const dx = a.currPos.x - playerPos.x;
      const dz = a.currPos.z - playerPos.z;
      if (dx * dx + dz * dz > actSq) continue;
      const he = this.transitHalfExtents[a.mode];
      if (!he) continue;
      this.scratchCenter.x = a.currPos.x;
      this.scratchCenter.y = a.currPos.y + he.y;
      this.scratchCenter.z = a.currPos.z;
      const handle = this.physics.registerKinematicCuboidCollider(
        `transit_veh:${i}`,
        this.scratchCenter,
        he,
        a.currYaw,
        { surfaceTag: 'prop' },
      );
      this.activeTransit.set(i, { agentIdx: i, halfY: he.y, handle });
    }
  }

  public dispose(): void {
    for (const item of this.active.values()) {
      item.handle.dispose();
    }
    this.active.clear();
    for (const item of this.activeTransit.values()) {
      item.handle.dispose();
    }
    this.activeTransit.clear();
  }
}
