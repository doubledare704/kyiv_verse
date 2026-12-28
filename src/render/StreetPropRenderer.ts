import type { StreetGrade } from '../world/environment/StreetGrade.ts';
import { lampWarmth } from './StreetLighting.ts';
import * as THREE from 'three';
import streetPropVert from '../shaders/streetProp.vert?raw';
import streetPropFrag from '../shaders/streetProp.frag?raw';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
  type ParsedPropTile,
  type QualityPresetConfig,
} from '../world/environment/EnvironmentTypes.ts';
import type { PropGeometrySet } from '../world/environment/StreetPropLoader.ts';
import type { LaneRef, RoadGraph } from '../world/traffic/RoadGraph.ts';
import audit from '../../docs/environment/phase6d/signals.csv?raw';
import { cautionLens, laneSignal, poleAudit, type PoleStatus } from '../world/traffic/TrafficSignals.ts';
import type { SharedWashUniforms } from './types.ts';

const classifyPole = poleAudit(audit);
const SIGNAL_KIND = 5;
const CROSSING = -4;
const POOL_CAPS = {
  lighting: 2600,
  traffic: 1200,
  transit: 240,
  urban: 1200,
} as const;

interface PropPool {
  readonly mesh: THREE.InstancedMesh;
  readonly meta: Float32Array;
  readonly metaAttr: THREE.InstancedBufferAttribute;
  readonly capacity: number;
  readonly cullDist: number;
  readonly isLamp: boolean;
  readonly lightWarmth: number;
  readonly lightingCode: number;
  count: number;
}

function createPropPool(
  sourceGeom: THREE.BufferGeometry,
  material: THREE.ShaderMaterial,
  capacity: number,
  cullDist: number,
  isLamp: boolean,
  lightWarmth: number,
  id: string,
): PropPool {
  const geom = sourceGeom.clone();
  const meta = new Float32Array(capacity * 4);
  const metaAttr = new THREE.InstancedBufferAttribute(meta, 4);
  metaAttr.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aInstMeta', metaAttr);

  const mesh = new THREE.InstancedMesh(geom, material, capacity);
  mesh.name = `prop_${id}`;
  mesh.count = 0;
  mesh.frustumCulled = false;
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  const lightingCode = id === 'kiosk' ? -2
    : id.startsWith('bus_stop_') ? -3
    : id === 'zebra_crossing' ? CROSSING : -1;
  return { mesh, meta, metaAttr, capacity, cullDist, isLamp, lightWarmth, lightingCode, count: 0 };
}

/**
 * GPU-instanced painterly renderer for Kyiv street furniture & urban infrastructure.
 * One `InstancedMesh` pool per prop kind (25 pools max), cell-level frustum culling,
 * per-category distance culling scaled by quality preset, zero per-frame allocations.
 */
export class StreetPropRenderer {
  public readonly group = new THREE.Group();

  private readonly lib: PropGeometrySet;
  private readonly material: THREE.ShaderMaterial;
  private readonly tiles = new Map<string, ParsedPropTile>();
  private readonly pools: PropPool[] = [];

  private quality: EnvironmentQuality = 'high';
  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;
  private lastX = Infinity;
  private lastZ = Infinity;
  private lastYaw = Infinity;
  private dirty = true;
  private signalRevision = -1;
  private readonly signalRefs: (LaneRef | PoleStatus)[] = [];
  private visibleProps = 0;

  private readonly streetGrade: StreetGrade;
  private readonly groundNormal = new THREE.Vector3();
  private readonly scratchMat = new THREE.Matrix4();
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchPos = new THREE.Vector3();
  private readonly scratchScale = new THREE.Vector3();
  private readonly tilt = new THREE.Quaternion();
  private readonly scratchUp = new THREE.Vector3(0, 1, 0);
  private readonly scratchForward = new THREE.Vector3();
  private readonly scratchFrustum = new THREE.Frustum();
  private readonly scratchProjScreen = new THREE.Matrix4();
  private readonly scratchSphere = new THREE.Sphere(new THREE.Vector3(), 175);

