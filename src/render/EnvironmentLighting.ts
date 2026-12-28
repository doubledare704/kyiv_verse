import type { StreetGrade } from '../world/environment/StreetGrade.ts';
import lightPoolVert from '../shaders/lightPool.vert?raw';
import lightPoolFrag from '../shaders/lightPool.frag?raw';
import { lampWarmth } from './StreetLighting.ts';
import * as THREE from 'three';
import type {
  ParsedPropTile,
  PropCatalog,
} from '../world/environment/EnvironmentTypes.ts';
import type { SharedWashUniforms } from './types.ts';

const MAX_POOLS = 320;
const POOL_RADIUS = 190;

/**
 * Lightweight nighttime environmental lighting:
 * 1) One additive `InstancedMesh` drawing soft radial light pools under active street lamps (1 draw call).
 * 2) Feeds the 6 closest street lamps into `wash.frag`'s existing `lantern[0..5]` / `flare[0..5]` uniforms
 *    so nearby buildings, trees, and the player receive real warm/cool illumination with zero PointLights.
 */
export class EnvironmentLighting {
  public readonly group = new THREE.Group();

  private readonly sharedUniforms: SharedWashUniforms;
  private readonly lampFlags: readonly boolean[];
  private readonly lampHeights: readonly number[];
  private readonly fixtureWarmth: readonly number[];
  private readonly armOffset: readonly number[];
  private readonly tiles = new Map<string, ParsedPropTile>();

  private readonly poolMesh: THREE.InstancedMesh;
  private readonly poolMaterial: THREE.ShaderMaterial;
  private readonly poolColors: Float32Array;
  private readonly poolColorAttr: THREE.InstancedBufferAttribute;

  private lastX = Infinity;
  private lastZ = Infinity;
  private lastNight = -1;

  // Scratch buffers for top-6 closest lamps (zero hot-loop allocations)
  private readonly nearDistSq = new Float64Array(6);
  private readonly nearX = new Float64Array(6);
  private readonly nearY = new Float64Array(6);
  private readonly nearZ = new Float64Array(6);
  private readonly nearWarm = new Float64Array(6);
  private readonly streetGrade: StreetGrade;
  private readonly groundNormal = new THREE.Vector3();
  private readonly lightColor = new THREE.Vector3();
  private readonly scratchMat = new THREE.Matrix4();
  private readonly scratchPos = new THREE.Vector3();
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchScale = new THREE.Vector3();

  public constructor(sharedUniforms: SharedWashUniforms, catalog: PropCatalog, streetGrade: StreetGrade) {
    this.streetGrade = streetGrade;
    this.group.name = 'kyiv_env_light_pools';
    this.sharedUniforms = sharedUniforms;
    this.lampFlags = catalog.props.map((p) => p.isLamp);
    this.lampHeights = catalog.props.map((p) => p.lightHeight);
    this.fixtureWarmth = catalog.props.map((p) => p.lightWarmth);
    // Single arms extend along local -Z after glTF export. Double arms share a central pool.
    this.armOffset = catalog.props.map((p) =>
      p.id === 'lamp_avenue_single' ? 2.45 : p.id === 'lamp_residential' ? 1.32 : 0,
    );

    const geom = new THREE.PlaneGeometry(1, 1);
    geom.rotateX(-Math.PI * 0.5);
    this.poolColors = new Float32Array(MAX_POOLS * 3);
    this.poolColorAttr = new THREE.InstancedBufferAttribute(this.poolColors, 3);
    this.poolColorAttr.setUsage(THREE.DynamicDrawUsage);
    geom.setAttribute('aPoolColor', this.poolColorAttr);

    this.poolMaterial = new THREE.ShaderMaterial({
      name: 'kyiv_ground_light_pools',
      vertexShader: lightPoolVert,
      fragmentShader: lightPoolFrag,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: {
        night: sharedUniforms.night,
      },
    });

    this.poolMesh = new THREE.InstancedMesh(geom, this.poolMaterial, MAX_POOLS);
    this.poolMesh.count = 0;
    this.poolMesh.frustumCulled = false;
    this.poolMesh.renderOrder = 2;
    this.poolMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.group.add(this.poolMesh);
  }

  private colorFor(warmth: number): THREE.Vector3 {
    return this.lightColor.set(0.65 + warmth * 0.65, 0.86 - warmth * 0.14, 1.1 - warmth * 0.82);
  }

  public addTile(tile: ParsedPropTile): void {
    this.tiles.set(tile.id, tile);
    this.lastX = Infinity;
  }

  public removeTile(tileId: string): void {
    if (this.tiles.delete(tileId)) {
      this.lastX = Infinity;
    }
  }

