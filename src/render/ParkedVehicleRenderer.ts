import * as THREE from 'three';
import vehicleVert from '../shaders/vehicle.vert?raw';
import vehicleFrag from '../shaders/vehicle.frag?raw';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
  type ParsedParkedTile,
  type QualityPresetConfig,
} from '../world/environment/EnvironmentTypes.ts';
import type { VehicleGeometrySet } from '../world/environment/ParkedVehicleLoader.ts';
import type { SharedWashUniforms } from './types.ts';

// 16 realistic muted/European Kyiv paint colors (index 15 reserved for yellow taxi)
const VEHICLE_PALETTE_SRGB: readonly (readonly [number, number, number])[] = [
  [0.86, 0.87, 0.88], // 0: crisp white
  [0.72, 0.74, 0.76], // 1: silver
  [0.44, 0.46, 0.49], // 2: slate gray
  [0.24, 0.26, 0.29], // 3: charcoal
  [0.14, 0.15, 0.17], // 4: graphite black
  [0.20, 0.30, 0.46], // 5: navy blue
  [0.34, 0.49, 0.64], // 6: steel blue
  [0.52, 0.18, 0.18], // 7: burgundy red
  [0.68, 0.20, 0.18], // 8: sedan red
  [0.30, 0.40, 0.33], // 9: dark green
  [0.66, 0.60, 0.50], // 10: beige / champagne
  [0.36, 0.27, 0.22], // 11: espresso brown
  [0.82, 0.81, 0.76], // 12: pearl cream
  [0.56, 0.58, 0.61], // 13: metallic pewter
  [0.24, 0.40, 0.44], // 14: muted teal
  [0.92, 0.76, 0.18], // 15: taxi yellow
];

const LOD0_CAP = 520;
const LOD1_CAP = 900;

interface VehiclePool {
  readonly mesh: THREE.InstancedMesh;
  readonly meta: Float32Array;
  readonly metaAttr: THREE.InstancedBufferAttribute;
  readonly capacity: number;
  count: number;
}

function createVehiclePool(
  sourceGeom: THREE.BufferGeometry,
  material: THREE.ShaderMaterial,
  capacity: number,
  name: string,
): VehiclePool {
  const geom = sourceGeom.clone();
  const meta = new Float32Array(capacity * 4);
  const metaAttr = new THREE.InstancedBufferAttribute(meta, 4);
  metaAttr.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aInstMeta', metaAttr);

  const mesh = new THREE.InstancedMesh(geom, material, capacity);
  mesh.name = name;
  mesh.count = 0;
  mesh.frustumCulled = false;
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  return { mesh, meta, metaAttr, capacity, count: 0 };
}

/**
 * GPU-instanced painterly renderer for Kyiv parked vehicles (10 kinds × 2 LODs = 20 pools).
 * Cell-level frustum culling, distance LOD switching, quality density scaling,
 * terrain pitch/roll orientation, zero per-frame heap allocations.
 */
export class ParkedVehicleRenderer {
  public readonly group = new THREE.Group();

  private readonly lib: VehicleGeometrySet;
  private readonly material: THREE.ShaderMaterial;
  private readonly tiles = new Map<string, ParsedParkedTile>();
  private readonly lod0Pools: VehiclePool[] = [];
  private readonly lod1Pools: VehiclePool[] = [];

  private quality: EnvironmentQuality = 'high';
  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;
  private lastX = Infinity;
  private lastZ = Infinity;
  private lastYaw = Infinity;
  private dirty = true;
  private visibleVehicles = 0;

  private readonly scratchMat = new THREE.Matrix4();
  private readonly scratchEuler = new THREE.Euler(0, 0, 0, 'YXZ');
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchPos = new THREE.Vector3();
  private readonly scratchScale = new THREE.Vector3(1, 1, 1);
  private readonly scratchForward = new THREE.Vector3();
  private readonly scratchFrustum = new THREE.Frustum();
  private readonly scratchProjScreen = new THREE.Matrix4();
  private readonly scratchSphere = new THREE.Sphere(new THREE.Vector3(), 165);

  public constructor(
    lib: VehicleGeometrySet,
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality = 'high',
  ) {
    this.group.name = 'kyiv_parked_vehicles_group';
    this.lib = lib;
    this.quality = initialQuality;
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];

    this.material = new THREE.ShaderMaterial({
      name: 'kyiv_parked_vehicles',
      vertexShader: vehicleVert,
      fragmentShader: vehicleFrag,
      vertexColors: true,
      side: THREE.FrontSide,
      uniforms: {
        time: sharedUniforms.time,
        paint: sharedUniforms.paint,
        night: sharedUniforms.night,
        sun: sharedUniforms.sun,
        tone: sharedUniforms.tone,
        grade: sharedUniforms.grade,
        mist: sharedUniforms.mist,
        strokeSheet: sharedUniforms.strokeSheet,
        weave: sharedUniforms.weave,
        lantern: sharedUniforms.lantern,
        flare: sharedUniforms.flare,
        lightCount: sharedUniforms.lightCount,
      },
    });

