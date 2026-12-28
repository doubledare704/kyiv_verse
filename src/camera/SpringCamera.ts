import { PerspectiveCamera, Vector3 } from 'three';
import type { InputSnapshot, LookDelta } from '../input/types.ts';
import type {
  IPhysicsWorld,
  MutableRaycastHit,
  MutableVec3,
  Vec3,
} from '../physics/contracts.ts';
import {
  approach,
  clamp,
  createMutableRaycastHit,
  createMutableVec3,
  setVec3,
  smoothstep,
  wrapAngle,
} from '../player/math.ts';
import type { PlayerFrameSnapshot } from '../player/types.ts';

export interface SpringCameraResetOptions {
  readonly yaw?: number;
  readonly pitch?: number;
  readonly zoom?: number;
  readonly position?: Vec3;
}

const LOWEST_PITCH = -1.02;
const HIGHEST_PITCH = 1.275;
const MIN_ZOOM = 1.11;
const MAX_ZOOM = 9.5;
const DEFAULT_ZOOM = 5.24;
const CAMERA_COLLISION_PAD = 0.22;

// Follow-assist constants ported from swingverse `follow.js`
const DEG = Math.PI / 180;
const FOLLOW_HOLD = 0.7;
const FOLLOW_EASE = 1.0;
const FOLLOW_NEAR = 4 * DEG;
const FOLLOW_FAR = 18 * DEG;
const FOLLOW_SIDE = 100 * DEG;
const FOLLOW_BACK = 130 * DEG;
const FOLLOW_QUICKEN = 3.0;
const FOLLOW_SETTLE = 6.0;

/**
 * Third-person spring camera rig with frame interpolation, shoulder tuck,
 * velocity/swing banking, dynamic FOV scaling, and `IPhysicsWorld` raycast
 * collision avoidance. Zero per-frame allocations.
 */
export class SpringCamera {
  public readonly camera: PerspectiveCamera;
  public assist = false;

  private readonly physics: IPhysicsWorld;

  // Orbit & zoom state
  private _yaw = 0;
  private _pitch = 0.08;
  private _zoom = DEFAULT_ZOOM;
  private _arm = DEFAULT_ZOOM;
  private _focus = DEFAULT_ZOOM;

  // Spring & feel state
  private yawRest = 4;
  private pitchRest = 4;
  private handRest = Infinity;
  private turning = 0;
  private lastYaw = 0;
  private panRate = 0;
  private reachSpeed = 0;
  private height = 1.356;
  private groundY = 0;
  private shock = 0;
  private lead = 0.37;
  private shield = 0;
  private slide = 0;
  private roll = 0;
  private flight = 0;
  private quick = 0;
  private rush = 0;
  private plunge = 0;
  private sag = 0;
  private grab = 0;
  private ease = 0;
  private curl = 1;
  private tip = 0;
  private travel = 0;
  private followingDive = false;
  private pitchOverride = false;
  private pointerCaptured = false;
  private previousProbe = DEFAULT_ZOOM;
  private lastAnchorActive = false;
  private anchorAge = 0;
  private initialized = false;

  // Smoothed horizontal velocity for follow-assist
  private boundX = 0;
  private boundZ = 0;

  // Scratch vectors & raycast buffers (zero hot-loop allocations)
  private readonly interpPos = new Vector3();
  private readonly chest = new Vector3();
  private readonly shoulder = new Vector3();
  private readonly tail = new Vector3();
  private readonly goal = new Vector3();
  private readonly boom = new Vector3();
  private readonly projected = new Vector3();
  private readonly probeEnd = new Vector3();

  private readonly rayOrigin: MutableVec3 = createMutableVec3();
  private readonly rayDir: MutableVec3 = createMutableVec3();
  private readonly rayHit: MutableRaycastHit = createMutableRaycastHit();

  constructor(camera: PerspectiveCamera, physics: IPhysicsWorld) {
    this.camera = camera;
    this.physics = physics;
    this.reset();
  }

