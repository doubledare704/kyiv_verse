import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import {
  KPRP_MAGIC,
  KPRP_VERSION,
  type ParsedPropTile,
  type PropCatalog,
  type PropCellSlice,
  type PropManifest,
} from './EnvironmentTypes.ts';

const HEADER_BYTES = 32;
const CELL_ENTRY_BYTES = 8;
const PROP_RECORD_BYTES = 16;
const TWO_PI = Math.PI * 2;

export interface PropGeometrySet {
  readonly catalog: PropCatalog;
  readonly geometries: THREE.BufferGeometry[];
  dispose(): void;
}

/**
 * Pure binary parser for `KPRP` v1 per-tile street furniture buffers.
 * Kept free of Three.js/DOM so Node unit tests can validate files directly.
 */
export function parsePropsBinary(id: string, buffer: ArrayBuffer): ParsedPropTile {
  const view = new DataView(buffer);
  if (buffer.byteLength < HEADER_BYTES) {
    throw new Error(`[KPRP] Tile "${id}" buffer too small (${buffer.byteLength} bytes).`);
  }
  const magic = view.getUint32(0, true);
  if (magic !== KPRP_MAGIC) {
    throw new Error(`[KPRP] Tile "${id}" bad magic 0x${magic.toString(16)}.`);
  }
  const version = view.getUint16(4, true);
  if (version !== KPRP_VERSION) {
    throw new Error(`[KPRP] Tile "${id}" unsupported version ${version}.`);
  }
  const cellGrid = view.getUint16(6, true);
  const originX = view.getInt32(8, true);
  const originZ = view.getInt32(12, true);
  const propCount = view.getUint32(16, true);
  const lampCount = view.getUint32(20, true);

  const cellCount = cellGrid * cellGrid;
  const propsOffsetBytes = HEADER_BYTES + cellCount * CELL_ENTRY_BYTES;
  const expectedBytes = propsOffsetBytes + propCount * PROP_RECORD_BYTES;
  if (buffer.byteLength < expectedBytes) {
    throw new Error(
      `[KPRP] Tile "${id}" truncated: got ${buffer.byteLength}, expected ${expectedBytes}.`,
    );
  }

  const cellSize = 2100 / Math.max(1, cellGrid);
  const cells: PropCellSlice[] = new Array(cellCount);
  let ptr = HEADER_BYTES;
  for (let i = 0; i < cellCount; i += 1) {
    const cx = i % cellGrid;
    const cz = Math.floor(i / cellGrid);
    cells[i] = {
      cellIndex: i,
      centerX: originX + (cx + 0.5) * cellSize,
      centerZ: originZ + (cz + 0.5) * cellSize,
      propOffset: view.getUint32(ptr, true),
      propCount: view.getUint32(ptr + 4, true),
    };
    ptr += CELL_ENTRY_BYTES;
  }

  const propPos = new Float32Array(propCount * 3);
  const propKind = new Uint8Array(propCount);
  const propYaw = new Float32Array(propCount);
  const propScale = new Float32Array(propCount);
  const propColorVar = new Uint8Array(propCount);

  ptr = propsOffsetBytes;
  for (let i = 0; i < propCount; i += 1) {
    const p3 = i * 3;
    propPos[p3] = view.getFloat32(ptr, true);
    propPos[p3 + 1] = view.getFloat32(ptr + 4, true);
    propPos[p3 + 2] = view.getFloat32(ptr + 8, true);
    propKind[i] = view.getUint8(ptr + 12);
    propYaw[i] = (view.getUint8(ptr + 13) / 255) * TWO_PI;
    propScale[i] = 0.6 + (view.getUint8(ptr + 14) / 255) * 0.8;
    propColorVar[i] = view.getUint8(ptr + 15);
    ptr += PROP_RECORD_BYTES;
  }

  return {
    id,
    originX,
    originZ,
    cellGrid,
    cells,
    propCount,
    lampCount,
    propPos,
    propKind,
    propYaw,
    propScale,
    propColorVar,
  };
}

export async function fetchPropManifest(
  url = '/world/environment/props_manifest.json',
): Promise<PropManifest> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`[PropManifest] HTTP ${res.status} for "${url}"`);
  }
  return (await res.json()) as PropManifest;
}

export async function fetchPropTile(id: string, url: string): Promise<ParsedPropTile> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`[KPRP] HTTP ${res.status} for "${url}"`);
  }
  return parsePropsBinary(id, await res.arrayBuffer());
}

function extractPropGeometry(scene: THREE.Object3D): THREE.BufferGeometry {
  let found: THREE.BufferGeometry | null = null;
  scene.traverse((node) => {
    if (found !== null || !(node instanceof THREE.Mesh)) return;
    found = node.geometry;
  });
  if (!found) {
    throw new Error('[StreetPropLoader] GLB contained no mesh geometry.');
  }
  const geom: THREE.BufferGeometry = found;
  if (!geom.getAttribute('normal')) {
    geom.computeVertexNormals();
  }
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
  if (!geom.getAttribute('_prop')) {
    geom.setAttribute('_prop', new THREE.BufferAttribute(new Float32Array(geom.getAttribute('position').count * 2), 2));
  }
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

export class PropLibraryLoader {
  private readonly dracoLoader: DRACOLoader;
  private readonly gltfLoader: GLTFLoader;

  public constructor(dracoDecoderPath = '/draco/') {
    this.dracoLoader = new DRACOLoader();
    this.dracoLoader.setDecoderPath(dracoDecoderPath);
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(this.dracoLoader);
  }

  public async loadLibrary(
    catalogUrl = '/environment/street_props/catalog.json',
  ): Promise<PropGeometrySet> {
    const res = await fetch(catalogUrl);
    if (!res.ok) {
      throw new Error(`[StreetPropLoader] HTTP ${res.status} for "${catalogUrl}"`);
    }
    const catalog = (await res.json()) as PropCatalog;
    const geometries = await Promise.all(
      catalog.props.map(async (p) => {
        const gltf = await this.gltfLoader.loadAsync(p.url);
        return extractPropGeometry(gltf.scene);
      }),
    );
    return {
      catalog,
      geometries,
      dispose: () => {
        for (const g of geometries) g.dispose();
      },
    };
  }

  public dispose(): void {
    this.dracoLoader.dispose();
  }
}
