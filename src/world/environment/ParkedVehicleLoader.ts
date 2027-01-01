import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import {
  KPRK_MAGIC,
  KPRK_VERSION,
  type ParkedCellSlice,
  type ParkedManifest,
  type ParsedParkedTile,
  type VehicleCatalog,
} from './EnvironmentTypes.ts';

const MAX_TILT_RAD = 0.35;
const INV_65535_TAU = (Math.PI * 2) / 65535;
const INV_127_TILT = MAX_TILT_RAD / 127;

/**
 * Pure parser for `parked_<tileId>.bin` (`KPRK` v1) into Structure-of-Arrays typed buffers.
 */
export function parseParkedBinary(id: string, buffer: ArrayBuffer): ParsedParkedTile {
  const view = new DataView(buffer);
  if (buffer.byteLength < 32) {
    throw new Error(`KPRK tile ${id} too short (${buffer.byteLength} bytes)`);
  }
  const magic = view.getUint32(0, true);
  if (magic !== KPRK_MAGIC) {
    throw new Error(`KPRK tile ${id} bad magic: 0x${magic.toString(16)}`);
  }
  const version = view.getUint16(4, true);
  if (version !== KPRK_VERSION) {
    throw new Error(`KPRK tile ${id} unsupported version: ${version}`);
  }
  const cellGrid = view.getUint16(6, true);
  const originX = view.getInt32(8, true);
  const originZ = view.getInt32(12, true);
  const vehicleCount = view.getUint32(16, true);
  const lotCount = view.getUint32(20, true);
  const curbCount = view.getUint32(24, true);

  const cellCount = cellGrid * cellGrid;
  const dirOffset = 32;
  const recOffset = dirOffset + cellCount * 8;
  const expected = recOffset + vehicleCount * 20;
  if (buffer.byteLength < expected) {
    throw new Error(`KPRK tile ${id} truncated: expected ${expected}, got ${buffer.byteLength}`);
  }

  const cellSize = 2100 / cellGrid;
  const halfCell = cellSize * 0.5;
  const cells: ParkedCellSlice[] = new Array<ParkedCellSlice>(cellCount);
  for (let ci = 0; ci < cellCount; ci += 1) {
    const cx = ci % cellGrid;
    const cz = Math.floor(ci / cellGrid);
    const off = dirOffset + ci * 8;
    cells[ci] = {
      cellIndex: ci,
      centerX: originX + cx * cellSize + halfCell,
      centerZ: originZ + cz * cellSize + halfCell,
      offset: view.getUint32(off, true),
      count: view.getUint32(off + 4, true),
    };
  }

  const pos = new Float32Array(vehicleCount * 3);
  const yaw = new Float32Array(vehicleCount);
  const pitch = new Float32Array(vehicleCount);
  const roll = new Float32Array(vehicleCount);
  const kind = new Uint8Array(vehicleCount);
  const colorIdx = new Uint8Array(vehicleCount);
  const flags = new Uint8Array(vehicleCount);

  for (let i = 0; i < vehicleCount; i += 1) {
    const r = recOffset + i * 20;
    const p3 = i * 3;
    pos[p3] = view.getFloat32(r, true);
    pos[p3 + 1] = view.getFloat32(r + 4, true);
    pos[p3 + 2] = view.getFloat32(r + 8, true);
    yaw[i] = view.getUint16(r + 12, true) * INV_65535_TAU;
    pitch[i] = view.getInt8(r + 14) * INV_127_TILT;
    roll[i] = view.getInt8(r + 15) * INV_127_TILT;
    kind[i] = view.getUint8(r + 16);
    colorIdx[i] = view.getUint8(r + 17);
    flags[i] = view.getUint8(r + 18);
  }

  return {
    id,
    originX,
    originZ,
    cellGrid,
    cells,
    vehicleCount,
    lotCount,
    curbCount,
    pos,
    yaw,
    pitch,
    roll,
    kind,
    colorIdx,
    flags,
  };
}

/**
 * Keeps every second parked car. Done at load so the renderer and colliders agree and
 * the baked .bin files (also patched by the street tools) stay untouched.
 */
