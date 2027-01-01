import * as THREE from 'three';
import vehicleVert from '../shaders/vehicle.vert?raw';
import vehicleFrag from '../shaders/vehicle.frag?raw';
import type { MutableVec3 } from '../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
  type QualityPresetConfig,
} from '../world/environment/EnvironmentTypes.ts';
import type { VehicleGeometrySet } from '../world/environment/ParkedVehicleLoader.ts';
import type { TrafficSimulation } from '../world/traffic/TrafficSimulation.ts';
import type { SharedWashUniforms } from './types.ts';

// Shared 16-color Kyiv palette (index 15 = yellow taxi)
const VEHICLE_PALETTE_SRGB: readonly (readonly [number, number, number])[] = [
  [0.86, 0.87, 0.88],
  [0.72, 0.74, 0.76],
  [0.44, 0.46, 0.49],
  [0.24, 0.26, 0.29],
  [0.14, 0.15, 0.17],
  [0.20, 0.30, 0.46],
  [0.34, 0.49, 0.64],
  [0.52, 0.18, 0.18],
  [0.68, 0.20, 0.18],
  [0.30, 0.40, 0.33],
  [0.66, 0.60, 0.50],
  [0.36, 0.27, 0.22],
  [0.82, 0.81, 0.76],
  [0.56, 0.58, 0.61],
  [0.24, 0.40, 0.44],
  [0.92, 0.76, 0.18],
];

const POOL_CAP = 64;
const MAX_BEAMS = 96;
const BEAM_MAX_DIST_SQ = 180 * 180;

interface TrafficPool {
  readonly mesh: THREE.InstancedMesh;
  readonly meta: Float32Array;
  readonly metaAttr: THREE.InstancedBufferAttribute;
  readonly motion: THREE.InstancedBufferAttribute;
  readonly capacity: number;
  count: number;
}

function createTrafficPool(
  sourceGeom: THREE.BufferGeometry,
  material: THREE.ShaderMaterial,
  name: string,
): TrafficPool {
  const geom = sourceGeom.clone();
  const meta = new Float32Array(POOL_CAP * 4);
  const metaAttr = new THREE.InstancedBufferAttribute(meta, 4);
  metaAttr.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aInstMeta', metaAttr);
  const motion = new THREE.InstancedBufferAttribute(new Float32Array(POOL_CAP * 4), 4);
  motion.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aMotion', motion);

  const mesh = new THREE.InstancedMesh(geom, material, POOL_CAP);
  mesh.name = name;
  mesh.count = 0;
  mesh.frustumCulled = false;
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  return { mesh, meta, metaAttr, motion, capacity: POOL_CAP, count: 0 };
}

function createHeadlightTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const grad = ctx.createRadialGradient(32, 118, 2, 32, 62, 64);
    grad.addColorStop(0.0, 'rgba(255, 244, 204, 0.85)');
    grad.addColorStop(0.35, 'rgba(255, 232, 168, 0.42)');
    grad.addColorStop(0.75, 'rgba(255, 218, 140, 0.10)');
    grad.addColorStop(1.0, 'rgba(255, 218, 140, 0.0)');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 64, 128);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

/**
 * GPU-instanced renderer for moving Kyiv traffic.
 * Reuses the shared `VehicleGeometrySet` from Phase 4 (does NOT dispose it).
 * Includes a 1-draw-call additive ground headlight beam pool at night (zero SpotLights).
 */
export class TrafficRenderer {
  public readonly group = new THREE.Group();

  private readonly catalog: VehicleGeometrySet['catalog']['vehicles'];
  private readonly material: THREE.ShaderMaterial;
  private readonly lod0Pools: TrafficPool[] = [];
  private readonly lod1Pools: TrafficPool[] = [];
  private readonly beamMesh: THREE.InstancedMesh;
  private readonly beamMat: THREE.MeshBasicMaterial;
  private readonly beamTex: THREE.CanvasTexture;

  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;
  private activeVehicles = 0;
  private visibleVehicles = 0;

  private readonly scratchInterp: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchPos = new THREE.Vector3();
  private readonly scratchEuler = new THREE.Euler(0, 0, 0, 'YXZ');
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchScale = new THREE.Vector3(1, 1, 1);
  private readonly scratchMat = new THREE.Matrix4();
  private readonly scratchBeamRotX = new THREE.Quaternion().setFromAxisAngle(
    new THREE.Vector3(1, 0, 0),
    -Math.PI / 2,
  );
  private readonly scratchBeamScale = new THREE.Vector3(1, 1, 1);
  private readonly scratchBeamPos = new THREE.Vector3();
  private readonly scratchBeamQuat = new THREE.Quaternion();
  private readonly scratchUp = new THREE.Vector3(0, 1, 0);

  public constructor(
    lib: VehicleGeometrySet,
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality = 'high',
  ) {
    this.catalog = lib.catalog.vehicles;
    this.group.name = 'kyiv_moving_traffic_group';
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];

