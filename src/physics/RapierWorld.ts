import RAPIER from '@dimforge/rapier3d-compat';
import type {
  AnchorCandidate,
  ColliderChunkHandle,
  ColliderChunkOptions,
  IPhysicsWorld,
  KinematicColliderHandle,
  MutableAnchorCandidate,
  MutableRaycastHit,
  MutableVec3,
  RaycastHit,
  SurfaceTag,
  Vec3,
} from './contracts';

interface FanRaySample {
  readonly rightWeight: number;
  readonly upWeight: number;
  readonly forwardWeight: number;
}

export interface RapierWorldConfig {
  readonly gravity?: Vec3;
  readonly minAnchorDistance?: number;
  readonly minAnchorHeightAbovePlayer?: number;
}

const DEFAULT_GRAVITY: Vec3 = { x: 0, y: -9.81, z: 0 };
const DEFAULT_MIN_ANCHOR_DISTANCE = 4;
const DEFAULT_MIN_ANCHOR_HEIGHT = 2.5;

const PITCH_DEGREES: readonly number[] = [12, 24, 38, 52];
const YAW_DEGREES: readonly number[] = [-36, -18, 0, 18, 36];

/** Precomputed local-space unit ray directions for conical swing-anchor search. */
const SWING_FAN_SAMPLES: readonly FanRaySample[] = (() => {
  const samples: FanRaySample[] = [];
  const degToRad = Math.PI / 180;
  for (const pitchDeg of PITCH_DEGREES) {
    const pitch = pitchDeg * degToRad;
    const cosPitch = Math.cos(pitch);
    const sinPitch = Math.sin(pitch);
    for (const yawDeg of YAW_DEGREES) {
      const yaw = yawDeg * degToRad;
      const sinYaw = Math.sin(yaw);
      const cosYaw = Math.cos(yaw);
      samples.push({
        rightWeight: cosPitch * sinYaw,
        upWeight: sinPitch,
        forwardWeight: cosPitch * cosYaw,
      });
    }
  }
  return samples;
})();

let rapierInitPromise: Promise<void> | null = null;

function ensureRapierInitialized(): Promise<void> {
  if (!rapierInitPromise) {
    rapierInitPromise = RAPIER.init();
  }
  return rapierInitPromise;
}

function surfaceAnchorWeight(tag: SurfaceTag): number {
  switch (tag) {
    case 'building':
      return 1.0;
    case 'bridge':
      return 0.9;
    case 'prop':
      return 0.45;
    case 'terrain':
      return 0;
  }
}

export class RapierWorld implements IPhysicsWorld {
  private readonly gravity: Vec3;
  private readonly minAnchorDistance: number;
  private readonly minAnchorHeightAbovePlayer: number;

  private world: RAPIER.World | null = null;
  private scratchRay: RAPIER.Ray | null = null;

  private readonly chunkColliders = new Map<string, RAPIER.Collider>();
  private readonly colliderSurfaceTags = new Map<number, SurfaceTag>();

  // Scratch structs reused across hot-path raycast and anchor queries (zero per-frame allocs).
  private readonly scratchHit: MutableRaycastHit = {
    point: { x: 0, y: 0, z: 0 },
    normal: { x: 0, y: 1, z: 0 },
    distance: 0,
    surfaceTag: 'building',
  };
  private readonly scratchAnchor: MutableAnchorCandidate = {
    point: { x: 0, y: 0, z: 0 },
    normal: { x: 0, y: 1, z: 0 },
    distance: 0,
    score: -Infinity,
  };
  private readonly scratchForward: MutableVec3 = { x: 0, y: 0, z: -1 };
  private readonly scratchRight: MutableVec3 = { x: 1, y: 0, z: 0 };
  private readonly scratchUp: MutableVec3 = { x: 0, y: 1, z: 0 };
  private readonly scratchRayDir: MutableVec3 = { x: 0, y: 0, z: -1 };

  public constructor(config: RapierWorldConfig = {}) {
    this.gravity = config.gravity ?? DEFAULT_GRAVITY;
    this.minAnchorDistance = config.minAnchorDistance ?? DEFAULT_MIN_ANCHOR_DISTANCE;
    this.minAnchorHeightAbovePlayer =
      config.minAnchorHeightAbovePlayer ?? DEFAULT_MIN_ANCHOR_HEIGHT;
  }

