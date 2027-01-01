import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import washVert from '../shaders/wash.vert?raw';
import washFrag from '../shaders/wash.frag?raw';
import {
  SurfaceType,
  WeaveKind,
  type SharedWashUniforms,
  type SurfaceBindingSpec,
  type WashUniforms,
} from './types.ts';

export interface BindGlbOptions {
  /** Override surface type for meshes with unnamed/default Blender material slots. */
  readonly fallbackSurface?: SurfaceType;
  /** Output alpha written by wash.frag (`1.0` = world scenery, `0.0` = player actor). */
  readonly coverage?: number;
  /** Keep brush strokes in local object space rather than world space. */
  readonly inMotion?: boolean;
}

const SURFACE_SPECS: Readonly<Record<SurfaceType, SurfaceBindingSpec>> = {
  [SurfaceType.Wall]: {
    kind: WeaveKind.Brick,
    glow: 0,
    grip: 1.0,
    defaultColor: [0.76, 0.66, 0.56],
  },
  [SurfaceType.Roof]: {
    kind: WeaveKind.Tar,
    glow: 0,
    grip: 0.96,
    defaultColor: [0.34, 0.31, 0.35],
  },
  [SurfaceType.Glass]: {
    kind: WeaveKind.Glass,
    glow: 0,
    grip: 1.0,
    defaultColor: [0.24, 0.32, 0.44],
  },
  [SurfaceType.Road]: {
    kind: WeaveKind.Asphalt,
    glow: 0,
    grip: 0.94,
    defaultColor: [0.27, 0.26, 0.31],
  },
  [SurfaceType.Water]: {
    kind: WeaveKind.Glass,
    glow: 0,
    grip: 1.0,
    defaultColor: [0.16, 0.31, 0.46],
  },
  [SurfaceType.Park]: {
    kind: WeaveKind.Leaf,
    glow: 0,
    grip: 1.0,
    defaultColor: [0.27, 0.48, 0.31],
  },
};

const landmarkSpec = (kind: WeaveKind, glow = 0, grip = 1): SurfaceBindingSpec => ({
  kind,
  glow,
  grip,
  defaultColor: [0.7, 0.7, 0.7],
});

/**
 * Slots written by `tools/kyiv/landmarks`. Negative glow follows the day/night switch,
 * so masonry reads as floodlit and signs light up without any point lights.
 */
const LANDMARK_SPECS: ReadonlyMap<string, SurfaceBindingSpec> = new Map([
  ['landmark_glass_blue', landmarkSpec(WeaveKind.Plain)],
  ['landmark_glass_green', landmarkSpec(WeaveKind.Plain)],
  ['landmark_glass_dark', landmarkSpec(WeaveKind.Plain)],
  ['landmark_window', landmarkSpec(WeaveKind.Plain)],
  ['landmark_screen', landmarkSpec(WeaveKind.Plain, -0.3)],
  ['landmark_stone_light', landmarkSpec(WeaveKind.Paint, -0.72)],
  ['landmark_stone_warm', landmarkSpec(WeaveKind.Stone, -0.85)],
  ['landmark_stone_shade', landmarkSpec(WeaveKind.Stone, -0.25, 0.72)],
  ['landmark_plaster', landmarkSpec(WeaveKind.Paint, -0.5)],
  ['landmark_concrete', landmarkSpec(WeaveKind.Paint, -0.2)],
  ['landmark_loggia', landmarkSpec(WeaveKind.Paint, -0.5, 0.85)],
  ['landmark_granite', landmarkSpec(WeaveKind.Stone)],
  ['landmark_paving', landmarkSpec(WeaveKind.Stone, 0, 0.96)],
  ['landmark_metal', landmarkSpec(WeaveKind.Zinc)],
  ['landmark_metal_dark', landmarkSpec(WeaveKind.Iron)],
  ['landmark_bronze', landmarkSpec(WeaveKind.Paint, -0.4)],
  ['landmark_gold', landmarkSpec(WeaveKind.Paint, -0.8)],
  ['landmark_roof', landmarkSpec(WeaveKind.Tar)],
  ['landmark_roof_tile', landmarkSpec(WeaveKind.Zinc)],
  ['landmark_lawn', landmarkSpec(WeaveKind.Leaf)],
  ['landmark_spruce', landmarkSpec(WeaveKind.Leaf)],
  ['landmark_water', landmarkSpec(WeaveKind.Glass)],
  ['landmark_asphalt', landmarkSpec(WeaveKind.Asphalt, 0, 0.94)],
  ['landmark_marking', landmarkSpec(WeaveKind.Paint)],
  ['landmark_ballast', landmarkSpec(WeaveKind.Stone, 0, 0.94)],
  ['landmark_steel_white', landmarkSpec(WeaveKind.Paint, -0.3)],
  ['landmark_steel_grey', landmarkSpec(WeaveKind.Paint, -0.2)],
  ['landmark_concrete_dark', landmarkSpec(WeaveKind.Paint, -0.12)],
  ['landmark_emissive', landmarkSpec(WeaveKind.Plain, -2)],
  ['landmark_emissive_blue', landmarkSpec(WeaveKind.Plain, -1.6)],
  ['landmark_emissive_green', landmarkSpec(WeaveKind.Plain, -1.6)],
  ['landmark_signage', landmarkSpec(WeaveKind.Plain, -1.9)],
  ['landmark_signage_blue', landmarkSpec(WeaveKind.Plain, -1.7)],
]);

