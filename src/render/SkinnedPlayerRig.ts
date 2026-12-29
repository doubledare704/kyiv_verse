import * as THREE from 'three';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import characterVert from '../shaders/character.vert?raw';
import characterFrag from '../shaders/character.frag?raw';
import { SwingversePoseController } from './SwingversePoses';
import type { RenderFrameSnapshot, SharedWashUniforms } from './types';

export interface CharacterManifestEntry {
  readonly id: string;
  readonly name: string;
  readonly gender: 'male' | 'female';
  readonly url: string;
  readonly webColor?: readonly [number, number, number];
}

export interface CharacterManifest {
  readonly version: number;
  readonly defaultId: string;
  readonly characters: readonly CharacterManifestEntry[];
}

export async function fetchCharacterManifest(
  url = '/characters/manifest.json',
): Promise<CharacterManifest> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch character manifest (${response.status})`);
  }
  return (await response.json()) as CharacterManifest;
}

interface LoadedCharacter {
  readonly id: string;
  readonly root: THREE.Group;
  readonly mixer: THREE.AnimationMixer;
  readonly actions: Map<string, THREE.AnimationAction>;
  readonly materials: THREE.ShaderMaterial[];
  readonly textures: THREE.Texture[];
  readonly geometries: THREE.BufferGeometry[];
  readonly handLeft: THREE.Object3D | null;
  readonly handRight: THREE.Object3D | null;
  readonly poseController: SwingversePoseController;
  currentClip: string;
  proceduralBlend: number;
  wasProcedural: boolean;
}

const LOOP_ONCE_CLIPS = new Set(['jump', 'land', 'roll']);

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

function damp(current: number, target: number, rate: number, dt: number): number {
  return current + (target - current) * (1 - Math.exp(-rate * dt));
}

function createCharacterMaterial(
  sharedUniforms: SharedWashUniforms,
  map: THREE.Texture,
  name: string,
  alphaCutoff = 0,
): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    name,
    vertexShader: characterVert,
    fragmentShader: characterFrag,
    uniforms: {
      uMap: { value: map },
      uAlphaCutoff: { value: alphaCutoff },
      sun: sharedUniforms.sun,
      tone: sharedUniforms.tone,
      night: sharedUniforms.night,
      paint: sharedUniforms.paint,
      lantern: sharedUniforms.lantern,
      flare: sharedUniforms.flare,
      lightCount: sharedUniforms.lightCount,
    },
    side: alphaCutoff > 0 ? THREE.DoubleSide : THREE.FrontSide,
    transparent: false,
    depthWrite: true,
  });
}

function findBone(root: THREE.Object3D, canonicalName: string): THREE.Object3D | null {
  let found: THREE.Object3D | null = null;
  root.traverse((obj) => {
    if (found) return;
    if (obj.name === canonicalName || obj.name.endsWith(`_${canonicalName}`)) {
      found = obj;
    }
  });
  return found;
}

/**
 * Loads and animates realistic Renderpeople `.glb` characters with retargeted
 * Mixamo `AnimationMixer` clips and a live swing-arm bone override aiming at
 * the active `webAnchor`. Zero per-frame allocations in `update()`.
 */
export class SkinnedPlayerRig {
  readonly root: THREE.Group;

  private readonly sharedUniforms: SharedWashUniforms;
  private readonly dracoLoader: DRACOLoader;
  private readonly gltfLoader: GLTFLoader;
  private readonly cache = new Map<string, LoadedCharacter>();
  private active: LoadedCharacter | null = null;
  private loadingId: string | null = null;

  private currentLeanX = 0;
  private currentLeanZ = 0;

  constructor(sharedUniforms: SharedWashUniforms, dracoDecoderPath = '/draco/') {
    this.sharedUniforms = sharedUniforms;
    this.root = new THREE.Group();
    this.root.name = 'kyiv_skinned_player_rig';

    this.dracoLoader = new DRACOLoader();
    this.dracoLoader.setDecoderPath(dracoDecoderPath);
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(this.dracoLoader);
  }

  get hasActiveCharacter(): boolean {
    return this.active !== null;
  }

  get activeCharacterId(): string | null {
    return this.active?.id ?? null;
  }

  async loadCharacter(id: string, url: string): Promise<void> {
    if (this.active?.id === id) {
      return;
    }

    const cached = this.cache.get(id);
    if (cached) {
      this.setActive(cached);
      return;
    }

    this.loadingId = id;
    const gltf = await this.gltfLoader.loadAsync(url);
    if (this.loadingId !== id) {
      // Another character was requested while loading; still cache for later switching.
    }

    const modelRoot = gltf.scene;
    modelRoot.name = `character_${id}`;

    const materials: THREE.ShaderMaterial[] = [];
    const textures: THREE.Texture[] = [];
    const geometries: THREE.BufferGeometry[] = [];
    const seenGeoms = new Set<THREE.BufferGeometry>();

    modelRoot.traverse((obj) => {
      if (!(obj instanceof THREE.Mesh)) return;
      obj.frustumCulled = false;

      if (obj.geometry && !seenGeoms.has(obj.geometry)) {
        seenGeoms.add(obj.geometry);
        geometries.push(obj.geometry);
      }

      const toCharacterMat = (srcMat: THREE.Material | undefined, suffix: string): THREE.Material => {
        if (!srcMat) {
          return new THREE.MeshBasicMaterial();
        }
        let map: THREE.Texture | null = null;
        if ('map' in srcMat) {
          const candidateMap = srcMat.map;
          if (candidateMap instanceof THREE.Texture) {
            candidateMap.colorSpace = THREE.SRGBColorSpace;
            map = candidateMap;
            textures.push(candidateMap);
          }
        }
        if (map) {
          const alphaCutoff = srcMat.alphaTest > 0 ? srcMat.alphaTest : srcMat.transparent ? 0.35 : 0.0;
          const shaderMat = createCharacterMaterial(
            this.sharedUniforms,
            map,
            `kyiv_char_${id}_${obj.name}_${suffix}`,
            alphaCutoff,
          );
          materials.push(shaderMat);
          srcMat.dispose();
          return shaderMat;
        }
        return srcMat;
      };

      if (Array.isArray(obj.material)) {
        obj.material = obj.material.map((m, i) => toCharacterMat(m, String(i)));
      } else {
        obj.material = toCharacterMat(obj.material, '0');
      }
    });

    // Capture rest-pose bind matrices BEFORE AnimationMixer mutates any bones
    const poseController = new SwingversePoseController(modelRoot);

    const mixer = new THREE.AnimationMixer(modelRoot);
    const actions = new Map<string, THREE.AnimationAction>();
    for (const clip of gltf.animations) {
      const action = mixer.clipAction(clip);
      const key = clip.name.toLowerCase();
      if (LOOP_ONCE_CLIPS.has(key)) {
        action.setLoop(THREE.LoopOnce, 1);
        action.clampWhenFinished = true;
      } else {
        action.setLoop(THREE.LoopRepeat, Infinity);
      }
      actions.set(key, action);
    }

    const entry: LoadedCharacter = {
      id,
      root: modelRoot,
      mixer,
      actions,
      materials,
      textures,
      geometries,
      handLeft: findBone(modelRoot, 'hand_l'),
      handRight: findBone(modelRoot, 'hand_r'),
      poseController,
      currentClip: '',
      proceduralBlend: 0,
      wasProcedural: false,
    };

    // Default to idle if present
    const idleAction = actions.get('idle');
    if (idleAction) {
      idleAction.reset().play();
      entry.currentClip = 'idle';
    }

    this.cache.set(id, entry);
    if (this.loadingId === id) {
      this.setActive(entry);
    }
  }

  private setActive(entry: LoadedCharacter): void {
    if (this.active && this.active !== entry) {
      this.root.remove(this.active.root);
    }
    this.active = entry;
    if (!entry.root.parent) {
      this.root.add(entry.root);
    }
  }

  private playClip(entry: LoadedCharacter, clipName: string, timeScale = 1.0): void {
    const target = entry.actions.get(clipName) ?? entry.actions.get('idle');
    if (!target) return;
    target.timeScale = timeScale;

    if (entry.currentClip === clipName) {
      return;
    }

    const prev = entry.actions.get(entry.currentClip);
    target.reset();
    target.enabled = true;
    target.setEffectiveWeight(1);
    target.play();
    if (prev && prev !== target) {
      target.crossFadeFrom(prev, 0.16, false);
    }
    entry.currentClip = clipName;
  }

  update(snapshot: RenderFrameSnapshot): void {
    const entry = this.active;
    if (!entry) return;

    const dt = clamp(snapshot.dt, 0.001, 0.05);
    const speed3 = Math.hypot(
      snapshot.playerVelocity.x,
      snapshot.playerVelocity.y,
      snapshot.playerVelocity.z,
    );
    const planarSpeed = snapshot.runSpeed ?? Math.hypot(
      snapshot.playerVelocity.x,
      snapshot.playerVelocity.z,
    );
    const mode = snapshot.mode;
    const move = snapshot.move ?? null;
    const diving = snapshot.diving;

    // Position & facing orientation
    this.root.position.set(
      snapshot.playerPosition.x,
      snapshot.playerPosition.y,
      snapshot.playerPosition.z,
    );

    const useProceduralAir =
      mode === 'air' &&
      ((snapshot.releaseAge ?? 99) < 2.2 || (snapshot.hang ?? 0) > 0.05 || speed3 > 14);
    const useProcedural =
      entry.poseController.isValid &&
      (diving || mode === 'swing' || mode === 'zip' || mode === 'climb' || useProceduralAir);

    let targetLeanX = 0;
    let targetLeanZ = 0;

    if (useProcedural) {
      entry.proceduralBlend = entry.wasProcedural
        ? Math.min(1, entry.proceduralBlend + dt * 12)
        : 0.25;
      entry.wasProcedural = true;

      // Save previous bone quaternions so transitions blend smoothly
      entry.poseController.snapshotCurrentPose();
      entry.poseController.update(snapshot);
      entry.poseController.blendFromSnapshot(entry.proceduralBlend);
    } else {
      if (entry.wasProcedural) {
        entry.poseController.restoreRestPositions();
        entry.wasProcedural = false;
      }
      entry.proceduralBlend = Math.max(0, entry.proceduralBlend - dt * 12);

      if (mode === 'wall') {
        if (snapshot.wallNormal) {
          const rightX = Math.cos(snapshot.playerYaw);
          const rightZ = -Math.sin(snapshot.playerYaw);
          const sideDot = snapshot.wallNormal.x * rightX + snapshot.wallNormal.z * rightZ;
          targetLeanZ = clamp(sideDot * 0.42, -0.45, 0.45);
        } else {
          targetLeanZ = 0.28;
        }
        this.playClip(entry, 'run', clamp(1.1 + speed3 * 0.04, 1.0, 2.0));
      } else if (mode === 'land') {
        if (move === 'roll') {
          this.playClip(entry, 'roll', 1.25);
        } else {
          this.playClip(entry, 'land', 1.2);
        }
      } else if (mode === 'jump') {
        this.playClip(entry, 'jump', 1.15);
      } else if (mode === 'air') {
        this.playClip(entry, 'fall', 1.0);
        targetLeanX = clamp(planarSpeed * 0.008 - snapshot.playerVelocity.y * 0.003, -0.12, 0.2);
      } else if (planarSpeed >= 0.4) {
        const sprintMult = clamp(snapshot.sprintMultiplier ?? 1, 1, 5);
        const rate = clamp((0.72 + planarSpeed * 0.032) * (1 + (sprintMult - 1) * 0.35), 0.72, 3.0);
        this.playClip(entry, 'run', rate);
      } else {
        this.playClip(entry, 'idle', 1.0);
      }

      entry.mixer.update(dt);
    }

    let trickX = 0;
    let trickY = 0;
    let trickZ = 0;
    if (snapshot.trickKind) {
      const p = clamp(snapshot.trickProgress ?? 0, 0, 1);
      const eased = p * p * (3 - 2 * p);
      const spin = eased * Math.PI * 2;
      if (snapshot.trickKind === 'backflip') {
        trickX = -spin;
      } else if (snapshot.trickKind === 'barrel') {
        trickZ = spin;
      } else {
        trickX = -spin;
        trickY = spin;
      }
    }

    // SwingversePoses drives pitch/roll internally via hip/spine bones.
    // Fast-damp any residual lean when climbing so the body stays flush with the wall.
    const leanRate = mode === 'climb' ? 25 : 10;
    this.currentLeanX = damp(this.currentLeanX, targetLeanX, leanRate, dt);
    this.currentLeanZ = damp(this.currentLeanZ, targetLeanZ, leanRate, dt);
    if (mode === 'climb') {
      if (Math.abs(this.currentLeanX) < 0.01) this.currentLeanX = 0;
      if (Math.abs(this.currentLeanZ) < 0.01) this.currentLeanZ = 0;
    }
    this.root.rotation.set(
      this.currentLeanX + trickX,
      snapshot.playerYaw + trickY,
      this.currentLeanZ + trickZ,
      'YXZ',
    );
    this.root.updateMatrixWorld(true);
  }

  getWristWorldPosition(hand: -1 | 1, out: THREE.Vector3): boolean {
    const entry = this.active;
    if (!entry) return false;
    const bone = hand === -1 ? entry.handRight : entry.handLeft;
    if (!bone) return false;
    bone.getWorldPosition(out);
    return true;
  }

  dispose(): void {
    for (const entry of this.cache.values()) {
      entry.mixer.stopAllAction();
      for (const m of entry.materials) m.dispose();
      for (const t of entry.textures) t.dispose();
      for (const g of entry.geometries) g.dispose();
      if (entry.root.parent) {
        entry.root.parent.remove(entry.root);
      }
    }
    this.cache.clear();
    this.active = null;
    this.dracoLoader.dispose();
  }
}
