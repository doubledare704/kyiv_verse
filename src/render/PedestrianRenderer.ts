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
import type { SharedWashUniforms } from './types.ts';

// Varied Kyiv coat / jacket palette (sRGB)
const COAT_PALETTE_SRGB: readonly (readonly [number, number, number])[] = [
  [0.20, 0.22, 0.26], // wool charcoal
  [0.72, 0.58, 0.42], // camel trench
  [0.30, 0.36, 0.26], // olive parka
  [0.48, 0.16, 0.20], // burgundy coat
  [0.16, 0.23, 0.38], // navy pea coat
  [0.44, 0.48, 0.54], // slate puffer
  [0.82, 0.64, 0.18], // mustard raincoat
  [0.78, 0.74, 0.68], // cream knit
  [0.34, 0.20, 0.34], // plum wool
  [0.18, 0.34, 0.26], // forest green
  [0.64, 0.30, 0.20], // warm rust
  [0.28, 0.42, 0.58], // denim blue
];

// Varied pants / jeans palette (sRGB)
const PANTS_PALETTE_SRGB: readonly (readonly [number, number, number])[] = [
  [0.18, 0.24, 0.36], // dark jeans
  [0.14, 0.14, 0.16], // black
  [0.28, 0.30, 0.33], // charcoal
  [0.48, 0.42, 0.34], // khaki
  [0.16, 0.20, 0.30], // navy
  [0.32, 0.24, 0.20], // brown
];

interface PartSpec {
  readonly width: number;
  readonly height: number;
  readonly depth: number;
  readonly centerX: number;
  readonly centerY: number;
  readonly centerZ: number;
  readonly partId: number;
  readonly side: number;
  readonly pivotX: number;
  readonly pivotY: number;
  readonly pivotZ: number;
}

/**
 * Builds a single compact low-poly stylized humanoid BufferGeometry (head, torso,
 * left/right arms, left/right legs = 6 boxes = 72 triangles) with `aPart` and `aPivot`
 * vertex attributes so `pedestrian.vert` animates walking gait on the GPU.
 */
function buildHumanoidGeometry(): THREE.BufferGeometry {
  const parts: readonly PartSpec[] = [
    // Head
    {
      width: 0.22, height: 0.24, depth: 0.22,
      centerX: 0, centerY: 1.62, centerZ: 0,
      partId: 0, side: 0, pivotX: 0, pivotY: 1.50, pivotZ: 0,
    },
    // Torso (coat/jacket)
    {
      width: 0.38, height: 0.58, depth: 0.22,
      centerX: 0, centerY: 1.19, centerZ: 0,
      partId: 1, side: 0, pivotX: 0, pivotY: 1.19, pivotZ: 0,
    },
    // Left arm
    {
      width: 0.12, height: 0.56, depth: 0.12,
      centerX: -0.25, centerY: 1.15, centerZ: 0,
      partId: 2, side: -1, pivotX: -0.25, pivotY: 1.42, pivotZ: 0,
    },
    // Right arm
    {
      width: 0.12, height: 0.56, depth: 0.12,
      centerX: 0.25, centerY: 1.15, centerZ: 0,
      partId: 2, side: 1, pivotX: 0.25, pivotY: 1.42, pivotZ: 0,
    },
    // Left leg
    {
      width: 0.14, height: 0.88, depth: 0.14,
      centerX: -0.10, centerY: 0.44, centerZ: 0,
      partId: 3, side: -1, pivotX: -0.10, pivotY: 0.88, pivotZ: 0,
    },
    // Right leg
    {
      width: 0.14, height: 0.88, depth: 0.14,
      centerX: 0.10, centerY: 0.44, centerZ: 0,
      partId: 3, side: 1, pivotX: 0.10, pivotY: 0.88, pivotZ: 0,
    },
  ];

  let totalVerts = 0;
  const boxes = parts.map((spec) => {
    const box = new THREE.BoxGeometry(spec.width, spec.height, spec.depth).toNonIndexed();
    box.translate(spec.centerX, spec.centerY, spec.centerZ);
    const count = box.getAttribute('position').count;
    totalVerts += count;
    return { spec, box, count };
  });

  const positions = new Float32Array(totalVerts * 3);
  const normals = new Float32Array(totalVerts * 3);
  const partAttr = new Float32Array(totalVerts * 2);
  const pivotAttr = new Float32Array(totalVerts * 3);

  let offset = 0;
  for (const { spec, box, count } of boxes) {
    const pos = box.getAttribute('position') as THREE.BufferAttribute;
    const norm = box.getAttribute('normal') as THREE.BufferAttribute;
    positions.set(pos.array as Float32Array, offset * 3);
    normals.set(norm.array as Float32Array, offset * 3);
    for (let i = 0; i < count; i += 1) {
      const v2 = (offset + i) * 2;
      partAttr[v2] = spec.partId;
      partAttr[v2 + 1] = spec.side;

      const v3 = (offset + i) * 3;
      pivotAttr[v3] = spec.pivotX;
      pivotAttr[v3 + 1] = spec.pivotY;
      pivotAttr[v3 + 2] = spec.pivotZ;
    }
    offset += count;
    box.dispose();
  }

  const merged = new THREE.BufferGeometry();
  merged.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  merged.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
  merged.setAttribute('aPart', new THREE.BufferAttribute(partAttr, 2));
  merged.setAttribute('aPivot', new THREE.BufferAttribute(pivotAttr, 3));
  merged.computeBoundingSphere();
  return merged;
}

