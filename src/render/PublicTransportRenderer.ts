import * as THREE from 'three';
import vehicleVert from '../shaders/vehicle.vert?raw';
import vehicleFrag from '../shaders/vehicle.frag?raw';
import type { MutableVec3 } from '../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
  type QualityPresetConfig,
} from '../world/environment/EnvironmentTypes.ts';
import type {
  ParsedTransitRoutes,
  PublicTransportSimulation,
  TransitGeometrySet,
} from '../world/traffic/PublicTransport.ts';
import type { PlatformClearance, TramPlatform } from '../world/traffic/TramPlatforms.ts';
import { TransitCorridors } from './TransitCorridors.ts';
import type { SharedWashUniforms } from './types.ts';

const POOL_CAP = 24;
const MAX_BEAMS = 40;
const BEAM_MAX_DIST_SQ = 220 * 220;
const LOD0_DIST_SQ = 180 * 180;

interface TransitPool {
  readonly mesh: THREE.InstancedMesh;
  readonly meta: Float32Array;
  readonly metaAttr: THREE.InstancedBufferAttribute;
  readonly left: THREE.InstancedBufferAttribute;
  readonly right: THREE.InstancedBufferAttribute;
  readonly capacity: number;
  count: number;
}

function createTransitPool(
  sourceGeom: THREE.BufferGeometry,
  material: THREE.ShaderMaterial,
  name: string,
): TransitPool {
  const geom = sourceGeom.clone();
  // Normalize each front/rear LED panel by its physical height. Front faces -Z.
  const pos = geom.getAttribute('position');
  const parts = geom.getAttribute('_veh');
  const panel = new THREE.BufferAttribute(new Float32Array(pos.count * 2), 2);
  for (const side of [-1, 1]) {
    const indices: number[] = [];
    let low = Infinity;
    let high = -Infinity;
    for (let i = 0; i < pos.count; i++) {
      if (Math.abs(parts.getX(i) - 5) > 0.1 || pos.getZ(i) * side <= 0) continue;
      indices.push(i);
      low = Math.min(low, pos.getY(i));
      high = Math.max(high, pos.getY(i));
    }
    const height = Math.max(0.01, high - low);
    for (const i of indices) {
      panel.setXY(i, side * pos.getX(i) / height, (pos.getY(i) - low) / height - 0.5);
    }
  }
  geom.setAttribute('aPanel', panel);
  const left = new THREE.InstancedBufferAttribute(new Float32Array(POOL_CAP * 3), 3);
  const right = new THREE.InstancedBufferAttribute(new Float32Array(POOL_CAP * 3), 3);
  geom.setAttribute('aLeftContact', left);
  geom.setAttribute('aRightContact', right);
  const meta = new Float32Array(POOL_CAP * 4);
  const metaAttr = new THREE.InstancedBufferAttribute(meta, 4);
  metaAttr.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aInstMeta', metaAttr);

  const mesh = new THREE.InstancedMesh(geom, material, POOL_CAP);
  mesh.name = name;
  mesh.count = 0;
  mesh.frustumCulled = false;
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  return { mesh, meta, metaAttr, left, right, capacity: POOL_CAP, count: 0 };
}

function createBeamTexture(): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = 64;
  canvas.height = 128;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    const grad = ctx.createRadialGradient(32, 118, 2, 32, 58, 66);
    grad.addColorStop(0.0, 'rgba(255, 244, 204, 0.88)');
    grad.addColorStop(0.35, 'rgba(255, 232, 168, 0.44)');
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
 * GPU-instanced renderer for Kyiv buses, trolleybuses, marshrutkas, and trams.
 * 6 types × 2 LODs = 12 pools + 1-draw-call additive night headlight beam pool.
 */
export class PublicTransportRenderer {
  public readonly group = new THREE.Group();

