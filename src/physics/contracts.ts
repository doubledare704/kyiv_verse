export type SurfaceTag = 'building' | 'terrain' | 'bridge' | 'prop';

export interface Vec3 {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export interface MutableVec3 {
  x: number;
  y: number;
  z: number;
}

export interface RaycastHit {
  readonly point: Vec3;
  readonly normal: Vec3;
  readonly distance: number;
  readonly surfaceTag: SurfaceTag;
}

export interface MutableRaycastHit {
  readonly point: MutableVec3;
  readonly normal: MutableVec3;
  distance: number;
  surfaceTag: SurfaceTag;
}

export interface AnchorCandidate {
  readonly point: Vec3;
  readonly normal: Vec3;
  readonly distance: number;
  readonly score: number;
}

export interface MutableAnchorCandidate {
  readonly point: MutableVec3;
  readonly normal: MutableVec3;
  distance: number;
  score: number;
}

export interface ColliderChunkOptions {
  readonly surfaceTag?: SurfaceTag;
  readonly friction?: number;
  readonly restitution?: number;
}

export interface ColliderChunkHandle {
  readonly chunkId: string;
  dispose(): void;
}

export interface KinematicColliderHandle extends ColliderChunkHandle {
  setPose(x: number, y: number, z: number, yaw: number): void;
}

export interface IPhysicsWorld {
  init(): Promise<void>;
  step(fixedDt: number): void;

  /** Register static trimesh colliders extracted from a collider .glb */
  registerColliderChunk(
    chunkId: string,
    vertices: Float32Array,
    indices: Uint32Array,
    options?: ColliderChunkOptions,
  ): ColliderChunkHandle;

  /** Register a lightweight static cylinder collider (e.g., nearby mature tree trunks, poles). */
  registerStaticCylinderCollider(
    id: string,
    center: Vec3,
    halfHeight: number,
    radius: number,
    options?: ColliderChunkOptions,
  ): ColliderChunkHandle;

  /** Register a lightweight static oriented cuboid collider (e.g., nearby parked vehicles). */
  registerStaticCuboidCollider(
    id: string,
    center: Vec3,
    halfExtents: Vec3,
    yaw: number,
    options?: ColliderChunkOptions,
  ): ColliderChunkHandle;

  /** Register a kinematic position-based cuboid collider (e.g., nearby moving traffic). */
  registerKinematicCuboidCollider(
    id: string,
    center: Vec3,
    halfExtents: Vec3,
    yaw: number,
    options?: ColliderChunkOptions,
  ): KinematicColliderHandle;

  /** General-purpose raycast for ground, wall-run, and camera occlusion */
  raycast(origin: Vec3, direction: Vec3, maxDistance: number): RaycastHit | null;

  /** Zero-allocation raycast writing into a caller-owned MutableRaycastHit */
  raycastInto(
    origin: Vec3,
    direction: Vec3,
    maxDistance: number,
    out: MutableRaycastHit,
  ): boolean;

  /** Conical/fan search for valid web-swinging attachment points ahead of the player */
  findSwingAnchor(origin: Vec3, forward: Vec3, maxDistance: number): AnchorCandidate | null;

  /** Zero-allocation swing anchor search writing into a caller-owned MutableAnchorCandidate */
  findSwingAnchorInto(
    origin: Vec3,
    forward: Vec3,
    maxDistance: number,
    out: MutableAnchorCandidate,
  ): boolean;

  /** Release underlying physics resources */
  dispose(): void;
}
