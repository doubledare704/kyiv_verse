import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import {
  KVEG_MAGIC,
  KVEG_VERSION,
  type EnvironmentManifest,
  type ParsedVegetationTile,
  type VegetationCatalog,
  type VegetationCellSlice,
} from './EnvironmentTypes.ts';

const HEADER_BYTES = 32;
const CELL_ENTRY_BYTES = 24;
const TREE_RECORD_BYTES = 20;
const GROUND_RECORD_BYTES = 16;
const CLUSTER_RECORD_BYTES = 16;
const TWO_PI = Math.PI * 2;

export interface VegetationGeometrySet {
  readonly catalog: VegetationCatalog;
  /** Indexed as `[speciesIndex][variantIndex][lod]` */
  readonly treeGeometries: THREE.BufferGeometry[][][];
  /** Indexed as `[groundIndex]` */
  readonly groundGeometries: THREE.BufferGeometry[];
  dispose(): void;
}

/**
 * Pure binary parser for `KVEG` v1 per-tile vegetation buffers.
 * Kept free of Three.js/DOM so Node unit tests can validate files directly.
 */
export function parseVegetationBinary(id: string, buffer: ArrayBuffer): ParsedVegetationTile {
  const view = new DataView(buffer);
  if (buffer.byteLength < HEADER_BYTES) {
    throw new Error(`[KVEG] Tile "${id}" buffer too small (${buffer.byteLength} bytes).`);
  }

  const magic = view.getUint32(0, true);
  if (magic !== KVEG_MAGIC) {
    throw new Error(`[KVEG] Tile "${id}" bad magic 0x${magic.toString(16)}.`);
  }
  const version = view.getUint16(4, true);
  if (version !== KVEG_VERSION) {
    throw new Error(`[KVEG] Tile "${id}" unsupported version ${version}.`);
  }

  const cellGrid = view.getUint16(6, true);
  const originX = view.getInt32(8, true);
  const originZ = view.getInt32(12, true);
  const treeCount = view.getUint32(16, true);
  const groundCount = view.getUint32(20, true);
  const clusterCount = view.getUint32(24, true);

  const cellCount = cellGrid * cellGrid;
  const cellsBytes = cellCount * CELL_ENTRY_BYTES;
  const treeOffsetBytes = HEADER_BYTES + cellsBytes;
  const groundOffsetBytes = treeOffsetBytes + treeCount * TREE_RECORD_BYTES;
  const clusterOffsetBytes = groundOffsetBytes + groundCount * GROUND_RECORD_BYTES;
  const expectedBytes = clusterOffsetBytes + clusterCount * CLUSTER_RECORD_BYTES;

  if (buffer.byteLength < expectedBytes) {
    throw new Error(
      `[KVEG] Tile "${id}" truncated: got ${buffer.byteLength}, expected ${expectedBytes}.`,
    );
  }

  const cellSize = 2100 / Math.max(1, cellGrid);
  const cells: VegetationCellSlice[] = new Array(cellCount);
  let ptr = HEADER_BYTES;
  for (let i = 0; i < cellCount; i += 1) {
    const cx = i % cellGrid;
    const cz = Math.floor(i / cellGrid);
    cells[i] = {
      cellIndex: i,
      cx,
      cz,
      centerX: originX + (cx + 0.5) * cellSize,
      centerZ: originZ + (cz + 0.5) * cellSize,
      treeOffset: view.getUint32(ptr, true),
      treeCount: view.getUint32(ptr + 4, true),
      groundOffset: view.getUint32(ptr + 8, true),
      groundCount: view.getUint32(ptr + 12, true),
      clusterOffset: view.getUint32(ptr + 16, true),
      clusterCount: view.getUint32(ptr + 20, true),
    };
    ptr += CELL_ENTRY_BYTES;
  }

  const treePos = new Float32Array(treeCount * 3);
  const treeYaw = new Float32Array(treeCount);
  const treeScale = new Float32Array(treeCount);
  const treeSpecies = new Uint8Array(treeCount);
  const treeVariant = new Uint8Array(treeCount);
  const treeColorVar = new Uint8Array(treeCount);
  const treeWindPhase = new Uint8Array(treeCount);

  ptr = treeOffsetBytes;
  for (let i = 0; i < treeCount; i += 1) {
    const p3 = i * 3;
    treePos[p3] = view.getFloat32(ptr, true);
    treePos[p3 + 1] = view.getFloat32(ptr + 4, true);
    treePos[p3 + 2] = view.getFloat32(ptr + 8, true);
    treeYaw[i] = (view.getUint16(ptr + 12, true) / 65535) * TWO_PI;
    treeScale[i] = (view.getUint16(ptr + 14, true) / 65535) * 4.0;
    treeSpecies[i] = view.getUint8(ptr + 16);
    treeVariant[i] = view.getUint8(ptr + 17);
    treeColorVar[i] = view.getUint8(ptr + 18);
    treeWindPhase[i] = view.getUint8(ptr + 19);
    ptr += TREE_RECORD_BYTES;
  }

  const groundPos = new Float32Array(groundCount * 3);
  const groundKind = new Uint8Array(groundCount);
  const groundYaw = new Float32Array(groundCount);
  const groundScale = new Float32Array(groundCount);
  const groundColorVar = new Uint8Array(groundCount);

  ptr = groundOffsetBytes;
  for (let i = 0; i < groundCount; i += 1) {
    const p3 = i * 3;
    groundPos[p3] = view.getFloat32(ptr, true);
    groundPos[p3 + 1] = view.getFloat32(ptr + 4, true);
    groundPos[p3 + 2] = view.getFloat32(ptr + 8, true);
    groundKind[i] = view.getUint8(ptr + 12);
    groundYaw[i] = (view.getUint8(ptr + 13) / 255) * TWO_PI;
    groundScale[i] = 0.25 + (view.getUint8(ptr + 14) / 255) * 2.25;
    groundColorVar[i] = view.getUint8(ptr + 15);
    ptr += GROUND_RECORD_BYTES;
  }

  const clusterPos = new Float32Array(clusterCount * 3);
  const clusterRadius = new Float32Array(clusterCount);
  const clusterHeight = new Float32Array(clusterCount);
  const clusterType = new Uint8Array(clusterCount);
  const clusterColorVar = new Uint8Array(clusterCount);

  ptr = clusterOffsetBytes;
  for (let i = 0; i < clusterCount; i += 1) {
    const p3 = i * 3;
    clusterPos[p3] = view.getFloat32(ptr, true);
    clusterPos[p3 + 1] = view.getFloat32(ptr + 4, true);
    clusterPos[p3 + 2] = view.getFloat32(ptr + 8, true);
    clusterRadius[i] = 2.0 + (view.getUint8(ptr + 12) / 255) * 58.0;
    clusterHeight[i] = 2.0 + (view.getUint8(ptr + 13) / 255) * 38.0;
    clusterType[i] = view.getUint8(ptr + 14);
    clusterColorVar[i] = view.getUint8(ptr + 15);
    ptr += CLUSTER_RECORD_BYTES;
  }

  return {
    id,
    originX,
    originZ,
    cellGrid,
    cells,
    treeCount,
    treePos,
    treeYaw,
    treeScale,
    treeSpecies,
    treeVariant,
    treeColorVar,
    treeWindPhase,
    groundCount,
    groundPos,
    groundKind,
    groundYaw,
    groundScale,
    groundColorVar,
    clusterCount,
    clusterPos,
    clusterRadius,
    clusterHeight,
    clusterType,
    clusterColorVar,
  };
}