  public get yaw(): number {
    return this._yaw;
  }

  public get pitch(): number {
    return this._pitch;
  }

  public get zoom(): number {
    return this._zoom;
  }

  public get arm(): number {
    return this._arm;
  }

  public get focus(): number {
    return this._focus;
  }

  public reset(options: SpringCameraResetOptions = {}): void {
    this._yaw = options.yaw ?? 0;
    this._pitch = clamp(options.pitch ?? 0.08, LOWEST_PITCH, HIGHEST_PITCH);
    this._zoom = clamp(options.zoom ?? DEFAULT_ZOOM, MIN_ZOOM, MAX_ZOOM);
    this._arm = this._zoom;
    this._focus = Math.max(0.6, this._arm);

    this.yawRest = 4;
    this.pitchRest = 4;
    this.handRest = Infinity;
    this.turning = 0;
    this.lastYaw = this._yaw;
    this.panRate = 0;
    this.reachSpeed = 0;
    this.height = 1.356;
    this.groundY = options.position?.y ?? 0;
    this.shock = 0;
    this.lead = 0.37;
    this.shield = 0;
    this.slide = 0;
    this.roll = 0;
    this.flight = 0;
    this.quick = 0;
    this.rush = 0;
    this.plunge = 0;
    this.sag = 0;
    this.grab = 0;
    this.ease = 0;
    this.curl = 1;
    this.tip = 0;
    this.travel = 0;
    this.followingDive = false;
    this.pitchOverride = false;
    this.pointerCaptured = false;
    this.previousProbe = this._zoom;
    this.lastAnchorActive = false;
    this.anchorAge = 0;
    this.boundX = 0;
    this.boundZ = 0;
    this.initialized = false;

    if (options.position) {
      this.tail.set(options.position.x, options.position.y + 1.356, options.position.z);
    }
  }

  /**
   * Apply user look & zoom deltas from `InputRig.consumeLook()`.
   */
  public applyLook(delta: LookDelta): void {
    this.pointerCaptured = delta.pointerLocked;

    if (Math.abs(delta.dx) > 0.0001 || Math.abs(delta.dy) > 0.0001) {
      this.turning = 0;
      this.handRest = 0;
    }
    if (Math.abs(delta.dx) > 0.0001) {
      this.yawRest = 0;
    }
    if (Math.abs(delta.dy) > 0.0001) {
      this.pitchRest = 0;
      this._pitch += this.tip;
      this.tip = 0;
      this.pitchOverride = true;
    }

    this._yaw += delta.dx;
    this._pitch = clamp(this._pitch + delta.dy, LOWEST_PITCH, HIGHEST_PITCH);
    this._zoom = clamp(this._zoom + delta.zoom, MIN_ZOOM, MAX_ZOOM);
  }

