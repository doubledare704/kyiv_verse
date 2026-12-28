import { chooseTreeLod, includeGround, treeFits, VARIANT_COUNTS } from './VegetationLod.ts';
import { SeasonBlend } from './SeasonBlend.ts';
import * as THREE from 'three';
import vegetationVert from '../shaders/vegetation.vert?raw';
import vegetationFrag from '../shaders/vegetation.frag?raw';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  type EnvironmentQuality,
  type ParsedVegetationTile,
  type QualityPresetConfig,
  type Season,
} from '../world/environment/EnvironmentTypes.ts';
import type { VegetationGeometrySet } from '../world/environment/VegetationLoader.ts';
import type { SharedWashUniforms } from './types.ts';

const TREE_BUCKET_CAP = [700, 1400, 3200, 6000] as const;
const GROUND_BUCKET_CAP = 5000;
const CLUSTER_BUCKET_CAP = 3500;
const TWO_PI = Math.PI * 2;

interface InstancedPool {
  readonly mesh: THREE.InstancedMesh;
  readonly meta: Float32Array;
  readonly metaAttr: THREE.InstancedBufferAttribute;
  readonly capacity: number;
  readonly matrixRange: { start: number; count: number };
  readonly metaRange: { start: number; count: number };
  count: number;
}

function createPool(
  sourceGeometry: THREE.BufferGeometry,
  material: THREE.ShaderMaterial,
  capacity: number,
  name: string,
): InstancedPool {
  const geom = sourceGeometry.clone();
  const meta = new Float32Array(capacity * 4);
  const metaAttr = new THREE.InstancedBufferAttribute(meta, 4);
  metaAttr.setUsage(THREE.DynamicDrawUsage);
  geom.setAttribute('aInstMeta', metaAttr);

  const mesh = new THREE.InstancedMesh(geom, material, capacity);
  mesh.name = name;
  mesh.count = 0;
  mesh.frustumCulled = false; // We perform cell-level frustum culling ourselves.
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  return {
    mesh, meta, metaAttr, capacity, count: 0,
    matrixRange: { start: 0, count: 0 },
    metaRange: { start: 0, count: 0 },
  };
}

function flushPool(pool: InstancedPool): void {
  const { mesh, metaAttr, count, matrixRange, metaRange } = pool;
  mesh.count = count;
  mesh.visible = count > 0;
  if (!count) return;

  // Three clears updateRanges after upload. Reuse the same prefix descriptors on each rebuild.
  matrixRange.count = count * mesh.instanceMatrix.itemSize;
  metaRange.count = count * metaAttr.itemSize;
  mesh.instanceMatrix.updateRanges[0] = matrixRange;
  metaAttr.updateRanges[0] = metaRange;
  mesh.instanceMatrix.needsUpdate = true;
  metaAttr.needsUpdate = true;
}

function createClusterGeometry(): THREE.BufferGeometry {
  const geom = new THREE.OctahedronGeometry(1.0, 1);
  const pos = geom.getAttribute('position');
  const count = pos.count;
  const colors = new Float32Array(count * 3);
  const veg = new Float32Array(count * 2);

  for (let i = 0; i < count; i += 1) {
    const y = pos.getY(i);
    // Flatten bottom so clusters sit nicely on terrain/forest height
    pos.setY(i, Math.max(-0.15, y * 0.65 + 0.35));
    const topT = Math.max(0, Math.min(1, (y + 1) * 0.5));
    colors[i * 3] = 0.08 + 0.10 * topT;
    colors[i * 3 + 1] = 0.17 + 0.16 * topT;
    colors[i * 3 + 2] = 0.06 + 0.06 * topT;
    veg[i * 2] = topT * 0.25;
    veg[i * 2 + 1] = 1.0;
  }
  geom.computeVertexNormals();
  geom.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geom.setAttribute('_veg', new THREE.BufferAttribute(veg, 2));
  return geom;
}

/**
 * GPU-instanced painterly vegetation renderer.
 * Batches resident `210 × 210 m` cells into shared `InstancedMesh` pools per
 * `(species, variant, lod)`, performs cell frustum culling, distance-based LOD,
 * quality preset scaling, GPU wind animation, and seasonal palette blending.
 * Zero per-frame heap allocations.
 */
export class VegetationRenderer {
  public readonly group = new THREE.Group();

