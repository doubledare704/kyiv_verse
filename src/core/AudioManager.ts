import * as THREE from 'three';

export type SoundId =
  | 'web_shoot'
  | 'web_release'
  | 'upswing_boost'
  | 'jump'
  | 'land_soft'
  | 'land_heavy'
  | 'footstep'
  | 'wall_step'
  | 'skid'
  | 'metro_chime'
  | 'ui_click'
  | 'wind_rush'
  | 'web_tension'
  | 'city_ambience'
  | 'music_bed';

export interface SoundAssetEntry {
  readonly id: SoundId;
  readonly url: string;
  readonly volume?: number;
  readonly loop?: boolean;
}

export interface PlaySoundOptions {
  readonly volume?: number;
  readonly playbackRate?: number;
}

export const KYIV_SOUND_ASSETS: readonly SoundAssetEntry[] = [
  { id: 'web_shoot', url: '/audio/web_shoot.m4a', volume: 0.65 },
  { id: 'web_release', url: '/audio/web_release.m4a', volume: 0.45 },
  { id: 'upswing_boost', url: '/audio/upswing_boost.m4a', volume: 0.55 },
  { id: 'jump', url: '/audio/jump.m4a', volume: 0.42 },
  { id: 'land_soft', url: '/audio/land_soft.m4a', volume: 0.42 },
  { id: 'land_heavy', url: '/audio/land_heavy.m4a', volume: 0.72 },
  { id: 'footstep', url: '/audio/footstep.m4a', volume: 0.24 },
  { id: 'wall_step', url: '/audio/wall_step.m4a', volume: 0.28 },
  { id: 'skid', url: '/audio/skid.m4a', volume: 0.40 },
  { id: 'metro_chime', url: '/audio/metro_chime.m4a', volume: 0.50 },
  { id: 'ui_click', url: '/audio/ui_click.m4a', volume: 0.30 },
  { id: 'wind_rush', url: '/audio/wind_rush.m4a', volume: 0.0, loop: true },
  { id: 'web_tension', url: '/audio/web_tension.m4a', volume: 0.0, loop: true },
  { id: 'city_ambience', url: '/audio/city_ambience.m4a', volume: 0.20, loop: true },
  { id: 'music_bed', url: '/audio/music_bed.m4a', volume: 0.12, loop: true },
];

export interface IAudioManager {
  readonly listener: THREE.AudioListener;
  unlock(): Promise<void>;
  preload(entries: readonly SoundAssetEntry[]): Promise<void>;
  playOneShot(id: SoundId, options?: PlaySoundOptions): void;
  startLoop(id: SoundId, options?: PlaySoundOptions): void;
  updateLoop(id: SoundId, volume: number, playbackRate?: number): void;
  stopLoop(id: SoundId): void;
  setMasterVolume(volume: number): void;
  getMasterVolume(): number;
  setMuted(muted: boolean): void;
  isMuted(): boolean;
  isUnlocked(): boolean;
  suspend(): void;
  resume(): void;
  dispose(): void;
}

const ONE_SHOT_VOICES = 3;

interface VoicePool {
  readonly voices: THREE.Audio[];
  cursor: number;
}

interface DesiredLoopState {
  volume: number;
  playbackRate: number;
}

/**
 * Static `.m4a` (AAC) audio manager backed by Three.js `AudioListener` and
 * Web Audio API. Uses a 3-voice ring buffer per one-shot so rapid footsteps,
 * wall steps, and web shots never clip each other, and defers loop playback
 * until both `AudioContext` unlock and buffer preload finish.
 */
export class ThreeAudioManager implements IAudioManager {
  public readonly listener: THREE.AudioListener;
  private readonly loader: THREE.AudioLoader;
  private readonly buffers = new Map<SoundId, AudioBuffer>();
  private readonly defaults = new Map<SoundId, SoundAssetEntry>();
  private readonly loops = new Map<SoundId, THREE.Audio>();
  private readonly desiredLoops = new Map<SoundId, DesiredLoopState>();
  private readonly oneShotPools = new Map<SoundId, VoicePool>();
  private masterVolume = 1;
  private muted = false;

  public constructor(listener?: THREE.AudioListener) {
    this.listener = listener ?? new THREE.AudioListener();
    this.loader = new THREE.AudioLoader();
  }

  public isUnlocked(): boolean {
    return this.listener.context.state === 'running';
  }

  public getMasterVolume(): number {
    return this.masterVolume;
  }

  public isMuted(): boolean {
    return this.muted;
  }

  public setMuted(muted: boolean): void {
    this.muted = muted;
    this.listener.setMasterVolume(muted ? 0 : this.masterVolume);
  }

  public setMasterVolume(volume: number): void {
    const clamped = volume < 0 ? 0 : volume > 1 ? 1 : volume;
    this.masterVolume = clamped;
    if (!this.muted) {
      this.listener.setMasterVolume(clamped);
    }
  }

