import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { ColliderChunkHandle, IPhysicsWorld } from '../physics/contracts';
import type { DistrictChunkDescriptor } from './manifest';

const identity = new THREE.Matrix4();

export interface TrimeshData {
  readonly vertices: Float32Array;
  readonly indices: Uint32Array;
}

export interface LoadedChunk {
  readonly id: string;
  readonly descriptor: DistrictChunkDescriptor;
  readonly visualRoot: THREE.Group;
  readonly colliderHandle: ColliderChunkHandle;
  dispose(): void;
}

/**
 * Optional hook invoked when a visual `.glb` finishes loading (e.g., to bind
 * Blender material slots to `wash.frag` via `render/materialBinder.ts`) without
 * coupling `world/` directly to `render/`.
 */
export type VisualChunkBinder = (
  visualRoot: THREE.Group,
  descriptor: DistrictChunkDescriptor,
) => void;

export interface ChunkLoaderOptions {
  readonly dracoDecoderPath?: string;
}

function disposeObject3D(root: THREE.Object3D): void {
  root.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) {
      return;
    }
    node.geometry.dispose();
    const material = node.material;
    if (Array.isArray(material)) {
      for (const mat of material) {
        mat.dispose();
      }
    } else if (material) {
      material.dispose();
    }
  });
}

/**
 * Extracts all triangle meshes from a collider `.glb` scene graph into a single
 * world-space `(vertices, indices)` buffer pair suitable for Rapier trimesh colliders.
 */
export function extractMergedTrimesh(root: THREE.Object3D): TrimeshData {
  root.updateMatrixWorld(true);

  const meshes: THREE.Mesh[] = [];
  let totalVertices = 0;
  let totalIndices = 0;

  root.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) {
      return;
    }
    const posAttr = node.geometry.getAttribute('position');
    if (!posAttr || posAttr.count === 0) {
      return;
    }
    meshes.push(node);
    totalVertices += posAttr.count;
    const indexAttr = node.geometry.getIndex();
    totalIndices += indexAttr ? indexAttr.count : posAttr.count;
  });

  // Generated tiles already use world metres. Reuse packed buffers when possible.
  const onlyMesh = meshes[0];
  if (meshes.length === 1 && onlyMesh && onlyMesh.matrixWorld.equals(identity)) {
    const positions = onlyMesh.geometry.getAttribute('position');
    const index = onlyMesh.geometry.getIndex();
    if (positions instanceof THREE.BufferAttribute && positions.itemSize === 3 &&
        positions.array instanceof Float32Array && index) {
      return {
        vertices: positions.array,
        indices: index.array instanceof Uint32Array ? index.array : Uint32Array.from(index.array),
      };
    }
  }

  const vertices = new Float32Array(totalVertices * 3);
  const indices = new Uint32Array(totalIndices);
  const scratchVertex = new THREE.Vector3();

  let vertexOffset = 0;
  let indexOffset = 0;

  for (const mesh of meshes) {
    const geometry = mesh.geometry;
    const posAttr = geometry.getAttribute('position');
    if (!posAttr) {
      continue;
    }

    const matrix = mesh.matrixWorld;
    const count = posAttr.count;
    for (let i = 0; i < count; i += 1) {
      scratchVertex.set(posAttr.getX(i), posAttr.getY(i), posAttr.getZ(i));
      scratchVertex.applyMatrix4(matrix);
      const outIdx = (vertexOffset + i) * 3;
      vertices[outIdx] = scratchVertex.x;
      vertices[outIdx + 1] = scratchVertex.y;
      vertices[outIdx + 2] = scratchVertex.z;
    }

    const indexAttr = geometry.getIndex();
    if (indexAttr) {
      const idxCount = indexAttr.count;
      for (let i = 0; i < idxCount; i += 1) {
        indices[indexOffset + i] = indexAttr.getX(i) + vertexOffset;
      }
      indexOffset += idxCount;
    } else {
      for (let i = 0; i < count; i += 1) {
        indices[indexOffset + i] = vertexOffset + i;
      }
      indexOffset += count;
    }

    vertexOffset += count;
  }

  return { vertices, indices };
}