  private readonly lib: VegetationGeometrySet;
  private readonly material: THREE.ShaderMaterial;
  private readonly blend: SeasonBlend;
  private readonly windDetailUniform: THREE.IUniform<number>;
  private readonly tiles = new Map<string, { tile: ParsedVegetationTile; lods: Uint8Array }>();
  private readonly fits: ReturnType<typeof treeFits>[];
  private readonly undergrowth: number[];
  private readonly groundReach: THREE.IUniform<number>;
  private lastPitchY = Infinity;
  private lastHeight = Infinity;

  // [species][variant][lod]
  private readonly treePools: InstancedPool[][][] = [];
  // [groundIndex]
  private readonly groundPools: InstancedPool[] = [];
  private readonly groundHideWinter: readonly boolean[];
  private readonly clusterPool: InstancedPool;
  private readonly pools: InstancedPool[];

  private readonly speciesEvergreen: readonly boolean[];
  private flowersHidden = false;
  private quality: EnvironmentQuality = 'high';
  private preset: QualityPresetConfig = ENVIRONMENT_QUALITY_PRESETS.high;

  private lastUpdateX = Infinity;
  private lastUpdateZ = Infinity;
  private lastUpdateYaw = Infinity;
  private dirty = true;
  private visibleTrees = 0;
  private visibleGround = 0;
  private visibleClusters = 0;

  // Pre-allocated scratch math objects (zero hot-loop allocations)
  private readonly scratchMat = new THREE.Matrix4();
  private readonly scratchQuat = new THREE.Quaternion();
  private readonly scratchPos = new THREE.Vector3();
  private readonly scratchScale = new THREE.Vector3();
  private readonly scratchUp = new THREE.Vector3(0, 1, 0);
  private readonly scratchForward = new THREE.Vector3();
  private readonly scratchFrustum = new THREE.Frustum();
  private readonly scratchProjScreen = new THREE.Matrix4();
  private readonly scratchSphere = new THREE.Sphere(new THREE.Vector3(), 160);

  public constructor(
    lib: VegetationGeometrySet,
    sharedUniforms: SharedWashUniforms,
    initialQuality: EnvironmentQuality = 'high',
    initialSeason: Season = 'summer',
  ) {
    this.group.name = 'kyiv_vegetation_group';
    this.lib = lib;
    this.fits = lib.treeGeometries.map(treeFits);
    this.undergrowth = lib.catalog.ground.filter(g => g.kind === 'undergrowth').map(g => g.index);
    this.speciesEvergreen = lib.catalog.species.map((s) => s.evergreen);
    this.groundHideWinter = lib.catalog.ground.map((g) => g.hideInWinter);

    this.blend = new SeasonBlend(sharedUniforms.uSeason.value, initialSeason);
    this.quality = initialQuality;
    this.preset = ENVIRONMENT_QUALITY_PRESETS[initialQuality];
    this.groundReach = { value: this.preset.groundVegDist };
    this.windDetailUniform = { value: this.preset.windDetail };

    this.material = new THREE.ShaderMaterial({
      name: 'kyiv_vegetation',
      vertexShader: vegetationVert,
      fragmentShader: vegetationFrag,
      vertexColors: true,
      side: THREE.FrontSide,
      uniforms: {
        time: sharedUniforms.time,
        wind: sharedUniforms.wind,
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
        uSeason: sharedUniforms.uSeason,
        uGroundReach: this.groundReach,
        uWindDetail: this.windDetailUniform,
      },
    });

    for (let sp = 0; sp < lib.catalog.species.length; sp += 1) {
      const spEntry = lib.catalog.species[sp];
      const spGeoms = lib.treeGeometries[sp];
      if (!spEntry || !spGeoms) continue;
      const varPools: InstancedPool[][] = [];
      for (let v = 0; v < spEntry.variants.length; v += 1) {
        const vGeoms = spGeoms[v];
        if (!vGeoms) continue;
        const lodPools: InstancedPool[] = [];
        for (let lod = 0; lod < 4; lod += 1) {
          const maxVar = VARIANT_COUNTS[lod] ?? 1;
          if (v >= maxVar) continue;
          const g = vGeoms[lod];
          if (!g) continue;
          const cap = TREE_BUCKET_CAP[lod] ?? 1000;
          const pool = createPool(g, this.material, cap, `veg_${spEntry.id}_v${v}_l${lod}`);
          this.group.add(pool.mesh);
          lodPools.push(pool);
        }
        varPools.push(lodPools);
      }
      this.treePools.push(varPools);
    }

    for (let gi = 0; gi < lib.catalog.ground.length; gi += 1) {
      const gEntry = lib.catalog.ground[gi];
      const geom = lib.groundGeometries[gi];
      if (!gEntry || !geom) continue;
      const pool = createPool(geom, this.material, GROUND_BUCKET_CAP, `veg_g_${gEntry.id}`);
      this.group.add(pool.mesh);
      this.groundPools.push(pool);
    }

    this.clusterPool = createPool(
      createClusterGeometry(),
      this.material,
      CLUSTER_BUCKET_CAP,
      'veg_forest_clusters',
    );
    this.group.add(this.clusterPool.mesh);
    this.pools = [...this.treePools.flat(2), ...this.groundPools, this.clusterPool];
  }

