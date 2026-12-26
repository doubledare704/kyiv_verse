import * as THREE from 'three';

export type SoundId =
  | 'web_shoot'
  | 'web_release'
  | 'wind_rush'
  | 'land_heavy'
  | 'wall_step'
  | 'city_ambience';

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

export interface IAudioManager {
  readonly listener: THREE.AudioListener;
  unlock(): Promise<void>;
  preload(entries: readonly SoundAssetEntry[]): Promise<void>;
  playOneShot(id: SoundId, options?: PlaySoundOptions): void;
  startLoop(id: SoundId, options?: PlaySoundOptions): void;
  updateLoop(id: SoundId, volume: number, playbackRate?: number): void;
  stopLoop(id: SoundId): void;
  setMasterVolume(volume: number): void;
  dispose(): void;
}

/**
 * Static `.mp3`/`.ogg` audio manager backed by Three.js `AudioListener` and Web Audio API.
 * Attach `audioManager.listener` to the active `THREE.Camera` for spatial/listener support.
 */
export class ThreeAudioManager implements IAudioManager {
  public readonly listener: THREE.AudioListener;
  private readonly loader: THREE.AudioLoader;
  private readonly buffers = new Map<SoundId, AudioBuffer>();
  private readonly defaults = new Map<SoundId, SoundAssetEntry>();
  private readonly loops = new Map<SoundId, THREE.Audio>();
  private readonly oneShotPool = new Map<SoundId, THREE.Audio>();

  public constructor(listener?: THREE.AudioListener) {
    this.listener = listener ?? new THREE.AudioListener();
    this.loader = new THREE.AudioLoader();
  }

  public async unlock(): Promise<void> {
    const context = this.listener.context;
    if (context.state === 'suspended') {
      await context.resume();
    }
  }

  public async preload(entries: readonly SoundAssetEntry[]): Promise<void> {
    await Promise.all(
      entries.map(async (entry) => {
        this.defaults.set(entry.id, entry);
        try {
          const buffer = await this.loader.loadAsync(entry.url);
          this.buffers.set(entry.id, buffer);
        } catch (err: unknown) {
          console.warn(`[AudioManager] Failed to load static audio "${entry.id}" (${entry.url}):`, err);
        }
      }),
    );
  }

  public playOneShot(id: SoundId, options?: PlaySoundOptions): void {
    const buffer = this.buffers.get(id);
    if (!buffer) {
      return;
    }

    let sound = this.oneShotPool.get(id);
    if (!sound) {
      sound = new THREE.Audio(this.listener);
      sound.setBuffer(buffer);
      sound.setLoop(false);
      this.oneShotPool.set(id, sound);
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
    const buffer = this.buffers.get(id);
    if (!buffer) {
      return;
    }

    let sound = this.loops.get(id);
    if (!sound) {
      sound = new THREE.Audio(this.listener);
      sound.setBuffer(buffer);
      sound.setLoop(true);
      this.loops.set(id, sound);
    }

    const baseVolume = this.defaults.get(id)?.volume ?? 1;
    sound.setVolume(options?.volume ?? baseVolume);
    sound.setPlaybackRate(options?.playbackRate ?? 1);
    if (!sound.isPlaying) {
      sound.play();
    }
  }

  public updateLoop(id: SoundId, volume: number, playbackRate?: number): void {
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
    const sound = this.loops.get(id);
    if (sound && sound.isPlaying) {
      sound.stop();
    }
  }

  public setMasterVolume(volume: number): void {
    const clamped = volume < 0 ? 0 : volume > 1 ? 1 : volume;
    this.listener.setMasterVolume(clamped);
  }

  public dispose(): void {
    for (const sound of this.loops.values()) {
      if (sound.isPlaying) {
        sound.stop();
      }
      sound.disconnect();
    }
    for (const sound of this.oneShotPool.values()) {
      if (sound.isPlaying) {
        sound.stop();
      }
      sound.disconnect();
    }
    this.loops.clear();
    this.oneShotPool.clear();
    this.buffers.clear();
    this.defaults.clear();
  }
}
