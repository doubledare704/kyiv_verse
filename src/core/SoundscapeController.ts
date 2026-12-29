import type { PlayerFrameSnapshot, PlayerMode, PlayerMove } from '../player/types';
import type { IAudioManager } from './AudioManager';

export interface SoundscapePrefs {
  readonly muted?: boolean;
  readonly musicEnabled?: boolean;
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

function damp(current: number, target: number, rate: number, dt: number): number {
  return current + (target - current) * (1 - Math.exp(-rate * dt));
}

/**
 * Engine-agnostic reactive soundscape controller that maps immutable
 * `PlayerFrameSnapshot` telemetry into one-shot SFX transitions, footstep/wall-step
 * cadences, and continuously modulated ambient/wind/web/music loops.
 * Zero per-frame heap allocations.
 */
export class SoundscapeController {
  private readonly audio: IAudioManager;
  private musicEnabled: boolean;

  private prevMode: PlayerMode = 'air';
  private prevMove: PlayerMove = null;
  private prevWebActive = false;
  private prevTrickKind: string | null = null;
  private prevWaterSkimAge = Infinity;
  private initialized = false;

  private stepAccum = 0;
  private wallStepAccum = 0;
  private stepParity = 0;

  private windVol = 0;
  private windRate = 0.85;
  private tensionVol = 0;
  private tensionRate = 0.9;
  private cityVol = 0.2;
  private musicVol = 0.12;

  public constructor(audio: IAudioManager, prefs?: SoundscapePrefs) {
    this.audio = audio;
    this.musicEnabled = prefs?.musicEnabled ?? true;
    if (prefs?.muted) {
      this.audio.setMuted(true);
    }
  }

  public start(): void {
    this.audio.startLoop('wind_rush', { volume: 0, playbackRate: 0.85 });
    this.audio.startLoop('web_tension', { volume: 0, playbackRate: 0.9 });
    this.audio.startLoop('city_ambience', { volume: 0.2, playbackRate: 1.0 });
    this.audio.startLoop('music_bed', {
      volume: this.musicEnabled ? 0.12 : 0,
      playbackRate: 1.0,
    });
  }

  public reset(): void {
    this.initialized = false;
    this.prevWebActive = false;
    this.prevMove = null;
    this.prevTrickKind = null;
    this.prevWaterSkimAge = Infinity;
    this.stepAccum = 0;
    this.wallStepAccum = 0;
    this.windVol = 0;
    this.tensionVol = 0;
    this.audio.updateLoop('wind_rush', 0, 0.85);
    this.audio.updateLoop('web_tension', 0, 0.9);
  }

  public isMuted(): boolean {
    return this.audio.isMuted();
  }

  public setMuted(muted: boolean): void {
    this.audio.setMuted(muted);
  }

  public toggleMute(): boolean {
    const next = !this.audio.isMuted();
    this.audio.setMuted(next);
    return next;
  }

  public isMusicEnabled(): boolean {
    return this.musicEnabled;
  }

  public setMusicEnabled(enabled: boolean): void {
    this.musicEnabled = enabled;
    if (!enabled) {
      this.musicVol = 0;
      this.audio.updateLoop('music_bed', 0, 1.0);
    }
  }

  public toggleMusic(): boolean {
    this.setMusicEnabled(!this.musicEnabled);
    return this.musicEnabled;
  }

  public playMetroChime(): void {
    this.audio.playOneShot('metro_chime', { volume: 0.5 });
  }

  public playUiClick(): void {
    this.audio.playOneShot('ui_click', { volume: 0.3 });
  }