  public suspend(): void {
    const context = this.listener.context;
    if (context.state === 'running') {
      void context.suspend();
    }
  }

  public resume(): void {
    const context = this.listener.context;
    if (context.state === 'suspended') {
      void context.resume().then(() => {
        this.flushDesiredLoops();
      });
    }
  }

  public async unlock(): Promise<void> {
    const context = this.listener.context;
    if (context.state === 'suspended') {
      await context.resume();
    }
    this.flushDesiredLoops();
  }

  public async preload(entries: readonly SoundAssetEntry[]): Promise<void> {
    await Promise.all(
      entries.map(async (entry) => {
        this.defaults.set(entry.id, entry);
        try {
          const buffer = await this.loader.loadAsync(entry.url);
          this.buffers.set(entry.id, buffer);
          if (this.desiredLoops.has(entry.id)) {
            this.ensureLoopPlaying(entry.id);
          }
        } catch (err: unknown) {
          console.warn(
            `[AudioManager] Failed to load static audio "${entry.id}" (${entry.url}):`,
            err,
          );
        }
      }),
    );
    this.flushDesiredLoops();
  }

  public playOneShot(id: SoundId, options?: PlaySoundOptions): void {
    if (this.muted || !this.isUnlocked()) {
      return;
    }
    const buffer = this.buffers.get(id);
    if (!buffer) {
      return;
    }

    let pool = this.oneShotPools.get(id);
    if (!pool) {
      const voices: THREE.Audio[] = [];
      for (let i = 0; i < ONE_SHOT_VOICES; i += 1) {
        const audio = new THREE.Audio(this.listener);
        audio.setBuffer(buffer);
        audio.setLoop(false);
        voices.push(audio);
      }
      pool = { voices, cursor: 0 };
      this.oneShotPools.set(id, pool);
    }

    const sound = pool.voices[pool.cursor];
    pool.cursor = (pool.cursor + 1) % pool.voices.length;
    if (!sound) {
      return;
    }

    if (sound.isPlaying) {
      sound.stop();
    }

    const baseVolume = this.defaults.get(id)?.volume ?? 1;
    sound.setVolume(options?.volume ?? baseVolume);
    sound.setPlaybackRate(options?.playbackRate ?? 1);
    sound.play();
  }

  public startLoop(id: SoundId, options?: PlaySoundOptions): void {
    const baseVolume = this.defaults.get(id)?.volume ?? 1;
    const volume = options?.volume ?? baseVolume;
    const playbackRate = options?.playbackRate ?? 1;

    const existing = this.desiredLoops.get(id);
    if (existing) {
      existing.volume = volume;
      existing.playbackRate = playbackRate;
    } else {
      this.desiredLoops.set(id, { volume, playbackRate });
    }

    this.ensureLoopPlaying(id);
  }

  public updateLoop(id: SoundId, volume: number, playbackRate?: number): void {
    const desired = this.desiredLoops.get(id);
    if (desired) {
      desired.volume = volume;
      if (playbackRate !== undefined) {
        desired.playbackRate = playbackRate;
      }
    }

    const sound = this.loops.get(id);
    if (!sound) {
      return;
    }
    sound.setVolume(volume);
    if (playbackRate !== undefined) {
      sound.setPlaybackRate(playbackRate);
    }
  }

  public stopLoop(id: SoundId): void {
    this.desiredLoops.delete(id);
    const sound = this.loops.get(id);
    if (sound && sound.isPlaying) {
      sound.stop();
    }
  }

  private flushDesiredLoops(): void {
    if (!this.isUnlocked()) {
      return;
    }
    for (const id of this.desiredLoops.keys()) {
      this.ensureLoopPlaying(id);
    }
  }

  private ensureLoopPlaying(id: SoundId): void {
    if (!this.isUnlocked()) {
      return;
    }
    const desired = this.desiredLoops.get(id);
    const buffer = this.buffers.get(id);
    if (!desired || !buffer) {
      return;
    }

    let sound = this.loops.get(id);
    if (!sound) {
      sound = new THREE.Audio(this.listener);
      sound.setBuffer(buffer);
      sound.setLoop(true);
      this.loops.set(id, sound);
    }

    sound.setVolume(desired.volume);
    sound.setPlaybackRate(desired.playbackRate);
    if (!sound.isPlaying) {
      sound.play();
    }
  }

  public dispose(): void {
    for (const sound of this.loops.values()) {
      if (sound.isPlaying) {
        sound.stop();
      }
      sound.disconnect();
    }
    for (const pool of this.oneShotPools.values()) {
      for (const sound of pool.voices) {
        if (sound.isPlaying) {
          sound.stop();
        }
        sound.disconnect();
      }
    }
    this.loops.clear();
    this.desiredLoops.clear();
    this.oneShotPools.clear();
    this.buffers.clear();
    this.defaults.clear();
  }
}