export async function fetchEnvironmentManifest(
  url = '/world/environment/manifest.json',
): Promise<EnvironmentManifest> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`[EnvironmentManifest] HTTP ${res.status} for "${url}"`);
  }
  return (await res.json()) as EnvironmentManifest;
}

export async function fetchVegetationTile(
  id: string,
  url: string,
): Promise<ParsedVegetationTile> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`[KVEG] HTTP ${res.status} for "${url}"`);
  }
  const buffer = await res.arrayBuffer();
  return parseVegetationBinary(id, buffer);
}

function extractFirstGeometry(scene: THREE.Object3D): THREE.BufferGeometry {
  let found: THREE.BufferGeometry | null = null;
  scene.traverse((node) => {
    if (found !== null || !(node instanceof THREE.Mesh)) return;
    found = node.geometry;
  });
  if (!found) {
    throw new Error('[VegetationLoader] GLB contained no mesh geometry.');
  }
  const geom: THREE.BufferGeometry = found;
  if (!geom.getAttribute('normal')) {
    geom.computeVertexNormals();
  }
  // Normalize vertex color to 3-component RGB if GLTFLoader provided RGBA.
  const col = geom.getAttribute('color');
  if (col && col.itemSize !== 3) {
    const rgb = new Float32Array(col.count * 3);
    for (let i = 0; i < col.count; i += 1) {
      rgb[i * 3] = col.getX(i);
      rgb[i * 3 + 1] = col.getY(i);
      rgb[i * 3 + 2] = col.getZ(i);
    }
    geom.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
  }
  if (!geom.getAttribute('_veg')) {
    // Fallback wind/flutter attribute if missing.
    const veg = new Float32Array(geom.getAttribute('position').count * 2);
    geom.setAttribute('_veg', new THREE.BufferAttribute(veg, 2));
  }
  // Dispose unused materials from the loaded GLB; VegetationRenderer uses shared ShaderMaterials.
  scene.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) return;
    const mat = node.material;
    if (Array.isArray(mat)) {
      for (const m of mat) m.dispose();
    } else if (mat) {
      mat.dispose();
    }
  });
  return geom;
}

