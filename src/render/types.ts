import type * as THREE from 'three';
import type { Vec3 } from '../physics/contracts';

export const SurfaceType = {
  Wall: 'wall',
  Roof: 'roof',
  Glass: 'glass',
  Road: 'road',
  Water: 'water',
  Park: 'park',
} as const;

export type SurfaceType = (typeof SurfaceType)[keyof typeof SurfaceType];

/**
 * 16 surface weave layers matching the `tileSize` and `finish` tables in `wash.frag`.
 */
export const WeaveKind = {
  Plain: 0,
  Brick: 1,
  Stone: 2,
  Paint: 3,
  Iron: 4,
  Zinc: 5,
  Wood: 6,
  Tar: 7,
  Glass: 8,
  Cloth: 9,
  Leaf: 10,
  Paper: 11,
  Asphalt: 12,
  Sand: 13,
  Ceramic: 14,
  Light: 15,
} as const;

export type WeaveKind = (typeof WeaveKind)[keyof typeof WeaveKind];

export interface SurfaceBindingSpec {
  readonly kind: WeaveKind;
  readonly glow: number;
  readonly grip: number;
  readonly defaultColor: readonly [number, number, number];
}

export type PlayerMovementMode =
  | 'ground'
  | 'land'
  | 'jump'
  | 'air'
  | 'swing'
  | 'zip'
  | 'wall'
  | 'climb'
  | 'vault';

export type FlourishKind = 'burst' | 'lines' | 'impact';

export type PainterlyQualityLevel = 0 | 1 | 2;

export interface PainterlyGain {
  screen: number;
  hatch: number;
  ink: number;
  plates: number;
  ghost: number;
  group: number;
  rim: number;
  glass: number;
  rooms: number;
  layers: number;
  glow: number;
  flourish: number;
}

/**
 * Immutable per-frame snapshot consumed by `src/render/`.
 * Rendering code MUST treat this strictly as read-only.
 */
export interface RenderFrameSnapshot {
  readonly time: number;
  readonly dt: number;
  readonly playerPosition: Vec3;
  readonly playerVelocity: Vec3;
  readonly playerYaw: number;
  readonly playerPitch: number;
  readonly mode: PlayerMovementMode;
  readonly airJumpReady?: boolean;
  readonly move?: 'skid' | 'roll' | 'wallrun' | 'wallclimb' | null;
  readonly runSpeed?: number;
  readonly sprintMultiplier?: number;
  readonly sprintTier?: 1 | 2 | 3 | 4;
  readonly sprintCharge?: number;
  readonly modeAge?: number;
  readonly wallNormal?: Vec3 | null;
  readonly flow?: number;
  readonly hang?: number;
  readonly releaseAge?: number;
  readonly diving: boolean;
  readonly landingImpact: number;
  readonly webActive: boolean;
  readonly webAnchor: Vec3 | null;
  readonly webTension: number;
  readonly webSlack: number;
  readonly webHand: -1 | 1;
  readonly zipTarget?: Vec3 | null;
  readonly zipPointLaunchReady?: boolean;
  readonly trickKind?: 'backflip' | 'barrel' | 'corkscrew' | 'dive_twist' | null;
  readonly trickProgress?: number;
  readonly trickCombo?: number;
  readonly waterSkimAge?: number;
  readonly boundaryWarning?: number;
  readonly cameraPosition: Vec3;
  readonly cameraLookAt: Vec3;
  readonly cameraFov: number;
  readonly cameraRoll?: number;
  readonly cameraYaw?: number;
  readonly focusDistance: number;
}

/**
 * Shared uniform block updated once per frame by `PainterlyPipeline`
 * and referenced by every `wash.frag` material.
 */
export type SharedWashUniforms = {
  uSeason: THREE.IUniform<THREE.Vector4>;
  time: THREE.IUniform<number>;
  wind: THREE.IUniform<number>;
  paint: THREE.IUniform<number>;
  night: THREE.IUniform<number>;
  sun: THREE.IUniform<THREE.Vector3>;
  tone: THREE.IUniform<THREE.Vector4>;
  grade: THREE.IUniform<THREE.Vector4>;
  mist: THREE.IUniform<THREE.Vector2>;
  strokeSheet: THREE.IUniform<THREE.DataTexture>;
  weave: THREE.IUniform<THREE.DataArrayTexture>;
  lantern: THREE.IUniform<THREE.Vector4[]>;
  flare: THREE.IUniform<THREE.Vector4[]>;
  lightCount: THREE.IUniform<number>;
};

export type WashUniforms = SharedWashUniforms & {
  coverage: THREE.IUniform<number>;
  cutoff: THREE.IUniform<number>;
  card?: THREE.IUniform<THREE.Texture | null>;
};

export type FinishUniforms = {
  film: THREE.IUniform<THREE.Texture | null>;
  depths: THREE.IUniform<THREE.Texture | null>;
  aura1: THREE.IUniform<THREE.Texture | null>;
  aura2: THREE.IUniform<THREE.Texture | null>;
  aura3: THREE.IUniform<THREE.Texture | null>;
  aura4: THREE.IUniform<THREE.Texture | null>;
  invProj: THREE.IUniform<THREE.Matrix4>;
  stepSize: THREE.IUniform<THREE.Vector2>;
  nearZ: THREE.IUniform<number>;
  farZ: THREE.IUniform<number>;
  focus: THREE.IUniform<number>;
  paint: THREE.IUniform<number>;
  night: THREE.IUniform<number>;
  inkLoad: THREE.IUniform<number>;
  time: THREE.IUniform<number>;
  sunRay: THREE.IUniform<THREE.Vector3>;
  press: THREE.IUniform<THREE.Vector4>;
  extra: THREE.IUniform<THREE.Vector4>;
  burst: THREE.IUniform<THREE.Vector4>;
  dash: THREE.IUniform<THREE.Vector4>;
  panel: THREE.IUniform<THREE.Vector4>;
};

export type BloomBlitUniforms = {
  source: THREE.IUniform<THREE.Texture | null>;
  footprint: THREE.IUniform<THREE.Vector2>;
  seed: THREE.IUniform<boolean>;
};

export type SkyUniforms = {
  time: THREE.IUniform<number>;
  night: THREE.IUniform<number>;
  paint: THREE.IUniform<number>;
  sun: THREE.IUniform<THREE.Vector3>;
};