  public async init(): Promise<void> {
    if (this.world !== null) {
      return;
    }
    await ensureRapierInitialized();
    this.world = new RAPIER.World({
      x: this.gravity.x,
      y: this.gravity.y,
      z: this.gravity.z,
    });
    this.scratchRay = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: -1 });
  }

  public step(fixedDt: number): void {
    const world = this.world;
    if (!world) {
      return;
    }
    world.timestep = fixedDt;
    world.step();
  }

  public registerColliderChunk(
    chunkId: string,
    vertices: Float32Array,
    indices: Uint32Array,
    options?: ColliderChunkOptions,
  ): ColliderChunkHandle {
    const world = this.requireWorld();

    if (vertices.length < 9 || indices.length < 3) {
      throw new Error(
        `[RapierWorld] Collider chunk "${chunkId}" has insufficient geometry (vertices=${vertices.length}, indices=${indices.length}).`,
      );
    }

    const existing = this.chunkColliders.get(chunkId);
    if (existing) {
      this.colliderSurfaceTags.delete(existing.handle);
      world.removeCollider(existing, false);
      this.chunkColliders.delete(chunkId);
    }

    const desc = RAPIER.ColliderDesc.trimesh(vertices, indices);
    if (options?.friction !== undefined) {
      desc.setFriction(options.friction);
    }
    if (options?.restitution !== undefined) {
      desc.setRestitution(options.restitution);
    }

    const collider = world.createCollider(desc);
    const surfaceTag: SurfaceTag = options?.surfaceTag ?? 'building';
    this.chunkColliders.set(chunkId, collider);
    this.colliderSurfaceTags.set(collider.handle, surfaceTag);

    let disposed = false;
    return {
      chunkId,
      dispose: () => {
        if (disposed) {
          return;
        }
        disposed = true;
        if (this.chunkColliders.get(chunkId) === collider) {
          this.chunkColliders.delete(chunkId);
        }
        this.colliderSurfaceTags.delete(collider.handle);
        if (this.world !== null) {
          this.world.removeCollider(collider, false);
        }
      },
    };
  }

  public registerStaticCylinderCollider(
    id: string,
    center: Vec3,
    halfHeight: number,
    radius: number,
    options?: ColliderChunkOptions,
  ): ColliderChunkHandle {
    const world = this.requireWorld();
    const existing = this.chunkColliders.get(id);
    if (existing) {
      this.colliderSurfaceTags.delete(existing.handle);
      world.removeCollider(existing, false);
      this.chunkColliders.delete(id);
    }

    const desc = RAPIER.ColliderDesc.cylinder(Math.max(0.2, halfHeight), Math.max(0.1, radius))
      .setTranslation(center.x, center.y, center.z);
    if (options?.friction !== undefined) {
      desc.setFriction(options.friction);
    }
    if (options?.restitution !== undefined) {
      desc.setRestitution(options.restitution);
    }

    const collider = world.createCollider(desc);
    const surfaceTag: SurfaceTag = options?.surfaceTag ?? 'prop';
    this.chunkColliders.set(id, collider);
    this.colliderSurfaceTags.set(collider.handle, surfaceTag);

    let disposed = false;
    return {
      chunkId: id,
      dispose: () => {
        if (disposed) {
          return;
        }
        disposed = true;
        if (this.chunkColliders.get(id) === collider) {
          this.chunkColliders.delete(id);
        }
        this.colliderSurfaceTags.delete(collider.handle);
        if (this.world !== null) {
          this.world.removeCollider(collider, false);
        }
      },
    };
  }

  public registerStaticCuboidCollider(
    id: string,
    center: Vec3,
    halfExtents: Vec3,
    yaw: number,
    options?: ColliderChunkOptions,
  ): ColliderChunkHandle {
    const world = this.requireWorld();
    const existing = this.chunkColliders.get(id);
    if (existing) {
      this.colliderSurfaceTags.delete(existing.handle);
      world.removeCollider(existing, false);
      this.chunkColliders.delete(id);
    }

    const halfYaw = yaw * 0.5;
    const desc = RAPIER.ColliderDesc.cuboid(
      Math.max(0.2, halfExtents.x),
      Math.max(0.2, halfExtents.y),
      Math.max(0.2, halfExtents.z),
    )
      .setTranslation(center.x, center.y, center.z)
      .setRotation({ x: 0, y: Math.sin(halfYaw), z: 0, w: Math.cos(halfYaw) });
    if (options?.friction !== undefined) {
      desc.setFriction(options.friction);
    }
    if (options?.restitution !== undefined) {
      desc.setRestitution(options.restitution);
    }

    const collider = world.createCollider(desc);
    const surfaceTag: SurfaceTag = options?.surfaceTag ?? 'prop';
    this.chunkColliders.set(id, collider);
    this.colliderSurfaceTags.set(collider.handle, surfaceTag);

    let disposed = false;
    return {
      chunkId: id,
      dispose: () => {
        if (disposed) {
          return;
        }
        disposed = true;
        if (this.chunkColliders.get(id) === collider) {
          this.chunkColliders.delete(id);
        }
        this.colliderSurfaceTags.delete(collider.handle);
        if (this.world !== null) {
          this.world.removeCollider(collider, false);
        }
      },
    };
  }

  public registerKinematicCuboidCollider(
    id: string,
    center: Vec3,
    halfExtents: Vec3,
    yaw: number,
    options?: ColliderChunkOptions,
  ): KinematicColliderHandle {
    const world = this.requireWorld();
    const existing = this.chunkColliders.get(id);
    if (existing) {
      this.colliderSurfaceTags.delete(existing.handle);
      world.removeCollider(existing, false);
      this.chunkColliders.delete(id);
    }

    const halfYaw = yaw * 0.5;
    const bodyDesc = RAPIER.RigidBodyDesc.kinematicPositionBased()
      .setTranslation(center.x, center.y, center.z)
      .setRotation({ x: 0, y: Math.sin(halfYaw), z: 0, w: Math.cos(halfYaw) });
    const body = world.createRigidBody(bodyDesc);

    const desc = RAPIER.ColliderDesc.cuboid(
      Math.max(0.2, halfExtents.x),
      Math.max(0.2, halfExtents.y),
      Math.max(0.2, halfExtents.z),
    );
    if (options?.friction !== undefined) {
      desc.setFriction(options.friction);
    }
    if (options?.restitution !== undefined) {
      desc.setRestitution(options.restitution);
    }
    const collider = world.createCollider(desc, body);
    const surfaceTag: SurfaceTag = options?.surfaceTag ?? 'prop';
    this.chunkColliders.set(id, collider);
    this.colliderSurfaceTags.set(collider.handle, surfaceTag);

    let disposed = false;
    return {
      chunkId: id,
      setPose: (x: number, y: number, z: number, nextYaw: number) => {
        if (disposed || this.world === null) return;
        const hy = nextYaw * 0.5;
        body.setNextKinematicTranslation({ x, y, z });
        body.setNextKinematicRotation({ x: 0, y: Math.sin(hy), z: 0, w: Math.cos(hy) });
      },
      dispose: () => {
        if (disposed) return;
        disposed = true;
        if (this.chunkColliders.get(id) === collider) {
          this.chunkColliders.delete(id);
        }
        this.colliderSurfaceTags.delete(collider.handle);
        if (this.world !== null) {
          this.world.removeRigidBody(body);
        }
      },
    };
  }

  public raycastInto(
    origin: Vec3,
    direction: Vec3,
    maxDistance: number,
    out: MutableRaycastHit,
  ): boolean {
    const world = this.world;
    const ray = this.scratchRay;
    if (!world || !ray || maxDistance <= 0) {
      return false;
    }

    const lenSq =
      direction.x * direction.x + direction.y * direction.y + direction.z * direction.z;
    if (lenSq < 1e-12) {
      return false;
    }
    const invLen = 1 / Math.sqrt(lenSq);
    const dx = direction.x * invLen;
    const dy = direction.y * invLen;
    const dz = direction.z * invLen;

    ray.origin.x = origin.x;
    ray.origin.y = origin.y;
    ray.origin.z = origin.z;
    ray.dir.x = dx;
    ray.dir.y = dy;
    ray.dir.z = dz;

    let hit = world.castRayAndGetNormal(ray, maxDistance, true);
    // A car that drives into the ray origin answers with distance zero and no normal. The street
    // behind that answer still has to be found, or the player falls through it.
    if (hit?.timeOfImpact === 0) {
      hit = world.castRayAndGetNormal(ray, maxDistance, true, undefined, undefined, hit.collider);
    }
    if (!hit) {
      return false;
    }

    const toi = hit.timeOfImpact;
    out.point.x = origin.x + dx * toi;
    out.point.y = origin.y + dy * toi;
    out.point.z = origin.z + dz * toi;
    out.normal.x = hit.normal.x;
    out.normal.y = hit.normal.y;
    out.normal.z = hit.normal.z;
    out.distance = toi;
    out.surfaceTag = this.colliderSurfaceTags.get(hit.collider.handle) ?? 'building';
    return true;
  }

  public raycast(origin: Vec3, direction: Vec3, maxDistance: number): RaycastHit | null {
    if (!this.raycastInto(origin, direction, maxDistance, this.scratchHit)) {
      return null;
    }
    return {
      point: {
        x: this.scratchHit.point.x,
        y: this.scratchHit.point.y,
        z: this.scratchHit.point.z,
      },
      normal: {
        x: this.scratchHit.normal.x,
        y: this.scratchHit.normal.y,
        z: this.scratchHit.normal.z,
      },
      distance: this.scratchHit.distance,
      surfaceTag: this.scratchHit.surfaceTag,
    };
  }

  public findSwingAnchorInto(
    origin: Vec3,
    forward: Vec3,
    maxDistance: number,
    out: MutableAnchorCandidate,
  ): boolean {
    if (!this.world || maxDistance <= this.minAnchorDistance) {
      return false;
    }

    // Project forward onto XZ plane so the fan pitch is always relative to the horizon.
    const horizLenSq = forward.x * forward.x + forward.z * forward.z;
    if (horizLenSq > 1e-8) {
      const invHoriz = 1 / Math.sqrt(horizLenSq);
      this.scratchForward.x = forward.x * invHoriz;
      this.scratchForward.y = 0;
      this.scratchForward.z = forward.z * invHoriz;
    } else {
      this.scratchForward.x = 0;
      this.scratchForward.y = 0;
      this.scratchForward.z = -1;
    }

    // right = normalize(forward x worldUp(0,1,0)) = (-fz, 0, fx)
    this.scratchRight.x = -this.scratchForward.z;
    this.scratchRight.y = 0;
    this.scratchRight.z = this.scratchForward.x;
    this.scratchUp.x = 0;
    this.scratchUp.y = 1;
    this.scratchUp.z = 0;

    let bestScore = -Infinity;
    let found = false;

    const invMaxDist = 1 / maxDistance;

    for (const sample of SWING_FAN_SAMPLES) {
      this.scratchRayDir.x =
        this.scratchRight.x * sample.rightWeight +
        this.scratchUp.x * sample.upWeight +
        this.scratchForward.x * sample.forwardWeight;
      this.scratchRayDir.y =
        this.scratchRight.y * sample.rightWeight +
        this.scratchUp.y * sample.upWeight +
        this.scratchForward.y * sample.forwardWeight;
      this.scratchRayDir.z =
        this.scratchRight.z * sample.rightWeight +
        this.scratchUp.z * sample.upWeight +
        this.scratchForward.z * sample.forwardWeight;

      if (!this.raycastInto(origin, this.scratchRayDir, maxDistance, this.scratchHit)) {
        continue;
      }

      const tagWeight = surfaceAnchorWeight(this.scratchHit.surfaceTag);
      if (tagWeight <= 0) {
        continue;
      }

      const dist = this.scratchHit.distance;
      const heightGain = this.scratchHit.point.y - origin.y;
      if (dist < this.minAnchorDistance || heightGain < this.minAnchorHeightAbovePlayer) {
        continue;
      }

      // Score favors forward-aligned, elevated anchors near the mid-range sweet spot.
      const distNorm = dist * invMaxDist;
      const sweetSpot = 1 - Math.abs(distNorm - 0.55) / 0.55;
      const elevationScore = Math.min(1, heightGain * invMaxDist * 2);
      const alignmentScore = sample.forwardWeight;
      const score =
        (alignmentScore * 0.45 + sweetSpot * 0.35 + elevationScore * 0.2) * tagWeight;

      if (score > bestScore) {
        bestScore = score;
        found = true;
        out.point.x = this.scratchHit.point.x;
        out.point.y = this.scratchHit.point.y;
        out.point.z = this.scratchHit.point.z;
        out.normal.x = this.scratchHit.normal.x;
        out.normal.y = this.scratchHit.normal.y;
        out.normal.z = this.scratchHit.normal.z;
        out.distance = dist;
        out.score = score;
      }
    }

    return found;
  }

  public findSwingAnchor(
    origin: Vec3,
    forward: Vec3,
    maxDistance: number,
  ): AnchorCandidate | null {
    if (!this.findSwingAnchorInto(origin, forward, maxDistance, this.scratchAnchor)) {
      return null;
    }
    return {
      point: {
        x: this.scratchAnchor.point.x,
        y: this.scratchAnchor.point.y,
        z: this.scratchAnchor.point.z,
      },
      normal: {
        x: this.scratchAnchor.normal.x,
        y: this.scratchAnchor.normal.y,
        z: this.scratchAnchor.normal.z,
      },
      distance: this.scratchAnchor.distance,
      score: this.scratchAnchor.score,
    };
  }

  public dispose(): void {
    this.chunkColliders.clear();
    this.colliderSurfaceTags.clear();
    this.scratchRay = null;
    if (this.world !== null) {
      this.world.free();
      this.world = null;
    }
  }

  private requireWorld(): RAPIER.World {
    if (this.world === null) {
      throw new Error('[RapierWorld] Call init() before using the physics world.');
    }
    return this.world;
  }
}