    for (let i = 0; i < lib.catalog.vehicles.length; i += 1) {
      const entry = lib.catalog.vehicles[i];
      const g0 = lib.lod0[i];
      const g1 = lib.lod1[i];
      if (!entry || !g0 || !g1) continue;
      const p0 = createVehiclePool(g0, this.material, LOD0_CAP, `parked_${entry.id}_lod0`);
      const p1 = createVehiclePool(g1, this.material, LOD1_CAP, `parked_${entry.id}_lod1`);
      this.group.add(p0.mesh);
      this.group.add(p1.mesh);
      this.lod0Pools.push(p0);
      this.lod1Pools.push(p1);
    }
  }

  public getQuality(): EnvironmentQuality {
    return this.quality;
  }

  public setQuality(quality: EnvironmentQuality): void {
    if (this.quality === quality) return;
    this.quality = quality;
    this.preset = ENVIRONMENT_QUALITY_PRESETS[quality];
    this.dirty = true;
  }

  public addTile(tile: ParsedParkedTile): void {
    this.tiles.set(tile.id, tile);
    this.dirty = true;
  }

  public removeTile(tileId: string): void {
    if (this.tiles.delete(tileId)) {
      this.dirty = true;
    }
  }

  public getStats(): { tiles: number; visibleVehicles: number } {
    return { tiles: this.tiles.size, visibleVehicles: this.visibleVehicles };
  }

  public update(camera: THREE.PerspectiveCamera): void {
    camera.getWorldDirection(this.scratchForward);
    const camX = camera.position.x;
    const camZ = camera.position.z;
    const camYaw = Math.atan2(this.scratchForward.x, this.scratchForward.z);

    const moved =
      Math.abs(camX - this.lastX) > 4 ||
      Math.abs(camZ - this.lastZ) > 4 ||
      Math.abs(camYaw - this.lastYaw) > 0.08;

    if (!this.dirty && !moved) return;
    this.dirty = false;
    this.lastX = camX;
    this.lastZ = camZ;
    this.lastYaw = camYaw;

    for (let i = 0; i < this.lod0Pools.length; i += 1) {
      this.lod0Pools[i]!.count = 0;
      this.lod1Pools[i]!.count = 0;
    }

    this.scratchProjScreen.multiplyMatrices(
      camera.projectionMatrix,
      camera.matrixWorldInverse,
    );
    this.scratchFrustum.setFromProjectionMatrix(this.scratchProjScreen);

    const lod0Dist = this.preset.vehicleLod0Dist;
    const maxDist = this.preset.vehicleMaxDist;
    const lod0Sq = lod0Dist * lod0Dist;
    const maxSq = maxDist * maxDist;
    const cellCull = maxDist + 160;
    const cellCullSq = cellCull * cellCull;
    const densityStep =
      this.preset.vehicleDensity >= 0.99 ? 1 : this.preset.vehicleDensity >= 0.7 ? 2 : 3;

    let total = 0;
    for (const tile of this.tiles.values()) {
      for (let ci = 0; ci < tile.cells.length; ci += 1) {
        const cell = tile.cells[ci]!;
        if (cell.count === 0) continue;
        const dxc = cell.centerX - camX;
        const dzc = cell.centerZ - camZ;
        if (dxc * dxc + dzc * dzc > cellCullSq) continue;

        const firstY = tile.pos[cell.offset * 3 + 1] ?? 15;
        this.scratchSphere.center.set(cell.centerX, firstY + 1.5, cell.centerZ);
        this.scratchSphere.radius = 165;
        if (!this.scratchFrustum.intersectsSphere(this.scratchSphere)) continue;

        const end = cell.offset + cell.count;
        for (let i = cell.offset; i < end; i += 1) {
          if (densityStep > 1 && i % densityStep !== 0) continue;

          const p3 = i * 3;
          const x = tile.pos[p3]!;
          const y = tile.pos[p3 + 1]!;
          const z = tile.pos[p3 + 2]!;
          const dx = x - camX;
          const dz = z - camZ;
          const dSq = dx * dx + dz * dz;
          if (dSq > maxSq) continue;

          const kind = tile.kind[i]!;
          const pool = dSq <= lod0Sq ? this.lod0Pools[kind] : this.lod1Pools[kind];
          if (!pool || pool.count >= pool.capacity) continue;

          const idx = pool.count++;
          this.scratchPos.set(x, y, z);
          this.scratchEuler.set(tile.pitch[i]!, tile.yaw[i]!, tile.roll[i]!, 'YXZ');
          this.scratchQuat.setFromEuler(this.scratchEuler);
          this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
          pool.mesh.setMatrixAt(idx, this.scratchMat);

          const rgb = VEHICLE_PALETTE_SRGB[tile.colorIdx[i] ?? 0] ?? VEHICLE_PALETTE_SRGB[0]!;
          const m4 = idx * 4;
          pool.meta[m4] = rgb[0];
          pool.meta[m4 + 1] = rgb[1];
          pool.meta[m4 + 2] = rgb[2];
          pool.meta[m4 + 3] = (tile.flags[i]! & 1) ? 1.0 : 0.0;
          total += 1;
        }
      }
    }

    for (let i = 0; i < this.lod0Pools.length; i += 1) {
      const p0 = this.lod0Pools[i]!;
      p0.mesh.count = p0.count;
      p0.mesh.visible = p0.count > 0;
      if (p0.count > 0) {
        p0.mesh.instanceMatrix.needsUpdate = true;
        p0.metaAttr.needsUpdate = true;
      }
      const p1 = this.lod1Pools[i]!;
      p1.mesh.count = p1.count;
      p1.mesh.visible = p1.count > 0;
      if (p1.count > 0) {
        p1.mesh.instanceMatrix.needsUpdate = true;
        p1.metaAttr.needsUpdate = true;
      }
    }
    this.visibleVehicles = total;
  }

  public dispose(): void {
    for (const pool of this.lod0Pools) {
      pool.mesh.removeFromParent();
      pool.mesh.geometry.dispose();
    }
    for (const pool of this.lod1Pools) {
      pool.mesh.removeFromParent();
      pool.mesh.geometry.dispose();
    }
    this.material.dispose();
    this.lib.dispose();
    this.tiles.clear();
  }
}