/** `landmark_paint_<bridge>` slots differ only in color, which the GLB carries. */
const PAINT_PREFIX = 'landmark_paint_';
const PAINT_SPEC = landmarkSpec(WeaveKind.Paint, -0.2);

const scratchColor = new THREE.Color();

/**
 * Terrain, lawns and paving lie centimetres apart, less than one depth step a few hundred metres away.
 * Terrain yields to lawns and lawns yield to paving, by this many polygon-offset layers.
 */
function groundDepthLayer(slot: string): number {
  if (slot === 'terrain' || slot === 'game_terrain') return 2;
  return slot === 'park' || slot === 'game_park' ? 1 : 0;
}

function createMulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Generates Swingverse's 512x512 RGBA procedural brush-stroke sheet.
 * Each channel holds an independent angled family of painterly chisel marks.
 */
export function createStrokeSheetTexture(): THREE.DataTexture {
  const size = 512;
  const rand = createMulberry32(76128);
  const cells = new Uint8Array(size * size * 4);

  const canUseCanvas = typeof document !== 'undefined';
  const canvas = canUseCanvas ? document.createElement('canvas') : null;
  const ctx = canvas ? canvas.getContext('2d', { willReadFrequently: true }) : null;

  if (canvas && ctx) {
    canvas.width = size;
    canvas.height = size;
    const strokeCounts = [2048, 4360, 5200, 3900] as const;
    const strokeAngles = [-0.26, 1.45, -0.88, 0.065] as const;
    const lengthScales = [1.3, 0.72, 0.68, 1.0] as const;
    const widthScales = [0.43, 0.23, 0.095, 0.18] as const;

    for (let chan = 0; chan < 4; chan++) {
      ctx.fillStyle = '#808080';
      ctx.fillRect(0, 0, size, size);

      const count = strokeCounts[chan] ?? 2048;
      const baseTilt = strokeAngles[chan] ?? 0;
      const lenScale = lengthScales[chan] ?? 1;
      const widthScale = widthScales[chan] ?? 0.2;

      for (let j = 0; j < count; j++) {
        const x = rand() * size;
        const y = rand() * size;
        const l = (1 + rand() ** 2 * 43) * lenScale;
        const breadth = 1 + rand() ** 1.8 * l * widthScale;
        const tilt = baseTilt + (rand() - 0.5) * 0.39;
        const lum = Math.round((rand() - 0.5) * 219 + 127);
        const alpha = 0.22 + rand() * 0.66;
        ctx.fillStyle = `rgba(${lum},${lum},${lum},${alpha})`;

        const cosT = Math.cos(tilt);
        const sinT = Math.sin(tilt);
        const oyStart = y - l < 0 ? 1 : 0;
        const oyEnd = y + l > size ? -1 : 0;
        const oxStart = x - l < 0 ? 1 : 0;
        const oxEnd = x + l > size ? -1 : 0;

        for (let oy = oyStart; oy >= oyEnd; oy--) {
          for (let ox = oxStart; ox >= oxEnd; ox--) {
            ctx.setTransform(cosT, sinT, -sinT, cosT, x + size * ox, y + size * oy);
            ctx.beginPath();
            ctx.moveTo(-l * 0.76, breadth * 0.18);
            ctx.lineTo(-l * 0.48, -breadth * 0.43);
            ctx.lineTo(l * 0.64, -breadth * 0.52);
            ctx.lineTo(l * 0.47, breadth * 0.09);
            ctx.lineTo(l * 0.83, breadth * 0.1);
            ctx.lineTo(l * 0.2, breadth * 0.45);
            ctx.lineTo(-l * 0.49, breadth * 0.63);
            ctx.fill();
          }
        }
      }

      ctx.resetTransform();
      const pixels = ctx.getImageData(0, 0, size, size).data;
      for (let i = 0; i < cells.length; i += 4) {
        cells[i + chan] = pixels[i] ?? 128;
      }
    }
  } else {
    for (let i = 0; i < cells.length; i++) {
      cells[i] = Math.round(112 + rand() * 32);
    }
  }

  const map = new THREE.DataTexture(cells, size, size, THREE.RGBAFormat);
  map.generateMipmaps = true;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.wrapS = THREE.RepeatWrapping;
  map.wrapT = THREE.RepeatWrapping;
  map.colorSpace = THREE.NoColorSpace;
  map.anisotropy = 4;
  map.needsUpdate = true;
  return map;
}