/**
 * Loads paired Draco-compressed district `.glb` chunks (`visual` for Three.js,
 * `collider` for Rapier) and owns their lifecycle.
 */
export class ChunkLoader {
  private disposed = false;
  private readonly gltfLoader: GLTFLoader;
  private readonly dracoLoader: DRACOLoader;
  private readonly loadedChunks = new Map<string, LoadedChunk>();

  public constructor(options: ChunkLoaderOptions = {}) {
    this.dracoLoader = new DRACOLoader();
    this.dracoLoader.setDecoderPath(options.dracoDecoderPath ?? '/draco/');
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(this.dracoLoader);
  }

  public async loadChunk(
    descriptor: DistrictChunkDescriptor,
    physics: IPhysicsWorld,
    onVisualLoaded?: VisualChunkBinder,
  ): Promise<LoadedChunk> {
    const existing = this.loadedChunks.get(descriptor.id);
    if (existing) {
      return existing;
    }

    const [visual, collider] = await Promise.allSettled([
      this.gltfLoader.loadAsync(descriptor.visualUrl),
      this.gltfLoader.loadAsync(descriptor.colliderUrl),
    ]);
    if (visual.status === 'rejected' || collider.status === 'rejected' || this.disposed) {
      if (visual.status === 'fulfilled') disposeObject3D(visual.value.scene);
      if (collider.status === 'fulfilled') disposeObject3D(collider.value.scene);
      if (visual.status === 'rejected') throw visual.reason;
      if (collider.status === 'rejected') throw collider.reason;
      throw new Error('Chunk loader disposed');
    }

    const visualRoot = visual.value.scene;
    const colliderRoot = collider.value.scene;
    const handles: ColliderChunkHandle[] = [];
    try {
      visualRoot.name = `chunk_visual_${descriptor.id}`;
      onVisualLoaded?.(visualRoot, descriptor);
      colliderRoot.updateMatrixWorld(true);
      colliderRoot.traverse(node => {
        if (!(node instanceof THREE.Mesh)) return;
        const terrain = node.name.toLowerCase().includes('terrain');
        const mesh = extractMergedTrimesh(node);
        handles.push(physics.registerColliderChunk(
          `${descriptor.id}:${handles.length}`, mesh.vertices, mesh.indices,
          { surfaceTag: terrain ? 'terrain' : descriptor.surfaceTag ?? 'building' },
        ));
      });
      if (!handles.length) throw new Error(`Empty collider: ${descriptor.id}`);
    } catch (error) {
      for (const handle of handles) handle.dispose();
      disposeObject3D(visualRoot);
      throw error;
    } finally {
      disposeObject3D(colliderRoot);
    }
    const colliderHandle: ColliderChunkHandle = {
      chunkId: descriptor.id,
      dispose() {
        for (const handle of handles.splice(0)) handle.dispose();
      },
    };

    let disposed = false;
    const chunk: LoadedChunk = {
      id: descriptor.id,
      descriptor,
      visualRoot,
      colliderHandle,
      dispose: () => {
        if (disposed) {
          return;
        }
        disposed = true;
        this.loadedChunks.delete(descriptor.id);
        visualRoot.removeFromParent();
        colliderHandle.dispose();
        disposeObject3D(visualRoot);
      },
    };

    this.loadedChunks.set(descriptor.id, chunk);
    return chunk;
  }

  public getLoadedChunk(chunkId: string): LoadedChunk | undefined {
    return this.loadedChunks.get(chunkId);
  }

  public unloadChunk(chunkId: string): void {
    const chunk = this.loadedChunks.get(chunkId);
    if (chunk) {
      chunk.dispose();
    }
  }

  public dispose(): void {
    this.disposed = true;
    for (const chunk of Array.from(this.loadedChunks.values())) {
      chunk.dispose();
    }
    this.loadedChunks.clear();
    this.dracoLoader.dispose();
  }
}