    this.material = new THREE.ShaderMaterial({
      name: 'kyiv_moving_traffic',
      defines: { MOVING_CAR: 1 },
      vertexShader: vehicleVert,
      fragmentShader: vehicleFrag,
      vertexColors: true,
      // Downloaded models mix triangle windings; the shader flips back faces.
      side: THREE.DoubleSide,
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
      const p0 = createTrafficPool(g0, this.material, `traffic_${entry.id}_lod0`);
      const p1 = createTrafficPool(g1, this.material, `traffic_${entry.id}_lod1`);
      this.group.add(p0.mesh);
      this.group.add(p1.mesh);
      this.lod0Pools.push(p0);
      this.lod1Pools.push(p1);
    }

    this.beamTex = createHeadlightTexture();
    const beamGeom = new THREE.PlaneGeometry(4.2, 11.5);
    this.beamMat = new THREE.MeshBasicMaterial({
      map: this.beamTex,
      transparent: true,
      opacity: 0,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.beamMesh = new THREE.InstancedMesh(beamGeom, this.beamMat, MAX_BEAMS);
    this.beamMesh.name = 'traffic_headlight_beams';
    this.beamMesh.count = 0;
    this.beamMesh.frustumCulled = false;
    this.beamMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.group.add(this.beamMesh);
  }

  public setQuality(quality: EnvironmentQuality): void {
    this.preset = ENVIRONMENT_QUALITY_PRESETS[quality];
  }

  public getStats(): { activeVehicles: number; visibleVehicles: number } {
    return { activeVehicles: this.activeVehicles, visibleVehicles: this.visibleVehicles };
  }

  public update(sim: TrafficSimulation, camera: THREE.PerspectiveCamera, night: number): void {
    const agents = sim.getAgents();
    const alpha = sim.getAlpha();
    const flash = sim.getSimTime() % 0.8 < 0.4;
    const camX = camera.position.x;
    const camZ = camera.position.z;
    const maxDistSq = this.preset.trafficMaxDist * this.preset.trafficMaxDist;
    const lod0DistSq = this.preset.vehicleLod0Dist * this.preset.vehicleLod0Dist;

    for (let i = 0; i < this.lod0Pools.length; i += 1) {
      this.lod0Pools[i]!.count = 0;
      this.lod1Pools[i]!.count = 0;
    }

    let beamCount = 0;
    let visCount = 0;
    let actCount = 0;

    for (let i = 0; i < agents.length; i += 1) {
      const a = agents[i]!;
      if (!a.active) continue;
      actCount += 1;

      const { yaw, pitch } = sim.interpolatePose(a, alpha, this.scratchInterp);
      const dx = this.scratchInterp.x - camX;
      const dz = this.scratchInterp.z - camZ;
      const dSq = dx * dx + dz * dz;
      if (dSq > maxDistSq) continue;

      const pool = dSq <= lod0DistSq ? this.lod0Pools[a.kind] : this.lod1Pools[a.kind];
      if (!pool || pool.count >= pool.capacity) continue;

      const idx = pool.count++;
      this.scratchPos.set(this.scratchInterp.x, this.scratchInterp.y, this.scratchInterp.z);
      this.scratchEuler.set(pitch, yaw, 0, 'YXZ');
      this.scratchQuat.setFromEuler(this.scratchEuler);
      this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
      pool.mesh.setMatrixAt(idx, this.scratchMat);

      const rgb = VEHICLE_PALETTE_SRGB[a.colorIdx] ?? VEHICLE_PALETTE_SRGB[0]!;
      const m4 = idx * 4;
      pool.meta[m4] = rgb[0];
      pool.meta[m4 + 1] = rgb[1];
      pool.meta[m4 + 2] = rgb[2];
      // 2.0 = moving normal, 3.0 = moving braking (bright red brake lights day & night)
      pool.meta[m4 + 3] = a.braking ? 3.0 : 2.0;
      const travel = a.prevTravel + alpha * (a.travel - a.prevTravel);
      const { wheelRadius, halfWheelbase } = this.catalog[a.kind]!;
      pool.motion.setXYZW(idx, travel / wheelRadius, wheelRadius, halfWheelbase, flash ? a.indicator : 0);
      visCount += 1;

      if (night > 0.08 && dSq <= BEAM_MAX_DIST_SQ && beamCount < MAX_BEAMS) {
        const fx = -Math.sin(yaw);
        const fz = -Math.cos(yaw);
        this.scratchBeamPos.set(
          this.scratchInterp.x + fx * 6.8,
          this.scratchInterp.y + 0.14,
          this.scratchInterp.z + fz * 6.8,
        );
        this.scratchBeamQuat.setFromAxisAngle(this.scratchUp, yaw).multiply(this.scratchBeamRotX);
        this.scratchMat.compose(this.scratchBeamPos, this.scratchBeamQuat, this.scratchBeamScale);
        this.beamMesh.setMatrixAt(beamCount++, this.scratchMat);
      }
    }

    for (let i = 0; i < this.lod0Pools.length; i += 1) {
      const p0 = this.lod0Pools[i]!;
      p0.mesh.count = p0.count;
      p0.mesh.visible = p0.count > 0;
      if (p0.count > 0) {
        p0.mesh.instanceMatrix.needsUpdate = true;
        p0.motion.needsUpdate = true;
        p0.metaAttr.needsUpdate = true;
      }
      const p1 = this.lod1Pools[i]!;
      p1.mesh.count = p1.count;
      p1.mesh.visible = p1.count > 0;
      if (p1.count > 0) {
        p1.mesh.instanceMatrix.needsUpdate = true;
        p1.motion.needsUpdate = true;
        p1.metaAttr.needsUpdate = true;
      }
    }

    this.beamMat.opacity = night * 0.42;
    this.beamMesh.count = beamCount;
    this.beamMesh.visible = beamCount > 0 && night > 0.08;
    if (beamCount > 0) {
      this.beamMesh.instanceMatrix.needsUpdate = true;
    }

    this.activeVehicles = actCount;
    this.visibleVehicles = visCount;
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
    this.beamMesh.removeFromParent();
    this.beamMesh.geometry.dispose();
    this.beamMat.dispose();
    this.beamTex.dispose();
    this.material.dispose();
  }
}
