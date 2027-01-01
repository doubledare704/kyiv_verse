import './style.css';
import * as THREE from 'three';
import { SpringCamera } from './camera/SpringCamera';
import {
  DEFAULT_CORE_CONFIG,
  EventBus,
  GameLoop,
  KYIV_SOUND_ASSETS,
  SoundscapeController,
  ThreeAudioManager,
} from './core';
import { InputRig } from './input/InputRig';
import { RapierWorld, type MutableVec3, type Vec3 } from './physics';
import { EnvironmentColliders } from './physics/EnvironmentColliders';
import { VehicleColliders } from './physics/VehicleColliders';
import { createMutableRaycastHit } from './player/math';
import { SwingController } from './player/SwingController';
import { PLAYER_TUNING } from './player/tuning';
import type { AirTrickKind, PlayerFrameSnapshot, PlayerMode, WorldBounds } from './player/types';
import { bindGlbMaterials } from './render/materialBinder';
import { EnvironmentLighting } from './render/EnvironmentLighting';
import { PainterlyPipeline } from './render/PainterlyPipeline';
import { ParkedVehicleRenderer } from './render/ParkedVehicleRenderer';
import { PedestrianRenderer } from './render/PedestrianRenderer';
import { PublicTransportRenderer } from './render/PublicTransportRenderer';
import { StreetPropRenderer } from './render/StreetPropRenderer';
import { TrafficRenderer } from './render/TrafficRenderer';
import { VegetationRenderer } from './render/VegetationRenderer';
import type { PlayerMovementMode, RenderFrameSnapshot } from './render/types';
import { WebLineView } from './render/WebLineView';
import {
  fetchCharacterManifest,
  type CharacterManifestEntry,
} from './render/SkinnedPlayerRig';
import { Minimap } from './ui/Minimap';
import { MetroMenu } from './ui/MetroMenu';
import { SpeedHud } from './ui/SpeedHud';
import { TouchControls } from './ui/TouchControls';
import { TouchMenu, type MenuAction } from './ui/TouchMenu';
import { createGoldenGateFrontages } from './render/GoldenGateFrontages';
import { createGoldenGateMetro } from './render/GoldenGateMetro';
import { MetroMarkerView } from './render/MetroMarkerView';
import { findNearestMetroStation, type MetroStation } from './world/metroStations';
import { ChunkStream, ChunkLoader, extractMergedTrimesh, fetchWorldManifest } from './world';
import {
  ENVIRONMENT_QUALITY_PRESETS,
  SEASON_ORDER,
  type EnvironmentQuality,
  type Season,
} from './world/environment/EnvironmentTypes';
import { EnvironmentStreamer } from './world/environment/EnvironmentStreamer';
import {
  VehicleLibraryLoader,
  fetchParkedManifest,
  fetchParkedTile,
} from './world/environment/ParkedVehicleLoader';
import { ParkedVehicleStreamer } from './world/environment/ParkedVehicleStreamer';
import { createStreetGrade } from './world/environment/StreetGrade';
import { PropStreamer } from './world/environment/PropStreamer';
import {
  RoadGraph,
  TrafficStreamer,
  fetchRoadGraphTile,
  fetchTrafficManifest,
} from './world/traffic/RoadGraph';
import {
  PublicTransportSimulation,
  TransitLibraryLoader,
  fetchTransitRoutes,
  fetchTrolleyPoles,
} from './world/traffic/PublicTransport';
import { PlatformClearance, tramPlatforms } from './world/traffic/TramPlatforms';
import { TrafficSimulation } from './world/traffic/TrafficSimulation';
import { PedestrianSimulation } from './world/pedestrians/PedestrianSimulation';
import { loadPedestrianBodies } from './world/pedestrians/PedestrianLoader';
import {
  PropLibraryLoader,
  fetchPropManifest,
  fetchPropTile,
} from './world/environment/StreetPropLoader';
import {
  VegetationLibraryLoader,
  fetchEnvironmentManifest,
  fetchVegetationTile,
} from './world/environment/VegetationLoader';

interface MutableRenderFrameSnapshot {
  time: number;
  dt: number;
  readonly playerPosition: MutableVec3;
  readonly playerVelocity: MutableVec3;
  playerYaw: number;
  playerPitch: number;
  mode: PlayerMovementMode;
  airJumpReady: boolean;
  move: 'skid' | 'roll' | 'wallrun' | 'wallclimb' | null;
  runSpeed: number;
  sprintMultiplier: number;
  sprintTier: 1 | 2 | 3 | 4;
  sprintCharge: number;
  modeAge: number;
  wallNormal: Vec3 | null;
  flow: number;
  hang: number;
  releaseAge: number;
  diving: boolean;
  landingImpact: number;
  webActive: boolean;
  webAnchor: Vec3 | null;
  webTension: number;
  webSlack: number;
  webHand: -1 | 1;
  zipTarget: Vec3 | null;
  zipPointLaunchReady: boolean;
  trickKind: AirTrickKind | null;
  trickProgress: number;
  trickCombo: number;
  waterSkimAge: number;
  boundaryWarning: number;
  readonly cameraPosition: MutableVec3;
  readonly cameraLookAt: MutableVec3;
  cameraFov: number;
  cameraRoll: number;
  cameraYaw: number;
  focusDistance: number;
}

const DEFAULT_SPAWN: Vec3 = { x: 0, y: 26, z: 0 };

function toRenderMode(mode: PlayerMode): PlayerMovementMode {
  if (mode === 'wallrun') return 'wall';
  if (mode === 'wallclimb') return 'climb';
  return mode;
}

/**
 * Builds a minimal Kyiv-avenue dev blockout when `.glb` district chunks are not
 * yet present on disk. Uses the exact same `bindGlbMaterials` + `extractMergedTrimesh`
 * + `IPhysicsWorld.registerColliderChunk` pipeline as production chunks.
 */