  public update(playerX: number, playerZ: number): void {
    const night = this.sharedUniforms.night.value;
    if (night < 0.02) {
      if (this.lastNight >= 0.02) {
        this.lastNight = night;
        this.poolMesh.count = 0;
        this.poolMesh.visible = false;
        this.sharedUniforms.lightCount.value = 0;
      }
      return;
    }

    const moved =
      Math.abs(playerX - this.lastX) > 6 ||
      Math.abs(playerZ - this.lastZ) > 6 ||
      this.lastNight < 0.02;

    if (!moved) {
      if (night !== this.lastNight) {
        this.lastNight = night;
        for (let i = 0; i < this.sharedUniforms.lightCount.value; i += 1) {
          this.sharedUniforms.flare.value[i]!.w = 1.35 * night;
        }
      }
      return;
    }
    this.lastX = playerX;
    this.lastZ = playerZ;
    this.lastNight = night;

    for (let i = 0; i < 6; i += 1) {
      this.nearDistSq[i] = Infinity;
    }
    let poolCount = 0;
    const poolSq = POOL_RADIUS * POOL_RADIUS;

    for (const tile of this.tiles.values()) {
      for (let ci = 0; ci < tile.cells.length; ci += 1) {
        const cell = tile.cells[ci]!;
        if (cell.propCount === 0) continue;
        const dxc = Math.abs(cell.centerX - playerX);
        const dzc = Math.abs(cell.centerZ - playerZ);
        if (dxc > POOL_RADIUS + 110 || dzc > POOL_RADIUS + 110) continue;

        const end = cell.propOffset + cell.propCount;
        for (let i = cell.propOffset; i < end; i += 1) {
          const kind = tile.propKind[i]!;
          if (!this.lampFlags[kind]) continue;
          const p3 = i * 3;
          const x = tile.propPos[p3]!;
          const y = tile.propPos[p3 + 1]!;
          const z = tile.propPos[p3 + 2]!;
          const dx = x - playerX;
          const dz = z - playerZ;
          const dSq = dx * dx + dz * dz;
          if (dSq > poolSq) continue;

          const warm = lampWarmth(x, z, this.fixtureWarmth[kind]!);
          const scale = tile.propScale[i]!;
          const offset = this.armOffset[kind]! * scale;
          const lightX = x - offset * Math.sin(tile.propYaw[i]!);
          const lightZ = z - offset * Math.cos(tile.propYaw[i]!);
          const height = this.lampHeights[kind]! * scale;
          if (poolCount < MAX_POOLS) {
            const diameter = 8 + height * 1.2;
            this.scratchQuat.identity();
            this.scratchPos.set(lightX, y + 0.14, lightZ);
            if (dSq < 70 * 70 && this.streetGrade(x, y, z, this.groundNormal)) {
              const fade = THREE.MathUtils.smoothstep(dSq, 50 * 50, 70 * 70);
              const n = this.groundNormal.lerp(this.up, fade).normalize();
              this.scratchQuat.setFromUnitVectors(this.up, n);
              this.scratchPos.y -= ((lightX - x) * n.x + (lightZ - z) * n.z) / n.y;
            }
            this.scratchScale.set(diameter, 1, diameter);
            this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
            this.poolMesh.setMatrixAt(poolCount, this.scratchMat);

            this.colorFor(warm).toArray(this.poolColors, poolCount * 3);
            poolCount += 1;
          }

          // Maintain top-6 closest lamps for wash.frag dynamic lamplight()
          if (dSq < this.nearDistSq[5]!) {
            let slot = 5;
            while (slot > 0 && dSq < this.nearDistSq[slot - 1]!) {
              this.nearDistSq[slot] = this.nearDistSq[slot - 1]!;
              this.nearX[slot] = this.nearX[slot - 1]!;
              this.nearY[slot] = this.nearY[slot - 1]!;
              this.nearZ[slot] = this.nearZ[slot - 1]!;
              this.nearWarm[slot] = this.nearWarm[slot - 1]!;
              slot -= 1;
            }
            this.nearDistSq[slot] = dSq;
            this.nearX[slot] = lightX;
            this.nearY[slot] = y + height;
            this.nearZ[slot] = lightZ;
            this.nearWarm[slot] = warm;
          }
        }
      }
    }

    this.poolMesh.count = poolCount;
    this.poolMesh.visible = poolCount > 0;
    if (poolCount > 0) {
      this.poolMesh.instanceMatrix.needsUpdate = true;
      this.poolColorAttr.needsUpdate = true;
    }

    const lanterns = this.sharedUniforms.lantern.value;
    const flares = this.sharedUniforms.flare.value;
    let activeLights = 0;
    for (let i = 0; i < 6; i += 1) {
      if (this.nearDistSq[i]! === Infinity) break;
      const color = this.colorFor(this.nearWarm[i]!);
      lanterns[i]?.set(this.nearX[i]!, this.nearY[i]!, this.nearZ[i]!, 1 / (26 * 26));
      flares[i]?.set(color.x, color.y, color.z, 1.35 * night);
      activeLights += 1;
    }
    this.sharedUniforms.lightCount.value = activeLights;
  }

  public dispose(): void {
    this.poolMesh.removeFromParent();
    this.poolMesh.geometry.dispose();
    this.poolMaterial.dispose();
    this.sharedUniforms.lightCount.value = 0;
    this.tiles.clear();
  }
}