export class VegetationLibraryLoader {
  private readonly dracoLoader: DRACOLoader;
  private readonly gltfLoader: GLTFLoader;

  public constructor(dracoDecoderPath = '/draco/') {
    this.dracoLoader = new DRACOLoader();
    this.dracoLoader.setDecoderPath(dracoDecoderPath);
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(this.dracoLoader);
  }

  public async loadLibrary(
    catalogUrl = '/environment/vegetation/catalog.json',
  ): Promise<VegetationGeometrySet> {
    const res = await fetch(catalogUrl);
    if (!res.ok) {
      throw new Error(`[VegetationLoader] HTTP ${res.status} for "${catalogUrl}"`);
    }
    const catalog = (await res.json()) as VegetationCatalog;

    const loadGeom = async (url: string): Promise<THREE.BufferGeometry> => {
      const gltf = await this.gltfLoader.loadAsync(url);
      return extractFirstGeometry(gltf.scene);
    };

    const treeGeometries: THREE.BufferGeometry[][][] = await Promise.all(
      catalog.species.map((sp) =>
        Promise.all(
          sp.variants.map((v) =>
            Promise.all([
              loadGeom(v.lod0.url),
              loadGeom(v.lod1.url),
              loadGeom(v.lod2.url),
              loadGeom(v.lod3.url),
            ]),
          ),
        ),
      ),
    );

    const groundGeometries: THREE.BufferGeometry[] = await Promise.all(
      catalog.ground.map((g) => loadGeom(g.url)),
    );

    return {
      catalog,
      treeGeometries,
      groundGeometries,
      dispose: () => {
        for (const spArr of treeGeometries) {
          for (const varArr of spArr) {
            for (const g of varArr) g.dispose();
          }
        }
        for (const g of groundGeometries) g.dispose();
      },
    };
  }

  public dispose(): void {
    this.dracoLoader.dispose();
  }
}