  public getSeason(): Season {
    return this.blend.season;
  }

  public setSeason(season: Season, animate = false): void {
    this.blend.set(season, animate);
  }

  public getQuality(): EnvironmentQuality {
    return this.quality;
  }

  public setQuality(quality: EnvironmentQuality): void {
    if (this.quality === quality) return;
    this.quality = quality;
    this.preset = ENVIRONMENT_QUALITY_PRESETS[quality];
    for (const state of this.tiles.values()) state.lods.fill(255);
    this.groundReach.value = this.preset.groundVegDist;
    this.windDetailUniform.value = this.preset.windDetail;
    this.dirty = true;
  }

  public addTile(tile: ParsedVegetationTile): void {
    this.tiles.set(tile.id, { tile, lods: new Uint8Array(tile.treeCount).fill(255) });
    this.dirty = true;
  }

  public removeTile(tileId: string): void {
    if (this.tiles.delete(tileId)) {
      this.dirty = true;
    }
  }

  public getStats(): {
    tiles: number;
    visibleTrees: number;
    visibleGround: number;
    visibleClusters: number;
    season: Season;
    quality: EnvironmentQuality;
  } {
    return {
      tiles: this.tiles.size,
      visibleTrees: this.visibleTrees,
      visibleGround: this.visibleGround,
      visibleClusters: this.visibleClusters,
      season: this.blend.season,
      quality: this.quality,
    };
  }

