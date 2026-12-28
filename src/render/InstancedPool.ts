import * as THREE from 'three';

export interface InstancedPool {
  readonly mesh: THREE.InstancedMesh;
  readonly meta: Float32Array;
  readonly metaAttr: THREE.InstancedBufferAttribute;
  readonly capacity: number;
  readonly matrixRange: { start: number; count: number };
  readonly metaRange: { start: number; count: number };
  count: number;
}

export function createPool(
  sourceGeometry: THREE.BufferGeometry,
  material: THREE.ShaderMaterial,
  capacity: number,
  name: string,
): InstancedPool {
  const geom = sourceGeometry.clone();
  const meta = new Float32Array(capacity * 4);
  const metaAttr = new THREE.InstancedBufferAttribute(meta, 4);
  metaAttr.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aInstMeta', metaAttr);

  const mesh = new THREE.InstancedMesh(geom, material, capacity);
  mesh.name = name;
  mesh.count = 0;
  mesh.frustumCulled = false; // We perform cell-level frustum culling ourselves.
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  return {
    mesh, meta, metaAttr, capacity, count: 0,
    matrixRange: { start: 0, count: 0 },
    metaRange: { start: 0, count: 0 },
  };
}

export function flushPool(pool: InstancedPool): void {
  const { mesh, metaAttr, count, matrixRange, metaRange } = pool;
  mesh.count = count;
  mesh.visible = count > 0;
  if (!count) return;

  markInstances(mesh.instanceMatrix, count, matrixRange);
  markInstances(metaAttr, count, metaRange);
}

// Three clears updateRanges after upload. Keep one reusable descriptor per attribute.
export function markInstances(
  attribute: THREE.InstancedBufferAttribute,
  count: number,
  range: { start: number; count: number },
): void {
  if (!count) return;
  range.count = count * attribute.itemSize;
  attribute.updateRanges[0] = range;
  attribute.needsUpdate = true;
}