export function halveParkedTile(tile: ParsedParkedTile): ParsedParkedTile {
  const keep: number[] = [];
  const cells = tile.cells.map((cell) => {
    const offset = keep.length;
    for (let i = cell.offset; i < cell.offset + cell.count; i += 1) {
      if (i % 2 === 0) keep.push(i);
    }
    return { ...cell, offset, count: keep.length - offset };
  });
  return {
    ...tile,
    cells,
    vehicleCount: keep.length,
    pos: Float32Array.from({ length: keep.length * 3 }, (_, j) => tile.pos[keep[Math.floor(j / 3)]! * 3 + (j % 3)]!),
    yaw: Float32Array.from(keep, (i) => tile.yaw[i]!),
    pitch: Float32Array.from(keep, (i) => tile.pitch[i]!),
    roll: Float32Array.from(keep, (i) => tile.roll[i]!),
    kind: Uint8Array.from(keep, (i) => tile.kind[i]!),
    colorIdx: Uint8Array.from(keep, (i) => tile.colorIdx[i]!),
    flags: Uint8Array.from(keep, (i) => tile.flags[i]!),
  };
}

export async function fetchParkedManifest(url: string): Promise<ParkedManifest> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch parked manifest: ${res.status}`);
  }
  return (await res.json()) as ParkedManifest;
}

export async function fetchParkedTile(id: string, url: string): Promise<ParsedParkedTile> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch parked tile ${id}: ${res.status}`);
  }
  const buf = await res.arrayBuffer();
  return halveParkedTile(parseParkedBinary(id, buf));
}

export interface VehicleGeometrySet {
  readonly catalog: VehicleCatalog;
  readonly lod0: readonly THREE.BufferGeometry[];
  readonly lod1: readonly THREE.BufferGeometry[];
  dispose(): void;
}

function extractFirstGeometry(root: THREE.Object3D, label: string): THREE.BufferGeometry {
  let found: THREE.BufferGeometry | null = null;
  root.traverse((obj) => {
    if (!found && obj instanceof THREE.Mesh && obj.geometry instanceof THREE.BufferGeometry) {
      found = obj.geometry;
    }
  });
  if (!found) {
    throw new Error(`No mesh geometry found in vehicle GLB: ${label}`);
  }
  const geom: THREE.BufferGeometry = found;
  if (!geom.getAttribute('_veh')) {
    const count = geom.getAttribute('position')?.count ?? 0;
    geom.setAttribute('_veh', new THREE.BufferAttribute(new Float32Array(count * 2), 2));
  }
  return geom;
}

export class VehicleLibraryLoader {
  private readonly draco = new DRACOLoader();
  private readonly gltf = new GLTFLoader();

  public constructor(dracoDecoderPath = '/draco/') {
    this.draco.setDecoderPath(dracoDecoderPath);
    this.gltf.setDRACOLoader(this.draco);
  }

  public async loadLibrary(catalogUrl: string): Promise<VehicleGeometrySet> {
    const res = await fetch(catalogUrl);
    if (!res.ok) {
      throw new Error(`Failed to fetch vehicle catalog: ${res.status}`);
    }
    const catalog = (await res.json()) as VehicleCatalog;
    const lod0: THREE.BufferGeometry[] = [];
    const lod1: THREE.BufferGeometry[] = [];

    const results = await Promise.all(
      catalog.vehicles.map(async (entry) => {
        const [g0, g1] = await Promise.all([
          this.gltf.loadAsync(entry.lod0.url),
          this.gltf.loadAsync(entry.lod1.url),
        ]);
        return {
          g0: extractFirstGeometry(g0.scene, entry.lod0.url),
          g1: extractFirstGeometry(g1.scene, entry.lod1.url),
        };
      }),
    );

    for (const pair of results) {
      lod0.push(pair.g0);
      lod1.push(pair.g1);
    }

    return {
      catalog,
      lod0,
      lod1,
      dispose() {
        for (const g of lod0) g.dispose();
        for (const g of lod1) g.dispose();
      },
    };
  }

  public dispose(): void {
    this.draco.dispose();
  }
}
