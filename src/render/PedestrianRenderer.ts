import * as THREE from 'three';
import pedestrianVert from '../shaders/pedestrian.vert?raw';
import pedestrianFrag from '../shaders/pedestrian.frag?raw';
import type { MutableVec3 } from '../physics/contracts.ts';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
  type QualityPresetConfig,
} from '../world/environment/EnvironmentTypes.ts';
import {
  PEDESTRIAN_MAX_AGENTS,
  type PedestrianSimulation,
} from '../world/pedestrians/PedestrianSimulation.ts';
import type { PedestrianBody } from '../world/pedestrians/PedestrianLoader.ts';
import {
  FLOATS_PER_BONE,
  PEDESTRIAN_BONES,
  WALK_ROWS,
  buildWalkTable,
} from '../world/pedestrians/walkCycle.ts';
import type { SharedWashUniforms } from './types.ts';

/** Beyond this the far mesh (~1.4k triangles) is indistinguishable from the near one (~8k). */
const LOD0_DIST_SQ = 30 * 30;

/** Every visible copy of one body at one level of detail: a single draw call. */
class Batch {
  public count = 0;
  public readonly mesh: THREE.InstancedMesh;
  private readonly walk: THREE.InstancedBufferAttribute;
  private readonly matrixRange = { start: 0, count: 0 };
  private readonly walkRange = { start: 0, count: 0 };

  public constructor(name: string, geometry: THREE.BufferGeometry, material: THREE.Material) {
    this.walk = new THREE.InstancedBufferAttribute(new Float32Array(PEDESTRIAN_MAX_AGENTS * 2), 2);
    this.walk.setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute('aWalk', this.walk);
    this.mesh = new THREE.InstancedMesh(geometry, material, PEDESTRIAN_MAX_AGENTS);
    this.mesh.name = name;
    this.mesh.count = 0;
    this.mesh.visible = false;
    this.mesh.frustumCulled = false;
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  }

  public add(matrix: THREE.Matrix4, walkPhase: number, strideAmp: number): void {
    this.mesh.setMatrixAt(this.count, matrix);
    this.walk.setXY(this.count, walkPhase, strideAmp);
    this.count += 1;
  }

  public commit(): void {
    this.mesh.count = this.count;
    this.mesh.visible = this.count > 0;
    if (this.count === 0) return;
    this.matrixRange.count = this.count * 16;
    this.mesh.instanceMatrix.updateRanges[0] = this.matrixRange;
    this.mesh.instanceMatrix.needsUpdate = true;
    this.walkRange.count = this.count * 2;
    this.walk.updateRanges[0] = this.walkRange;
    this.walk.needsUpdate = true;
  }
}

/**
 * GPU-instanced pedestrian crowd: one draw call per body and level of detail.
 * The walk is a bone table per body, sampled in `pedestrian.vert` (zero CPU skinning).
 */
export class PedestrianRenderer {
  public readonly group = new THREE.Group();

  private readonly batches: Batch[][] = [];
  private readonly materials: THREE.ShaderMaterial[] = [];
  private readonly boneMaps: THREE.DataTexture[] = [];

  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;
  private activeCount = 0;
  private visibleCount = 0;

  private readonly scratchInterp: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchPos = new THREE.Vector3();
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchScale = new THREE.Vector3(1, 1, 1);
  private readonly scratchUp = new THREE.Vector3(0, 1, 0);
  private readonly scratchMat = new THREE.Matrix4();

  public constructor(
    bodies: readonly PedestrianBody[],
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality = 'high',
  ) {
    this.group.name = 'kyiv_pedestrians_group';
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];

    for (const body of bodies) {
      const boneMap = new THREE.DataTexture(
        buildWalkTable(body.joints),
        (PEDESTRIAN_BONES * FLOATS_PER_BONE) / 4,
        WALK_ROWS,
        THREE.RGBAFormat,
        THREE.FloatType,
      );
      boneMap.needsUpdate = true;
      const material = new THREE.ShaderMaterial({
        name: `kyiv_pedestrian_${body.id}`,
        vertexShader: pedestrianVert,
        fragmentShader: pedestrianFrag,
        // Scanned meshes have open seams where limbs were separated.
        side: THREE.DoubleSide,
        uniforms: {
          boneMap: { value: boneMap },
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
      const lods = body.lods.map((geometry, lod) => new Batch(`kyiv_pedestrians_${body.id}_lod${lod}`, geometry, material));
      for (const batch of lods) this.group.add(batch.mesh);
      this.batches.push(lods);
      this.materials.push(material);
      this.boneMaps.push(boneMap);
    }
  }

  public setQuality(quality: EnvironmentQuality): void {
    this.preset = ENVIRONMENT_QUALITY_PRESETS[quality];
  }

  public getStats(): { activePedestrians: number; visiblePedestrians: number } {
    return { activePedestrians: this.activeCount, visiblePedestrians: this.visibleCount };
  }

  public update(sim: PedestrianSimulation, camera: THREE.PerspectiveCamera): void {
    const agents = sim.getAgents();
    const alpha = sim.getAlpha();
    const camX = camera.position.x;
    const camZ = camera.position.z;
    const maxDistSq = this.preset.pedestrianMaxDist * this.preset.pedestrianMaxDist;

    let actCount = 0;
    let visCount = 0;
    for (const lods of this.batches) for (const batch of lods) batch.count = 0;

    for (let i = 0; i < agents.length; i += 1) {
      const a = agents[i]!;
      if (!a.active) continue;
      actCount += 1;

      const { yaw, walkPhase, strideAmp } = sim.interpolatePose(a, alpha, this.scratchInterp);
      const dx = this.scratchInterp.x - camX;
      const dz = this.scratchInterp.z - camZ;
      const distSq = dx * dx + dz * dz;
      if (distSq > maxDistSq) continue;
      const batch = this.batches[a.bodyIdx % this.batches.length]?.[distSq < LOD0_DIST_SQ ? 0 : 1];
      if (!batch) continue;

      visCount += 1;
      this.scratchPos.set(this.scratchInterp.x, this.scratchInterp.y, this.scratchInterp.z);
      this.scratchQuat.setFromAxisAngle(this.scratchUp, yaw);
      // Uniform scale: the simulation lengthens the stride to match.
      this.scratchScale.setScalar(a.heightScale);
      this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
      batch.add(this.scratchMat, walkPhase, strideAmp);
    }

    for (const lods of this.batches) for (const batch of lods) batch.commit();
    this.activeCount = actCount;
    this.visibleCount = visCount;
  }

  public dispose(): void {
    this.group.removeFromParent();
    for (const lods of this.batches) for (const batch of lods) batch.mesh.geometry.dispose();
    for (const material of this.materials) material.dispose();
    for (const boneMap of this.boneMaps) boneMap.dispose();
  }
}