  public update(camera: THREE.PerspectiveCamera, frameDt = 0): void {
    this.blend.advance(frameDt);
    if (this.flowersHidden !== this.blend.hideFlowers) {
      this.flowersHidden = this.blend.hideFlowers;
      this.dirty = true;
    }
    camera.getWorldDirection(this.scratchForward);
    const camX = camera.position.x;
    const camZ = camera.position.z;
    const yaw = Math.atan2(this.scratchForward.x, this.scratchForward.z);

    const moved =
      Math.abs(camX - this.lastUpdateX) > 4 ||
      Math.abs(camZ - this.lastUpdateZ) > 4 ||
      Math.abs(camera.position.y - this.lastHeight) > 5 ||
      Math.abs(this.scratchForward.y - this.lastPitchY) > 0.07 ||
      Math.abs(yaw - this.lastUpdateYaw) > 0.08;

    if (!this.dirty && !moved) return;

    this.dirty = false;
    this.lastUpdateX = camX;
    this.lastUpdateZ = camZ;
    this.lastUpdateYaw = yaw;
    this.lastHeight = camera.position.y;
    this.lastPitchY = this.scratchForward.y;

    for (let i = 0; i < this.pools.length; i++) this.pools[i]!.count = 0;

    this.scratchProjScreen.multiplyMatrices(
      camera.projectionMatrix,
      camera.matrixWorldInverse,
    );
    this.scratchFrustum.setFromProjectionMatrix(this.scratchProjScreen);

    const p = this.preset;
    const maxTreeSq = p.maxTreeDist * p.maxTreeDist;
    const lod2Sq = p.treeLod2Dist * p.treeLod2Dist;
    const lod3Sq = p.treeLod3Dist * p.treeLod3Dist;
    const groundSq = p.groundVegDist * p.groundVegDist;
    const clusterMinSq = (p.treeLod2Dist * 0.75) ** 2;
    const clusterMaxSq = p.clusterMaxDist * p.clusterMaxDist;
    const clusterFadeSq = (p.clusterMaxDist * 0.85) ** 2;

    let treeTotal = 0;
    let groundTotal = 0;
    let clusterTotal = 0;

    for (const { tile, lods } of this.tiles.values()) {
      for (let ci = 0; ci < tile.cells.length; ci += 1) {
        const cell = tile.cells[ci]!;
        if (cell.treeCount === 0 && cell.groundCount === 0 && cell.clusterCount === 0) {
          continue;
        }
        const dxC = cell.centerX - camX;
        const dzC = cell.centerZ - camZ;
        const cellDistSq = dxC * dxC + dzC * dzC;
        const maxRange = p.clusterMaxDist + 160;
        if (cellDistSq > maxRange * maxRange) continue;

        // Cell-level frustum test using actual cell elevation (prevents hilltop/panorama clipping)
        let cellCenterY = 18;
        if (cell.treeCount > 0) {
          cellCenterY = (tile.treePos[cell.treeOffset * 3 + 1] ?? 10) + 10;
        } else if (cell.clusterCount > 0) {
          cellCenterY = (tile.clusterPos[cell.clusterOffset * 3 + 1] ?? 10) + 12;
        } else if (cell.groundCount > 0) {
          cellCenterY = tile.groundPos[cell.groundOffset * 3 + 1]!;
        }
        this.scratchSphere.center.set(cell.centerX, cellCenterY, cell.centerZ);
        this.scratchSphere.radius = 185;
        if (!this.scratchFrustum.intersectsSphere(this.scratchSphere)) continue;

        const woodland = cell.clusterCount >= 3 && cell.treeCount >= 30;
        // Trees
        if (cell.treeCount > 0 && cellDistSq < (p.maxTreeDist + 160) ** 2) {
          const endT = cell.treeOffset + cell.treeCount;
          for (let i = cell.treeOffset; i < endT; i += 1) {
            const p3 = i * 3;
            const x = tile.treePos[p3]!;
            const y = tile.treePos[p3 + 1]!;
            const z = tile.treePos[p3 + 2]!;
            const ddx = x - camX;
            const ddz = z - camZ;
            const dSq = ddx * ddx + ddz * ddz;
            if (dSq >= maxTreeSq) continue;

            const lod = chooseTreeLod(dSq, lods[i]!, tile.treeWindPhase[i]!, p);
            lods[i] = lod;
            const sp = tile.treeSpecies[i]!;
            const fit = this.fits[sp]?.[tile.treeVariant[i]!]?.[lod];
            if (!fit) continue;
            const pool = this.treePools[sp]?.[fit.variant]?.[lod];
            if (!pool || pool.count >= pool.capacity) continue;

            const idx = pool.count++;
            const scale = tile.treeScale[i]!;
            const taper = 1 - THREE.MathUtils.smoothstep(dSq, lod3Sq, maxTreeSq);
            const width = scale * fit.width * taper;
            this.scratchPos.set(x, y, z);
            this.scratchQuat.setFromAxisAngle(this.scratchUp, tile.treeYaw[i]!);
            this.scratchScale.set(width, scale * fit.height * taper, width);
            this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
            pool.mesh.setMatrixAt(idx, this.scratchMat);

            const m4 = idx * 4;
            pool.meta[m4] = (tile.treeWindPhase[i]! / 255) * TWO_PI;
            pool.meta[m4 + 1] = tile.treeColorVar[i]! / 255 - 0.5;
            pool.meta[m4 + 2] = sp;
            pool.meta[m4 + 3] = (woodland ? 2 : 0) + (this.speciesEvergreen[sp] ? 1 : 0);
            treeTotal += 1;

            // Reuse mapped trunk sites for low understory, without spawning new obstacles.
            if (woodland && dSq < groundSq && this.undergrowth.length > 0 &&
                includeGround(i, tile.treeWindPhase[i]!, p.groundDensity * 0.72)) {
              const kind = this.undergrowth[i % this.undergrowth.length]!;
              groundTotal += this.placeGround(kind, x, y, z, tile.treeYaw[i]!, scale * 1.35,
                tile.treeColorVar[i]! / 255, 0.82);
            }
          }
        }

        // Ground vegetation (shrubs, hedges, reeds, grass, flowers, stumps)
        if (cell.groundCount > 0 && cellDistSq < (p.groundVegDist + 160) ** 2) {
          const endG = cell.groundOffset + cell.groundCount;
          for (let i = cell.groundOffset; i < endG; i += 1) {
            if (!includeGround(i, tile.groundColorVar[i]!, p.groundDensity)) continue;
            const kind = tile.groundKind[i]!;
            if (this.flowersHidden && this.groundHideWinter[kind]) continue;
            const p3 = i * 3;
            const x = tile.groundPos[p3]!;
            const y = tile.groundPos[p3 + 1]!;
            const z = tile.groundPos[p3 + 2]!;
            const ddx = x - camX;
            const ddz = z - camZ;
            if (ddx * ddx + ddz * ddz > groundSq) continue;

            groundTotal += this.placeGround(kind, x, y, z, tile.groundYaw[i]!, tile.groundScale[i]!,
              tile.groundColorVar[i]! / 255, 1);
          }
        }

        // Distant forest canopy clusters (fill beyond LOD2 distance)
        if (cell.clusterCount > 0) {
          const endC = cell.clusterOffset + cell.clusterCount;
          for (let i = cell.clusterOffset; i < endC; i += 1) {
            const pool = this.clusterPool;
            if (pool.count >= pool.capacity) break;
            const p3 = i * 3;
            const x = tile.clusterPos[p3]!;
            const y = tile.clusterPos[p3 + 1]!;
            const z = tile.clusterPos[p3 + 2]!;
            const dSq = (x - camX) ** 2 + (z - camZ) ** 2;
            if (dSq <= clusterMinSq || dSq >= clusterMaxSq) continue;
            const blend = THREE.MathUtils.smoothstep(dSq, clusterMinSq, lod2Sq)
              * (1 - THREE.MathUtils.smoothstep(dSq, clusterFadeSq, clusterMaxSq));
            const r = tile.clusterRadius[i]! * (woodland ? 0.86 : 0.55) * blend;
            const h = tile.clusterHeight[i]!;
            const idx = pool.count++;
            this.scratchPos.set(x, y, z);
            this.scratchQuat.identity();
            this.scratchScale.set(r, h * 0.85 * blend, r);
            this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
            pool.mesh.setMatrixAt(idx, this.scratchMat);

            const ctype = tile.clusterType[i]!;
            const m4 = idx * 4;
            pool.meta[m4] = (tile.clusterColorVar[i]! / 255) * TWO_PI;
            pool.meta[m4 + 1] = tile.clusterColorVar[i]! / 255 - 0.5;
            pool.meta[m4 + 2] = ctype === 1 ? 6 : ctype === 3 ? 8 : 5;
            pool.meta[m4 + 3] = ctype === 1 ? 1 : 0;
            clusterTotal += 1;
          }
        }
      }
    }

    for (let i = 0; i < this.pools.length; i++) flushPool(this.pools[i]!);

    this.visibleTrees = treeTotal;
    this.visibleGround = groundTotal;
    this.visibleClusters = clusterTotal;
  }

  private placeGround(kind: number, x: number, y: number, z: number, yaw: number,
    scale: number, tint: number, heightRatio: number): number {
    const pool = this.groundPools[kind];
    if (!pool || pool.count >= pool.capacity) return 0;
    const idx = pool.count++;
    this.scratchPos.set(x, y, z);
    this.scratchQuat.setFromAxisAngle(this.scratchUp, yaw);
    this.scratchScale.set(scale, scale * heightRatio, scale);
    this.scratchMat.compose(this.scratchPos, this.scratchQuat, this.scratchScale);
    pool.mesh.setMatrixAt(idx, this.scratchMat);
    const m4 = idx * 4;
    pool.meta[m4] = tint * TWO_PI;
    pool.meta[m4 + 1] = tint - 0.5;
    pool.meta[m4 + 2] = this.groundHideWinter[kind] ? -2 : -1;
    pool.meta[m4 + 3] = 0;
    return 1;
  }

  public dispose(): void {
    for (const pool of this.pools) {
      pool.mesh.removeFromParent();
      pool.mesh.dispose();
      pool.mesh.geometry.dispose();
    }
    this.material.dispose();
    this.lib.dispose();
    this.tiles.clear();
  }
}