  public constructor(
    lib: PropGeometrySet,
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality,
    streetGrade: StreetGrade,
  ) {
    this.streetGrade = streetGrade;
    this.group.name = 'kyiv_street_props_group';
    this.lib = lib;
    this.quality = initialQuality;
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];

    this.material = new THREE.ShaderMaterial({
      name: 'kyiv_street_props',
      vertexShader: streetPropVert,
      fragmentShader: streetPropFrag,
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

    for (let i = 0; i < lib.catalog.props.length; i += 1) {
      const entry = lib.catalog.props[i];
      const geom = lib.geometries[i];
      if (!entry || !geom) continue;
      const cap = POOL_CAPS[entry.category] ?? 600;
      const pool = createPropPool(
        geom,
        this.material,
        cap,
        entry.cullDist,
        entry.isLamp,
        entry.lightWarmth,
        entry.id,
      );
      this.group.add(pool.mesh);
      this.pools.push(pool);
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

  public addTile(tile: ParsedPropTile): void {
    this.tiles.set(tile.id, tile);
    this.dirty = true;
  }

  public removeTile(tileId: string): void {
    if (this.tiles.delete(tileId)) {
      this.dirty = true;
    }
  }

  public getStats(): { tiles: number; visibleProps: number } {
    return { tiles: this.tiles.size, visibleProps: this.visibleProps };
  }

  private refreshSignals(time: number): void {
    const pool = this.pools[SIGNAL_KIND];
    if (!pool) return;
    for (let i = 0; i < pool.count; i++) {
      const binding = this.signalRefs[i]!;
      const ref = typeof binding === 'string' ? null : binding;
      const state = ref && laneSignal(time, ref);
      const lens = typeof binding === 'string' ? cautionLens(binding, time) : state === 'green' ? 3 : state === 'yellow' ? 2 : 1;
      const walk = !ref ? -1 : laneSignal(time, ref, true) === 'green' ? 1 : 0;
      const j = i * 4 + 2;
      if (pool.meta[j] === lens && pool.meta[j + 1] === walk) continue;
      pool.meta[j] = lens;
      pool.meta[j + 1] = walk;
      pool.metaAttr.needsUpdate = true;
    }
  }

  public update(camera: THREE.PerspectiveCamera, graph: RoadGraph | null, time: number): void {
    camera.getWorldDirection(this.scratchForward);
    const camX = camera.position.x;
    const camZ = camera.position.z;
    const yaw = Math.atan2(this.scratchForward.x, this.scratchForward.z);

    const moved =
      Math.abs(camX - this.lastX) > 4 ||
      Math.abs(camZ - this.lastZ) > 4 ||
      Math.abs(yaw - this.lastYaw) > 0.08;

    const revision = graph?.signalRevision ?? -1;
    if (!this.dirty && !moved && revision === this.signalRevision) {
      this.refreshSignals(time);
      return;
    }
    this.signalRevision = revision;
    this.signalRefs.length = 0;
    this.dirty = false;
    this.lastX = camX;
    this.lastZ = camZ;
    this.lastYaw = yaw;

    for (let i = 0; i < this.pools.length; i += 1) {
      this.pools[i]!.count = 0;
    }

    this.scratchProjScreen.multiplyMatrices(
      camera.projectionMatrix,
      camera.matrixWorldInverse,
    );
    this.scratchFrustum.setFromProjectionMatrix(this.scratchProjScreen);

    const distScale = this.preset.propDistScale;
    const maxAnyDist = 660 * distScale + 160;
    const maxAnySq = maxAnyDist * maxAnyDist;
    const densityStep = this.preset.propDensity >= 0.99 ? 1 : this.preset.propDensity >= 0.75 ? 2 : 3;

    let total = 0;
    for (const tile of this.tiles.values()) {
      for (let ci = 0; ci < tile.cells.length; ci += 1) {
        const cell = tile.cells[ci]!;
        if (cell.propCount === 0) continue;
        const dxc = cell.centerX - camX;
        const dzc = cell.centerZ - camZ;
        if (dxc * dxc + dzc * dzc > maxAnySq) continue;

        const firstY = tile.propPos[cell.propOffset * 3 + 1] ?? 15;
        this.scratchSphere.center.set(cell.centerX, firstY + 5, cell.centerZ);
        this.scratchSphere.radius = 175;
        if (!this.scratchFrustum.intersectsSphere(this.scratchSphere)) continue;

        const end = cell.propOffset + cell.propCount;
        for (let i = cell.propOffset; i < end; i += 1) {
          const kind = tile.propKind[i]!;
          const pool = this.pools[kind];
          if (!pool || pool.count >= pool.capacity) continue;

          // Keep all lamps/metro/signals; thin small urban props on lower presets
          if (!pool.isLamp && densityStep > 1 && (i % densityStep) !== 0 && kind !== 15 && kind !== SIGNAL_KIND) {
            continue;
          }

          const p3 = i * 3;
          const x = tile.propPos[p3]!;
          const y = tile.propPos[p3 + 1]!;
          const z = tile.propPos[p3 + 2]!;
          const dx = x - camX;
          const dz = z - camZ;
          const maxD = pool.cullDist * distScale;
          if (dx * dx + dz * dz > maxD * maxD) continue;

          const idx = pool.count++;
          const scale = tile.propScale[i]!;
          this.scratchPos.set(x, y, z);
          let facing = tile.propYaw[i]!;
          if (kind === SIGNAL_KIND) {
            const status = classifyPole(x, z);
            const approach = status === 'pending' ? graph?.matchSignal(x, z, facing) : null;
            this.signalRefs[idx] = approach?.ref ?? status;
            facing = approach?.yaw ?? facing;
          }
          this.scratchQuat.setFromAxisAngle(this.scratchUp, facing);
          if (pool.lightingCode === CROSSING) {
            // KPRP uses +20 cm throughout. Blosm center roads sit at +30 cm.
            if (tile.id === 'center') this.scratchPos.y += 0.10;
            const distanceSq = dx * dx + dz * dz;
            if (distanceSq < 90 * 90 && this.streetGrade(x, y - 0.20, z, this.groundNormal)) {
              const fade = THREE.MathUtils.smoothstep(distanceSq, 65 * 65, 90 * 90);
              this.groundNormal.lerp(this.scratchUp, fade).normalize();
              this.scratchQuat.premultiply(this.tilt.setFromUnitVectors(this.scratchUp, this.groundNormal));
            }
          }
          this.scratchScale.set(scale, scale, scale);
          this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
          pool.mesh.setMatrixAt(idx, this.scratchMat);

          const m4 = idx * 4;
          pool.meta[m4] = tile.propColorVar[i]! / 255 - 0.5;
          pool.meta[m4 + 1] = pool.isLamp ? lampWarmth(x, z, pool.lightWarmth) : pool.lightingCode;
          pool.meta[m4 + 2] = 0;
          pool.meta[m4 + 3] = 0;
          total += 1;
        }
      }
    }

    for (let i = 0; i < this.pools.length; i += 1) {
      const pool = this.pools[i]!;
      pool.mesh.count = pool.count;
      pool.mesh.visible = pool.count > 0;
      if (pool.count > 0) {
        pool.mesh.instanceMatrix.needsUpdate = true;
        pool.metaAttr.needsUpdate = true;
      }
    }
    this.refreshSignals(time);
    this.visibleProps = total;
  }

  public dispose(): void {
    for (const pool of this.pools) {
      pool.mesh.removeFromParent();
      pool.mesh.geometry.dispose();
    }
    this.material.dispose();
    this.lib.dispose();
    this.tiles.clear();
  }
}