  /**
   * Update camera transform and dynamic FOV for the current animation frame.
   *
   * @param dt Animation frame delta in seconds
   * @param alpha Fixed-timestep interpolation factor in [0, 1]
   * @param player Immutable player frame snapshot
   * @param input Current input snapshot
   */
  public update(
    dt: number,
    alpha: number,
    player: PlayerFrameSnapshot,
    input: InputSnapshot,
  ): void {
    const instant = !this.initialized || dt <= 0;
    const stepDt = instant ? 0 : Math.min(dt, 0.1);
    const t = clamp(alpha, 0, 1);

    // Interpolate player feet between previous and current fixed physics ticks
    this.interpPos.set(
      player.previousPosition.x + (player.position.x - player.previousPosition.x) * t,
      player.previousPosition.y + (player.position.y - player.previousPosition.y) * t,
      player.previousPosition.z + (player.position.z - player.previousPosition.z) * t,
    );

    const v = player.velocity;
    const planar = Math.hypot(v.x, v.z);
    const speed = Math.hypot(v.x, v.y, v.z);
    const aerial = player.mode !== 'ground' && player.mode !== 'land';

    this.yawRest += stepDt;
    this.pitchRest += stepDt;
    this.handRest += stepDt;

    // Flight, speed, dive rush, swing sag, catch grab, and crest ease envelopes
    const power = aerial ? smoothstep(speed, 4, 21) : 0;
    const targetFlight = aerial ? 0.23 + 0.77 * power : 0;
    this.flight = instant
      ? targetFlight
      : approach(
          this.flight,
          targetFlight,
          targetFlight > this.flight ? 5.7 : 4.6,
          stepDt,
        );

    const targetQuick = smoothstep(speed, 3.4, 39);
    this.quick = instant ? targetQuick : approach(this.quick, targetQuick, 6, stepDt);

    const express = aerial ? smoothstep(speed, 35, 108) : 0;
    const falling = aerial
      ? smoothstep(-v.y, 14, 73) * smoothstep(player.drop, 7, 96)
      : 0;
    this.rush = instant
      ? express
      : approach(this.rush, express, express > this.rush ? 4.2 : 3.35, stepDt);
    this.plunge = instant
      ? falling
      : approach(this.plunge, falling, falling > this.plunge ? 5.75 : 4.6, stepDt);

    const catchLoad =
      smoothstep(player.catchSpeed, 46, 102) * (1 - smoothstep(player.catchAge, 0.19, 0.82));
    if (catchLoad > 0.97 && player.hand !== 0 && player.catchAge < 0.04) {
      this.curl = player.hand;
    } else if (catchLoad === 0) {
      this.curl = player.hand !== 0 ? player.hand : 1;
    }

    const taut = player.mode === 'swing' ? clamp(player.tension, 0, 1) : 0;
    const levelArc = 1 - smoothstep(Math.abs(v.y) / Math.max(speed, 1), 0.3, 0.72);
    const targetSag = taut * levelArc * smoothstep(speed, 22, 50);
    this.sag = instant
      ? targetSag
      : approach(this.sag, targetSag, targetSag > this.sag ? 6.6 : 3.1, stepDt);

    const hasAnchor = player.anchor !== null;
    if (hasAnchor !== this.lastAnchorActive) {
      this.lastAnchorActive = hasAnchor;
      this.anchorAge = 0;
    } else {
      this.anchorAge += stepDt;
    }
    const targetGrab =
      taut > 0 && this.anchorAge > 0.09 && this.anchorAge < 0.24
        ? smoothstep(speed, 12, 44)
        : 0;
    this.grab = instant
      ? targetGrab
      : approach(this.grab, targetGrab, targetGrab > this.grab ? 26 : 7, stepDt);

    const targetEase =
      player.mode === 'air' && !player.dive && player.releaseRise > 0
        ? (1 - smoothstep(Math.abs(v.y), 2.5, 12)) *
          smoothstep(player.clearance, 6, 15) *
          smoothstep(planar, 5, 18)
        : 0;
    this.ease = instant
      ? targetEase
      : approach(this.ease, targetEase, targetEase > this.ease ? 3.4 : 5.2, stepDt);

    const steering = Math.abs(input.moveX) > 0.08 || Math.abs(input.moveY) > 0.08;
    if (steering) {
      this.yawRest = 0;
    }

    // Optional follow-assist or gentle hands-free coast behind velocity
    if (!instant) {
      if (this.assist) {
        this.stepFollowAssist(stepDt, input, aerial, player);
      } else {
        this.turning = 0;
        if (
          !this.pointerCaptured &&
          !steering &&
          aerial &&
          planar > 4.5 &&
          player.mode !== 'wallrun' &&
          player.mode !== 'wallclimb'
        ) {
          const turn = wrapAngle(Math.atan2(-v.x, -v.z) - this._yaw);
          const guide = smoothstep(this.yawRest, 0.56, 1.45) * smoothstep(planar, 5, 15);
          this._yaw += clamp(turn * 1.85, -1.42, 1.42) * guide * stepDt;
        }
      }
    }

    const cy = Math.cos(this._yaw);
    const sy = Math.sin(this._yaw);
    const lateral = v.x * cy - v.z * sy;
    const forward = -v.z * cy - v.x * sy;

    // Auto-pitch settling when mouse is not captured
    if (!instant && aerial && !this.pointerCaptured) {
      const dropRatio = clamp(-v.y / 29, -0.78, 1.0);
      const lowGround = 1 - smoothstep(player.clearance / Math.max(-v.y, 1), 0.18, 0.91);
      const aimPitch = clamp(
        0.225 +
          0.318 * dropRatio +
          0.23 * smoothstep(this.interpPos.y, 4, 50) +
          this.plunge * (0.31 - 0.508 * lowGround),
        0.015,
        1.115,
      );
      const rate =
        (3.9 + 1.45 * catchLoad) * this.flight * smoothstep(this.pitchRest, 0.36, 1.18);
      const adjusted = approach(this._pitch, aimPitch, rate, stepDt);
      this._pitch += clamp(adjusted - this._pitch, -1.84 * stepDt, 1.68 * stepDt);
      this.travel = Math.max(this.travel, this.flight);
    } else if (!instant && !this.pointerCaptured && this.travel > 0.2) {
      const settle = smoothstep(this.pitchRest, 0.36, 0.93);
      if (settle > 0) {
        this._pitch = approach(
          this._pitch,
          clamp(this._pitch, -0.24, 0.161),
          6 * settle,
          stepDt,
        );
      }
      this.travel -= stepDt * 0.87;
    }

    // Subtle dive/upswing eye tip when pointer-locked (yields immediately to manual pitch)
    const descending = this.pointerCaptured && player.mode === 'air' && v.y < 0;
    if (!descending || player.drop < 1) {
      this.followingDive = false;
      this.pitchOverride = false;
    } else if (
      player.drop > (player.dive ? 9 : 32) &&
      player.clearance > 36 &&
      this.pitchRest > 0.77 &&
      this._pitch > -0.19
    ) {
      this.followingDive = true;
    }

    const contactEta = player.clearance / Math.max(-v.y, 1);
    const diveAim = 0.59 + 0.467 * this.plunge - 0.5 * (1 - smoothstep(contactEta, 0.13, 0.84));
    const lifting =
      aerial &&
      forward > 4 &&
      ((player.mode === 'swing' && player.tension > 0.12) ||
        (player.mode === 'air' && player.releaseRise > 0));
    const pull = lifting
      ? smoothstep(v.y, 1, 26) *
        smoothstep(forward, 4, 22) *
        smoothstep(this.pitchRest, 0.17, 0.59) *
        (1 - smoothstep(this._pitch, 0.59, 0.96))
      : 0;
    const climb = -0.066 - 0.27 * smoothstep(v.y / Math.max(18, planar), 0.16, 0.88);
    const relax = this.followingDive && !this.pitchOverride ? Math.max(0, diveAim - this._pitch) : 0;
    const incline = relax + clamp(climb - this._pitch, -0.59, 0) * pull;
    if (!instant) {
      const tipRate = incline > this.tip ? (this.tip < 0 ? 4.15 : 3.31) : 5.35 + 1.75 * pull;
      const nextTip = approach(this.tip, incline, tipRate, stepDt);
      this.tip += clamp(nextTip - this.tip, -(1.81 + 0.48 * pull) * stepDt, 1.49 * stepDt);
    }

    const sight = clamp(this._pitch + this.tip, LOWEST_PITCH, HIGHEST_PITCH);

    // Boom length & framing calculations
    const close = 1 - smoothstep(this._zoom, 1.3, 3.85);
    const portrait = 1 - smoothstep(this.camera.aspect, 0.58, 1.49);
    const wide = 1 - portrait;
    const sprint = smoothstep(planar, 8, 17.4) * (1 - this.flight);
    const calm = this.ease * wide;
    const followZoom =
      this._zoom +
      (0.98 * wide + close * 1.31) * this.flight +
      0.28 * this.quick * wide +
      0.19 * portrait +
      0.4 * sprint -
      0.5 * calm +
      0.4 * this.sag * wide;
    const drawIn = this.rush * this.plunge;
    const plungeArm = 0.58 * drawIn * smoothstep(this._zoom, 2.7, 4.38);
    const desiredBoom =
      Math.max(
        this._zoom - 0.52 * drawIn,
        followZoom -
          Math.min(followZoom - 3.47 + 1.34 * drawIn, 1.61 + 1.26 * drawIn) *
            (0.62 * this.rush + 0.38 * this.plunge),
      ) - plungeArm;

    const orbitUp = smoothstep(sight, 0.34, 1.1);
    const seat = 0.948 + 0.408 * (1 - orbitUp) + 0.18 * close - 0.29 * this.flight;
    if (player.mode === 'land' && player.age < 0.025) {
      this.shock = Math.min(0.17, player.impact * 0.006);
    }
    this.shock = instant ? 0 : approach(this.shock, 0, 12, stepDt);

    const onFootWeight = 1 - smoothstep(this.flight, 0.04, 0.42);
    const closeArm = onFootWeight * (1 - smoothstep(this._arm, 3.35, 5.1));
    const walking =
      onFootWeight * (1 - smoothstep(planar, 3, 8)) * smoothstep(this._arm, 1.58, 2.71);
    const stepAllowance = 0.14 + 0.24 * walking;
    this.groundY =
      aerial || instant
        ? this.interpPos.y
        : clamp(
            approach(this.groundY, this.interpPos.y, 19 - 11 * walking, stepDt),
            this.interpPos.y - stepAllowance,
            this.interpPos.y + stepAllowance,
          );

    const targetHeight =
      seat + (this.groundY - this.interpPos.y) * (1 - walking) - this.shock - 0.26 * this.sag * wide;
    this.height = instant ? targetHeight : approach(this.height, targetHeight, 14, stepDt);

    const targetLead =
      0.37 * (1 - this.flight) * (1 - orbitUp) * (1 - portrait * 0.73) * (1 - close) +
      clamp(lateral * 0.036, -0.79, 0.79) * this.flight;
    this.lead = instant ? 0.37 : approach(this.lead, targetLead, 7, stepDt);

    const targetSlide = this.flight * clamp(forward * 0.012, -0.25, 0.42);
    this.slide = instant ? 0 : approach(this.slide, targetSlide, 7, stepDt);

    const rotating = instant ? 0 : clamp(wrapAngle(this._yaw - this.lastYaw) / stepDt, -4, 4);
    this.panRate = instant ? 0 : approach(this.panRate, rotating, 18, stepDt);
    this.lastYaw = this._yaw;

    const bank =
      -0.078 * this.flight * clamp(lateral / 15, -1, 1) +
      0.047 * this.rush * clamp(this.panRate, -1, 1);
    const targetRoll = clamp(bank + 0.077 * catchLoad * this.curl, -0.136, 0.136);
    this.roll = instant ? 0 : approach(this.roll, targetRoll, 6.1, stepDt);

    // Sprung world-space chest pivot
    const pivotHeight =
      1.17 + (clamp(this.height, 0.77, 1.48) - 1.17) * smoothstep(this._arm, 0.33, 1.54);
    this.chest.set(this.interpPos.x, this.interpPos.y + pivotHeight, this.interpPos.z);

    if (instant) {
      this.tail.copy(this.chest);
    } else {
      const hold = smoothstep(this._arm, 0.85, 3.8 - 1.4 * closeArm);
      this.shoulder.copy(this.chest);
      this.tail.lerp(this.chest, 1 - Math.exp(-stepDt * (19 + 12 * this.flight)));
      this.chest.lerp(
        this.tail,
        hold * (0.68 - 0.25 * this.flight - 0.16 * drawIn + 0.32 * closeArm),
      );
      const sepDist = this.chest.distanceTo(this.shoulder);
      if (sepDist > 0.07) {
        const clearDist = this.probeSegment(this.shoulder, this.chest, 0.18);
        if (clearDist < sepDist) {
          this.chest.lerp(this.shoulder, 1 - clearDist / sepDist);
        }
      }
    }

    const boomLength = Math.max(MIN_ZOOM, desiredBoom - this.slide);

    // Wall tuck: reduce shoulder offset when grazing beside a wall
    const roomWeight = 1 - smoothstep(this.flight, 0.05, 0.48);
    let targetShield = 0;
    if (roomWeight > 0 && Math.abs(this.lead) > 0.01) {
      const sign = this.lead >= 0 ? 1 : -1;
      this.probeEnd.set(this.chest.x + cy * sign, this.chest.y, this.chest.z - sy * sign);
      const sideClear = this.probeSegment(this.chest, this.probeEnd, 0.2);
      if (sideClear < 0.95) {
        targetShield = roomWeight * sign * Math.max(0, 0.95 - sideClear);
      }
    }
    this.shield = instant
      ? targetShield
      : approach(
          this.shield,
          targetShield,
          Math.abs(this.shield) < Math.abs(targetShield) ? 16 : 7,
          stepDt,
        );

    const offsetShoulder = clamp(
      this.lead - this.shield,
      -boomLength * 0.24,
      boomLength * 0.24,
    );
    const sideOffset =
      offsetShoulder * Math.max(0, Math.cos(sight)) * smoothstep(this._arm, 0.18, 0.92);
    const horizDist = boomLength * Math.cos(sight);

    this.probeEnd.set(
      this.chest.x + cy * sideOffset + sy * horizDist,
      this.chest.y + Math.sin(sight) * boomLength,
      this.chest.z - sy * sideOffset + cy * horizDist,
    );
    this.boom.subVectors(this.probeEnd, this.chest);
    const totalBoom = Math.max(0.01, this.boom.length());

    // Direct & predictive boom occlusion probes via IPhysicsWorld.raycastInto
    const safeDist = this.probeSegment(this.chest, this.probeEnd, CAMERA_COLLISION_PAD);
    let anticipate = totalBoom;
    if (!instant && speed > 0.4) {
      const horizon = this.flight * 0.22 + (1 - this.flight) * 0.28;
      this.projected.copy(this.chest).addScaledVector(
        this.goal.set(v.x, v.y, v.z),
        horizon,
      );
      this.probeEnd.copy(this.projected).add(this.boom);
      const futureOpen = this.probeSegment(this.projected, this.probeEnd, CAMERA_COLLISION_PAD);
      if (futureOpen < totalBoom) {
        anticipate = Math.min(anticipate, futureOpen + horizon * (5.9 + this.flight * 5.8));
      }
    }

    const predicted = instant ? anticipate : Math.min(anticipate, this.previousProbe);
    this.previousProbe = anticipate;
    const limit = Math.max(0.15, Math.min(Math.max(1.55, predicted), safeDist));

    if (instant) {
      this._arm = limit;
    } else {
      const press = smoothstep(this._arm - limit, 0.54, 3.05);
      const inwardRate = 15 + this.flight * 13 + press * (20 + 5 * this.flight);
      const springK = 24 - (limit > this._arm ? 16 * closeArm : 0);
      const dv = clamp((limit - this._arm) * springK, -inwardRate, 7 + this.flight * 6);
      this.reachSpeed = approach(
        this.reachSpeed,
        dv,
        dv < this.reachSpeed ? 28 : 18,
        stepDt,
      );
      this._arm = clamp(this._arm + this.reachSpeed * stepDt, Math.min(0.15, limit), totalBoom);
      if (this._arm > safeDist) {
        this._arm = Math.max(0.15, safeDist);
      }
    }

    // Place camera at chest + boom * (arm / totalBoom)
    this.goal.copy(this.chest).addScaledVector(this.boom, this._arm / totalBoom);
    this.camera.position.copy(this.goal);
    this.camera.rotation.set(-sight, this._yaw, this.roll, 'YXZ');

    // Dynamic FOV tied to flight, speed, rush/dive, swing sag, catch grab, sprint & boom compression
    const push = clamp(this._arm / totalBoom, 0, 1);
    const widen = smoothstep(1 - push, 0.12, 0.88) * 18;
    const portraitLens = (1 - smoothstep(this._zoom, 1.16, 2.97)) * (1 - this.flight) * wide;
    const targetFov =
      44 +
      15 * portrait +
      this.flight * 7.4 +
      this.quick * 7.2 +
      widen +
      11.3 * this.rush +
      1.8 * catchLoad -
      7.5 * portraitLens +
      3.3 * sprint +
      4.6 * this.sag +
      2.6 * this.grab -
      4.8 * calm;

    const nextFov = instant ? targetFov : approach(this.camera.fov, targetFov, 8, stepDt);
    if (Math.abs(this.camera.fov - nextFov) > 0.0001) {
      this.camera.fov = nextFov;
      this.camera.updateProjectionMatrix();
    }

    this._focus = Math.max(0.6, this._arm);
    this.camera.updateMatrixWorld();
    this.initialized = true;
  }