function buildDevBlockout(
  scene: THREE.Scene,
  physics: RapierWorld,
  pipeline: PainterlyPipeline,
): void {
  const groundGroup = new THREE.Group();
  groundGroup.name = 'dev_blockout_ground';

  const roadMat = new THREE.MeshStandardMaterial({ name: 'road', color: 0x3b3f4a });
  const groundMesh = new THREE.Mesh(new THREE.BoxGeometry(600, 2, 600), roadMat);
  groundMesh.position.set(0, -1, 0);
  groundMesh.name = 'road';
  groundGroup.add(groundMesh);

  const groundTrimesh = extractMergedTrimesh(groundGroup);
  physics.registerColliderChunk('dev_ground', groundTrimesh.vertices, groundTrimesh.indices, {
    surfaceTag: 'terrain',
  });
  bindGlbMaterials(groundGroup, pipeline.sharedUniforms);
  scene.add(groundGroup);

  const buildingsGroup = new THREE.Group();
  buildingsGroup.name = 'dev_blockout_buildings';

  const wallPalette = [0xc97b5d, 0xd4a373, 0xb88b6e, 0x8f9aa8, 0xc2956e];
  const roofMat = new THREE.MeshStandardMaterial({ name: 'roof', color: 0x4a5568 });
  const glassMat = new THREE.MeshStandardMaterial({ name: 'glass', color: 0x6ea4bf });

  // Spawn rooftop platform at (0, 24, 0) so the player starts above the avenue.
  const spawnWallMat = new THREE.MeshStandardMaterial({ name: 'wall', color: 0xc97b5d });
  const spawnTower = new THREE.Mesh(new THREE.BoxGeometry(16, 24, 16), spawnWallMat);
  spawnTower.position.set(0, 12, 0);
  spawnTower.name = 'wall';
  buildingsGroup.add(spawnTower);

  const spawnRoof = new THREE.Mesh(new THREE.BoxGeometry(16.4, 0.8, 16.4), roofMat);
  spawnRoof.position.set(0, 24.4, 0);
  spawnRoof.name = 'roof';
  buildingsGroup.add(spawnRoof);

  // Two parallel rows of buildings forming a swingable boulevard along -Z and +Z.
  for (let row = -5; row <= 5; row += 1) {
    const z = row * 38;
    for (const side of [-1, 1] as const) {
      if (row === 0 && side === 1) {
        continue;
      }
      const x = side * (26 + ((Math.abs(row * 7 + side * 3) % 3) * 4));
      const width = 16 + ((Math.abs(row * 5) % 4) * 3);
      const depth = 18 + ((Math.abs(row * 3 + side) % 3) * 4);
      const height = 28 + ((Math.abs(row * 11 + side * 5) % 6) * 9);

      const paletteIdx = Math.abs(row + (side > 0 ? 2 : 0)) % wallPalette.length;
      const colorHex = wallPalette[paletteIdx] ?? 0xc97b5d;
      const wallMat = new THREE.MeshStandardMaterial({ name: 'wall', color: colorHex });

      const body = new THREE.Mesh(new THREE.BoxGeometry(width, height, depth), wallMat);
      body.position.set(x, height * 0.5, z);
      body.name = 'wall';
      buildingsGroup.add(body);

      const roof = new THREE.Mesh(new THREE.BoxGeometry(width + 0.5, 0.8, depth + 0.5), roofMat);
      roof.position.set(x, height + 0.4, z);
      roof.name = 'roof';
      buildingsGroup.add(roof);

      // Upper glass crown on taller towers for visual contrast.
      if (height >= 46) {
        const crown = new THREE.Mesh(
          new THREE.BoxGeometry(width * 0.72, 8, depth * 0.72),
          glassMat,
        );
        crown.position.set(x, height + 4.4, z);
        crown.name = 'glass';
        buildingsGroup.add(crown);
      }
    }
  }

  const buildingTrimesh = extractMergedTrimesh(buildingsGroup);
  physics.registerColliderChunk(
    'dev_buildings',
    buildingTrimesh.vertices,
    buildingTrimesh.indices,
    { surfaceTag: 'building' },
  );
  bindGlbMaterials(buildingsGroup, pipeline.sharedUniforms);
  scene.add(buildingsGroup);
}

