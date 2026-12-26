import type { SurfaceTag, Vec3 } from '../physics/contracts';

export interface ChunkBounds {
  readonly min: Vec3;
  readonly max: Vec3;
}

/**
 * District chunk entry following AGENTS.md Blender-to-Shader naming:
 * `kyiv_<district>_visual.glb` and `kyiv_<district>_collider.glb`.
 */
export interface DistrictChunkDescriptor {
  readonly id: string;
  readonly name: string;
  readonly visualUrl: string;
  readonly colliderUrl: string;
  readonly bounds: ChunkBounds;
  readonly surfaceTag?: SurfaceTag;
}

export interface WorldManifest {
  readonly version: number;
  readonly dracoDecoderPath: string;
  readonly spawnPoint: Vec3;
  readonly chunks: readonly DistrictChunkDescriptor[];
}

const VALID_SURFACE_TAGS: ReadonlySet<string> = new Set<SurfaceTag>([
  'building',
  'terrain',
  'bridge',
  'prop',
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isVec3(value: unknown): value is Vec3 {
  return (
    isRecord(value) &&
    typeof value['x'] === 'number' &&
    typeof value['y'] === 'number' &&
    typeof value['z'] === 'number'
  );
}

function isChunkBounds(value: unknown): value is ChunkBounds {
  return isRecord(value) && isVec3(value['min']) && isVec3(value['max']);
}

function isDistrictChunkDescriptor(value: unknown): value is DistrictChunkDescriptor {
  if (!isRecord(value)) {
    return false;
  }
  const tag = value['surfaceTag'];
  const validTag = tag === undefined || (typeof tag === 'string' && VALID_SURFACE_TAGS.has(tag));
  return (
    typeof value['id'] === 'string' &&
    typeof value['name'] === 'string' &&
    typeof value['visualUrl'] === 'string' &&
    typeof value['colliderUrl'] === 'string' &&
    isChunkBounds(value['bounds']) &&
    validTag
  );
}

export function isWorldManifest(value: unknown): value is WorldManifest {
  if (!isRecord(value)) {
    return false;
  }
  const chunks = value['chunks'];
  return (
    typeof value['version'] === 'number' &&
    typeof value['dracoDecoderPath'] === 'string' &&
    isVec3(value['spawnPoint']) &&
    Array.isArray(chunks) &&
    chunks.every(isDistrictChunkDescriptor)
  );
}

export async function fetchWorldManifest(
  url = '/world/manifest.json',
): Promise<WorldManifest> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`[WorldManifest] Failed to fetch "${url}": HTTP ${response.status}`);
  }
  const json: unknown = await response.json();
  if (!isWorldManifest(json)) {
    throw new Error(`[WorldManifest] Invalid manifest schema at "${url}".`);
  }
  return json;
}