  private readonly corridors: TransitCorridors;
  private readonly lib: TransitGeometrySet;
  private readonly material: THREE.ShaderMaterial;
  private readonly lod0Pools: TransitPool[] = [];
  private readonly lod1Pools: TransitPool[] = [];
  private readonly beamMesh: THREE.InstancedMesh;
  private readonly beamMat: THREE.MeshBasicMaterial;
  private readonly beamTex: THREE.CanvasTexture;
  private readonly halfLengths: readonly number[];

  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;
  private activeTransit = 0;
  private visibleTransit = 0;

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
    lib: TransitGeometrySet,
    routes: ParsedTransitRoutes,
    platforms: readonly TramPlatform[],
    clearance: PlatformClearance,
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality = 'high',
  ) {
    this.group.name = 'kyiv_public_transport_group';
    this.lib = lib;
    this.corridors = new TransitCorridors(routes, platforms, clearance);
    this.group.add(this.corridors.rails, this.corridors.wires, this.corridors.platforms);
    this.halfLengths = lib.catalog.transit.map((t) => t.length * 0.5);
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];

    this.material = new THREE.ShaderMaterial({
      name: 'kyiv_public_transport',
      defines: { TRANSIT: 1 },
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

    for (let i = 0; i < lib.catalog.transit.length; i += 1) {
      const entry = lib.catalog.transit[i];
      const g0 = lib.lod0[i];
      const g1 = lib.lod1[i];
      if (!entry || !g0 || !g1) continue;
      const p0 = createTransitPool(g0, this.material, `transit_${entry.id}_lod0`);
      const p1 = createTransitPool(g1, this.material, `transit_${entry.id}_lod1`);
      this.group.add(p0.mesh);
      this.group.add(p1.mesh);
      this.lod0Pools.push(p0);
      this.lod1Pools.push(p1);
    }

    this.beamTex = createBeamTexture();
    const beamGeom = new THREE.PlaneGeometry(5.2, 13.5);
    this.beamMat = new THREE.MeshBasicMaterial({
      map: this.beamTex,
      transparent: true,
      opacity: 0,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    this.beamMesh = new THREE.InstancedMesh(beamGeom, this.beamMat, MAX_BEAMS);
    this.beamMesh.name = 'transit_headlight_beams';
    this.beamMesh.count = 0;
    this.beamMesh.frustumCulled = false;
    this.beamMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.group.add(this.beamMesh);
  }

  public setQuality(quality: EnvironmentQuality): void {
    this.preset = ENVIRONMENT_QUALITY_PRESETS[quality];
  }

  public getStats(): { activeTransit: number; visibleTransit: number } {
    return { activeTransit: this.activeTransit, visibleTransit: this.visibleTransit };
  }

  public update(sim: PublicTransportSimulation, camera: THREE.PerspectiveCamera, night: number): void {
    const agents = sim.getAgents();
    const alpha = sim.getAlpha();
    const camX = camera.position.x;
    const camZ = camera.position.z;
    this.corridors.update(camX, camZ, this.preset.trafficMaxDist);
    const maxDistSq = Math.max(this.preset.trafficMaxDist + 180, 620) ** 2;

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

      const pool = dSq <= LOD0_DIST_SQ ? this.lod0Pools[a.mode] : this.lod1Pools[a.mode];
      if (!pool || pool.count >= pool.capacity) continue;

      const idx = pool.count++;
      this.scratchPos.set(this.scratchInterp.x, this.scratchInterp.y, this.scratchInterp.z);
      this.scratchEuler.set(pitch, yaw, 0, 'YXZ');
      this.scratchQuat.setFromEuler(this.scratchEuler);
      this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
      pool.mesh.setMatrixAt(idx, this.scratchMat);

      const m4 = idx * 4;
      pool.meta[m4] = a.routeNumber;
      pool.meta[m4 + 1] = a.mode === 2 ? 2 : 1;
      if (a.mode === 2) {
        const d = a.prevDist + (a.dist - a.prevDist) * alpha;
        const tip = this.scratchPos;
        this.corridors.contact(a.routeIdx, d, a.dir, -1, tip);
        pool.left.setXYZ(idx, tip.x, tip.y, tip.z);
        this.corridors.contact(a.routeIdx, d, a.dir, 1, tip);
        pool.right.setXYZ(idx, tip.x, tip.y, tip.z);
      }
      pool.meta[m4 + 2] = 1.0;
      pool.meta[m4 + 3] = a.braking ? 3.0 : 2.0;
      visCount += 1;

      if (night > 0.08 && dSq <= BEAM_MAX_DIST_SQ && beamCount < MAX_BEAMS) {
        const fx = -Math.sin(yaw);
        const fz = -Math.cos(yaw);
        const forwardOff = (this.halfLengths[a.mode] ?? 6.0) + 5.8;
        this.scratchBeamPos.set(
          this.scratchInterp.x + fx * forwardOff,
          this.scratchInterp.y + 0.16,
          this.scratchInterp.z + fz * forwardOff,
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
        p0.metaAttr.needsUpdate = true;
        if (i === 2) p0.left.needsUpdate = p0.right.needsUpdate = true;
      }
      const p1 = this.lod1Pools[i]!;
      p1.mesh.count = p1.count;
      p1.mesh.visible = p1.count > 0;
      if (p1.count > 0) {
        p1.mesh.instanceMatrix.needsUpdate = true;
        p1.metaAttr.needsUpdate = true;
        if (i === 2) p1.left.needsUpdate = p1.right.needsUpdate = true;
      }
    }

    this.beamMat.opacity = night * 0.48;
    this.beamMesh.count = beamCount;
    this.beamMesh.visible = beamCount > 0 && night > 0.08;
    if (beamCount > 0) {
      this.beamMesh.instanceMatrix.needsUpdate = true;
    }

    this.activeTransit = actCount;
    this.visibleTransit = visCount;
  }

  public dispose(): void {
    this.corridors.dispose();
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
    this.lib.dispose();
  }
}