  public update(fixedDt: number, snap: PlayerFrameSnapshot, nightAmount: number): void {
    const dt = clamp(fixedDt, 0.001, 0.1);
    const webActive = snap.anchor !== null;

    if (!this.initialized) {
      this.prevMode = snap.mode;
      this.prevMove = snap.move;
      this.prevWebActive = webActive;
      this.prevTrickKind = snap.trickKind ?? null;
      this.prevWaterSkimAge = snap.waterSkimAge ?? Infinity;
      this.initialized = true;
    } else {
      // Web-Zip start / Point-Launch / Web attach & release
      if (snap.mode === 'zip' && this.prevMode !== 'zip') {
        this.audio.playOneShot('web_shoot', { volume: 0.7, playbackRate: 1.18 });
      } else if (this.prevMode === 'zip' && snap.mode === 'jump') {
        this.audio.playOneShot('upswing_boost', { volume: 0.65, playbackRate: 1.12 });
      } else if (webActive && !this.prevWebActive) {
        this.audio.playOneShot('web_shoot', {
          volume: 0.65,
          playbackRate: 0.92 + clamp(snap.ropeLength / 90, 0, 0.2),
        });
      } else if (!webActive && this.prevWebActive) {
        const upswingBoost = snap.releaseQuality > 0.35;
        this.audio.playOneShot('web_release', {
          volume: 0.45,
          playbackRate: upswingBoost ? 1.15 : 0.96,
        });
        if (upswingBoost) {
          this.audio.playOneShot('upswing_boost', {
            volume: 0.35 + 0.35 * clamp(snap.releaseQuality, 0, 1),
            playbackRate: 0.96 + 0.16 * clamp(snap.flow, 0, 1),
          });
        }
      }

      // Air trick whoosh
      const nextTrick = snap.trickKind ?? null;
      if (nextTrick !== null && this.prevTrickKind === null) {
        this.audio.playOneShot('jump', { volume: 0.36, playbackRate: 1.28 });
      }
      this.prevTrickKind = nextTrick;

      // Dnipro water-skim bounce
      const nextWaterAge = snap.waterSkimAge ?? Infinity;
      if (nextWaterAge < this.prevWaterSkimAge && nextWaterAge < 0.2) {
        this.audio.playOneShot('skid', { volume: 0.48, playbackRate: 1.25 });
        this.audio.playOneShot('jump', { volume: 0.42, playbackRate: 1.1 });
      }
      this.prevWaterSkimAge = nextWaterAge;

      // Jump / double jump
      if (snap.mode === 'jump' && this.prevMode !== 'jump' && this.prevMode !== 'zip') {
        const isDoubleJump = this.prevMode === 'air';
        this.audio.playOneShot('jump', {
          volume: isDoubleJump ? 0.48 : 0.4,
          playbackRate: isDoubleJump ? 1.22 : 1.0,
        });
      }

      // Landings
      if (snap.mode === 'land' && this.prevMode !== 'land') {
        if (snap.impact > 12) {
          this.audio.playOneShot('land_heavy', {
            volume: clamp(0.45 + (snap.impact - 12) / 30, 0.45, 0.82),
            playbackRate: 0.92 + clamp(snap.impact / 80, 0, 0.12),
          });
        } else {
          this.audio.playOneShot('land_soft', {
            volume: clamp(0.28 + snap.impact / 28, 0.28, 0.5),
            playbackRate: 0.95 + (this.stepParity & 1) * 0.08,
          });
        }
      }

      // Skid or roll scuff
      if ((snap.move === 'skid' || snap.move === 'roll') && snap.move !== this.prevMove) {
        this.audio.playOneShot('skid', {
          volume: snap.move === 'roll' ? 0.42 : 0.36,
          playbackRate: snap.move === 'roll' ? 0.9 : 1.08,
        });
      }

      // Ground footsteps
      if (snap.grounded && snap.runSpeed > 0.6 && snap.move !== 'skid' && snap.move !== 'roll') {
        const strideRate = clamp(1.75 + snap.runSpeed * 0.26, 1.75, 5.8);
        this.stepAccum += dt * strideRate;
        if (this.stepAccum >= 1) {
          this.stepAccum -= 1;
          this.stepParity = (this.stepParity + 1) & 3;
          const jitter = 0.92 + this.stepParity * 0.06;
          this.audio.playOneShot('footstep', {
            volume: clamp(0.16 + snap.sprintTier * 0.035, 0.16, 0.32),
            playbackRate: jitter,
          });
        }
      } else {
        this.stepAccum = Math.min(this.stepAccum, 0.85);
      }

      // Wall-run & wall-climb steps
      if ((snap.mode === 'wallrun' || snap.mode === 'wallclimb') && snap.speed > 0.4) {
        const wallRate =
          snap.mode === 'wallrun'
            ? clamp(3.2 + snap.speed * 0.18, 3.2, 6.2)
            : clamp(2.2 + snap.speed * 0.22, 2.2, 4.6);
        this.wallStepAccum += dt * wallRate;
        if (this.wallStepAccum >= 1) {
          this.wallStepAccum -= 1;
          this.stepParity = (this.stepParity + 1) & 3;
          this.audio.playOneShot('wall_step', {
            volume: snap.mode === 'wallrun' ? 0.28 : 0.22,
            playbackRate: 0.93 + this.stepParity * 0.06,
          });
        }
      } else {
        this.wallStepAccum = 0;
      }

      this.prevMode = snap.mode;
      this.prevMove = snap.move;
      this.prevWebActive = webActive;
    }

    // Continuous loop modulation
    const speedFactor = clamp((snap.speed - 9) / 36, 0, 1);
    const diveBoost = snap.dive ? 0.15 : 0;
    const targetWindVol = clamp(speedFactor * 0.62 + diveBoost, 0, 0.72);
    const targetWindRate = 0.78 + speedFactor * 0.56 + (snap.dive ? 0.12 : 0);
    this.windVol = damp(this.windVol, targetWindVol, 6.5, dt);
    this.windRate = damp(this.windRate, targetWindRate, 5.0, dt);
    this.audio.updateLoop('wind_rush', this.windVol, this.windRate);

    const targetTensionVol = webActive
      ? clamp(snap.tension, 0, 1) * clamp(snap.speed / 28, 0, 1) * 0.38
      : 0;
    const targetTensionRate = 0.85 + clamp(snap.tension, 0, 1) * 0.47;
    this.tensionVol = damp(this.tensionVol, targetTensionVol, 9.0, dt);
    this.tensionRate = damp(this.tensionRate, targetTensionRate, 7.0, dt);
    this.audio.updateLoop('web_tension', this.tensionVol, this.tensionRate);

    const altT = clamp((snap.position.y - 25) / 105, 0, 1);
    const altFactor = 1.0 - altT * 0.68;
    const nightFactor = 1.0 - clamp(nightAmount, 0, 1) * 0.28;
    const targetCityVol = 0.24 * altFactor * nightFactor;
    this.cityVol = damp(this.cityVol, targetCityVol, 2.5, dt);
    this.audio.updateLoop('city_ambience', this.cityVol, 1.0);

    const energy = clamp(snap.flow * 0.6 + speedFactor * 0.4 + (webActive ? 0.15 : 0), 0, 1);
    const targetMusicVol = this.musicEnabled ? 0.1 + energy * 0.15 : 0;
    this.musicVol = damp(this.musicVol, targetMusicVol, 2.2, dt);
    this.audio.updateLoop('music_bed', this.musicVol, 1.0);
  }
}