/**
 * Synthesizes a 16-layer `DataArrayTexture` (RGBA: tone, warmth, relief, gloss; 128 = neutral)
 * matching the 16 `WeaveKind` slots expected by `wash.frag`.
 */
export function createWeaveArrayTexture(size = 128): THREE.DataArrayTexture {
  const layers = 16;
  const stride = size * size * 4;
  const data = new Uint8Array(stride * layers);
  const rand = createMulberry32(918273);

  // Tileable value noise helper
  const grid = 16;
  const noiseField = new Float32Array(grid * grid);
  const refillNoise = () => {
    for (let i = 0; i < noiseField.length; i++) {
      noiseField[i] = rand();
    }
  };
  const sampleNoise = (u: number, v: number, freq: number): number => {
    const gx = ((u * freq) % grid + grid) % grid;
    const gy = ((v * freq) % grid + grid) % grid;
    const x0 = Math.floor(gx);
    const y0 = Math.floor(gy);
    const x1 = (x0 + 1) % grid;
    const y1 = (y0 + 1) % grid;
    const fx = gx - x0;
    const fy = gy - y0;
    const sx = fx * fx * (3 - 2 * fx);
    const sy = fy * fy * (3 - 2 * fy);
    const n00 = noiseField[y0 * grid + x0] ?? 0.5;
    const n10 = noiseField[y0 * grid + x1] ?? 0.5;
    const n01 = noiseField[y1 * grid + x0] ?? 0.5;
    const n11 = noiseField[y1 * grid + x1] ?? 0.5;
    const nx0 = n00 + (n10 - n00) * sx;
    const nx1 = n01 + (n11 - n01) * sx;
    return nx0 + (nx1 - nx0) * sy;
  };

  const clampByte = (v: number): number => Math.max(0, Math.min(255, Math.round(v * 255)));

  for (let layer = 0; layer < layers; layer++) {
    refillNoise();
    const offset = layer * stride;

    for (let y = 0; y < size; y++) {
      const v = y / size;
      for (let x = 0; x < size; x++) {
        const u = x / size;
        const nLo = sampleNoise(u, v, 4);
        const nHi = sampleNoise(u + 0.37, v + 0.19, 12);
        const nFine = sampleNoise(u * 2.0, v * 2.0, 16);

        let tone = 0.5 + (nLo - 0.5) * 0.16 + (nHi - 0.5) * 0.08;
        let warmth = 0.5 + (nLo - 0.5) * 0.18;
        let relief = 0.5 + (nHi - 0.5) * 0.24;
        let gloss = 0.5 + (nLo - 0.5) * 0.14;

        switch (layer) {
          case WeaveKind.Brick: {
            const rows = 8;
            const cols = 4;
            const row = Math.floor(v * rows);
            const rowFrac = (v * rows) % 1;
            const stagger = (row & 1) * 0.5;
            const colFrac = (u * cols + stagger) % 1;
            const mortar = rowFrac < 0.11 || colFrac < 0.06;
            const brickId = ((row * 31 + Math.floor(u * cols + stagger) * 17) & 15) / 15;
            tone = mortar ? 0.38 : 0.46 + brickId * 0.12 + (nHi - 0.5) * 0.1;
            warmth = mortar ? 0.42 : 0.48 + (brickId - 0.5) * 0.24;
            relief = mortar ? 0.22 : 0.62 + (nFine - 0.5) * 0.16;
            gloss = mortar ? 0.28 : 0.44 + (nLo - 0.5) * 0.14;
            break;
          }
          case WeaveKind.Stone: {
            const row = Math.floor(v * 4);
            const seam = (v * 4) % 1 < 0.06 || ((u * 3 + (row & 1) * 0.5) % 1) < 0.05;
            tone = seam ? 0.36 : 0.49 + (nLo - 0.5) * 0.2;
            relief = seam ? 0.25 : 0.55 + (nHi - 0.5) * 0.22;
            gloss = seam ? 0.3 : 0.46 + (nLo - 0.5) * 0.16;
            break;
          }
          case WeaveKind.Tar:
          case WeaveKind.Asphalt: {
            tone = 0.48 + (nLo - 0.5) * 0.18 + (nFine - 0.5) * 0.16;
            warmth = 0.48 + (nHi - 0.5) * 0.12;
            relief = 0.5 + (nFine - 0.5) * 0.42;
            gloss = 0.46 + (nLo - 0.5) * 0.28;
            break;
          }
          case WeaveKind.Glass: {
            const paneX = (u * 2) % 1;
            const paneY = (v * 2) % 1;
            const mullion = paneX < 0.04 || paneY < 0.04;
            tone = mullion ? 0.34 : 0.5 + (nLo - 0.5) * 0.08;
            warmth = 0.5 + (nLo - 0.5) * 0.1;
            relief = mullion ? 0.35 : 0.52;
            gloss = mullion ? 0.22 : 0.78 + (nHi - 0.5) * 0.16;
            break;
          }
          case WeaveKind.Leaf: {
            const dab = Math.sin(u * Math.PI * 10 + nLo * 4) * Math.cos(v * Math.PI * 10 + nHi * 4);
            tone = 0.5 + dab * 0.16 + (nHi - 0.5) * 0.18;
            warmth = 0.52 + (nLo - 0.5) * 0.26;
            relief = 0.5 + dab * 0.28;
            gloss = 0.52 + (nHi - 0.5) * 0.2;
            break;
          }
          case WeaveKind.Iron:
          case WeaveKind.Zinc: {
            const streak = sampleNoise(u * 0.5, v * 3.0, 8);
            tone = 0.5 + (streak - 0.5) * 0.18;
            relief = 0.5 + (streak - 0.5) * 0.16;
            gloss = 0.68 + (nLo - 0.5) * 0.22;
            break;
          }
          case WeaveKind.Wood: {
            const grain = Math.sin((u * 12 + nLo * 2.5) * Math.PI * 2) * 0.5 + 0.5;
            tone = 0.44 + grain * 0.14;
            warmth = 0.54 + (grain - 0.5) * 0.22;
            relief = 0.46 + grain * 0.2;
            gloss = 0.48 + grain * 0.14;
            break;
          }
          default:
            break;
        }

        const idx = offset + (y * size + x) * 4;
        data[idx] = clampByte(tone);
        data[idx + 1] = clampByte(warmth);
        data[idx + 2] = clampByte(relief);
        data[idx + 3] = clampByte(gloss);
      }
    }
  }

  const map = new THREE.DataArrayTexture(data, size, size, layers);
  map.wrapS = THREE.RepeatWrapping;
  map.wrapT = THREE.RepeatWrapping;
  map.magFilter = THREE.LinearFilter;
  map.minFilter = THREE.LinearMipmapLinearFilter;
  map.generateMipmaps = true;
  map.anisotropy = 4;
  map.colorSpace = THREE.NoColorSpace;
  map.needsUpdate = true;
  return map;
}