async function bootstrap(): Promise<void> {
  const canvas = document.createElement('canvas');
  canvas.style.width = '100%';
  canvas.style.height = '100%';
  document.body.appendChild(canvas);

  const physics = new RapierWorld();
  await physics.init();

  const UI_QUALITY_ORDER: readonly EnvironmentQuality[] = ['low', 'medium', 'high'];
  const QUALITY_MAX_DPR: Readonly<Record<EnvironmentQuality, number>> = {
    low: 1.0,
    medium: 1.5,
    high: 2.0,
    ultra: 2.0,
  };
  const QUALITY_PAINTERLY_LEVEL: Readonly<Record<EnvironmentQuality, 0 | 1 | 2>> = {
    low: 0,
    medium: 1,
    high: 2,
    ultra: 2,
  };
  const getTargetPixelRatio = (quality: EnvironmentQuality): number =>
    Math.min(window.devicePixelRatio || 1, QUALITY_MAX_DPR[quality]);

  let seasonIdx = SEASON_ORDER.indexOf('summer');
  // Phones and tablets start on the cheap preset; the menu can raise it.
  const coarsePointer = window.matchMedia('(pointer: coarse)').matches;
  let qualityIdx = UI_QUALITY_ORDER.indexOf(coarsePointer ? 'low' : 'high');
  const qualityBadgeEl = document.getElementById('quality-badge');
  const updateQualityBadge = (quality: EnvironmentQuality): void => {
    if (!qualityBadgeEl) return;
    const dpr = getTargetPixelRatio(quality).toFixed(2).replace(/\.00$/, '');
    qualityBadgeEl.textContent = `Graphics: ${quality.toUpperCase()} (${dpr}×)`;
  };
  updateQualityBadge(UI_QUALITY_ORDER[qualityIdx] ?? 'high');

  const events = new EventBus();
  const pipeline = new PainterlyPipeline({
    canvas,
    width: window.innerWidth,
    height: window.innerHeight,
    pixelRatio: getTargetPixelRatio(UI_QUALITY_ORDER[qualityIdx] ?? 'high'),
    quality: QUALITY_PAINTERLY_LEVEL[UI_QUALITY_ORDER[qualityIdx] ?? 'high'],
  });

  const audioManager = new ThreeAudioManager();
  pipeline.camera.add(audioManager.listener);

  const AUDIO_STORAGE_KEY = 'kyiv_verse_audio';
  let savedAudioPrefs: { muted?: boolean; musicEnabled?: boolean } = {};
  try {
    const raw = window.localStorage.getItem(AUDIO_STORAGE_KEY);
    if (raw) {
      const parsed: unknown = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') {
        const rec = parsed as Record<string, unknown>;
        savedAudioPrefs = {
          muted: typeof rec['muted'] === 'boolean' ? rec['muted'] : false,
          musicEnabled: typeof rec['musicEnabled'] === 'boolean' ? rec['musicEnabled'] : true,
        };
      }
    }
  } catch {
    savedAudioPrefs = {};
  }

  const soundscape = new SoundscapeController(audioManager, savedAudioPrefs);
  soundscape.start();
  void audioManager.preload(KYIV_SOUND_ASSETS);

  const saveAudioPrefs = (): void => {
    try {
      window.localStorage.setItem(
        AUDIO_STORAGE_KEY,
        JSON.stringify({
          muted: soundscape.isMuted(),
          musicEnabled: soundscape.isMusicEnabled(),
        }),
      );
    } catch {
      // Ignore storage errors (private mode, etc.)
    }
  };

  const audioToggleBtn = document.getElementById('audio-toggle') as HTMLButtonElement | null;
  const musicToggleBtn = document.getElementById('music-toggle') as HTMLButtonElement | null;
  const updateAudioButtons = (): void => {
    if (audioToggleBtn) {
      const muted = soundscape.isMuted();
      audioToggleBtn.textContent = muted ? 'Sound: MUTED' : 'Sound: ON';
      audioToggleBtn.classList.toggle('off', muted);
    }
    if (musicToggleBtn) {
      const on = soundscape.isMusicEnabled() && !soundscape.isMuted();
      musicToggleBtn.textContent = soundscape.isMusicEnabled() ? 'Music: ON' : 'Music: OFF';
      musicToggleBtn.classList.toggle('off', !on);
    }
  };
  updateAudioButtons();

  const toggleSoundMute = (): void => {
    void audioManager.unlock();
    const muted = soundscape.toggleMute();
    updateAudioButtons();
    saveAudioPrefs();
    if (!muted) {
      soundscape.playUiClick();
    }
  };

  const toggleMusic = (): void => {
    void audioManager.unlock();
    soundscape.toggleMusic();
    updateAudioButtons();
    saveAudioPrefs();
    soundscape.playUiClick();
  };

  audioToggleBtn?.addEventListener('pointerdown', (e) => e.stopPropagation());
  audioToggleBtn?.addEventListener('click', (e) => {
    e.stopPropagation();
    toggleSoundMute();
  });
  musicToggleBtn?.addEventListener('pointerdown', (e) => e.stopPropagation());
  musicToggleBtn?.addEventListener('click', (e) => {
    e.stopPropagation();
    toggleMusic();
  });

  const handleVisibilityChange = (): void => {
    if (document.hidden) {
      audioManager.suspend();
    } else {
      audioManager.resume();
    }
  };
  document.addEventListener('visibilitychange', handleVisibilityChange);

  // A touch `pointerdown` does not count as user activation on iOS, so listen for the
  // release too and keep trying until the context is actually running.
  const unlockEvents = ['pointerdown', 'pointerup', 'touchend', 'keydown'] as const;
  const unlockAudio = (): void => {
    void audioManager.unlock().then(() => {
      if (!audioManager.isUnlocked()) return;
      for (const type of unlockEvents) window.removeEventListener(type, unlockAudio);
    });
  };
  for (const type of unlockEvents) window.addEventListener(type, unlockAudio);

  const webLineView = new WebLineView(pipeline.sharedUniforms);
  pipeline.scene.add(webLineView.group);
  const minimap = new Minimap(
    document.getElementById('minimap'),
    document.getElementById('minimap-canvas') as HTMLCanvasElement | null,
  );
  const speedHud = new SpeedHud(document.getElementById('sprint-hud'));
  const metroMarkerView = new MetroMarkerView((x, z) => {
    const hit = physics.raycast({ x, y: 240, z }, { x: 0, y: -1, z: 0 }, 340);
    return hit ? hit.point.y : null;
  });
  pipeline.scene.add(metroMarkerView.group);

  // Realistic character picker (loads async so the city starts immediately)
  const CHAR_STORAGE_KEY = 'kyiv_verse_character';
  let characterList: readonly CharacterManifestEntry[] = [];
  let activeCharacterIdx = 0;
  const pickerEl = document.getElementById('character-picker');

  const updatePickerButtons = (activeId: string): void => {
    if (!pickerEl) return;
    for (const child of Array.from(pickerEl.children)) {
      if (child instanceof HTMLButtonElement) {
        child.classList.toggle('active', child.dataset['charId'] === activeId);
      }
    }
  };

  const selectCharacterByIndex = (idx: number): void => {
    if (characterList.length === 0) return;
    const wrapped = ((idx % characterList.length) + characterList.length) % characterList.length;
    const entry = characterList[wrapped];
    if (!entry) return;
    activeCharacterIdx = wrapped;
    updatePickerButtons(entry.id);
    try {
      window.localStorage.setItem(CHAR_STORAGE_KEY, entry.id);
    } catch {
      // Ignore storage errors (private mode, etc.)
    }
    void webLineView.loadCharacter(entry.id, entry.url, entry.webColor).catch((err: unknown) => {
      console.warn(`Failed to load character '${entry.id}':`, err);
    });
    soundscape.playUiClick();
  };

  void (async () => {
    try {
      const charManifest = await fetchCharacterManifest('/characters/manifest.json');
      characterList = charManifest.characters;
      let savedId: string | null = null;
      try {
        savedId = window.localStorage.getItem(CHAR_STORAGE_KEY);
      } catch {
        savedId = null;
      }
      const startId = savedId ?? charManifest.defaultId;
      const startIdx = Math.max(
        0,
        characterList.findIndex((c) => c.id === startId),
      );
      if (pickerEl) {
        pickerEl.innerHTML = '';
        characterList.forEach((entry, index) => {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.textContent = entry.name;
          btn.dataset['charId'] = entry.id;
          btn.addEventListener('pointerdown', (e) => {
            e.stopPropagation();
          });
          btn.addEventListener('click', (e) => {
            e.stopPropagation();
            selectCharacterByIndex(index);
          });
          pickerEl.appendChild(btn);
        });
      }
      selectCharacterByIndex(startIdx);
    } catch (err: unknown) {
      console.warn('Character manifest unavailable; using procedural fallback:', err);
    }
  })();

  // Attempt to load production Kyiv district chunks; fall back to dev blockout if absent.
  let spawnPoint: Vec3 = DEFAULT_SPAWN;
  let loadedWorldBounds: WorldBounds | null = null;
  let loadedKyivWorld = false;
  let chunkLoader: ChunkLoader | null = null;
  let stream: ChunkStream | null = null;
  let vegLibLoader: VegetationLibraryLoader | null = null;
  let envStreamer: EnvironmentStreamer | null = null;
  let vegetationRenderer: VegetationRenderer | null = null;
  let envColliders: EnvironmentColliders | null = null;
  let propLibLoader: PropLibraryLoader | null = null;
  let propStreamer: PropStreamer | null = null;
  let streetPropRenderer: StreetPropRenderer | null = null;
  let vehLibLoader: VehicleLibraryLoader | null = null;
  let parkedStreamer: ParkedVehicleStreamer | null = null;
  let parkedVehicleRenderer: ParkedVehicleRenderer | null = null;
  let roadGraph: RoadGraph | null = null;
  let trafficStreamer: TrafficStreamer | null = null;
  let trafficSim: TrafficSimulation | null = null;
  let trafficRenderer: TrafficRenderer | null = null;
  let pedestrianSim: PedestrianSimulation | null = null;
  let pedestrianRenderer: PedestrianRenderer | null = null;
  let vehicleColliders: VehicleColliders | null = null;
  let transitLibLoader: TransitLibraryLoader | null = null;
  let transitSim: PublicTransportSimulation | null = null;
  let transitRenderer: PublicTransportRenderer | null = null;
  let envLighting: EnvironmentLighting | null = null;

  try {
    const manifest = await fetchWorldManifest('/world/manifest.json');
    spawnPoint = manifest.spawnPoint;
    loadedKyivWorld = true;
    let minX = Infinity;
    let maxX = -Infinity;
    let minZ = Infinity;
    let maxZ = -Infinity;
    for (const c of manifest.chunks) {
      if (c.bounds) {
        if (c.bounds.min.x < minX) minX = c.bounds.min.x;
        if (c.bounds.max.x > maxX) maxX = c.bounds.max.x;
        if (c.bounds.min.z < minZ) minZ = c.bounds.min.z;
        if (c.bounds.max.z > maxZ) maxZ = c.bounds.max.z;
      }
    }
    if (Number.isFinite(minX) && Number.isFinite(maxX) && Number.isFinite(minZ) && Number.isFinite(maxZ)) {
      loadedWorldBounds = { minX, maxX, minZ, maxZ };
    }
    minimap.setLandmarks(manifest);
    const loader = new ChunkLoader({ dracoDecoderPath: manifest.dracoDecoderPath });
    chunkLoader = loader;
    const city = new ChunkStream(manifest.chunks, spawnPoint, {
      async load(descriptor) {
        const chunk = await loader.loadChunk(descriptor, physics, root => {
          bindGlbMaterials(root, pipeline.sharedUniforms);
          if (descriptor.id === 'golden_gate_square') {
            root.add(createGoldenGateMetro(pipeline.sharedUniforms), createGoldenGateFrontages(pipeline.sharedUniforms));
          }
        });
        pipeline.scene.add(chunk.visualRoot);
        events.emit('world:chunkLoaded', { chunkId: descriptor.id });
      },
      unload(id) {
        loader.unloadChunk(id);
        events.emit('world:chunkUnloaded', { chunkId: id });
      },
    });
    await city.start();
    stream = city;
    stream.update(spawnPoint);
  } catch (error) {
    console.warn('Unable to load Kyiv spawn', error);
    chunkLoader?.dispose();
    chunkLoader = null;
    spawnPoint = DEFAULT_SPAWN;
    buildDevBlockout(pipeline.scene, physics, pipeline);
  }

  // Rapier indexes new static colliders on step, including the spawn roof.
  physics.step(DEFAULT_CORE_CONFIG.fixedDt);
  const dropHeight = spawnPoint.y;
  const resolveMetroGround = (x: number, z: number): Vec3 => {
    const offsets: readonly (readonly [number, number])[] = [
      [0, 0],
      [8, 0],
      [-8, 0],
      [0, 8],
      [0, -8],
    ];
    let fallback: Vec3 | null = null;
    for (const [ox, oz] of offsets) {
      const px = x + ox;
      const pz = z + oz;
      const down = { x: 0, y: -1, z: 0 };
      const hit = physics.raycast({ x: px, y: 240, z: pz }, down, 340);
      if (!hit) continue;
      const top = { x: px, y: hit.point.y + 0.12, z: pz };
      // Landmark paving is tagged as building: it is still ground when the terrain lies right under it.
      const paving = (): boolean =>
        physics.raycast({ x: px, y: top.y - 0.17, z: pz }, down, 1)?.surfaceTag === 'terrain';
      if (hit.surfaceTag === 'terrain' || paving()) return top;
      fallback ??= top;
    }
    return fallback ?? { x, y: dropHeight, z };
  };

  // The manifest spawn is the Khreshchatyk metro mark: stand the player on the ground there.
  if (loadedKyivWorld) spawnPoint = resolveMetroGround(spawnPoint.x, spawnPoint.z);
  const player = new SwingController(physics, spawnPoint, Math.PI);
  if (loadedWorldBounds) {
    player.setWorldBounds(loadedWorldBounds);
  }
  if (loadedKyivWorld) {
    player.setWaterLevel(PLAYER_TUNING.water.levelY);
  }
  const springCamera = new SpringCamera(pipeline.camera, physics);
  springCamera.reset({ yaw: Math.PI, pitch: 0.12, position: spawnPoint });

  let prevMode: PlayerMode = player.getSnapshot().mode;
  let prevWebActive = false;

  const placePlayer = (position: Vec3, yaw: number): void => {
    player.reset(position, yaw);
    springCamera.reset({ yaw, pitch: 0.12, position });
    soundscape.reset();
    prevMode = player.getSnapshot().mode;
    prevWebActive = false;
  };

  let closestMetro = findNearestMetroStation(spawnPoint.x, spawnPoint.z, Infinity)!.station;
  // Reset returns to the metro closest to the player. The dev blockout has no city to travel across.
  const resetSession = (): void => {
    if (loadedKyivWorld) travelTo(closestMetro);
    else placePlayer(spawnPoint, Math.PI);
  };

  const touchRoot = document.getElementById('touch-controls');
  const inputRig = new InputRig(canvas, { touchContainer: touchRoot, onReset: resetSession });
  const touchControls = new TouchControls(touchRoot, inputRig);

  let touchUi = false;
  const enableTouchUi = (): void => {
    if (touchUi) return;
    touchUi = true;
    document.body.classList.add('touch');
    // With both thumbs busy the camera has to follow the player by itself.
    springCamera.assist = true;
  };
  if (coarsePointer) enableTouchUi();
  window.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'touch') enableTouchUi();
  });

  let isTeleporting = false;
  let currentNearbyMetro: MetroStation | null = null;
  const travelTo = (station: MetroStation): void => {
    if (isTeleporting) return;
    isTeleporting = true;
    metroMenu.close();
    inputRig.reset();
    void (async () => {
      try {
        soundscape.playMetroChime();
        await metroMenu.fadeOut(station);
        if (stream) {
          await Promise.race([
            stream.ensureLoadedAt(station.x, station.z),
            new Promise<void>((resolve) => window.setTimeout(resolve, 4000)),
          ]);
        }
        physics.step(DEFAULT_CORE_CONFIG.fixedDt);
        const targetPos = resolveMetroGround(station.x, station.z);
        // Look through the gate from the pedestrian promenade.
        const yaw = station.id === 'zoloti_vorota' ? 0.35 : Math.PI;
        placePlayer(targetPos, yaw);
        stream?.update(targetPos);
        chunkLoader?.updateDetails(targetPos);
        envStreamer?.update(targetPos, 0, 0);
        propStreamer?.update(targetPos, 0, 0);
        parkedStreamer?.update(targetPos, 0, 0);
        trafficStreamer?.update(targetPos, 0, 0);
        envColliders?.update(targetPos);
        await new Promise<void>((resolve) => window.setTimeout(resolve, 150));
        await metroMenu.fadeIn();
      } finally {
        isTeleporting = false;
      }
    })();
  };

  const metroMenu = new MetroMenu(
    {
      prompt: document.getElementById('metro-prompt'),
      overlay: document.getElementById('metro-menu'),
      fade: document.getElementById('teleport-fade'),
    },
    travelTo,
  );

  // Capture Tab before InputRig so proximity-gated Metro menu toggles cleanly
  window.addEventListener(
    'keydown',
    (event: KeyboardEvent) => {
      if (event.code !== 'KeyT' || event.repeat) return;
      if (metroMenu.isOpen) return; // handled by MetroMenu capture listener
      if (currentNearbyMetro !== null && !isTeleporting) {
        event.preventDefault();
        event.stopPropagation();
        if (document.pointerLockElement === canvas) {
          document.exitPointerLock();
        }
        inputRig.reset();
        soundscape.playMetroChime();
        metroMenu.open(currentNearbyMetro);
      }
    },
    true,
  );

  // Initialize citywide vegetation asynchronously (fails gracefully in blockout mode).
  void (async () => {
    try {
      const loader = new VegetationLibraryLoader('/draco/');
      vegLibLoader = loader;
      const [envManifest, lib] = await Promise.all([
        fetchEnvironmentManifest('/world/environment/manifest.json'),
        loader.loadLibrary('/environment/vegetation/catalog.json'),
      ]);
      const renderer = new VegetationRenderer(
        lib,
        pipeline.sharedUniforms,
        UI_QUALITY_ORDER[qualityIdx] ?? 'high',
        SEASON_ORDER[seasonIdx] ?? 'summer',
      );
      const colliders = new EnvironmentColliders(physics, lib.catalog);
      vegetationRenderer = renderer;
      envColliders = colliders;
      pipeline.scene.add(renderer.group);

      const streamer = new EnvironmentStreamer(envManifest.tiles, {
        fetchTile: (entry) => fetchVegetationTile(entry.id, entry.url),
        onTileLoaded: (tile) => {
          renderer.addTile(tile);
          colliders.addTile(tile);
        },
        onTileUnloaded: (id) => {
          renderer.removeTile(id);
          colliders.removeTile(id);
        },
      });
      streamer.setCanopyRange(ENVIRONMENT_QUALITY_PRESETS[renderer.getQuality()].clusterMaxDist);
      envStreamer = streamer;
      streamer.update(player.getSnapshot().position);

      const clearance = new PlatformClearance();
      // Initialize citywide street furniture & nighttime lamp lighting
      try {
        const pLoader = new PropLibraryLoader('/draco/');
        propLibLoader = pLoader;
        const [propManifest, propLib] = await Promise.all([
          fetchPropManifest('/world/environment/props_manifest.json'),
          pLoader.loadLibrary('/environment/street_props/catalog.json'),
        ]);
        const streetGrade = createStreetGrade(physics);
        const pRenderer = new StreetPropRenderer(
          propLib,
          pipeline.sharedUniforms,
          UI_QUALITY_ORDER[qualityIdx] ?? 'high',
          streetGrade,
        );
        const lighting = new EnvironmentLighting(pipeline.sharedUniforms, propLib.catalog, streetGrade);
        colliders.setPropCatalog(propLib.catalog);
        streetPropRenderer = pRenderer;
        envLighting = lighting;
        pipeline.scene.add(pRenderer.group);
        pipeline.scene.add(lighting.group);

        const pStreamer = new PropStreamer(propManifest.tiles, {
          fetchTile: (entry) => fetchPropTile(entry.id, entry.url),
          onTileLoaded: (tile) => {
            clearance.addTile(tile);
            pRenderer.addTile(tile);
            lighting.addTile(tile);
            colliders.addPropTile(tile);
          },
          onTileUnloaded: (id) => {
            clearance.removeTile(id);
            pRenderer.removeTile(id);
            lighting.removeTile(id);
            colliders.removePropTile(id);
          },
        });
        propStreamer = pStreamer;
        pStreamer.update(player.getSnapshot().position);
      } catch (propError) {
        console.warn('Street furniture environment unavailable:', propError);
        propLibLoader?.dispose();
        propLibLoader = null;
      }

      // Initialize citywide parked vehicles asynchronously
      try {
        const vLoader = new VehicleLibraryLoader('/draco/');
        vehLibLoader = vLoader;
        const [parkedManifest, vehLib] = await Promise.all([
          fetchParkedManifest('/world/environment/parked_manifest.json'),
          vLoader.loadLibrary('/environment/vehicles/catalog.json'),
        ]);
        const vRenderer = new ParkedVehicleRenderer(
          vehLib,
          pipeline.sharedUniforms,
          UI_QUALITY_ORDER[qualityIdx] ?? 'high',
        );
        colliders.setVehicleCatalog(vehLib.catalog);
        parkedVehicleRenderer = vRenderer;
        pipeline.scene.add(vRenderer.group);

        const vStreamer = new ParkedVehicleStreamer(parkedManifest.tiles, {
          fetchTile: (entry) => fetchParkedTile(entry.id, entry.url),
          onTileLoaded: (tile) => {
            vRenderer.addTile(tile);
            colliders.addParkedTile(tile);
          },
          onTileUnloaded: (id) => {
            vRenderer.removeTile(id);
            colliders.removeParkedTile(id);
          },
        });
        parkedStreamer = vStreamer;
        vStreamer.update(player.getSnapshot().position);

        // Initialize citywide moving traffic sharing the already-loaded VehicleGeometrySet
        try {
          const trafficManifest = await fetchTrafficManifest('/world/traffic/manifest.json');
          const graph = new RoadGraph();
          const sim = new TrafficSimulation(graph, UI_QUALITY_ORDER[qualityIdx] ?? 'high');
          const tRenderer = new TrafficRenderer(
            vehLib,
            pipeline.sharedUniforms,
            UI_QUALITY_ORDER[qualityIdx] ?? 'high',
          );
          const groundRayStart = { x: 0, y: 120, z: 0 };
          const groundRayDown = { x: 0, y: -1, z: 0 };
          const groundHit = createMutableRaycastHit();
          const pSim = new PedestrianSimulation(
            graph,
            UI_QUALITY_ORDER[qualityIdx] ?? 'high',
            {
              groundHeightFn: (x, z) => {
                groundRayStart.x = x;
                groundRayStart.z = z;
                // Cars, benches and lamps are not ground to walk on.
                return physics.raycastInto(groundRayStart, groundRayDown, 200, groundHit) && groundHit.surfaceTag !== 'prop'
                  ? groundHit.point.y : null;
              },
            },
          );
          const pedBodies = await loadPedestrianBodies('/environment/pedestrians/catalog.json').catch((error: unknown) => {
            console.warn('Pedestrian models unavailable:', error);
            return [];
          });
          const pedRenderer = new PedestrianRenderer(
            pedBodies,
            pipeline.sharedUniforms,
            UI_QUALITY_ORDER[qualityIdx] ?? 'high',
          );
          const vColliders = new VehicleColliders(physics, vehLib.catalog);
          roadGraph = graph;
          trafficSim = sim;
          trafficRenderer = tRenderer;
          pedestrianSim = pSim;
          pedestrianRenderer = pedRenderer;
          vehicleColliders = vColliders;
          pipeline.scene.add(tRenderer.group);
          pipeline.scene.add(pedRenderer.group);

          const tStreamer = new TrafficStreamer(trafficManifest.tiles, {
            fetchTile: (entry) => fetchRoadGraphTile(entry.id, entry.url, entry.curbDistanceDm),
            onTileLoaded: (tile) => {
              graph.addTile(tile);
            },
            onTileUnloaded: (id) => {
              graph.removeTile(id);
            },
          });
          trafficStreamer = tStreamer;
          tStreamer.update(player.getSnapshot().position);

          // Initialize Kyiv public transport (buses, trolleybuses, marshrutkas, trams)
          try {
            const trLoader = new TransitLibraryLoader('/draco/');
            transitLibLoader = trLoader;
            const [transitRoutes, trolleyPoles, transitLib] = await Promise.all([
              fetchTransitRoutes('/world/traffic/transit_routes.bin'),
              fetchTrolleyPoles('/world/traffic/trolley_poles.bin'),
              trLoader.loadLibrary('/environment/transit/catalog.json'),
            ]);
            const trSim = new PublicTransportSimulation(
              transitRoutes,
              transitLib.catalog,
              UI_QUALITY_ORDER[qualityIdx] ?? 'high',
            );
            const trRenderer = new PublicTransportRenderer(
              transitLib,
              transitRoutes,
              tramPlatforms(transitRoutes),
              clearance,
              pipeline.sharedUniforms,
              UI_QUALITY_ORDER[qualityIdx] ?? 'high',
              trolleyPoles,
            );
            vColliders.setTransitCatalog(transitLib.catalog);
            transitSim = trSim;
            transitRenderer = trRenderer;
            pipeline.scene.add(trRenderer.group);
          } catch (transitError) {
            console.warn('Public transport unavailable:', transitError);
            transitLibLoader?.dispose();
            transitLibLoader = null;
          }
        } catch (trafficError) {
          console.warn('Moving traffic unavailable:', trafficError);
        }
      } catch (vehError) {
        console.warn('Parked vehicles environment unavailable:', vehError);
        vehLibLoader?.dispose();
        vehLibLoader = null;
      }
    } catch (error) {
      console.warn('Vegetation environment unavailable:', error);
      vegLibLoader?.dispose();
      vegLibLoader = null;
    }
  })();

  // Update HUD hint to match swinging + environment controls.
  const hudSpan = document.querySelector('#hud > span');
  if (hudSpan) {
    hudSpan.innerHTML =
      'Click to look · <kbd>WASD</kbd> move · <kbd>Shift</kbd> sprint · <kbd>E</kbd> swing · <kbd>F</kbd> zip · <kbd>X</kbd> trick · <kbd>Space</kbd> jump · <kbd>Q</kbd> dive · <kbd>T</kbd> metro · <kbd>N</kbd> night · <kbd>V</kbd> season · <kbd>G</kbd> quality · <kbd>M</kbd> map · <kbd>C</kbd> character · <kbd>U</kbd> mute · <kbd>B</kbd> music · <kbd>R</kbd> nearest metro';
  }

  const traversalToastEl = document.getElementById('traversal-toast');
  let lastToastKey = '';
  const updateTraversalToast = (snap: RenderFrameSnapshot): void => {
    if (!traversalToastEl) return;
    let text = '';
    let kind: '' | 'warn' | 'launch' = '';
    if ((snap.boundaryWarning ?? 0) > 0.05) {
      text = 'World edge · Returning to Kyiv';
      kind = 'warn';
    } else if (snap.zipPointLaunchReady) {
      text = touchUi ? 'Point-Launch!' : '[Space] Point-Launch!';
      kind = 'launch';
    } else if (snap.trickKind) {
      const label = snap.trickKind.replace('_', ' ');
      const combo = (snap.trickCombo ?? 0) + 1;
      text = combo > 1 ? `${label} ×${combo} · FLOW` : `${label} · FLOW`;
      kind = 'launch';
    } else if (snap.zipTarget && !snap.webActive && !touchUi) {
      text = '[F] Web-Zip';
    }
    const key = `${kind}:${text}`;
    if (key === lastToastKey) return;
    lastToastKey = key;
    if (!text) {
      traversalToastEl.classList.remove('visible', 'warn', 'launch');
      return;
    }
    traversalToastEl.textContent = text;
    traversalToastEl.classList.toggle('warn', kind === 'warn');
    traversalToastEl.classList.toggle('launch', kind === 'launch');
    traversalToastEl.classList.add('visible');
  };

  // Pre-allocated mutable backing structs for zero-allocation hot loops.
  const renderAnchor: MutableVec3 = { x: 0, y: 0, z: 0 };
  const renderZipTarget: MutableVec3 = { x: 0, y: 0, z: 0 };
  const renderWallNormal: MutableVec3 = { x: 0, y: 0, z: 0 };
  const renderSnapshot: MutableRenderFrameSnapshot = {
    time: 0,
    dt: 1 / 60,
    playerPosition: { x: spawnPoint.x, y: spawnPoint.y, z: spawnPoint.z },
    playerVelocity: { x: 0, y: 0, z: 0 },
    playerYaw: Math.PI,
    playerPitch: 0,
    mode: 'air',
    airJumpReady: true,
    move: null,
    runSpeed: 0,
    sprintMultiplier: 1,
    sprintTier: 1,
    sprintCharge: 0,
    modeAge: 0,
    wallNormal: null,
    flow: 0,
    hang: 0,
    releaseAge: 99,
    diving: false,
    landingImpact: 0,
    webActive: false,
    webAnchor: null,
    webTension: 0,
    webSlack: 0,
    webHand: 1,
    zipTarget: null,
    zipPointLaunchReady: false,
    trickKind: null,
    trickProgress: 0,
    trickCombo: 0,
    waterSkimAge: Infinity,
    boundaryWarning: 0,
    cameraPosition: { x: spawnPoint.x, y: spawnPoint.y + 3, z: spawnPoint.z + 6 },
    cameraLookAt: { x: spawnPoint.x, y: spawnPoint.y + 1.4, z: spawnPoint.z },
    cameraFov: pipeline.camera.fov,
    cameraRoll: 0,
    cameraYaw: 0,
    focusDistance: springCamera.focus,
  };
  const scratchForward = new THREE.Vector3();

  let elapsedSeconds = 0;
  let nightMode = false;
  let lastInput = inputRig.sample();

  const toggleNight = (): void => {
    nightMode = !nightMode;
    pipeline.setNight(nightMode ? 1 : 0, true);
  };
  const cycleSeason = (): void => {
    seasonIdx = (seasonIdx + 1) % SEASON_ORDER.length;
    const nextSeason: Season = SEASON_ORDER[seasonIdx] ?? 'summer';
    vegetationRenderer?.setSeason(nextSeason, true);
  };
  const cycleQuality = (): void => {
    qualityIdx = (qualityIdx + 1) % UI_QUALITY_ORDER.length;
    const nextQuality: EnvironmentQuality = UI_QUALITY_ORDER[qualityIdx] ?? 'high';
    updateQualityBadge(nextQuality);
    pipeline.setQuality(QUALITY_PAINTERLY_LEVEL[nextQuality]);
    pipeline.resize(window.innerWidth, window.innerHeight, getTargetPixelRatio(nextQuality));
    vegetationRenderer?.setQuality(nextQuality);
    envStreamer?.setCanopyRange(ENVIRONMENT_QUALITY_PRESETS[nextQuality].clusterMaxDist);
    streetPropRenderer?.setQuality(nextQuality);
    parkedVehicleRenderer?.setQuality(nextQuality);
    trafficSim?.setQuality(nextQuality);
    trafficRenderer?.setQuality(nextQuality);
    pedestrianSim?.setQuality(nextQuality);
    pedestrianRenderer?.setQuality(nextQuality);
    transitSim?.setQuality(nextQuality);
    transitRenderer?.setQuality(nextQuality);
  };

  window.addEventListener('keydown', (event: KeyboardEvent) => {
    if (event.repeat) {
      return;
    }
    if (event.code === 'KeyN') {
      toggleNight();
    } else if (event.code === 'KeyV') {
      cycleSeason();
    } else if (event.code === 'KeyG') {
      cycleQuality();
    } else if (event.code === 'KeyM') {
      minimap.cycleMode();
    } else if (event.code === 'KeyC') {
      selectCharacterByIndex(activeCharacterIdx + 1);
    } else if (event.code === 'KeyU') {
      toggleSoundMute();
    } else if (event.code === 'KeyB') {
      toggleMusic();
    }
  });

  let lookSensitivity = 1;
  let invertLook = false;
  const onOff = (value: boolean): string => (value ? 'ON' : 'OFF');
  const menuActions: readonly MenuAction[] = [
    { label: () => 'Go to nearest metro', run: resetSession, closes: true },
    { label: () => 'Change map view', run: () => minimap.cycleMode() },
    {
      label: () => `Hero: ${characterList[activeCharacterIdx]?.name ?? '…'}`,
      run: () => selectCharacterByIndex(activeCharacterIdx + 1),
    },
    { label: () => `Night: ${onOff(nightMode)}`, run: toggleNight },
    { label: () => `Season: ${SEASON_ORDER[seasonIdx] ?? 'summer'}`, run: cycleSeason },
    { label: () => `Graphics: ${UI_QUALITY_ORDER[qualityIdx] ?? 'high'}`, run: cycleQuality },
    { label: () => `Sound: ${onOff(!soundscape.isMuted())}`, run: toggleSoundMute },
    { label: () => `Music: ${onOff(soundscape.isMusicEnabled())}`, run: toggleMusic },
    {
      label: () => `Auto camera: ${onOff(springCamera.assist)}`,
      run: () => {
        springCamera.assist = !springCamera.assist;
      },
    },
    {
      label: () => `Invert look: ${onOff(invertLook)}`,
      run: () => {
        invertLook = !invertLook;
        inputRig.setInvertY(invertLook);
      },
    },
  ];
  const touchMenu = new TouchMenu({
    dialog: document.getElementById('touch-menu') as HTMLDialogElement | null,
    openButton: document.getElementById('touch-menu-btn'),
    actions: menuActions,
    sensitivity: () => lookSensitivity,
    onSensitivity: (value) => {
      lookSensitivity = value;
      inputRig.setSensitivity(value);
    },
    onOpenChange: (open) => inputRig.setPaused(open),
  });

  window.addEventListener('resize', () => {
    const activeQuality: EnvironmentQuality = UI_QUALITY_ORDER[qualityIdx] ?? 'high';
    updateQualityBadge(activeQuality);
    pipeline.resize(
      window.innerWidth,
      window.innerHeight,
      getTargetPixelRatio(activeQuality),
    );
  });

  const syncRenderSnapshot = (
    snap: PlayerFrameSnapshot,
    alpha: number,
    frameDt: number,
  ): RenderFrameSnapshot => {
    renderSnapshot.time = elapsedSeconds;
    renderSnapshot.dt = frameDt;

    renderSnapshot.playerPosition.x =
      snap.previousPosition.x + (snap.position.x - snap.previousPosition.x) * alpha;
    renderSnapshot.playerPosition.y =
      snap.previousPosition.y + (snap.position.y - snap.previousPosition.y) * alpha;
    renderSnapshot.playerPosition.z =
      snap.previousPosition.z + (snap.position.z - snap.previousPosition.z) * alpha;

    renderSnapshot.playerVelocity.x = snap.velocity.x;
    renderSnapshot.playerVelocity.y = snap.velocity.y;
    renderSnapshot.playerVelocity.z = snap.velocity.z;

    renderSnapshot.playerYaw = snap.yaw;
    const planarSpeed = Math.hypot(snap.velocity.x, snap.velocity.z);
    renderSnapshot.playerPitch =
      planarSpeed > 0.5 ? Math.atan2(snap.velocity.y, planarSpeed) * 0.4 : 0;

    renderSnapshot.mode = toRenderMode(snap.mode);
    renderSnapshot.move = snap.move;
    renderSnapshot.airJumpReady = snap.airJumpReady;
    renderSnapshot.runSpeed = snap.runSpeed;
    renderSnapshot.sprintMultiplier = snap.sprintMultiplier;
    renderSnapshot.sprintTier = snap.sprintTier;
    renderSnapshot.sprintCharge = snap.sprintCharge;
    renderSnapshot.modeAge = snap.age;
    if (snap.wallNormal !== null) {
      renderWallNormal.x = snap.wallNormal.x;
      renderWallNormal.y = snap.wallNormal.y;
      renderWallNormal.z = snap.wallNormal.z;
      renderSnapshot.wallNormal = renderWallNormal;
    } else {
      renderSnapshot.wallNormal = null;
    }
    renderSnapshot.flow = snap.flow;
    renderSnapshot.hang = snap.hang;
    renderSnapshot.releaseAge = snap.releaseAge;
    renderSnapshot.diving = snap.dive;
    renderSnapshot.landingImpact = snap.impact;

    if (snap.anchor !== null) {
      renderAnchor.x = snap.anchor.x;
      renderAnchor.y = snap.anchor.y;
      renderAnchor.z = snap.anchor.z;
      renderSnapshot.webActive = true;
      renderSnapshot.webAnchor = renderAnchor;
    } else {
      renderSnapshot.webActive = false;
      renderSnapshot.webAnchor = null;
    }
    renderSnapshot.webTension = snap.tension;
    renderSnapshot.webSlack = snap.slack;
    renderSnapshot.webHand = snap.hand === -1 ? -1 : 1;

    if (snap.zipTarget !== null) {
      renderZipTarget.x = snap.zipTarget.x;
      renderZipTarget.y = snap.zipTarget.y;
      renderZipTarget.z = snap.zipTarget.z;
      renderSnapshot.zipTarget = renderZipTarget;
    } else {
      renderSnapshot.zipTarget = null;
    }
    renderSnapshot.zipPointLaunchReady = snap.zipPointLaunchReady;
    renderSnapshot.trickKind = snap.trickKind;
    renderSnapshot.trickProgress = snap.trickProgress;
    renderSnapshot.trickCombo = snap.trickCombo;
    renderSnapshot.waterSkimAge = snap.waterSkimAge;
    renderSnapshot.boundaryWarning = snap.boundaryWarning;

    const camPos = pipeline.camera.position;
    renderSnapshot.cameraPosition.x = camPos.x;
    renderSnapshot.cameraPosition.y = camPos.y;
    renderSnapshot.cameraPosition.z = camPos.z;

    pipeline.camera.getWorldDirection(scratchForward);
    const focus = springCamera.focus;
    renderSnapshot.cameraLookAt.x = camPos.x + scratchForward.x * focus;
    renderSnapshot.cameraLookAt.y = camPos.y + scratchForward.y * focus;
    renderSnapshot.cameraLookAt.z = camPos.z + scratchForward.z * focus;

    renderSnapshot.cameraFov = pipeline.camera.fov;
    renderSnapshot.cameraRoll = pipeline.camera.rotation.z;
    renderSnapshot.cameraYaw = springCamera.yaw;
    renderSnapshot.focusDistance = focus;

    return renderSnapshot;
  };

  const loop = new GameLoop({
    onFixedUpdate: (fixedDt: number) => {
      if (metroMenu.isOpen || touchMenu.isOpen || isTeleporting) {
        return;
      }
      lastInput = inputRig.sample();
      physics.step(fixedDt);
      player.step(fixedDt, lastInput, springCamera.yaw, springCamera.pitch);

      const snap = player.getSnapshot();
      const webActive = snap.anchor !== null;

      soundscape.update(fixedDt, snap, nightMode ? 1 : 0);

      if (webActive && !prevWebActive && snap.anchor !== null) {
        events.emit('swing:attach', { anchor: snap.anchor, ropeLength: snap.ropeLength });
      } else if (!webActive && prevWebActive) {
        const upswingBoost = snap.releaseQuality > 0.35;
        events.emit('swing:release', { speed: snap.speed, upswingBoost });
        if (upswingBoost) {
          pipeline.triggerFlourish(
            'burst',
            snap.position.x,
            snap.position.y + 1.2,
            snap.position.z,
            Math.min(1, snap.releaseQuality),
          );
        }
      }

      if (snap.mode === 'land' && prevMode !== 'land') {
        events.emit('player:land', { impactSpeed: snap.impact });
        if (snap.impact > 12) {
          pipeline.triggerFlourish(
            'impact',
            snap.position.x,
            snap.position.y,
            snap.position.z,
            Math.min(1, snap.impact / 28),
          );
        }
      }

      if (prevMode === 'zip' && snap.mode === 'jump') {
        pipeline.triggerFlourish(
          'burst',
          snap.position.x,
          snap.position.y + 1.1,
          snap.position.z,
          0.95,
        );
      }

      if (snap.waterSkimAge < 0.05 && prevMode !== 'jump') {
        pipeline.triggerFlourish(
          'impact',
          snap.position.x,
          snap.position.y,
          snap.position.z,
          0.8,
        );
      }

      if (snap.mode === 'wallrun' && prevMode !== 'wallrun' && snap.wallNormal !== null) {
        events.emit('player:wallrunStart', { normal: snap.wallNormal });
      } else if (snap.mode !== 'wallrun' && prevMode === 'wallrun') {
        events.emit('player:wallrunEnd', {});
      }

      prevMode = snap.mode;
      prevWebActive = webActive;
    },
    onRender: (alpha: number, frameDt: number) => {
      elapsedSeconds += frameDt;

      const lookDelta = inputRig.consumeLook(frameDt);
      if (!metroMenu.isOpen && !isTeleporting) {
        springCamera.applyLook(lookDelta);
      }

      const playerSnap = player.getSnapshot();
      const nearest = findNearestMetroStation(
        playerSnap.position.x,
        playerSnap.position.z,
        Infinity,
      )!;
      closestMetro = nearest.station;
      currentNearbyMetro = nearest.distance <= 24 ? nearest.station : null;
      metroMenu.setNearbyStation(currentNearbyMetro);
      metroMarkerView.update(
        playerSnap.position.x,
        playerSnap.position.y,
        playerSnap.position.z,
        elapsedSeconds,
      );
      stream?.update(playerSnap.position);
      chunkLoader?.updateDetails(playerSnap.position);
      envStreamer?.update(playerSnap.position, playerSnap.velocity.x, playerSnap.velocity.z);
      propStreamer?.update(playerSnap.position, playerSnap.velocity.x, playerSnap.velocity.z);
      parkedStreamer?.update(playerSnap.position, playerSnap.velocity.x, playerSnap.velocity.z);
      trafficStreamer?.update(playerSnap.position, playerSnap.velocity.x, playerSnap.velocity.z);
      envColliders?.update(playerSnap.position);
      trafficSim?.step(frameDt, playerSnap.position);
      pedestrianSim?.step(frameDt, playerSnap.position);
      transitSim?.step(frameDt, playerSnap.position);
      if (trafficSim) {
        vehicleColliders?.update(trafficSim, playerSnap.position);
      }
      if (transitSim) {
        vehicleColliders?.updateTransit(transitSim, playerSnap.position);
      }
      springCamera.update(frameDt, alpha, playerSnap, lastInput);
      const night = pipeline.advanceNight(frameDt);
      vegetationRenderer?.update(pipeline.camera, frameDt);
      streetPropRenderer?.update(pipeline.camera, roadGraph, trafficSim?.getSimTime() ?? 0);
      parkedVehicleRenderer?.update(pipeline.camera);
      if (trafficSim) {
        trafficRenderer?.update(trafficSim, pipeline.camera, night);
      }
      if (pedestrianSim) {
        pedestrianRenderer?.update(pedestrianSim, pipeline.camera);
      }
      if (transitSim) {
        transitRenderer?.update(transitSim, pipeline.camera, night);
      }
      envLighting?.update(playerSnap.position.x, playerSnap.position.z);

      const frameSnapshot = syncRenderSnapshot(playerSnap, alpha, frameDt);
      webLineView.update(frameSnapshot);
      speedHud.update(frameSnapshot);
      touchControls.update(frameSnapshot);
      updateTraversalToast(frameSnapshot);
      minimap.update(frameSnapshot, roadGraph, transitSim);
      pipeline.render(frameSnapshot);
    },
  });

  loop.start();

  window.addEventListener('beforeunload', () => {
    loop.stop();
    inputRig.dispose();
    metroMenu.dispose();
    metroMarkerView.dispose();
    minimap.dispose();
    webLineView.dispose();
    envStreamer?.dispose();
    propStreamer?.dispose();
    parkedStreamer?.dispose();
    trafficStreamer?.dispose();
    envColliders?.dispose();
    vehicleColliders?.dispose();
    vegetationRenderer?.dispose();
    streetPropRenderer?.dispose();
    trafficRenderer?.dispose();
    pedestrianRenderer?.dispose();
    transitRenderer?.dispose();
    parkedVehicleRenderer?.dispose();
    roadGraph?.dispose();
    envLighting?.dispose();
    vegLibLoader?.dispose();
    propLibLoader?.dispose();
    vehLibLoader?.dispose();
    transitLibLoader?.dispose();
    stream?.dispose();
    pipeline.dispose();
    document.removeEventListener('visibilitychange', handleVisibilityChange);
    audioManager.dispose();
    chunkLoader?.dispose();
    physics.dispose();
    events.clear();
  });
}

void bootstrap();