/**
 * Single-draw-call GPU-instanced pedestrian crowd renderer.
 * Arm/leg walking animation runs entirely in `pedestrian.vert` (zero CPU skinning).
 */
export class PedestrianRenderer {
  public readonly group = new THREE.Group();

  private readonly material: THREE.ShaderMaterial;
  private readonly mesh: THREE.InstancedMesh;
  private readonly coatData: Float32Array;
  private readonly coatAttr: THREE.InstancedBufferAttribute;
  private readonly pantsData: Float32Array;
  private readonly pantsAttr: THREE.InstancedBufferAttribute;

  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;
  private activeCount = 0;
  private visibleCount = 0;

  private readonly scratchInterp: MutableVec3 = { x: 0, y: 0, z: 0 };
  private readonly scratchPos = new THREE.Vector3();
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchScale = new THREE.Vector3(1, 1, 1);
  private readonly scratchUp = new THREE.Vector3(0, 1, 0);
  private readonly scratchMat = new THREE.Matrix4();
  private readonly matrixRange = { start: 0, count: 0 };
  private readonly coatRange = { start: 0, count: 0 };
  private readonly pantsRange = { start: 0, count: 0 };

  public constructor(
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality = 'high',
  ) {
    this.group.name = 'kyiv_pedestrians_group';
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];

    this.material = new THREE.ShaderMaterial({
      name: 'kyiv_pedestrians',
      vertexShader: pedestrianVert,
      fragmentShader: pedestrianFrag,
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

    const geom = buildHumanoidGeometry();
    this.coatData = new Float32Array(PEDESTRIAN_MAX_AGENTS * 4);
    this.coatAttr = new THREE.InstancedBufferAttribute(this.coatData, 4);
    this.coatAttr.setUsage(THREE.DynamicDrawUsage);
    geom.setAttribute('aInstCoat', this.coatAttr);

    this.pantsData = new Float32Array(PEDESTRIAN_MAX_AGENTS * 4);
    this.pantsAttr = new THREE.InstancedBufferAttribute(this.pantsData, 4);
    this.pantsAttr.setUsage(THREE.DynamicDrawUsage);
    geom.setAttribute('aInstPants', this.pantsAttr);

    this.mesh = new THREE.InstancedMesh(geom, this.material, PEDESTRIAN_MAX_AGENTS);
    this.mesh.name = 'kyiv_pedestrians_instanced';
    this.mesh.count = 0;
    this.mesh.frustumCulled = false;
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.group.add(this.mesh);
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

    for (let i = 0; i < agents.length; i += 1) {
      const a = agents[i]!;
      if (!a.active) continue;
      actCount += 1;

      const { yaw, walkPhase, strideAmp } = sim.interpolatePose(a, alpha, this.scratchInterp);
      const dx = this.scratchInterp.x - camX;
      const dz = this.scratchInterp.z - camZ;
      if (dx * dx + dz * dz > maxDistSq) continue;

      const idx = visCount++;
      this.scratchPos.set(this.scratchInterp.x, this.scratchInterp.y, this.scratchInterp.z);
      this.scratchQuat.setFromAxisAngle(this.scratchUp, yaw);
      const h = a.heightScale;
      this.scratchScale.set(0.95 + (h - 0.95) * 0.4, h, 0.95 + (h - 0.95) * 0.4);
      this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
      this.mesh.setMatrixAt(idx, this.scratchMat);

      const c4 = idx * 4;
      const coat = COAT_PALETTE_SRGB[a.coatColorIdx] ?? COAT_PALETTE_SRGB[0]!;
      this.coatData[c4] = coat[0];
      this.coatData[c4 + 1] = coat[1];
      this.coatData[c4 + 2] = coat[2];
      this.coatData[c4 + 3] = walkPhase;

      const pants = PANTS_PALETTE_SRGB[a.pantsColorIdx] ?? PANTS_PALETTE_SRGB[0]!;
      this.pantsData[c4] = pants[0];
      this.pantsData[c4 + 1] = pants[1];
      this.pantsData[c4 + 2] = pants[2];
      this.pantsData[c4 + 3] = strideAmp;
    }

    this.mesh.count = visCount;
    this.mesh.visible = visCount > 0;
    if (visCount > 0) {
      this.matrixRange.count = visCount * 16;
      this.mesh.instanceMatrix.updateRanges[0] = this.matrixRange;
      this.mesh.instanceMatrix.needsUpdate = true;

      this.coatRange.count = visCount * 4;
      this.coatAttr.updateRanges[0] = this.coatRange;
      this.coatAttr.needsUpdate = true;

      this.pantsRange.count = visCount * 4;
      this.pantsAttr.updateRanges[0] = this.pantsRange;
      this.pantsAttr.needsUpdate = true;
    }

    this.activeCount = actCount;
    this.visibleCount = visCount;
  }

  public dispose(): void {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose();
    this.material.dispose();
  }
}
