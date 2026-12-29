import assert from 'node:assert/strict';
import test from 'node:test';
import { SoundscapeController } from '../../src/core/SoundscapeController.ts';

function makeMockAudio() {
  const oneShots = [];
  const startedLoops = [];
  const loopState = new Map();
  let muted = false;
  let masterVolume = 1;

  return {
    oneShots,
    startedLoops,
    loopState,
    listener: {},
    async unlock() {},
    async preload() {},
    playOneShot(id, opts) {
      oneShots.push({ id, ...(opts ?? {}) });
    },
    startLoop(id, opts) {
      startedLoops.push({ id, ...(opts ?? {}) });
      loopState.set(id, { volume: opts?.volume ?? 1, playbackRate: opts?.playbackRate ?? 1 });
    },
    updateLoop(id, volume, playbackRate) {
      loopState.set(id, {
        volume,
        playbackRate: playbackRate ?? loopState.get(id)?.playbackRate ?? 1,
      });
    },
    stopLoop(id) {
      loopState.delete(id);
    },
    setMasterVolume(v) {
      masterVolume = v;
    },
    getMasterVolume() {
      return masterVolume;
    },
    setMuted(m) {
      muted = m;
    },
    isMuted() {
      return muted;
    },
    isUnlocked() {
      return true;
    },
    suspend() {},
    resume() {},
    dispose() {},
  };
}

function makePlayerSnap(overrides = {}) {
  return {
    position: { x: 0, y: 10, z: 0 },
    previousPosition: { x: 0, y: 10, z: 0 },
    velocity: { x: 0, y: 0, z: 0 },
    yaw: 0,
    speed: 0,
    runSpeed: 0,
    sprintMultiplier: 1,
    sprintTier: 1,
    sprintCharge: 0,
    mode: 'ground',
    move: null,
    age: 0.2,
    grounded: true,
    dive: false,
    anchor: null,
    hand: 0,
    ropeLength: 0,
    tension: 0,
    slack: 0,
    flow: 0,
    releaseQuality: 0,
    releaseAge: 99,
    releaseRise: 0,
    hang: 0,
    catchSpeed: 0,
    catchAge: 99,
    impact: 0,
    clearance: 0,
    drop: 0,
    wallNormal: null,
    ...overrides,
  };
}

test('SoundscapeController fires all one-shot SFX transitions cleanly', () => {
  const audio = makeMockAudio();
  const sc = new SoundscapeController(audio);
  sc.start();

  assert.deepEqual(
    audio.startedLoops.map((l) => l.id),
    ['wind_rush', 'web_tension', 'city_ambience', 'music_bed'],
  );

  // Prime state
  sc.update(1 / 60, makePlayerSnap(), 0);

  // Web attach -> web_shoot
  sc.update(
    1 / 60,
    makePlayerSnap({
      mode: 'swing',
      grounded: false,
      anchor: { x: 10, y: 30, z: -20 },
      ropeLength: 28,
      tension: 0.8,
      speed: 22,
    }),
    0,
  );
  // Web release with upswing boost -> web_release + upswing_boost
  sc.update(
    1 / 60,
    makePlayerSnap({
      mode: 'air',
      grounded: false,
      anchor: null,
      releaseQuality: 0.75,
      flow: 0.5,
      speed: 28,
    }),
    0,
  );
  // Jump from air (double jump)
  sc.update(1 / 60, makePlayerSnap({ mode: 'jump', grounded: false }), 0);
  // Soft landing
  sc.update(1 / 60, makePlayerSnap({ mode: 'land', grounded: true, impact: 6 }), 0);
  // Transition back to ground, then heavy landing
  sc.update(1 / 60, makePlayerSnap({ mode: 'air', grounded: false }), 0);
  sc.update(1 / 60, makePlayerSnap({ mode: 'land', grounded: true, impact: 18 }), 0);
  // Skid
  sc.update(1 / 60, makePlayerSnap({ mode: 'ground', move: 'skid', grounded: true }), 0);

  // Footsteps over 0.6s of running
  for (let i = 0; i < 36; i += 1) {
    sc.update(1 / 60, makePlayerSnap({ mode: 'ground', grounded: true, runSpeed: 10, speed: 10 }), 0);
  }
  // Wall steps over 0.6s of wall running
  for (let i = 0; i < 36; i += 1) {
    sc.update(1 / 60, makePlayerSnap({ mode: 'wallrun', grounded: false, speed: 14 }), 0);
  }

  sc.playMetroChime();
  sc.playUiClick();

  const fired = new Set(audio.oneShots.map((s) => s.id));
  for (const expected of [
    'web_shoot',
    'web_release',
    'upswing_boost',
    'jump',
    'land_soft',
    'land_heavy',
    'skid',
    'footstep',
    'wall_step',
    'metro_chime',
    'ui_click',
  ]) {
    assert.ok(fired.has(expected), `expected one-shot "${expected}" to fire`);
  }
});

test('SoundscapeController modulates wind, ambience altitude, music toggle, and reset', () => {
  const audio = makeMockAudio();
  const sc = new SoundscapeController(audio, { musicEnabled: true });
  sc.start();

  // Idle at street level (y=10)
  for (let i = 0; i < 120; i += 1) {
    sc.update(1 / 60, makePlayerSnap({ position: { x: 0, y: 10, z: 0 }, speed: 0 }), 0);
  }
  const idleWind = audio.loopState.get('wind_rush');
  const lowCity = audio.loopState.get('city_ambience');
  assert.ok(idleWind.volume < 0.01, `expected near-silent idle wind, got ${idleWind.volume}`);
  assert.ok(lowCity.volume > 0.2, `expected loud street city ambience, got ${lowCity.volume}`);

  // Diving high speed at high altitude (y=140)
  for (let i = 0; i < 120; i += 1) {
    sc.update(
      1 / 60,
      makePlayerSnap({
        mode: 'air',
        grounded: false,
        dive: true,
        position: { x: 0, y: 140, z: 0 },
        speed: 48,
      }),
      0,
    );
  }
  const diveWind = audio.loopState.get('wind_rush');
  const highCity = audio.loopState.get('city_ambience');
  assert.ok(diveWind.volume > 0.55, `expected strong dive wind, got ${diveWind.volume}`);
  assert.ok(diveWind.playbackRate > idleWind.playbackRate);
  assert.ok(highCity.volume < lowCity.volume * 0.5, `expected attenuated high-altitude city ambience`);

  // Music toggle off silences music_bed
  assert.equal(sc.toggleMusic(), false);
  sc.update(1 / 60, makePlayerSnap({ flow: 1, speed: 40 }), 0);
  assert.equal(audio.loopState.get('music_bed').volume, 0);

  // Reset clears wind & tension loops and edge memory
  sc.reset();
  assert.equal(audio.loopState.get('wind_rush').volume, 0);
  assert.equal(audio.loopState.get('web_tension').volume, 0);
  const countBefore = audio.oneShots.length;
  sc.update(1 / 60, makePlayerSnap({ mode: 'land', grounded: true, impact: 20 }), 0);
  assert.equal(audio.oneShots.length, countBefore, 'reset() should suppress false landing transition');
});