/**
 * Maps a Blender `.glb` material slot name to one of the 6 canonical Kyiv surface types.
 */
export function resolveSurfaceType(
  materialName: string,
  fallback: SurfaceType = SurfaceType.Wall,
): SurfaceType {
  const lower = materialName.toLowerCase();
  if (lower.includes('water') || lower.includes('river') || lower.includes('dnipro')) {
    return SurfaceType.Water;
  }
  if (lower.includes('glass') || lower.includes('window') || lower.includes('pane')) {
    return SurfaceType.Glass;
  }
  if (
    (lower.includes('park') && !lower.includes('parking')) ||
    lower.includes('grass') ||
    lower.includes('tree') ||
    lower.includes('leaf') ||
    lower.includes('foliage') ||
    lower.includes('lawn')
  ) {
    return SurfaceType.Park;
  }
  if (
    lower.includes('road') ||
    lower.includes('asphalt') ||
    lower.includes('street') ||
    lower.includes('pavement') ||
    lower.includes('sidewalk') ||
    lower.includes('bridge')
  ) {
    return SurfaceType.Road;
  }
  if (lower.includes('roof') || lower.includes('tar') || lower.includes('dome') || lower.includes('tile')) {
    return SurfaceType.Roof;
  }
  if (
    lower.includes('wall') ||
    lower.includes('brick') ||
    lower.includes('facade') ||
    lower.includes('stone') ||
    lower.includes('concrete') ||
    lower.includes('plaster')
  ) {
    return SurfaceType.Wall;
  }
  return fallback;
}

