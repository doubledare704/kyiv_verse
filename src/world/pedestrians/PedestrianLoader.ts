import type * as THREE from 'three';
import { Mesh } from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { PedestrianJoints } from './walkCycle.ts';

interface PedestrianCatalog {
  readonly models: readonly {
    readonly id: string;
    readonly joints: PedestrianJoints;
    readonly lod0: { readonly url: string };
    readonly lod1: { readonly url: string };
  }[];
}

/** One person: near and far meshes, and the joints their walk is solved from. */
export interface PedestrianBody {
  readonly id: string;
  readonly joints: PedestrianJoints;
  readonly lods: readonly THREE.BufferGeometry[];
}

/** The caller owns the returned geometries. */
export async function loadPedestrianBodies(
  catalogUrl: string,
  dracoDecoderPath = '/draco/',
): Promise<PedestrianBody[]> {
  const response = await fetch(catalogUrl);
  if (!response.ok) {
    throw new Error(`Failed to fetch pedestrian catalog: ${response.status}`);
  }
  const catalog = (await response.json()) as PedestrianCatalog;
  const draco = new DRACOLoader().setDecoderPath(dracoDecoderPath);
  const gltf = new GLTFLoader().setDRACOLoader(draco);

  const loadMesh = async (url: string): Promise<THREE.BufferGeometry> => {
    const { scene } = await gltf.loadAsync(url);
    const mesh = scene.getObjectByProperty('isMesh', true);
    if (!(mesh instanceof Mesh) || !mesh.geometry.getAttribute('_skin') || !mesh.geometry.getAttribute('color')) {
      throw new Error(`Pedestrian GLB lacks a skinned, coloured mesh: ${url}`);
    }
    return mesh.geometry as THREE.BufferGeometry;
  };

  try {
    return await Promise.all(
      catalog.models.map(async ({ id, joints, lod0, lod1 }) => ({
        id,
        joints,
        lods: await Promise.all([loadMesh(lod0.url), loadMesh(lod1.url)]),
      })),
    );
  } finally {
    draco.dispose();
  }
}