  private stepFollowAssist(
    dt: number,
    input: InputSnapshot,
    aerial: boolean,
    player: PlayerFrameSnapshot,
  ): void {
    const settle = aerial ? 5 : 12;
    this.boundX = approach(this.boundX, player.velocity.x, settle, dt);
    this.boundZ = approach(this.boundZ, player.velocity.z, settle, dt);
    const speed = Math.hypot(this.boundX, this.boundZ);

    let want = 0;
    if (player.mode !== 'wallrun' && player.mode !== 'wallclimb' && speed > 0.01) {
      const turn = wrapAngle(Math.atan2(-this.boundX, -this.boundZ) - this._yaw);
      const fastest = aerial
        ? 1.0 + 0.4 * smoothstep(speed, 12, 42)
        : 0.5 + 0.65 * smoothstep(speed, 2.5, 15);
      const lean = Math.abs(input.moveX);
      const keen = 1.7 + (0.75 * fastest - 1.7) * Math.min(1, 2 * lean);
      const going = aerial ? smoothstep(speed, 4, 12) : smoothstep(speed, 0.6, 2.4);
      const before = 1 - smoothstep(Math.abs(turn), FOLLOW_SIDE, FOLLOW_BACK);
      want =
        clamp(turn * keen, -fastest, fastest) *
        smoothstep(Math.abs(turn), FOLLOW_NEAR, FOLLOW_FAR) *
        going;
      const steering = Math.abs(input.moveX) > 0.08 || Math.abs(input.moveY) > 0.08;
      if (steering || player.mode !== 'air') {
        want *= before;
      }
    }

    const share = smoothstep(this.handRest, FOLLOW_HOLD, FOLLOW_HOLD + FOLLOW_EASE);
    const targetRate = want * share;
    const accel = (this.turning * (targetRate - this.turning) < 0 ? FOLLOW_SETTLE : FOLLOW_QUICKEN) * dt;
    this.turning += clamp(targetRate - this.turning, -accel, accel);
    this._yaw += this.turning * dt;
  }

  /**
   * Raycast from `from` to `to` via `IPhysicsWorld.raycastInto`, returning safe
   * distance minus `padding` (or the full segment length if unobstructed).
   */
  private probeSegment(from: Vector3, to: Vector3, padding: number): number {
    const dx = to.x - from.x;
    const dy = to.y - from.y;
    const dz = to.z - from.z;
    const dist = Math.hypot(dx, dy, dz);
    if (dist < 1e-5) return 0;

    setVec3(this.rayOrigin, from.x, from.y, from.z);
    setVec3(this.rayDir, dx / dist, dy / dist, dz / dist);
    if (this.physics.raycastInto(this.rayOrigin, this.rayDir, dist, this.rayHit)) {
      return Math.max(0, this.rayHit.distance - padding);
    }
    return dist;
  }
}