export function getSurfaceSpec(surfaceType: SurfaceType): SurfaceBindingSpec {
  return SURFACE_SPECS[surfaceType];
}

function isStandardLikeMaterial(
  mat: THREE.Material,
): mat is THREE.MeshStandardMaterial | THREE.MeshPhysicalMaterial | THREE.MeshBasicMaterial {
  return (
    mat instanceof THREE.MeshStandardMaterial ||
    mat instanceof THREE.MeshPhysicalMaterial ||
    mat instanceof THREE.MeshBasicMaterial
  );
}

/**
 * Ensures a `BufferGeometry` carries `normal`, `uv`, 3-component sRGB `color`,
 * and `surface` (`vec3(kind, glow, grip)`) attributes required by `wash.vert`.
 */
export function ensureWashGeometryAttributes(
  geometry: THREE.BufferGeometry,
  spec: SurfaceBindingSpec,
  materialTint?: THREE.Color,
  materialEmissiveStrength = 0,
): void {
  const posAttr = geometry.getAttribute('position');
  if (!posAttr) return;
  const vertexCount = posAttr.count;

  if (!geometry.getAttribute('normal')) {
    geometry.computeVertexNormals();
  }

  if (!geometry.getAttribute('uv')) {
    const uvs = new Float32Array(vertexCount * 2);
    geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
  }

  const baseR = materialTint ? materialTint.r : spec.defaultColor[0];
  const baseG = materialTint ? materialTint.g : spec.defaultColor[1];
  const baseB = materialTint ? materialTint.b : spec.defaultColor[2];

  const existingColor = geometry.getAttribute('color');
  if (!existingColor) {
    const colors = new Float32Array(vertexCount * 3);
    for (let i = 0; i < vertexCount; i++) {
      const idx = i * 3;
      colors[idx] = baseR;
      colors[idx + 1] = baseG;
      colors[idx + 2] = baseB;
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  } else if (existingColor.itemSize !== 3) {
    // Normalize RGBA vertex colors into 3-component RGB so `wash.vert` reads `color.rgb` consistently.
    const colors = new Float32Array(vertexCount * 3);
    for (let i = 0; i < vertexCount; i++) {
      const idx = i * 3;
      colors[idx] = existingColor.getX(i) * baseR;
      colors[idx + 1] = existingColor.getY(i) * baseG;
      colors[idx + 2] = existingColor.getZ(i) * baseB;
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  }

  if (!geometry.getAttribute('surface')) {
    const surfaces = new Float32Array(vertexCount * 3);
    const glow = materialEmissiveStrength > 0 ? materialEmissiveStrength : spec.glow;
    for (let i = 0; i < vertexCount; i++) {
      const idx = i * 3;
      surfaces[idx] = spec.kind;
      surfaces[idx + 1] = glow;
      surfaces[idx + 2] = spec.grip;
    }
    geometry.setAttribute('surface', new THREE.BufferAttribute(surfaces, 3));
  }
}

export function createWashShaderMaterial(
  sharedUniforms: SharedWashUniforms,
  options?: {
    readonly coverage?: number;
    readonly cutoff?: number;
    readonly facade?: boolean;
    readonly card?: THREE.Texture | null;
    readonly transparentCard?: boolean;
    readonly inMotion?: boolean;
    readonly side?: THREE.Side;
    readonly name?: string;
  },
): THREE.ShaderMaterial {
  const defines: Record<string, number> = {
    SURFACES: 1,
  };
  if (options?.facade) defines.FACADE = 1;
  if (options?.inMotion) {
    defines.IN_MOTION = 1;
  }
  if (options?.card) {
    defines.CARD = 1;
    if (options.transparentCard) {
      defines.CARD_TRANSPARENT = 1;
    }
  }

  const uniforms: WashUniforms = {
    uSeason: sharedUniforms.uSeason,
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
    coverage: { value: options?.coverage ?? 1.0 },
    cutoff: { value: options?.cutoff ?? 0.5 },
  };
  if (options?.card) {
    uniforms.card = { value: options.card };
  }

  return new THREE.ShaderMaterial({
    name: options?.name ?? 'kyiv_wash',
    vertexShader: washVert,
    fragmentShader: washFrag,
    uniforms,
    defines,
    vertexColors: true,
    transparent: Boolean(options?.transparentCard),
    side: options?.side ?? THREE.FrontSide,
  });
}

/**
 * Creates a `wash.frag` material configured for the player proxy:
 * `coverage = 0.0` writes alpha 0 so `finish.frag` sets `actorMask = 1.0`
 * (finer ink outlines + protection against background chromatic plate slip).
 */
export function createActorWashMaterial(
  sharedUniforms: SharedWashUniforms,
  name = 'kyiv_actor_wash',
): THREE.ShaderMaterial {
  return createWashShaderMaterial(sharedUniforms, {
    coverage: 0.0,
    inMotion: true,
    name,
  });
}

/**
 * Traverses a loaded Blender `.glb` scene graph, maps each mesh's material slot name
 * (`wall | roof | glass | road | water | park`) and vertex colors to `wash.frag`
 * attributes/uniforms, and replaces standard glTF materials with painterly `ShaderMaterial`s.
 */
export function bindGlbMaterials(
  root: THREE.Object3D,
  sharedUniforms: SharedWashUniforms,
  options?: BindGlbOptions,
): THREE.ShaderMaterial[] {
  const fallback = options?.fallbackSurface ?? SurfaceType.Wall;
  const coverage = options?.coverage ?? 1.0;
  const inMotion = options?.inMotion ?? false;
  const createdMaterials: THREE.ShaderMaterial[] = [];
  const paintedSlots = new Map<string, THREE.Mesh[]>();

  root.traverse((obj) => {
    if (!(obj instanceof THREE.Mesh)) return;

    const sourceList: readonly THREE.Material[] = Array.isArray(obj.material)
      ? obj.material
      : [obj.material];

    const primarySource = sourceList[0];
    if (!primarySource) return;

    const surfaceType = resolveSurfaceType(primarySource.name || obj.name, fallback);
    const paving = /^Kyiv_(areas_|paths_footway|roads_pedestrian|paths_steps)/.test(obj.name);
    const spec = paving || primarySource.name === 'street_paving' ? landmarkSpec(WeaveKind.Stone)
      : primarySource.name === 'game_terrain' ? landmarkSpec(WeaveKind.Asphalt)
      : primarySource.name === 'street_paint' ? landmarkSpec(WeaveKind.Paint, -0.18)
      : primarySource.name.startsWith('street_') ? landmarkSpec(WeaveKind.Paint)
      : LANDMARK_SPECS.get(primarySource.name) ??
      (primarySource.name.startsWith(PAINT_PREFIX) ? PAINT_SPEC : getSurfaceSpec(surfaceType));

    let tint: THREE.Color | undefined;
    let emissiveStrength = 0;
    let cardTexture: THREE.Texture | null = null;
    let transparentCard = false;
    let side: THREE.Side = primarySource.side;

    if (isStandardLikeMaterial(primarySource)) {
      // GLTFLoader decodes baseColorFactor to linear; convert to sRGB for Swingverse's painterly palette.
      scratchColor.copy(primarySource.color).convertLinearToSRGB();
      // Blosm assigned the same neutral gray to every ground slot.
      if (paving) scratchColor.setRGB(0.54, 0.50, 0.46);
      else if (obj.name === 'Kyiv_paths_cycleway') scratchColor.setRGB(0.48, 0.26, 0.22);
      else if (primarySource.name === 'game_road') scratchColor.setRGB(0.27, 0.27, 0.31);
      else if (primarySource.name === 'game_terrain') scratchColor.setRGB(0.44, 0.42, 0.40);
      // The grid tiles' park and water colors, so the center matches its neighbors.
      else if (primarySource.name === 'game_park') scratchColor.setRGB(0.42, 0.60, 0.40);
      else if (primarySource.name === 'game_water') scratchColor.setRGB(0.28, 0.53, 0.63);
      tint = scratchColor;
      cardTexture = primarySource.map ?? null;
      transparentCard = primarySource.transparent && cardTexture !== null;
      if (
        (primarySource instanceof THREE.MeshStandardMaterial ||
          primarySource instanceof THREE.MeshPhysicalMaterial) &&
        primarySource.emissiveIntensity > 0
      ) {
        const em = primarySource.emissive;
        if (em.r + em.g + em.b > 0.01) {
          emissiveStrength = primarySource.emissiveIntensity;
        }
      }
      side = primarySource.side;
    }

    if (obj.geometry instanceof THREE.BufferGeometry) {
      ensureWashGeometryAttributes(obj.geometry, spec, tint, emissiveStrength);
    }

    const washMat = createWashShaderMaterial(sharedUniforms, {
      coverage,
      facade: obj.geometry.hasAttribute('_facade'),
      card: cardTexture,
      transparentCard,
      inMotion,
      side,
      name: `wash_${surfaceType}_${primarySource.name || obj.name}`,
    });

    const depthLayer = groundDepthLayer(primarySource.name);
    if (depthLayer > 0) {
      washMat.polygonOffset = true;
      washMat.polygonOffsetFactor = depthLayer;
      washMat.polygonOffsetUnits = depthLayer * 4;
    }

    obj.material = washMat;
    createdMaterials.push(washMat);
    if (obj.parent && !cardTexture && obj.geometry.hasAttribute('_facade')) {
      const key = `${obj.parent.uuid}_${side}`;
      const slots = paintedSlots.get(key);
      if (slots) slots.push(obj);
      else paintedSlots.set(key, [obj]);
    }

    for (const oldMat of sourceList) {
      if (oldMat !== washMat) {
        oldMat.dispose();
      }
    }
  });

  for (const slots of paintedSlots.values()) joinPaintedSlots(slots);
  return createdMaterials.filter((material) => material.userData['joined'] !== true);
}

/** Landmark slots differ only in vertex attributes once bound, so siblings share one draw call. */
function joinPaintedSlots(meshes: readonly THREE.Mesh[]): void {
  const [first, ...rest] = meshes;
  if (!first || !rest.length) return;
  const joined: THREE.BufferGeometry | null = mergeGeometries(meshes.map((mesh) => mesh.geometry));
  if (!joined) return; // attribute sets differ: keep one draw per slot
  for (const mesh of meshes) mesh.geometry.dispose();
  first.geometry = joined;
  for (const mesh of rest) {
    mesh.removeFromParent();
    if (mesh.material instanceof THREE.Material) {
      mesh.material.userData['joined'] = true;
      mesh.material.dispose();
    }
  }
}
