import type { InputSnapshot } from '../input/types.ts';
import type {
  IPhysicsWorld,
  MutableAnchorCandidate,
  MutableRaycastHit,
  MutableVec3,
  SurfaceTag,
  Vec3,
} from '../physics/contracts.ts';
import {
  addScaledVec3,
  clamp,
  clampLengthVec3,
  copyVec3,
  createMutableAnchorCandidate,
  createMutableRaycastHit,
  createMutableVec3,
  distanceVec3,
  dotVec3,
  flatLengthVec3,
  lengthSqVec3,
  lengthVec3,
  lerpVec3,
  normalizeVec3,
  scaleVec3,
  setVec3,
  smoothstep,
  subVec3,
  wrapAngle,
} from './math.ts';
import { PLAYER_TUNING } from './tuning.ts';
import type {
  AirTrickKind,
  PlayerFrameSnapshot,
  PlayerMode,
  PlayerMove,
  SwingHand,
  WorldBounds,
} from './types.ts';

interface MutablePlayerSnapshot {
  readonly position: MutableVec3;
  readonly previousPosition: MutableVec3;
  readonly velocity: MutableVec3;
  yaw: number;
  speed: number;
  runSpeed: number;
  sprintMultiplier: number;
  sprintTier: 1 | 2 | 3 | 4;
  sprintCharge: number;
  mode: PlayerMode;
  move: PlayerMove;
  age: number;
  grounded: boolean;
  dive: boolean;
  anchor: Vec3 | null;
  hand: SwingHand;
  ropeLength: number;
  tension: number;
  slack: number;
  airJumpReady: boolean;
  flow: number;
  releaseQuality: number;
  releaseAge: number;
  releaseRise: number;
  hang: number;
  catchSpeed: number;
  catchAge: number;
  impact: number;
  clearance: number;
  drop: number;
  wallNormal: Vec3 | null;
  zipTarget: Vec3 | null;
  zipPointLaunchReady: boolean;
  trickKind: AirTrickKind | null;
  trickProgress: number;
  trickCombo: number;
  waterSkimAge: number;
  boundaryWarning: number;
}

interface WallContact {
  hit: boolean;
  readonly normal: MutableVec3;
  impactSpeed: number;
  surfaceTag: SurfaceTag;
}

const DEFAULT_SPAWN: Vec3 = { x: 0, y: 2, z: 0 };
const DOWN_DIR: Vec3 = { x: 0, y: -1, z: 0 };
const UP_DIR: Vec3 = { x: 0, y: 1, z: 0 };
const TRICK_CYCLE: readonly AirTrickKind[] = ['backflip', 'barrel', 'corkscrew'];
const ZIP_FAN_OFFSETS: readonly (readonly [number, number])[] = [
  [0, 0],
  [0, 0.06],
  [0, -0.05],
  [0.06, 0],
  [-0.06, 0],
];

/**
 * Pure TypeScript web-swinging, diving, wall-running, and ground locomotion
 * controller. Operates strictly on `IPhysicsWorld` and `Vec3` math primitives
 * with zero per-frame allocations.
 */
export class SwingController {
  private readonly physics: IPhysicsWorld;

  // Core kinematic state
  private readonly position: MutableVec3 = createMutableVec3();
  private readonly previousPosition: MutableVec3 = createMutableVec3();
  private readonly velocity: MutableVec3 = createMutableVec3();
  private yaw = Math.PI;
  private runSpeed = 0;

  // Locomotion state machine
  private mode: PlayerMode = 'air';
  private move: PlayerMove = null;
  private age = 0;
  private grounded = false;
  private diveActive = false;
  private apexY = 0;
  private clearance = 0;
  private drop = 0;
  private impact = 0;
  private slideSpeed = 0;
  private justLanded = false;

  // Timers & edge memory
  private grace = 0;
  private jumpBuffer = 0;
  private sprintHoldTime = 0;
  private sprintMultiplier = 1;
  private sprintTier: 1 | 2 | 3 | 4 = 1;
  private sprintCharge = 0;
  private sprintDecayStart = 1;
  private sprintDecayElapsed = 0;
  private leapTime = 100;
  private recastDelay = 0;
  private wallRunCooldown = 0;
  private wallClimbCooldown = 0;
  private airJumpsRemaining: number = PLAYER_TUNING.jump.maxAirJumps;
  private shoveTimer = 0;
  private lastJump = false;
  private lastGrip = false;
  private caught = false;
  private spent = false;
  private holding = false;
  private blockedOverhead = false;
  private hiddenTime = 0;
  private hiddenInDive = false;
  private lostInDive = false;

  // Pendulum / strand state
  private anchorActive = false;
  private readonly anchorPoint: MutableVec3 = createMutableVec3();
  private readonly lastAnchorPoint: MutableVec3 = createMutableVec3();
  private hasLastAnchor = false;
  private hand: SwingHand = 0;
  private nextHand: SwingHand = 1;
  private ropeLength = 0;
  private tension = 0;
  private peakTension = 0;
  private slack = 0;
  private attachDelay = 0;
  private fastCatch = 0;
  private swingBack = false;
  private overTopSlack = false;
  private overTopLooseTime = 0;
  private readonly swingCourse: MutableVec3 = createMutableVec3(0, 0, -1);
  private readonly coastDrift: MutableVec3 = createMutableVec3();

  // Upswing release follow-through & flow chain
  private releaseTurn = 0;
  private releaseBoost = 0;
  private releaseSpan = 0.145;
  private releaseElapsed = 0;
  private releaseQuality = 0;
  private releaseAge = Infinity;
  private releaseRise = 0;
  private flow = 0;
  private hang = 0;
  private catchSpeed = 0;
  private catchAge = Infinity;

  // Wall-run state
  private wallRunActive = false;
  private readonly wallRunNormal: MutableVec3 = createMutableVec3();
  private readonly wallRunAlong: MutableVec3 = createMutableVec3();
  private readonly spentWallNormal: MutableVec3 = createMutableVec3();
  private hasSpentWall = false;
  private wallRunSpeed = 0;
  private wallRunAge = 0;
  private wallRunIdle = 0;
  private wallRunBack = 0;
  private wallRunSteered = false;

  // Wall-climb state
  private wallClimbActive = false;
  private readonly wallClimbNormal: MutableVec3 = createMutableVec3();

  // Web-zip & Point-Launch state
  private zipActive = false;
  private zipAge = 0;
  private zipDuration = 0.3;
  private zipCooldown = 0;
  private hasZipTarget = false;
  private zipPointLaunchReady = false;
  private pointLaunchGrace = 0;
  private readonly zipTargetPos: MutableVec3 = createMutableVec3();
  private readonly zipAnchor: MutableVec3 = createMutableVec3();
  private readonly zipStartPos: MutableVec3 = createMutableVec3();

  // Air-trick & combo state
  private trickActive = false;
  private trickKind: AirTrickKind | null = null;
  private trickProgress = 0;
  private trickCombo = 0;
  private trickCooldown = 0;
  private trickCycleIdx = 0;

  // Dnipro water-skim & world-edge boundary state
  private waterLevelY: number | null = null;
  private waterSkimAge = Infinity;
  private waterCooldown = 0;
  private worldBounds: WorldBounds | null = null;
  private boundaryWarning = 0;

  // Pre-allocated scratch vectors & query outputs (zero hot-loop allocations)
  private readonly forward: MutableVec3 = createMutableVec3();
  private readonly intent: MutableVec3 = createMutableVec3();
  private readonly heading: MutableVec3 = createMutableVec3();
  private readonly delta: MutableVec3 = createMutableVec3();
  private readonly launchVel: MutableVec3 = createMutableVec3();
  private readonly course: MutableVec3 = createMutableVec3();
  private readonly aimDir: MutableVec3 = createMutableVec3();
  private readonly handOrigin: MutableVec3 = createMutableVec3();
  private readonly ropeAxis: MutableVec3 = createMutableVec3();
  private readonly tangent: MutableVec3 = createMutableVec3();
  private readonly rayOrigin: MutableVec3 = createMutableVec3();
  private readonly rayDir: MutableVec3 = createMutableVec3();
  private readonly moveStep: MutableVec3 = createMutableVec3();
  private readonly blockedPos: MutableVec3 = createMutableVec3();
  private readonly blockedHeading: MutableVec3 = createMutableVec3();

  private readonly rayHit: MutableRaycastHit = createMutableRaycastHit();
  private readonly auxRayHit: MutableRaycastHit = createMutableRaycastHit();
  private readonly anchorCandidate: MutableAnchorCandidate = createMutableAnchorCandidate();
  private readonly wallContact: WallContact = {
    hit: false,
    normal: createMutableVec3(),
    impactSpeed: 0,
    surfaceTag: 'terrain',
  };

  // Reused immutable snapshot view
  private readonly snapshot: MutablePlayerSnapshot;

  constructor(physics: IPhysicsWorld, initialPosition: Vec3 = DEFAULT_SPAWN, initialYaw = Math.PI) {
    this.physics = physics;
    this.snapshot = {
      position: this.position,
      previousPosition: this.previousPosition,
      velocity: this.velocity,
      yaw: this.yaw,
      speed: 0,
      runSpeed: 0,
      sprintMultiplier: 1,
      sprintTier: 1,
      sprintCharge: 0,
      mode: this.mode,
      move: this.move,
      age: 0,
      grounded: false,
      dive: false,
      anchor: null,
      hand: 0,
      ropeLength: 0,
      tension: 0,
      slack: 0,
      flow: 0,
      releaseQuality: 0,
      releaseAge: Infinity,
      releaseRise: 0,
      airJumpReady: true,
      hang: 0,
      catchSpeed: 0,
      catchAge: Infinity,
      impact: 0,
      clearance: 0,
      drop: 0,
      wallNormal: null,
      zipTarget: null,
      zipPointLaunchReady: false,
      trickKind: null,
      trickProgress: 0,
      trickCombo: 0,
      waterSkimAge: Infinity,
      boundaryWarning: 0,
    };
    this.reset(initialPosition, initialYaw);
  }

  public setWorldBounds(bounds: WorldBounds | null): void {
    this.worldBounds = bounds;
  }

  public setWaterLevel(levelY: number | null): void {
    this.waterLevelY = levelY;
  }

  public reset(position: Vec3 = DEFAULT_SPAWN, yaw = Math.PI): void {
    copyVec3(this.position, position);
    copyVec3(this.previousPosition, position);
    setVec3(this.velocity, 0, 0, 0);
    this.yaw = yaw;
    this.runSpeed = 0;

    this.mode = 'air';
    this.move = null;
    this.age = 0;
    this.grounded = false;
    this.diveActive = false;
    this.impact = 0;
    this.slideSpeed = 0;
    this.justLanded = false;

    this.grace = 0;
    this.jumpBuffer = 0;
    this.sprintHoldTime = 0;
    this.sprintMultiplier = 1;
    this.sprintTier = 1;
    this.sprintCharge = 0;
    this.sprintDecayStart = 1;
    this.sprintDecayElapsed = 0;
    this.leapTime = 100;
    this.recastDelay = 0;
    this.wallRunCooldown = 0;
    this.shoveTimer = 0;
    this.lastJump = false;
    this.lastGrip = false;
    this.caught = false;
    this.spent = false;
    this.holding = false;
    this.blockedOverhead = false;
    this.hiddenTime = 0;
    this.hiddenInDive = false;
    this.lostInDive = false;

    this.releaseRope(0);
    this.hasLastAnchor = false;
    this.nextHand = 1;
    this.attachDelay = 0;
    setVec3(this.coastDrift, 0, 0, 0);

    this.releaseQuality = 0;
    this.releaseAge = Infinity;
    this.releaseRise = 0;
    this.flow = 0;
    this.hang = 0;
    this.catchSpeed = 0;
    this.catchAge = Infinity;

    this.clearWallRun();
    this.clearWallClimb();
    this.hasSpentWall = false;
    this.wallClimbCooldown = 0;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;

    this.zipActive = false;
    this.zipAge = 0;
    this.zipDuration = 0.3;
    this.zipCooldown = 0;
    this.hasZipTarget = false;
    this.zipPointLaunchReady = false;
    this.pointLaunchGrace = 0;
    this.trickActive = false;
    this.trickKind = null;
    this.trickProgress = 0;
    this.trickCombo = 0;
    this.trickCooldown = 0;
    this.waterSkimAge = Infinity;
    this.waterCooldown = 0;
    this.boundaryWarning = 0;

    // Snap onto ground if spawned right above a floor
    if (this.probeGround(this.position.x, this.position.y, this.position.z, 0.35, this.rayHit)) {
      this.position.y = this.rayHit.point.y;
      copyVec3(this.previousPosition, this.position);
      this.grounded = true;
      this.mode = 'ground';
    }

    this.apexY = this.position.y;
    this.clearance = this.grounded ? 0 : this.measureClearance();
    this.drop = 0;
    this.syncSnapshot();
  }

  public getSnapshot(): PlayerFrameSnapshot {
    return this.snapshot;
  }

  /**
   * Advance the player simulation by one fixed timestep (`fixedDt`, nominally `1/60`).
   */
  public step(
    fixedDt: number,
    input: InputSnapshot,
    viewYaw: number,
    viewPitch: number,
  ): PlayerFrameSnapshot {
    if (!(fixedDt > 0)) {
      return this.snapshot;
    }

    copyVec3(this.previousPosition, this.position);

    this.catchAge += fixedDt;
    this.releaseAge += fixedDt;
    this.age += fixedDt;
    this.wallRunCooldown = Math.max(0, this.wallRunCooldown - fixedDt);
    this.wallClimbCooldown = Math.max(0, this.wallClimbCooldown - fixedDt);
    this.zipCooldown = Math.max(0, this.zipCooldown - fixedDt);
    this.pointLaunchGrace = Math.max(0, this.pointLaunchGrace - fixedDt);
    this.trickCooldown = Math.max(0, this.trickCooldown - fixedDt);
    this.waterCooldown = Math.max(0, this.waterCooldown - fixedDt);
    this.waterSkimAge += fixedDt;
    this.recastDelay = Math.max(0, this.recastDelay - fixedDt);
    this.leapTime += fixedDt;
    this.jumpBuffer = Math.max(0, this.jumpBuffer - fixedDt);
    this.grace = this.grounded ? PLAYER_TUNING.ground.coyoteTime : Math.max(0, this.grace - fixedDt);
    this.runSpeed = 0;
    this.diveActive = false;

    // Camera-relative movement intent on the XZ plane
    setVec3(this.forward, -Math.sin(viewYaw), 0, -Math.cos(viewYaw));
    setVec3(
      this.intent,
      -this.forward.z * input.moveX + this.forward.x * input.moveY,
      0,
      this.forward.x * input.moveX + this.forward.z * input.moveY,
    );
    clampLengthVec3(this.intent, 1);
    if (lengthSqVec3(this.intent) > 0.0025) {
      copyVec3(this.heading, this.intent);
    } else {
      copyVec3(this.heading, this.forward);
    }
    normalizeVec3(this.heading);

    // One press of grip = one line until released (or lost in a fast dive)
    const pressed = (input.grip || input.gripDown) && !input.gripUp && !input.dive;
    const cast = input.gripDown || (pressed && !this.lastGrip);
    if (!pressed || cast) {
      this.caught = false;
      this.spent = false;
    }
    const held = pressed && !this.spent;
    this.holding = held;

    if (
      this.blockedOverhead &&
      (!held ||
        cast ||
        dotVec3(this.heading, this.blockedHeading) < 0.95 ||
        Math.hypot(
          this.position.x - this.blockedPos.x,
          this.position.z - this.blockedPos.z,
        ) > 1.1)
    ) {
      this.blockedOverhead = false;
      this.recastDelay = 0;
    }

    const grip = held && !this.blockedOverhead;
    if (cast && !this.anchorActive) {
      this.recastDelay = 0;
      this.releaseRope(0);
    }

    const tappedJump = input.jumpDown || (input.jump && !this.lastJump);
    if (tappedJump) {
      this.jumpBuffer = PLAYER_TUNING.ground.jumpBufferTime;
    }
    this.lastJump = input.jump;
    this.lastGrip = pressed;

    if (this.anchorActive) {
      this.hasSpentWall = false;
    }

    // Handle active Web-Zip before normal ground/air branches
    if (this.zipActive) {
      this.stepZip(fixedDt, input, viewYaw);
      this.applyWorldBounds();
      this.syncSnapshot();
      return this.snapshot;
    }

    // Post-arrival Point-Launch grace window right as feet touch the ledge
    if (this.pointLaunchGrace > 0 && tappedJump) {
      this.executePointLaunch(viewYaw);
      this.applyWorldBounds();
      this.syncSnapshot();
      return this.snapshot;
    }

    // Update Web-Zip aim target ahead of the camera
    this.updateZipTarget(viewYaw, viewPitch);

    // Start Web-Zip when player presses F / LB with a valid target
    if (input.zipDown && this.hasZipTarget && this.zipCooldown <= 0) {
      this.startZip();
      this.applyWorldBounds();
      this.syncSnapshot();
      return this.snapshot;
    }

    // Grounded / coyote jump or grip-launch off ground
    const canGripLaunch =
      grip &&
      this.grounded &&
      this.isHeadClear(this.position.x, this.position.y + 0.6, this.position.z) &&
      (cast || this.mode !== 'land' || this.age >= 0.1);

    if ((this.grace > 0 && this.jumpBuffer > 0) || canGripLaunch) {
      this.performJump(grip, input.run);
    }

    this.updateSprintState(fixedDt, input);

    if (this.isOnFoot()) {
      this.stepGround(fixedDt, input, grip);
      if (this.wallClimbActive) {
        this.yaw = Math.atan2(-this.wallClimbNormal.x, -this.wallClimbNormal.z);
      } else {
        this.faceDirection(this.intent.x, this.intent.z, fixedDt);
      }
      this.checkWaterSkim();
    } else {
      this.stepAir(fixedDt, input, grip, viewPitch);
      if (this.wallRunActive) {
        this.faceDirection(this.wallRunAlong.x, this.wallRunAlong.z, fixedDt);
      } else if (this.wallClimbActive) {
        this.faceDirection(-this.wallClimbNormal.x, -this.wallClimbNormal.z, fixedDt);
      } else {
        this.faceDirection(this.velocity.x, this.velocity.z, fixedDt);
      }
      this.stepAirTrick(fixedDt, input);
    }

    this.applyWorldBounds();

    // Update one-press-one-line state
    if (this.holding) {
      if (this.anchorActive) {
        this.caught = true;
      } else if (this.caught) {
        if (this.velocity.y < PLAYER_TUNING.gravity.fallDragStartVy || this.lostInDive) {
          this.caught = false;
        } else {
          this.spent = true;
        }
      }
    }
    this.lostInDive = false;

    // Flow chain decays on ground or after long unattached air gaps
    if (this.grounded) {
      this.flow = Math.max(0, this.flow - fixedDt * PLAYER_TUNING.swing.flowGroundDecay);
    } else if (!this.anchorActive && this.releaseAge > PLAYER_TUNING.swing.flowAirDecayGrace) {
      this.flow = Math.max(0, this.flow - fixedDt * PLAYER_TUNING.swing.flowAirDecay);
    }

    // Apex, drop, and clearance telemetry
    if (this.grounded) {
      this.apexY = this.position.y;
      this.clearance = 0;
    } else {
      this.apexY = this.velocity.y > 0 ? this.position.y : Math.max(this.apexY, this.position.y);
      this.clearance = this.measureClearance();
    }
    this.drop = Math.max(0, this.apexY - this.position.y);

    this.syncSnapshot();
    return this.snapshot;
  }

  private isOnFoot(): boolean {
    return this.mode === 'ground' || this.mode === 'land';
  }

  private setMode(next: PlayerMode): void {
    this.move = null;
    if (next !== 'land') {
      this.impact = 0;
    }
    this.mode = next;
    this.age = 0;
  }

  private setMove(next: PlayerMove): void {
    if (this.move === next) return;
    this.move = next;
  }

  private resetSprintState(): void {
    this.sprintHoldTime = 0;
    this.sprintMultiplier = 1;
    this.sprintTier = 1;
    this.sprintCharge = 0;
    this.sprintDecayStart = 1;
    this.sprintDecayElapsed = 0;
  }

  private updateSprintState(dt: number, input: InputSnapshot): void {
    const s = PLAYER_TUNING.sprint;
    if (!this.grounded) {
      this.resetSprintState();
      return;
    }

    if (input.run && !input.walk && flatLengthVec3(this.intent) > 0.05 && this.move === null) {
      this.sprintHoldTime += dt;
      let targetMult: number = s.tier2Multiplier;
      let targetTier: 1 | 2 | 3 | 4 = 2;
      let charge = this.sprintHoldTime / s.tier3Time;

      if (this.sprintHoldTime >= s.tier4Time) {
        targetMult = s.tier4Multiplier;
        targetTier = 4;
        charge = 1;
      } else if (this.sprintHoldTime >= s.tier3Time) {
        targetMult = s.tier3Multiplier;
        targetTier = 3;
        charge = (this.sprintHoldTime - s.tier3Time) / (s.tier4Time - s.tier3Time);
      }

      // x2 applies on the press itself; only the higher tiers ease in.
      this.sprintMultiplier = Math.max(this.sprintMultiplier, s.tier2Multiplier);

      if (targetMult >= this.sprintMultiplier) {
        this.sprintMultiplier += (targetMult - this.sprintMultiplier) * (1 - Math.exp(-s.rampRate * dt));
      } else {
        this.sprintMultiplier = targetMult;
      }
      this.sprintTier = targetTier;
      this.sprintCharge = clamp(charge, 0, 1);
      this.sprintDecayStart = this.sprintMultiplier;
      this.sprintDecayElapsed = 0;
      return;
    }

    this.sprintHoldTime = 0;
    if (this.sprintMultiplier > 1.001) {
      this.sprintDecayElapsed += dt;
      const t = clamp(this.sprintDecayElapsed / s.decayDuration, 0, 1);
      this.sprintMultiplier = 1 + (this.sprintDecayStart - 1) * (1 - t);
      this.sprintTier =
        this.sprintMultiplier >= 4.5
          ? 4
          : this.sprintMultiplier >= 2.5
            ? 3
            : this.sprintMultiplier >= 1.5
              ? 2
              : 1;
      this.sprintCharge = 0;
    } else {
      this.sprintMultiplier = 1;
      this.sprintTier = 1;
      this.sprintCharge = 0;
    }
  }

  private getTargetGroundPace(input: InputSnapshot): number {
    if (input.walk) return PLAYER_TUNING.ground.walkSpeed;
    return PLAYER_TUNING.ground.jogSpeed * this.sprintMultiplier;
  }

  private faceDirection(dirX: number, dirZ: number, dt: number): void {
    if (Math.abs(dirX) + Math.abs(dirZ) < 0.02) return;
    const error = wrapAngle(Math.atan2(dirX, dirZ) - this.yaw);
    const maxStep = PLAYER_TUNING.ground.maxYawStepRate * dt;
    this.yaw += clamp(
      error * (1 - Math.exp(-PLAYER_TUNING.ground.turnRate * dt)),
      -maxStep,
      maxStep,
    );
  }

  private takeOff(verticalSpeed: number): void {
    this.velocity.y = verticalSpeed;
    copyVec3(this.launchVel, this.velocity);
    this.grounded = false;
    this.grace = 0;
    this.jumpBuffer = 0;
    this.leapTime = 0;
    this.resetSprintState();
    this.setMode('jump');
  }

  private performJump(grip: boolean, run: boolean): void {
    const j = PLAYER_TUNING.jump;
    const s = PLAYER_TUNING.sprint;
    const speed = flatLengthVec3(this.velocity);
    const hasIntent = flatLengthVec3(this.intent) > 0.05;
    const bonusMult = Math.max(0, this.sprintMultiplier - 1);
    const kick = grip
      ? run
        ? j.gripRunHorizontalKick
        : j.gripHorizontalKick
      : hasIntent
        ? run
          ? j.runHorizontalKick
          : j.movingHorizontalKick
        : speed;

    if (grip || hasIntent) {
      const carry = Math.max(speed * (bonusMult > 0.1 ? s.jumpHorizontalScale : 1), kick);
      if (
        grip &&
        speed > 10 &&
        this.velocity.x * this.heading.x + this.velocity.z * this.heading.z > speed * 0.75
      ) {
        const scale = carry / speed;
        this.velocity.x *= scale;
        this.velocity.z *= scale;
      } else {
        this.velocity.x = this.heading.x * carry;
        this.velocity.z = this.heading.z * carry;
      }
    }

    const lift =
      (grip
        ? run
          ? j.gripRunLift
          : j.gripLift
        : hasIntent
          ? run
            ? j.runLift
            : j.movingLift
          : j.standingLift) +
      bonusMult * s.jumpLiftBoostPerMultiplier;
    this.takeOff(lift);
  }

  private stepGround(dt: number, input: InputSnapshot, grip: boolean): void {
    const g = PLAYER_TUNING.ground;
    const targetPace = this.getTargetGroundPace(input);
    setVec3(this.delta, this.intent.x * targetPace, 0, this.intent.z * targetPace);

    const speed0 = flatLengthVec3(this.velocity);
    const wanted =
      speed0 > 0.1
        ? Math.max(0, (this.delta.x * this.velocity.x + this.delta.z * this.velocity.z) / speed0)
        : 0;

    this.delta.x -= this.velocity.x;
    this.delta.z -= this.velocity.z;

    const remainingLand = g.landDuration - this.age;
    if (this.justLanded && !grip) {
      const spare = this.slideSpeed - wanted;
      if (this.slideSpeed > g.rollThreshold && spare > 6) {
        this.setMove('roll');
      } else if (this.slideSpeed > g.skidThreshold && spare > 5) {
        this.setMove('skid');
      }
    } else if (
      this.move === null &&
      this.mode === 'ground' &&
      !grip &&
      flatLengthVec3(this.intent) < 0.05 &&
      speed0 > g.skidThreshold &&
      !input.walk
    ) {
      this.slideSpeed = speed0;
      this.setMove('skid');
    }
    this.justLanded = false;

    if (this.move === 'roll' || this.move === 'skid') {
      if (grip || speed0 - wanted < 0.6 || speed0 < 1) {
        this.move = null;
      } else {
        this.stepSkid(dt, speed0, wanted);
      }
    }

    if (this.move !== null) {
      setVec3(this.delta, 0, 0, 0);
    } else if (this.mode === 'land' && remainingLand > 0) {
      scaleVec3(this.delta, grip ? 0 : Math.min(1, (1.4 * dt) / remainingLand));
    } else {
      const braking = this.velocity.x * this.delta.x + this.velocity.z * this.delta.z < 0;
      const baseDrive = input.walk ? g.walkAccel : input.run ? g.runAccel : g.jogAccel;
      const drive =
        !braking && this.sprintMultiplier > 1
          ? baseDrive * Math.max(1, this.sprintMultiplier * 0.65)
          : baseDrive;
      const stop = clamp(g.brakeSpeedFactor * speed0, g.brakeMin, g.brakeMax);
      clampLengthVec3(this.delta, dt * (braking ? Math.max(stop, drive) : drive));
    }

    this.velocity.x += this.delta.x;
    this.velocity.z += this.delta.z;
    this.velocity.y = 0;

    this.moveAndCollide(dt, true);

    // Check grounded wall-run entry when sprinting/jogging glancingly into a tall building wall
    if (
      this.wallContact.hit &&
      !input.walk &&
      !input.dive &&
      !grip &&
      !input.grip &&
      !this.blockedOverhead &&
      !input.jump &&
      this.jumpBuffer <= 0 &&
      this.wallRunCooldown <= 0 &&
      flatLengthVec3(this.intent) > 0.3 &&
      this.tryStartWallRun(speed0, true)
    ) {
      return;
    }

    // Check grounded wall-climb entry when pressing squarely into a building/bridge wall
    if (
      this.wallContact.hit &&
      !input.walk &&
      !input.dive &&
      !grip &&
      !input.grip &&
      !input.jump &&
      this.jumpBuffer <= 0 &&
      this.wallClimbCooldown <= 0 &&
      this.tryStartWallClimb(true)
    ) {
      return;
    }

    if (!this.grounded) {
      this.setMode('air');
    } else {
      this.runSpeed = flatLengthVec3(this.velocity);
      if (this.mode === 'land' && remainingLand <= 0 && this.move === null) {
        this.setMode('ground');
      }
    }
  }

  private stepSkid(dt: number, speed: number, wanted: number): void {
    const g = PLAYER_TUNING.ground;
    const rolling = this.move === 'roll';
    const baseTime = rolling
      ? g.rollDuration * (1 + 0.3 * smoothstep(this.slideSpeed, 30, 60))
      : g.skidDuration;
    const share = Math.min(1, speed / Math.max(1, this.slideSpeed));
    const brake = (this.slideSpeed / baseTime) * (0.55 + 0.9 * share);
    const ux = this.velocity.x / speed;
    const uz = this.velocity.z / speed;

    const nextSpeed = Math.max(wanted, speed - brake * dt);
    let c = 1;
    let s = 0;
    if (wanted > 0) {
      const angle = Math.atan2(
        this.heading.x * this.velocity.z - this.heading.z * this.velocity.x,
        this.heading.x * this.velocity.x + this.heading.z * this.velocity.z,
      );
      const turn = clamp(angle, -1.7 * dt, 1.7 * dt);
      c = Math.cos(turn);
      s = Math.sin(turn);
    }

    this.velocity.x = (ux * c + uz * s) * nextSpeed;
    this.velocity.z = (uz * c - ux * s) * nextSpeed;
  }

  private stepAir(
    dt: number,
    input: InputSnapshot,
    grip: boolean,
    viewPitch: number,
  ): void {
    if (this.wallRunActive) {
      this.stepWallRun(dt, input, grip);
      return;
    }
    if (this.wallClimbActive) {
      this.stepWallClimb(dt, input, grip);
      return;
    }

    const { dive } = input;
    const tuningG = PLAYER_TUNING.gravity;
    const tuningS = PLAYER_TUNING.swing;
    const tuningA = PLAYER_TUNING.air;

    // Brief shove window after kicking off a wall-run prevents immediate steering back into the wall
    if (this.shoveTimer > 0) {
      this.shoveTimer = Math.max(0, this.shoveTimer - dt);
      const back = -dotVec3(this.heading, this.wallRunNormal);
      if (grip || dive || this.anchorActive) {
        this.shoveTimer = 0;
      } else if (back > 0) {
        addScaledVec3(this.heading, this.wallRunNormal, back);
        if (lengthSqVec3(this.heading) < 0.09) {
          copyVec3(this.heading, this.wallRunAlong);
        }
        normalizeVec3(this.heading);
      }
    }

    const speedBefore = lengthVec3(this.velocity);
    const flatBefore = flatLengthVec3(this.velocity);
    const intentAmount = flatLengthVec3(this.intent);
    const handActive = grip || this.spent;
    const steering =
      handActive && (input.pointerLocked || input.touchAiming) ? 1 : intentAmount;

    // Release active swing when grip is let go or jump is pressed
    if (this.anchorActive && (!grip || this.jumpBuffer > 0)) {
      const shouldLaunch = !dive && (input.gripUp || !input.grip || this.jumpBuffer > 0);
      if (this.jumpBuffer > 0) {
        this.velocity.y = Math.max(6, this.velocity.y + 6);
        addScaledVec3(this.velocity, this.heading, 2);
        this.jumpBuffer = 0;
      }
      this.recastDelay = grip ? tuningS.recastAfterJumpDelay : 0;
      if (shouldLaunch) {
        this.launchFromSwing(true);
      } else {
        this.releaseRope(0);
      }
      this.setMode('air');
    }

    // Mid-air jump (double jump) when unattached and not on a wall
    if (
      !this.anchorActive &&
      !this.wallRunActive &&
      !this.wallClimbActive &&
      this.jumpBuffer > 0 &&
      this.airJumpsRemaining > 0 &&
      this.leapTime >= PLAYER_TUNING.jump.airJumpMinLeapTime
    ) {
      this.airJumpsRemaining -= 1;
      this.diveActive = false;
      this.cancelReleaseFollow();
      const lift = Math.max(this.velocity.y + 8, PLAYER_TUNING.jump.airJumpLift);
      if (intentAmount > 0.05) {
        const carry = Math.max(flatBefore, PLAYER_TUNING.jump.airJumpHorizontalKick);
        this.velocity.x = this.heading.x * carry;
        this.velocity.z = this.heading.z * carry;
      }
      this.takeOff(lift);
    }

    if (this.mode === 'jump' && this.age >= PLAYER_TUNING.jump.jumpModeDuration) {
      this.setMode('air');
    }
    if (!this.anchorActive && this.mode === 'swing') {
      this.setMode('air');
    }

    // Cast a new web line if grip is held and this press hasn't already spent its line
    const readyToCast =
      grip &&
      this.recastDelay <= 0 &&
      this.leapTime >= PLAYER_TUNING.jump.minLeapBeforeAttach;
    if (readyToCast && !this.anchorActive && !this.caught) {
      if (steering > 0.05 || flatBefore < 3) {
        copyVec3(this.course, this.heading);
      } else {
        setVec3(this.course, this.velocity.x, 0, this.velocity.z);
        normalizeVec3(this.course);
        lerpVec3(this.course, this.heading, 0.28);
        normalizeVec3(this.course);
      }
      if (this.tryAttachSwing(dt, this.course, viewPitch)) {
        this.hiddenTime = 0;
        this.setMode('swing');
      }
    }

    // Hang-time float at the crest of a timed upswing release
    const hang =
      !this.anchorActive && !dive && this.releaseAge < tuningS.hangMaxReleaseAge
        ? this.releaseQuality * (1 - smoothstep(Math.abs(this.velocity.y), 1.5, 7.5))
        : 0;
    this.hang = hang;

    const gravity = dive
      ? tuningG.base * tuningG.diveMultiplier
      : tuningG.base * (1 - tuningG.hangReduction * hang);

    const fallingFast = !this.anchorActive && this.velocity.y < tuningG.fallDragStartVy;
    const terminal = dive ? tuningG.terminalDive : tuningG.terminalNormal;
    const drag = fallingFast
      ? clamp(
          (this.velocity.y * this.velocity.y - 900) / (terminal * terminal - 900),
          0,
          1,
        )
      : 0;
    this.velocity.y -= dt * gravity * (1 - drag);

    this.steerInAir(dt, steering, dive, handActive, input.run);

    // Step pendulum constraint if attached
    if (this.anchorActive) {
      const stillAttached = this.stepSwingPendulum(dt, steering, input.run, viewPitch);
      if (!stillAttached) {
        this.launchFromSwing(false);
        this.setMode('air');
      }
    }

    // Follow-through arc rotation & boost payout from a manual upswing release
    let paidHorizontal = 0;
    if (dive) {
      this.cancelReleaseFollow();
    } else {
      paidHorizontal = this.stepReleaseFollow(dt);
    }

    // Dive plunge & hands-free dive braking
    if (dive) {
      if (this.leapTime >= 0.09 || flatLengthVec3(this.launchVel) < 5) {
        this.velocity.y -= clamp(this.velocity.y + 4, 0, dt * tuningA.diveImmediatePlungeRate);
      }
      const brake = Math.exp(-tuningA.diveHandsFreeBrake * (1 - intentAmount) * dt);
      this.velocity.x *= brake;
      this.velocity.z *= brake;
    }

    // Light atmospheric air drag
    scaleVec3(this.velocity, 1 - dt * tuningG.airDrag);

    // Horizontal pace cap (swing chain + flow + run bonus), leaving fall speed uncapped
    const limit = dive
      ? tuningA.diveHorizontalCap
      : tuningS.cruisePace +
        tuningS.flowBonusPace * this.flow +
        (handActive && input.run ? tuningS.runPaceBonus : 0);
    const retention =
      this.catchAge < 5 && speedBefore > 55
        ? tuningS.highSpeedRetention
        : tuningS.normalRetention;
    const across = flatLengthVec3(this.velocity);
    const maxHorizontal =
      Math.max(limit, (this.anchorActive ? speedBefore : flatBefore) - retention * dt) +
      paidHorizontal;
    if (across > maxHorizontal && across > 1e-6) {
      const scale = maxHorizontal / across;
      this.velocity.x *= scale;
      this.velocity.z *= scale;
    }
    clampLengthVec3(this.velocity, tuningG.maxSpeed);

    const speedIn = flatLengthVec3(this.velocity);
    const hitHead = this.moveAndCollide(dt, false);

    if (this.wallContact.hit || hitHead) {
      this.cancelReleaseFollow();
    }

    if (grip && hitHead) {
      this.blockedOverhead = true;
      copyVec3(this.blockedPos, this.position);
      copyVec3(this.blockedHeading, this.heading);
      this.recastDelay = 0.48;
      this.releaseRope(0);
      this.setMode('air');
    }

    // Glancing wall contact in air (without web line) starts a wall-run
    if (
      !grip &&
      !dive &&
      !hitHead &&
      !this.grounded &&
      !this.anchorActive &&
      !input.grip &&
      !this.blockedOverhead &&
      this.wallRunCooldown <= 0 &&
      this.jumpBuffer <= 0 &&
      this.wallContact.hit &&
      this.wallContact.impactSpeed < 0.7 * speedIn &&
      this.tryStartWallRun(speedIn, false)
    ) {
      return;
    }

    // Pressing into a vertical building/bridge wall in air sticks to climb
    if (
      !grip &&
      !dive &&
      !hitHead &&
      !this.grounded &&
      !this.anchorActive &&
      !input.grip &&
      this.wallClimbCooldown <= 0 &&
      this.jumpBuffer <= 0 &&
      this.wallContact.hit &&
      this.tryStartWallClimb(false)
    ) {
      return;
    }

    // Cut the web line if occluded by solid geometry for HIDDEN seconds running
    if (this.anchorActive) {
      if (!this.isRopeVisible()) {
        if (this.hiddenTime === 0) {
          this.hiddenInDive = this.velocity.y < tuningG.fallDragStartVy;
        }
        this.hiddenTime += dt;
        if (this.hiddenTime >= tuningS.occludedGraceTime - 1e-9) {
          this.lostInDive = this.hiddenInDive;
          this.hiddenTime = 0;
          this.releaseRope(tuningS.occludedReleaseDelay);
          this.setMode('air');
        }
      } else {
        this.hiddenTime = 0;
      }
    }

    if (this.grounded) {
      this.handleLanding(Math.max(0, -this.velocity.y));
    } else {
      this.diveActive = dive;
    }
  }

  private steerInAir(
    dt: number,
    amount: number,
    dive: boolean,
    gripHeld: boolean,
    power: boolean,
  ): void {
    if (amount < 0.04) return;
    const a = PLAYER_TUNING.air;
    let speed = flatLengthVec3(this.velocity);

    // Lean into a long fall: trade vertical speed for forward speed while conserving kinetic energy
    if (
      !dive &&
      !this.anchorActive &&
      this.velocity.y < a.fallLeanMinVy &&
      this.clearance > a.fallLeanMinClearance &&
      this.drop > a.fallLeanMinDrop &&
      speed > 3 &&
      dotVec3(this.velocity, this.heading) > speed * 0.9
    ) {
      const targetSpeed = gripHeld ? 26 : 21;
      const drive = clamp(targetSpeed - speed, 0, dt * a.fallLeanAccel * amount);
      this.velocity.x += (drive * this.velocity.x) / speed;
      this.velocity.z += (drive * this.velocity.z) / speed;
      this.velocity.y = -Math.sqrt(
        Math.max(0, this.velocity.y * this.velocity.y - drive * (2 * speed + drive)),
      );
      speed += drive;
    }

    const dot = this.velocity.x * this.heading.x + this.velocity.z * this.heading.z;

    if (this.anchorActive) {
      if (this.isSwingReturning()) return;
      if (speed > 2) {
        const angle = Math.atan2(
          this.heading.x * this.velocity.z - this.heading.z * this.velocity.x,
          dot,
        );
        const cap =
          1.05 + 0.75 * this.tension + 1.4 * smoothstep(-dot / speed, 0, 0.6);
        const turn = clamp(angle * 6, -cap, cap) * amount * dt;
        const c = Math.cos(turn);
        const s = Math.sin(turn);
        const vx = this.velocity.x;
        const vz = this.velocity.z;
        this.velocity.x = vx * c + vz * s;
        this.velocity.z = vz * c - vx * s;

        const minSwingSpeed = power ? 28 : 22;
        if (speed < minSwingSpeed) {
          const drive = Math.min(minSwingSpeed - speed, dt * 14 * amount);
          this.velocity.x += (drive * this.velocity.x) / speed;
          this.velocity.z += (drive * this.velocity.z) / speed;
        }
        return;
      }

      setVec3(
        this.delta,
        this.heading.x * Math.max(22, speed) - this.velocity.x,
        0,
        this.heading.z * Math.max(22, speed) - this.velocity.z,
      );
      clampLengthVec3(this.delta, dt * amount * (dot <= 0 ? 112 : 32));
      this.velocity.x += this.delta.x;
      this.velocity.z += this.delta.z;
      return;
    }

    // Free flight: hops steer directly; fast flight bends laterally without braking
    const carry = smoothstep(speed, a.hopSpeed, a.carrySpeed);
    if (carry > 0 && speed > 0.5) {
      const angle = Math.atan2(
        this.heading.x * this.velocity.z - this.heading.z * this.velocity.x,
        dot,
      );
      const rate = Math.min(a.maxTurnRate, a.leanAccel / speed) * amount * carry * dt;
      const turn = clamp(angle, -rate, rate);
      const c = Math.cos(turn);
      const s = Math.sin(turn);
      const vx = this.velocity.x;
      const vz = this.velocity.z;
      this.velocity.x = vx * c + vz * s;
      this.velocity.z = vz * c - vx * s;
    }

    const glidePace = gripHeld ? a.gripCruiseSpeed : dive ? a.diveCruiseSpeed : a.cruiseSpeed;
    if (carry < 1) {
      const target = Math.max(glidePace, speed);
      setVec3(
        this.delta,
        this.heading.x * target - this.velocity.x,
        0,
        this.heading.z * target - this.velocity.z,
      );
      const rate = gripHeld && dot <= 0 ? 112 : dot < 0 || gripHeld ? 32 : 19;
      clampLengthVec3(this.delta, dt * amount * (1 - carry) * rate);
      this.velocity.x += this.delta.x;
      this.velocity.z += this.delta.z;
    }

    if (carry > 0 && dot > 0.7 * speed && speed < glidePace) {
      const drive = Math.min(glidePace - speed, dt * 19 * amount * carry);
      this.velocity.x += (drive * this.velocity.x) / speed;
      this.velocity.z += (drive * this.velocity.z) / speed;
    }
  }

  private tryAttachSwing(dt: number, courseDir: Vec3, viewPitch: number): boolean {
    const s = PLAYER_TUNING.swing;
    this.attachDelay -= dt;
    if (
      this.attachDelay > 0 &&
      lengthSqVec3(this.coastDrift) > 0 &&
      dotVec3(this.coastDrift, courseDir) < 0.72
    ) {
      this.attachDelay = 0;
    }
    if (this.attachDelay > 0) return false;

    setVec3(this.coastDrift, 0, 0, 0);
    setVec3(
      this.handOrigin,
      this.position.x,
      this.position.y + PLAYER_TUNING.body.handHeight,
      this.position.z,
    );

    const pitch = clamp(viewPitch, s.minAnchorPitch, s.maxAnchorPitch);
    const cosP = Math.cos(pitch);
    setVec3(this.aimDir, courseDir.x * cosP, -Math.sin(pitch), courseDir.z * cosP);
    normalizeVec3(this.aimDir);

    const found = this.physics.findSwingAnchorInto(
      this.handOrigin,
      this.aimDir,
      s.maxAnchorDistance,
      this.anchorCandidate,
    );
    if (!found) {
      this.attachDelay = s.missRetryDelay;
      return false;
    }

    // Reject anchors that are too close or behind/below the hand
    subVec3(this.ropeAxis, this.anchorCandidate.point, this.handOrigin);
    const dist = lengthVec3(this.ropeAxis);
    if (dist < s.minDetachDistance || this.ropeAxis.y < 1.2) {
      this.attachDelay = s.missRetryDelay;
      return false;
    }

    this.cancelReleaseFollow();
    this.swingBack = false;
    this.overTopSlack = false;
    this.overTopLooseTime = 0;
    copyVec3(this.swingCourse, courseDir);
    copyVec3(this.anchorPoint, this.anchorCandidate.point);
    this.anchorActive = true;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
    this.ropeLength = dist;
    const crossY = this.ropeAxis.x * this.swingCourse.z - this.ropeAxis.z * this.swingCourse.x;
    this.hand = crossY > 0 ? 1 : crossY < 0 ? -1 : this.nextHand;
    this.slack = 0;

    // Record high-speed dive catch for dive-to-speed energy conversion
    const speed = lengthVec3(this.velocity);
    this.fastCatch = smoothstep(speed, s.fastCatchMinSpeed, s.fastCatchMaxSpeed);
    if (
      this.velocity.y < s.fastCatchMinVy &&
      this.fastCatch > 0 &&
      this.catchAge > s.fastCatchCooldown
    ) {
      this.catchSpeed = speed;
      this.catchAge = 0;
    }

    return true;
  }

  private stepSwingPendulum(
    dt: number,
    steer: number,
    powered: boolean,
    viewPitch: number,
  ): boolean {
    const s = PLAYER_TUNING.swing;
    setVec3(
      this.handOrigin,
      this.position.x,
      this.position.y + PLAYER_TUNING.body.handHeight,
      this.position.z,
    );
    subVec3(this.ropeAxis, this.anchorPoint, this.handOrigin);
    const dist = lengthVec3(this.ropeAxis);
    if (dist < s.minDetachDistance) {
      return false;
    }

    // Over-the-top slack pendulum when the body rises level with or above the anchor
    if (this.ropeAxis.y < 0.95) {
      return this.stepOverTopPendulum(dt, dist);
    }

    this.overTopSlack = false;
    this.slack = 0;

    const ahead = dotVec3(this.ropeAxis, this.swingCourse);
    const across = flatLengthVec3(this.velocity);

    if (!this.swingBack && this.age > 0.35 && dotVec3(this.velocity, this.swingCourse) < 0) {
      this.swingBack = true;
    }
    const help = this.swingBack ? 0 : 1 - smoothstep(-ahead / dist, 0.38, 0.7);
    scaleVec3(this.ropeAxis, 1 / dist);

    // Preload tension when catching late near the ground
    const timeToGround = this.clearance / Math.max(1, -this.velocity.y);
    const urgency = this.fastCatch * (1 - smoothstep(timeToGround, 0.08, 0.34));
    const taut = smoothstep(
      this.age + 0.055 * urgency,
      0.066 - 0.056 * this.fastCatch,
      0.18 - 0.092 * this.fastCatch,
    );

    // Tangent pump along the swing plane
    copyVec3(this.tangent, this.swingCourse);
    lerpVec3(this.tangent, this.heading, steer);
    addScaledVec3(this.tangent, this.ropeAxis, -dotVec3(this.tangent, this.ropeAxis));
    scaleVec3(this.tangent, 1 / Math.max(0.48, lengthVec3(this.tangent)));
    if (this.tangent.y < 0) {
      this.tangent.y *= 0.3;
    }

    const pumpPower =
      (powered ? 5 : 3.4) + 15 * (1 - smoothstep(across, 13, powered ? 38 : 34));
    if (this.swingBack) {
      const along = dotVec3(this.velocity, this.tangent);
      addScaledVec3(
        this.velocity,
        this.tangent,
        Math.sign(along) * 2.4 * smoothstep(Math.abs(along), 1, 6) * taut * dt,
      );
    } else {
      addScaledVec3(this.velocity, this.tangent, pumpPower * help * taut * dt);
    }

    // Keep daylight beneath the boots by auto-reeling near streets/rooftops
    const lead = s.lowGroundLeadTime;
    const floorAheadY = this.probeFloorY(
      this.position.x + lead * this.velocity.x,
      this.position.y + 10,
      this.position.z + lead * this.velocity.z,
      30,
    );
    const floorNearY = this.probeFloorY(
      this.position.x,
      this.position.y + 1,
      this.position.z,
      20,
    );
    const surfaceY = Math.max(floorAheadY, floorNearY);
    const low = clamp(
      (surfaceY + s.lowGroundMargin - this.position.y - this.velocity.y * lead) / 5,
      0,
      1,
    );

    const lift = smoothstep(this.ropeAxis.y, 0.08, 0.58);
    const radial = dotVec3(this.velocity, this.ropeAxis);

    // Round a level approach smoothly onto the arc
    const speed = lengthVec3(this.velocity);
    const side = Math.sqrt(Math.max(0, speed * speed - radial * radial));
    const down = smoothstep(side, 0.42 * speed, 0.7 * speed) * (1 - low) * (1 - this.fastCatch);
    if (radial > 0 && speed > 6 && down > 0 && this.velocity.y < 0.25 * speed && ahead > 0) {
      const k = (1 - Math.exp(-dt * 9)) * down * taut;
      addScaledVec3(this.velocity, this.ropeAxis, -radial * k);
      const newLen = lengthVec3(this.velocity);
      if (newLen > 1) {
        scaleVec3(this.velocity, speed / newLen);
      }
    }

    // Heavier into the drop, lighter climbing out of it
    const heavy =
      this.velocity.y < 0
        ? s.downwardHeavyBase + s.downwardHeavyFlowBonus * this.flow
        : -s.upwardLightFactor * smoothstep(this.velocity.y, 0, 9);
    this.velocity.y -= PLAYER_TUNING.gravity.base * heavy * help * taut * dt * (1 - low);

    const drive = (powered ? 3.4 : 1.8) + Math.max(0, -viewPitch) * 13;
    const takeUp = drive + (31 - drive) * low;
    const reel = takeUp * lift * smoothstep(ahead, -12, 5) * taut;
    this.ropeLength = Math.max(
      s.minRopeLength,
      dist - 0.75,
      Math.min(this.ropeLength, dist) - reel * dt,
    );

    // One-way sphere constraint: compute radial tension impulse and absorbed work
    const radial2 = dotVec3(this.velocity, this.ropeAxis);
    const side2 = Math.max(0, lengthSqVec3(this.velocity) - radial2 * radial2);
    const radius = Math.sqrt(Math.max(0, this.ropeLength * this.ropeLength - side2 * dt * dt));
    const baseCap = Math.min(powered ? 175 : 150, 84 + side2 / dist);
    const reserve =
      this.velocity.y < 0
        ? Math.min(1400, (this.velocity.y * this.velocity.y) / Math.max(4, this.clearance - 7))
        : 0;
    const cap = baseCap + this.fastCatch * (Math.max(260 + side2 / dist, reserve) - baseCap);
    const load = clamp((dist - radius) / dt - radial2, 0, dt * cap) * taut;
    const work = -load * (2 * radial2 + load);
    addScaledVec3(this.velocity, this.ropeAxis, load);

    // Dive-to-speed conversion: feed kinetic energy absorbed by a stretched line
    // back into the swing tangent plane (when clear ahead)
    if (this.fastCatch > 0 && work > 0 && this.velocity.y < 0) {
      copyVec3(this.tangent, this.swingCourse);
      lerpVec3(this.tangent, this.heading, steer);
      addScaledVec3(this.tangent, this.ropeAxis, -dotVec3(this.tangent, this.ropeAxis));
      normalizeVec3(this.tangent);
      const along = dotVec3(this.velocity, this.tangent);
      const pump =
        Math.sqrt(along * along + work * this.fastCatch * s.diveCatchEnergyReturn) -
        Math.abs(along);
      const probeDist = clamp(lengthVec3(this.velocity) * 0.16, 5, 14);
      setVec3(this.rayOrigin, this.position.x, this.position.y + 1.0, this.position.z);
      if (!this.physics.raycastInto(this.rayOrigin, this.tangent, probeDist, this.auxRayHit)) {
        addScaledVec3(this.velocity, this.tangent, Math.min(pump, dt * (340 + 450 * urgency)));
      }
    }

    // Cancel unwanted off-axis pull in the tangent plane while steering
    if (steer > 0.05) {
      const lateral =
        this.heading.x * this.velocity.z - this.heading.z * this.velocity.x;
      const limit = Math.max(0, dotVec3(this.velocity, this.heading)) * 0.05 + 0.35;
      if (Math.abs(lateral) > limit) {
        setVec3(this.tangent, -this.heading.z, 0, this.heading.x);
        addScaledVec3(this.tangent, this.ropeAxis, -dotVec3(this.tangent, this.ropeAxis));
        const correction =
          (clamp(lateral, -limit, limit) - lateral) /
          Math.max(0.06, lengthSqVec3(this.tangent));
        const held = smoothstep(
          dotVec3(this.velocity, this.heading) / Math.max(1, flatLengthVec3(this.velocity)),
          0.72,
          0.96,
        );
        const maxTurn = (38 + 112 * held + this.fastCatch * 230) * dt;
        addScaledVec3(this.velocity, this.tangent, clamp(correction, -maxTurn, maxTurn) * steer);
      }
    }

    const rawTension = clamp((load / dt + reel) * s.tensionScale, 0, 1);
    this.tension += (rawTension - this.tension) * (1 - Math.exp(-dt * s.tensionSmoothRate));
    this.peakTension = Math.max(this.tension, this.peakTension - dt * s.peakTensionDecay);
    return true;
  }

  private stepOverTopPendulum(dt: number, dist: number): boolean {
    const s = PLAYER_TUNING.swing;
    if (!this.overTopSlack) {
      this.overTopSlack = true;
      this.overTopLooseTime = 0;
    }
    this.overTopLooseTime += dt;
    scaleVec3(this.ropeAxis, 1 / dist);
    const radial = dotVec3(this.velocity, this.ropeAxis);
    if (
      this.overTopLooseTime > s.overTopLooseTime ||
      (-this.ropeAxis.y * dist > Math.max(s.overTopMinHeight, s.overTopLengthRatio * this.ropeLength) &&
        this.velocity.y > 0 &&
        radial < 0)
    ) {
      return false;
    }

    const side = Math.max(0, lengthSqVec3(this.velocity) - radial * radial);
    const radius = Math.sqrt(Math.max(0, this.ropeLength * this.ropeLength - side * dt * dt));
    const cap = Math.min(150, 84 + side / dist);
    const load = clamp((dist - radius) / dt - radial, 0, dt * cap);
    addScaledVec3(this.velocity, this.ropeAxis, load);
    this.slack = Math.max(0, this.ropeLength - dist);
    const rawTension = clamp((load / dt) * s.tensionScale, 0, 1);
    this.tension += (rawTension - this.tension) * (1 - Math.exp(-dt * s.tensionSmoothRate));
    this.peakTension = Math.max(this.tension, this.peakTension - dt * s.peakTensionDecay);
    return true;
  }

  private launchFromSwing(manual: boolean): void {
    const s = PLAYER_TUNING.swing;
    const speed = lengthVec3(this.velocity);
    const across = flatLengthVec3(this.velocity);
    const angle = Math.atan2(this.velocity.y, across);
    const loaded =
      smoothstep(this.age, 0.102, 0.285) *
      smoothstep(Math.max(this.tension, this.peakTension), 0.08, 0.54) *
      smoothstep(speed, 13, 31) *
      smoothstep(across, 8, 19);
    const weight = loaded * smoothstep(angle, -0.22, 0.195);
    const timing =
      smoothstep(angle, 0.02, manual ? 0.2 : 0.34) * (1 - 0.45 * smoothstep(angle, 0.8, 1.2));
    const quality = loaded * timing * (manual ? 1 : 0.55);
    const rush = smoothstep(speed, 57, 97);
    const limit = manual ? 0.99 - 0.246 * rush : 0.82 - 0.24 * rush;
    const power = manual ? 1 : smoothstep(speed, 24, 40);
    const late = manual ? smoothstep(angle, 0.16, 0.42) : 0;
    const pull =
      power *
      weight *
      clamp(
        (limit - angle) * 0.8,
        0,
        (manual ? 0.04 + 0.29 * late : 0.09 + 0.135 * rush) + 0.028 * rush,
      );
    const kick =
      quality *
      (manual
        ? (s.upswingLaunchBoostBase + s.upswingLaunchBoostSpeedScale * Math.min(speed, 60)) *
          (1 - 0.6 * late)
        : s.autoReleaseBoostBase + s.autoReleaseBoostSpeedScale * Math.min(speed, 60)) *
      (1 - rush);

    const paced = manual && pull > 0 && across >= 3;
    if (!paced && kick > 0 && speed > 1) {
      scaleVec3(this.velocity, 1 + kick / speed);
    }

    const rise = (speed + kick) * Math.sin(angle + pull);
    const ridden = this.age;

    const wait = manual
      ? 0
      : this.age < 0.22 || dotVec3(this.swingCourse, this.heading) < 0.4
        ? 0.12
        : clamp((rise + 8) / PLAYER_TUNING.gravity.base, 0.22, 1.2 + 0.19 * smoothstep(speed, 55, 90));
    if (!manual && wait > 0.12) {
      copyVec3(this.coastDrift, this.heading);
    }

    this.releaseRope(wait);
    if (weight > 0) {
      this.releaseRise = Math.max(0, rise);
    }

    if (ridden > 0.3 || loaded > 0) {
      this.releaseQuality = quality;
      this.releaseAge = 0;
      const gain = (quality - 0.42) * 0.46;
      this.flow =
        gain > 0
          ? Math.max(this.flow, Math.min(manual ? 1 : 0.35, this.flow + gain))
          : Math.max(0, this.flow + gain);
    }

    this.releaseTurn = pull;
    this.releaseBoost = paced ? Math.max(0, kick) : 0;
    this.releaseSpan = s.followBaseSpan + s.followRushSpanBonus * rush;
    this.releaseElapsed = 0;
  }

  private stepReleaseFollow(dt: number): number {
    if (this.releaseTurn === 0) return 0;
    const a = 1 - this.releaseElapsed / this.releaseSpan;
    this.releaseElapsed = Math.min(this.releaseSpan, this.releaseElapsed + dt);
    const b = 1 - this.releaseElapsed / this.releaseSpan;
    const share = (a * a - b * b) * 1.5 - 0.5 * (a * a * a - b * b * b);
    const angle = this.releaseTurn * share;
    const speed = lengthVec3(this.velocity);

    let paidHorizontal = 0;
    if (this.releaseBoost > 0 && speed > 1) {
      paidHorizontal = (this.releaseBoost * share * flatLengthVec3(this.velocity)) / speed;
      scaleVec3(this.velocity, 1 + (this.releaseBoost * share) / speed);
    }
    if (this.releaseElapsed >= this.releaseSpan) {
      this.releaseTurn = 0;
      this.releaseBoost = 0;
    }

    const across = flatLengthVec3(this.velocity);
    if (across < 3) {
      this.releaseTurn = 0;
      this.releaseBoost = 0;
      return paidHorizontal;
    }

    const c = Math.cos(angle);
    const s = Math.sin(angle);
    const scale = Math.max(0, c - (s * this.velocity.y) / across);
    this.velocity.x *= scale;
    this.velocity.y = this.velocity.y * c + across * s;
    this.velocity.z *= scale;
    return paidHorizontal;
  }

  private cancelReleaseFollow(): void {
    this.releaseTurn = 0;
    this.releaseBoost = 0;
    this.releaseRise = 0;
  }

  private releaseRope(wait: number): void {
    this.cancelReleaseFollow();
    if (this.anchorActive) {
      copyVec3(this.lastAnchorPoint, this.anchorPoint);
      this.hasLastAnchor = true;
      this.nextHand = this.hand === 1 ? -1 : 1;
    }
    if (wait <= 0.31) {
      setVec3(this.coastDrift, 0, 0, 0);
    }
    this.attachDelay = wait;
    this.anchorActive = false;
    this.hand = 0;
    this.ropeLength = 0;
    this.tension = 0;
    this.peakTension = 0;
    this.slack = 0;
    this.fastCatch = 0;
    this.overTopSlack = false;
  }

  private isSwingReturning(): boolean {
    return (
      this.anchorActive &&
      this.velocity.x * this.swingCourse.x + this.velocity.z * this.swingCourse.z < 0 &&
      dotVec3(this.heading, this.swingCourse) > 0
    );
  }

  private isRopeVisible(): boolean {
    setVec3(
      this.handOrigin,
      this.position.x,
      this.position.y + PLAYER_TUNING.body.handHeight,
      this.position.z,
    );
    subVec3(this.rayDir, this.anchorPoint, this.handOrigin);
    const dist = lengthVec3(this.rayDir);
    if (dist < 1.0) return true;
    scaleVec3(this.rayDir, 1 / dist);
    // Stop short of the anchor face itself so the attached wall does not cut its own line
    const hit = this.physics.raycastInto(this.handOrigin, this.rayDir, dist - 0.65, this.auxRayHit);
    return !hit;
  }

  private tryStartWallRun(carrySpeed: number, fromGround: boolean): boolean {
    const w = PLAYER_TUNING.wallRun;
    if (!this.wallContact.hit || this.wallContact.surfaceTag !== 'building') return false;
    if (carrySpeed > w.maxEntrySpeed || this.velocity.y < -25) return false;

    const nx = this.wallContact.normal.x;
    const nz = this.wallContact.normal.z;
    const horizNormalLen = Math.hypot(nx, nz);
    if (horizNormalLen < 0.85) return false;
    const unx = nx / horizNormalLen;
    const unz = nz / horizNormalLen;

    // Require leaving the previously run wall before re-attaching to the same normal
    if (
      this.hasSpentWall &&
      unx * this.spentWallNormal.x + unz * this.spentWallNormal.z > 0.92
    ) {
      return false;
    }

    const paceAlongWall = this.velocity.z * unx - this.velocity.x * unz;
    if (Math.abs(paceAlongWall) < w.minEntrySpeed) return false;
    const sign = Math.sign(paceAlongWall);

    const still = lengthSqVec3(this.intent) < 0.0025;
    const press = still ? 0 : -(this.heading.x * unx + this.heading.z * unz);
    if (press > 0.77 || press < (fromGround ? 0.2 : -0.1)) return false;
    if (!still && (this.heading.z * unx - this.heading.x * unz) * sign < -0.1) return false;

    // Verify wall continues a couple of strides ahead
    const alongX = -unz * sign;
    const alongZ = unx * sign;
    const lead = Math.max(2.5, 0.3 * Math.abs(paceAlongWall));
    setVec3(
      this.rayOrigin,
      this.position.x + alongX * lead,
      this.position.y + 1.0,
      this.position.z + alongZ * lead,
    );
    setVec3(this.rayDir, -unx, 0, -unz);
    if (
      !this.physics.raycastInto(
        this.rayOrigin,
        this.rayDir,
        w.wallReach + PLAYER_TUNING.body.radius + 0.4,
        this.auxRayHit,
      )
    ) {
      return false;
    }

    this.wallRunActive = true;
    this.grounded = false;
    this.grace = 0;
    this.hasSpentWall = false;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
    setVec3(this.wallRunNormal, unx, 0, unz);
    setVec3(this.wallRunAlong, alongX, 0, alongZ);
    this.wallRunSpeed = clamp(
      Math.max(Math.abs(paceAlongWall), 0.85 * carrySpeed),
      w.minSustainedSpeed,
      w.maxEntrySpeed,
    );
    this.wallRunAge = 0;
    this.wallRunIdle = 0;
    this.wallRunBack = 0;
    this.wallRunSteered = !still;

    setVec3(
      this.velocity,
      this.wallRunAlong.x * this.wallRunSpeed,
      fromGround ? 0 : clamp(this.velocity.y, -2 * w.maxSinkSpeed, 9),
      this.wallRunAlong.z * this.wallRunSpeed,
    );
    this.setMode('wallrun');
    this.setMove('wallrun');
    return true;
  }

  private stepWallRun(dt: number, input: InputSnapshot, grip: boolean): void {
    const w = PLAYER_TUNING.wallRun;
    const still = lengthSqVec3(this.intent) < 0.0025;
    const press = still ? 0 : -dotVec3(this.heading, this.wallRunNormal);
    if (!still) this.wallRunSteered = true;
    this.wallRunIdle = still && this.wallRunSteered ? this.wallRunIdle + dt : 0;
    this.wallRunBack =
      !still && dotVec3(this.heading, this.wallRunAlong) < -0.6 ? this.wallRunBack + dt : 0;

    let exitHow: 'kick' | 'hop' | 'away' | null = null;
    if (this.jumpBuffer > 0) {
      exitHow = 'kick';
    } else if (grip || input.dive) {
      exitHow = 'away';
    } else if (press < -0.3 || this.wallRunBack > 0.15) {
      exitHow = 'away';
    } else if (this.wallRunIdle > 0.15) {
      exitHow = 'hop';
    }

    if (exitHow === null) {
      this.wallRunAge += dt;
      this.wallRunSpeed = Math.max(
        w.minSustainedSpeed,
        this.wallRunSpeed - (1 + 0.05 * this.wallRunSpeed) * dt,
      );

      // Ease down slowly toward streetClearance above whatever floor is below
      const floorY = this.probeFloorY(
        this.position.x,
        this.position.y + 0.2,
        this.position.z,
        w.streetClearance + 1.5,
      );
      const room =
        floorY > PLAYER_TUNING.body.worldFloorFallbackY + 0.1
          ? this.position.y - floorY - w.streetClearance
          : Infinity;
      const minVy =
        room < 0 ? Math.min(2.2, -4 * room) : -Math.min(w.maxSinkSpeed, 4 * room);
      this.velocity.y = Math.max(minVy, this.velocity.y - 0.15 * PLAYER_TUNING.gravity.base * dt);
      this.velocity.x = this.wallRunAlong.x * this.wallRunSpeed - this.wallRunNormal.x;
      this.velocity.z = this.wallRunAlong.z * this.wallRunSpeed - this.wallRunNormal.z;

      this.moveAndCollide(dt, false);

      const remainingSpeed =
        this.velocity.x * this.wallRunAlong.x + this.velocity.z * this.wallRunAlong.z;
      this.velocity.x = this.wallRunAlong.x * remainingSpeed;
      this.velocity.z = this.wallRunAlong.z * remainingSpeed;

      if (this.grounded) {
        this.leaveWallRun('none');
        this.handleLanding(Math.max(0, -this.velocity.y));
        return;
      }

      if (this.wallRunAge > w.maxDuration) {
        exitHow = 'hop';
      } else {
        // Check wall continuity beside the player
        setVec3(this.rayOrigin, this.position.x, this.position.y + 1.0, this.position.z);
        setVec3(this.rayDir, -this.wallRunNormal.x, 0, -this.wallRunNormal.z);
        const stillOnWall =
          remainingSpeed >= 0.6 * this.wallRunSpeed &&
          this.physics.raycastInto(
            this.rayOrigin,
            this.rayDir,
            w.wallReach + PLAYER_TUNING.body.radius + 0.25,
            this.auxRayHit,
          );
        if (!stillOnWall) {
          this.leaveWallRun('none');
          this.wallRunCooldown = 0.2;
          this.setMode('air');
          return;
        }
        return;
      }
    }

    this.leaveWallRun(exitHow);
    this.wallRunCooldown = w.reattachCooldown;
    if (exitHow === 'away') {
      this.setMode('air');
      return;
    }

    this.jumpBuffer = 0;
    this.takeOff(this.velocity.y);
    this.shoveTimer = exitHow === 'kick' ? w.kickShoveDuration : w.hopShoveDuration;
  }

  private leaveWallRun(how: 'kick' | 'hop' | 'away' | 'none'): void {
    if (!this.wallRunActive) return;
    const w = PLAYER_TUNING.wallRun;
    if (how === 'kick' || how === 'hop') {
      const full = how === 'kick';
      setVec3(
        this.velocity,
        this.wallRunAlong.x * this.wallRunSpeed +
          this.wallRunNormal.x * (full ? w.kickOutSpeed : w.hopOutSpeed),
        clamp(this.velocity.y, 0, full ? 4 : 2) + (full ? w.kickUpBoost : w.hopUpBoost),
        this.wallRunAlong.z * this.wallRunSpeed +
          this.wallRunNormal.z * (full ? w.kickOutSpeed : w.hopOutSpeed),
      );
    } else if (how === 'away') {
      addScaledVec3(this.velocity, this.wallRunNormal, w.awayOutSpeed);
    }
    copyVec3(this.spentWallNormal, this.wallRunNormal);
    this.hasSpentWall = true;
    this.wallRunActive = false;
  }

  private clearWallRun(): void {
    this.wallRunActive = false;
    this.wallRunSpeed = 0;
    this.wallRunAge = 0;
    this.wallRunIdle = 0;
    this.wallRunBack = 0;
    this.wallRunSteered = false;
  }

  private tryStartWallClimb(fromGround: boolean): boolean {
    const wc = PLAYER_TUNING.wallClimb;
    if (!this.wallContact.hit) return false;
    if (this.wallContact.surfaceTag !== 'building' && this.wallContact.surfaceTag !== 'bridge') {
      return false;
    }
    if (this.wallClimbCooldown > 0) return false;

    const nx = this.wallContact.normal.x;
    const nz = this.wallContact.normal.z;
    const horizNormalLen = Math.hypot(nx, nz);
    if (horizNormalLen < 0.85) return false;
    const unx = nx / horizNormalLen;
    const unz = nz / horizNormalLen;

    const press = -(this.heading.x * unx + this.heading.z * unz);
    const minPress = fromGround ? wc.enterPressGround : wc.enterPressAir;
    if (press < minPress || lengthSqVec3(this.intent) <= 0.04) {
      return false;
    }

    // Confirm solid vertical wall at chest height
    setVec3(this.rayOrigin, this.position.x, this.position.y + 1.0, this.position.z);
    setVec3(this.rayDir, -unx, 0, -unz);
    if (
      !this.physics.raycastInto(
        this.rayOrigin,
        this.rayDir,
        wc.wallReach + PLAYER_TUNING.body.radius,
        this.auxRayHit,
      )
    ) {
      return false;
    }

    this.wallClimbActive = true;
    this.grounded = false;
    this.grace = 0;
    this.diveActive = false;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
    setVec3(this.wallClimbNormal, unx, 0, unz);
    setVec3(this.velocity, 0, 0, 0);
    this.yaw = Math.atan2(-unx, -unz);
    this.position.x = this.auxRayHit.point.x + unx * wc.standoff;
    this.position.z = this.auxRayHit.point.z + unz * wc.standoff;
    this.setMode('wallclimb');
    this.setMove('wallclimb');
    return true;
  }

  private stepWallClimb(dt: number, input: InputSnapshot, grip: boolean): void {
    const wc = PLAYER_TUNING.wallClimb;
    const unx = this.wallClimbNormal.x;
    const unz = this.wallClimbNormal.z;
    // Player's right vector when facing into the wall (-wallNormal)
    const rightX = -unz;
    const rightZ = unx;

    // Jump off wall
    if (this.jumpBuffer > 0) {
      setVec3(
        this.velocity,
        unx * wc.kickOutSpeed + rightX * (input.moveX * 4),
        wc.kickUpBoost,
        unz * wc.kickOutSpeed + rightZ * (input.moveX * 4),
      );
      copyVec3(this.wallRunNormal, this.wallClimbNormal);
      this.clearWallClimb();
      this.wallClimbCooldown = wc.reattachCooldown;
      this.shoveTimer = wc.kickShoveDuration;
      this.takeOff(this.velocity.y);
      return;
    }

    // Detach on grip (E) or dive (Q)
    if (grip || input.dive) {
      setVec3(this.velocity, unx * wc.detachOutSpeed, 0, unz * wc.detachOutSpeed);
      this.clearWallClimb();
      this.wallClimbCooldown = wc.reattachCooldown;
      this.setMode('air');
      return;
    }

    const upSpeed = input.moveY * (input.run ? wc.sprintClimbSpeed : wc.climbSpeed);
    const latSpeed = input.moveX * wc.strafeSpeed;
    setVec3(this.velocity, rightX * latSpeed, upSpeed, rightZ * latSpeed);

    this.position.x += this.velocity.x * dt;
    this.position.y += this.velocity.y * dt;
    this.position.z += this.velocity.z * dt;

    // Climbing down onto ground
    if (upSpeed < -0.1) {
      const floorY = this.probeFloorY(this.position.x, this.position.y + 0.35, this.position.z, 0.55);
      if (floorY >= this.position.y - 0.05) {
        this.position.y = floorY;
        this.clearWallClimb();
        this.wallClimbCooldown = 0.2;
        this.grounded = true;
        this.velocity.y = 0;
        this.setMode('ground');
        return;
      }
    }

    // Probe wall continuity at chest height
    setVec3(this.rayOrigin, this.position.x, this.position.y + 1.0, this.position.z);
    setVec3(this.rayDir, -unx, 0, -unz);
    const hasWall = this.physics.raycastInto(
      this.rayOrigin,
      this.rayDir,
      wc.wallReach + PLAYER_TUNING.body.radius,
      this.auxRayHit,
    );

    if (hasWall) {
      const hLen = Math.hypot(this.auxRayHit.normal.x, this.auxRayHit.normal.z);
      if (hLen >= 0.85) {
        const nnx = this.auxRayHit.normal.x / hLen;
        const nnz = this.auxRayHit.normal.z / hLen;
        this.wallClimbNormal.x = nnx;
        this.wallClimbNormal.z = nnz;
        this.position.x = this.auxRayHit.point.x + nnx * wc.standoff;
        this.position.z = this.auxRayHit.point.z + nnz * wc.standoff;
      }
      return;
    }

    // Reached top edge while climbing up -> mantle onto rooftop if present
    if (input.moveY > 0.1) {
      const mantleDist = PLAYER_TUNING.body.radius + wc.mantleForwardOffset;
      const mx = this.position.x - unx * mantleDist;
      const mz = this.position.z - unz * mantleDist;
      const roofY = this.probeFloorY(
        mx,
        this.position.y + wc.mantleProbeHeight,
        mz,
        wc.mantleMaxDrop,
      );
      if (roofY > PLAYER_TUNING.body.worldFloorFallbackY + 0.1) {
        this.position.x = mx;
        this.position.z = mz;
        this.position.y = roofY + 0.05;
        setVec3(this.velocity, -unx * 4, 2.5, -unz * 4);
        this.clearWallClimb();
        this.wallClimbCooldown = 0.25;
        this.setMode('air');
        return;
      }
    }

    // Slid off side edge of wall
    setVec3(this.velocity, unx * 1.5, 0, unz * 1.5);
    this.clearWallClimb();
    this.wallClimbCooldown = 0.25;
    this.setMode('air');
  }

  private clearWallClimb(): void {
    this.wallClimbActive = false;
  }

  private updateZipTarget(viewYaw: number, viewPitch: number): void {
    const zt = PLAYER_TUNING.zip;
    this.hasZipTarget = false;
    this.zipPointLaunchReady = false;

    setVec3(
      this.rayOrigin,
      this.position.x,
      this.position.y + PLAYER_TUNING.body.handHeight,
      this.position.z,
    );

    // Camera pitch is positive looking down. Airborne aim follows the view so a roof below can be
    // picked; on the ground it stays mirrored, so a level camera still reaches rooftops.
    const aimPitch = this.grounded ? viewPitch : -viewPitch;
    let bestScore = Infinity;
    for (let i = 0; i < ZIP_FAN_OFFSETS.length; i += 1) {
      const pair = ZIP_FAN_OFFSETS[i]!;
      const yaw = viewYaw + pair[0];
      const pitch = clamp(aimPitch + pair[1], -1.1, 1.1);
      const cp = Math.cos(pitch);
      setVec3(this.rayDir, -Math.sin(yaw) * cp, Math.sin(pitch), -Math.cos(yaw) * cp);

      if (!this.physics.raycastInto(this.rayOrigin, this.rayDir, zt.maxDistance, this.rayHit)) {
        continue;
      }
      if (this.rayHit.distance < zt.minDistance) {
        continue;
      }

      let tx = this.rayHit.point.x;
      let ty = this.rayHit.point.y;
      let tz = this.rayHit.point.z;

      // If hitting a vertical building/bridge face, snap to rooftop ledge above if within 14 m
      if (this.rayHit.normal.y < 0.55) {
        if (this.rayHit.surfaceTag !== 'building' && this.rayHit.surfaceTag !== 'bridge') {
          continue;
        }
        const probeX = tx - this.rayHit.normal.x * 0.6;
        const probeZ = tz - this.rayHit.normal.z * 0.6;
        const roofY = this.probeFloorY(probeX, ty + 14, probeZ, 14.5);
        if (roofY > ty - 1.0 && roofY < ty + 14.0) {
          tx = probeX;
          ty = roofY;
          tz = probeZ;
        } else {
          continue;
        }
      }

      const anglePenalty = (Math.abs(pair[0]) + Math.abs(pair[1])) * 120;
      const score = anglePenalty + this.rayHit.distance * 0.25;
      if (score < bestScore) {
        bestScore = score;
        setVec3(this.zipTargetPos, tx, ty, tz);
        this.hasZipTarget = true;
      }
    }
  }

  private startZip(): void {
    const zt = PLAYER_TUNING.zip;
    this.releaseRope(0);
    this.clearWallRun();
    this.clearWallClimb();
    this.trickActive = false;
    this.trickKind = null;
    this.trickProgress = 0;

    this.grounded = false;
    this.diveActive = false;
    this.grace = 0;
    this.jumpBuffer = 0;
    this.pointLaunchGrace = 0;

    copyVec3(this.zipStartPos, this.position);
    copyVec3(this.zipAnchor, this.zipTargetPos);
    const dist = distanceVec3(this.position, this.zipAnchor);
    this.zipDuration = clamp(dist / zt.pullSpeed, 0.14, zt.maxDuration);
    this.zipAge = 0;
    this.zipActive = true;
    this.zipPointLaunchReady = dist <= zt.pointLaunchWindowDist;
    this.hasZipTarget = false;

    const dx = this.zipAnchor.x - this.position.x;
    const dz = this.zipAnchor.z - this.position.z;
    if (Math.hypot(dx, dz) > 0.2) {
      this.yaw = Math.atan2(dx, dz);
    }
    this.setMode('zip');
    this.setMove(null);
  }

  private stepZip(dt: number, input: InputSnapshot, viewYaw: number): void {
    const zt = PLAYER_TUNING.zip;
    this.zipAge += dt;

    const dx = this.zipAnchor.x - this.position.x;
    const dy = this.zipAnchor.y - this.position.y;
    const dz = this.zipAnchor.z - this.position.z;
    const dist = Math.hypot(dx, dy, dz);
    this.zipPointLaunchReady = dist <= zt.pointLaunchWindowDist;

    if (this.zipPointLaunchReady && (input.jumpDown || this.jumpBuffer > 0)) {
      this.executePointLaunch(viewYaw);
      return;
    }

    if (dist <= zt.arrivalDistance || this.zipAge >= this.zipDuration) {
      this.position.x = this.zipAnchor.x;
      this.position.y = this.zipAnchor.y + 0.08;
      this.position.z = this.zipAnchor.z;
      setVec3(this.velocity, 0, 0, 0);
      this.runSpeed = 0;
      this.grounded = true;
      this.zipActive = false;
      this.zipPointLaunchReady = false;
      this.zipCooldown = zt.cooldown;
      this.pointLaunchGrace = zt.pointLaunchGraceTime;
      this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
      this.setMode('land');
      this.impact = 4;
      return;
    }

    const stepDist = Math.min(dist, zt.pullSpeed * dt);
    const invD = 1 / Math.max(0.0001, dist);
    this.velocity.x = dx * invD * zt.pullSpeed;
    this.velocity.y = dy * invD * zt.pullSpeed + 2.5 * (1 - clamp(this.zipAge / this.zipDuration, 0, 1));
    this.velocity.z = dz * invD * zt.pullSpeed;

    this.position.x += dx * invD * stepDist;
    this.position.y += dy * invD * stepDist + Math.sin(clamp(this.zipAge / this.zipDuration, 0, 1) * Math.PI) * 0.06;
    this.position.z += dz * invD * stepDist;
  }

  private executePointLaunch(viewYaw: number): void {
    const zt = PLAYER_TUNING.zip;
    this.zipActive = false;
    this.zipPointLaunchReady = false;
    this.pointLaunchGrace = 0;
    this.zipCooldown = zt.cooldown;

    const fwdX = -Math.sin(viewYaw);
    const fwdZ = -Math.cos(viewYaw);
    setVec3(
      this.velocity,
      fwdX * zt.pointLaunchForwardSpeed,
      zt.pointLaunchLift,
      fwdZ * zt.pointLaunchForwardSpeed,
    );
    this.yaw = Math.atan2(fwdX, fwdZ);
    this.flow = Math.min(1, this.flow + zt.flowBonus);
    this.releaseQuality = 0.9;
    this.releaseAge = 0;
    this.releaseRise = zt.pointLaunchLift;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
    this.takeOff(zt.pointLaunchLift);
  }

  private stepAirTrick(dt: number, input: InputSnapshot): void {
    const tr = PLAYER_TUNING.trick;
    const canTrick =
      (this.mode === 'air' || this.mode === 'jump') &&
      !this.anchorActive &&
      !this.zipActive &&
      !this.wallRunActive &&
      !this.wallClimbActive;

    if (!canTrick) {
      this.trickActive = false;
      this.trickKind = null;
      this.trickProgress = 0;
      return;
    }

    if (
      input.trickDown &&
      !this.trickActive &&
      this.trickCooldown <= 0 &&
      this.clearance >= tr.minClearance &&
      this.age >= tr.minAirAge
    ) {
      this.trickActive = true;
      this.trickProgress = 0;
      if (this.diveActive) {
        this.trickKind = 'dive_twist';
      } else {
        this.trickKind = TRICK_CYCLE[this.trickCycleIdx % TRICK_CYCLE.length] ?? 'backflip';
        this.trickCycleIdx = (this.trickCycleIdx + 1) % TRICK_CYCLE.length;
      }
      this.velocity.y += tr.hangLiftBonus;
    }

    if (this.trickActive) {
      this.trickProgress += dt / tr.duration;
      if (this.trickProgress >= 1) {
        this.trickCombo = Math.min(tr.maxCombo, this.trickCombo + 1);
        this.flow = Math.min(1, this.flow + tr.flowBonus);
        this.trickActive = false;
        this.trickKind = null;
        this.trickProgress = 0;
        this.trickCooldown = tr.cooldown;
      }
    }
  }

  private checkWaterSkim(): boolean {
    if (this.waterLevelY === null || this.waterCooldown > 0) {
      return false;
    }
    const wt = PLAYER_TUNING.water;
    if (this.position.y > this.waterLevelY) {
      return false;
    }
    if (!this.probeGround(this.position.x, this.position.y + 0.5, this.position.z, 1.2, this.rayHit)) {
      return false;
    }
    if (this.rayHit.surfaceTag !== 'terrain' || this.rayHit.normal.y <= 0.985) {
      return false;
    }

    const hSpeed = flatLengthVec3(this.velocity);
    if (hSpeed >= wt.minSkimSpeed) {
      this.velocity.x *= wt.skimHorizontalKeep;
      this.velocity.z *= wt.skimHorizontalKeep;
      this.velocity.y = clamp(hSpeed * 0.45, wt.skimBounceMinVy, wt.skimBounceMaxVy);
    } else {
      this.velocity.x = this.heading.x * wt.slowRecoverForward;
      this.velocity.z = this.heading.z * wt.slowRecoverForward;
      this.velocity.y = wt.slowRecoverVy;
    }
    this.position.y = Math.max(this.position.y, this.waterLevelY + 0.08);
    this.waterSkimAge = 0;
    this.waterCooldown = wt.cooldown;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
    this.takeOff(this.velocity.y);
    return true;
  }

  private applyWorldBounds(): void {
    const bounds = this.worldBounds;
    if (!bounds) {
      this.boundaryWarning = 0;
      return;
    }
    const bt = PLAYER_TUNING.bounds;
    const minX = bounds.minX + bt.insetMargin;
    const maxX = bounds.maxX - bt.insetMargin;
    const minZ = bounds.minZ + bt.insetMargin;
    const maxZ = bounds.maxZ - bt.insetMargin;
    if (minX >= maxX || minZ >= maxZ) {
      this.boundaryWarning = 0;
      return;
    }

    const distMinX = this.position.x - minX;
    const distMaxX = maxX - this.position.x;
    const distMinZ = this.position.z - minZ;
    const distMaxZ = maxZ - this.position.z;
    const minDist = Math.min(distMinX, distMaxX, distMinZ, distMaxZ);
    this.boundaryWarning = clamp(1 - minDist / bt.warnDistance, 0, 1);

    let pushed = false;
    if (this.position.x < minX) {
      this.position.x = minX;
      if (this.velocity.x < bt.pushBackSpeed) this.velocity.x = bt.pushBackSpeed;
      pushed = true;
    } else if (this.position.x > maxX) {
      this.position.x = maxX;
      if (this.velocity.x > -bt.pushBackSpeed) this.velocity.x = -bt.pushBackSpeed;
      pushed = true;
    }

    if (this.position.z < minZ) {
      this.position.z = minZ;
      if (this.velocity.z < bt.pushBackSpeed) this.velocity.z = bt.pushBackSpeed;
      pushed = true;
    } else if (this.position.z > maxZ) {
      this.position.z = maxZ;
      if (this.velocity.z > -bt.pushBackSpeed) this.velocity.z = -bt.pushBackSpeed;
      pushed = true;
    }

    if (pushed && this.anchorActive) {
      this.releaseRope(0.15);
    }
  }

  private handleLanding(downwardImpact: number): void {
    if (this.blockedOverhead) {
      this.blockedOverhead = false;
      this.recastDelay = 0;
    }
    this.releaseRope(0);
    this.clearWallRun();
    this.clearWallClimb();
    this.trickActive = false;
    this.trickKind = null;
    this.trickProgress = 0;
    this.trickCombo = 0;
    this.airJumpsRemaining = PLAYER_TUNING.jump.maxAirJumps;
    this.shoveTimer = 0;
    this.velocity.y = 0;
    this.setMode('land');
    this.impact = downwardImpact;
    this.runSpeed = flatLengthVec3(this.velocity);
    this.slideSpeed = this.runSpeed;
    this.justLanded = true;
    this.checkWaterSkim();
  }

  /**
   * Integrate position over `dt` and resolve wall, ceiling, and ground contacts
   * strictly through `IPhysicsWorld.raycastInto` (zero allocations).
   */
  private moveAndCollide(dt: number, stayGrounded: boolean): boolean {
    const b = PLAYER_TUNING.body;
    this.wallContact.hit = false;
    this.wallContact.impactSpeed = 0;

    // 1. Horizontal sweep + slide against walls
    const horizDx = this.velocity.x * dt;
    const horizDz = this.velocity.z * dt;
    const horizDist = Math.hypot(horizDx, horizDz);

    if (horizDist > 1e-5) {
      setVec3(this.moveStep, horizDx / horizDist, 0, horizDz / horizDist);
      const probeDist = horizDist + b.radius;

      // Probe at chest height (1.1m) and shin height (0.45m)
      setVec3(this.rayOrigin, this.position.x, this.position.y + 1.1, this.position.z);
      const chestHit = this.physics.raycastInto(
        this.rayOrigin,
        this.moveStep,
        probeDist,
        this.rayHit,
      );

      setVec3(this.rayOrigin, this.position.x, this.position.y + 0.45, this.position.z);
      const shinHit = this.physics.raycastInto(
        this.rayOrigin,
        this.moveStep,
        probeDist,
        this.auxRayHit,
      );

      let chosenHit: MutableRaycastHit | null = null;
      if (chestHit && shinHit) {
        chosenHit = this.rayHit.distance <= this.auxRayHit.distance ? this.rayHit : this.auxRayHit;
      } else if (chestHit) {
        chosenHit = this.rayHit;
      } else if (shinHit) {
        chosenHit = this.auxRayHit;
      }

      if (chosenHit && Math.abs(chosenHit.normal.y) < 0.55) {
        const travel = Math.max(0, chosenHit.distance - b.radius - 0.005);
        this.position.x += this.moveStep.x * travel;
        this.position.z += this.moveStep.z * travel;

        const nx = chosenHit.normal.x;
        const nz = chosenHit.normal.z;
        const nLen = Math.hypot(nx, nz);
        if (nLen > 1e-5) {
          const unx = nx / nLen;
          const unz = nz / nLen;
          const intoWall = -(this.velocity.x * unx + this.velocity.z * unz);
          this.wallContact.hit = true;
          setVec3(this.wallContact.normal, unx, 0, unz);
          this.wallContact.impactSpeed = Math.max(0, intoWall);
          this.wallContact.surfaceTag = chosenHit.surfaceTag;

          if (intoWall > 0) {
            this.velocity.x += unx * intoWall;
            this.velocity.z += unz * intoWall;
          }

          // Slide remaining horizontal fraction along the wall
          const remaining = Math.max(0, horizDist - travel);
          if (remaining > 1e-4) {
            const slideSpeed = flatLengthVec3(this.velocity);
            if (slideSpeed > 1e-4) {
              this.position.x += (this.velocity.x / slideSpeed) * remaining * 0.5;
              this.position.z += (this.velocity.z / slideSpeed) * remaining * 0.5;
            }
          }
        }
      } else {
        this.position.x += horizDx;
        this.position.z += horizDz;
      }
    }

    // 2. Vertical movement + ceiling / ground resolution
    let hitHead = false;
    const vertDy = this.velocity.y * dt;

    if (vertDy > 0) {
      setVec3(this.rayOrigin, this.position.x, this.position.y + b.height * 0.5, this.position.z);
      const maxUp = b.height * 0.5 + vertDy + b.ceilingProbeMargin;
      if (this.physics.raycastInto(this.rayOrigin, UP_DIR, maxUp, this.rayHit)) {
        const headroom = Math.max(0, this.rayHit.distance - b.height * 0.5 - b.ceilingProbeMargin);
        this.position.y += Math.min(vertDy, headroom);
        this.velocity.y = 0;
        hitHead = true;
      } else {
        this.position.y += vertDy;
      }
      this.grounded = false;
    } else {
      const startOffset = stayGrounded ? b.stepHeight + b.groundProbeOffset : b.groundProbeOffset;
      const probeLen = startOffset + Math.abs(vertDy) + (stayGrounded ? b.groundSnapDistance : 0.06);
      setVec3(this.rayOrigin, this.position.x, this.position.y + startOffset, this.position.z);

      if (
        this.physics.raycastInto(this.rayOrigin, DOWN_DIR, probeLen, this.rayHit) &&
        this.rayHit.normal.y >= 0.45
      ) {
        const floorY = this.rayHit.point.y;
        const nextY = this.position.y + vertDy;
        if (nextY <= floorY + (stayGrounded ? b.groundSnapDistance : 0.04)) {
          this.position.y = floorY;
          this.grounded = true;
        } else {
          this.position.y = nextY;
          this.grounded = false;
        }
      } else {
        this.position.y += vertDy;
        this.grounded = false;
      }
    }

    // Safety floor clamp so the player never falls infinitely if chunks are not loaded yet
    if (this.position.y < b.worldFloorFallbackY) {
      this.position.y = b.worldFloorFallbackY;
      this.grounded = true;
    }

    // Clear spent wall normal once we've moved away from it
    if (this.hasSpentWall && !this.wallContact.hit) {
      this.hasSpentWall = false;
    }

    return hitHead;
  }

  private probeGround(
    x: number,
    y: number,
    z: number,
    maxBelow: number,
    out: MutableRaycastHit,
  ): boolean {
    setVec3(this.rayOrigin, x, y + 0.25, z);
    return (
      this.physics.raycastInto(this.rayOrigin, DOWN_DIR, maxBelow + 0.25, out) &&
      out.normal.y >= 0.45
    );
  }

  private probeFloorY(x: number, startY: number, z: number, maxDist: number): number {
    setVec3(this.rayOrigin, x, startY, z);
    if (
      this.physics.raycastInto(this.rayOrigin, DOWN_DIR, maxDist, this.auxRayHit) &&
      this.auxRayHit.normal.y >= 0.45
    ) {
      return this.auxRayHit.point.y;
    }
    return PLAYER_TUNING.body.worldFloorFallbackY;
  }

  private isHeadClear(x: number, y: number, z: number): boolean {
    setVec3(this.rayOrigin, x, y, z);
    return !this.physics.raycastInto(
      this.rayOrigin,
      UP_DIR,
      PLAYER_TUNING.body.height,
      this.auxRayHit,
    );
  }

  private measureClearance(): number {
    const maxProbe = PLAYER_TUNING.body.clearanceProbeMax;
    const nearY = this.probeFloorY(this.position.x, this.position.y + 0.03, this.position.z, maxProbe);
    let highestFloorY = nearY;
    if (this.velocity.y < 0) {
      const leadY = this.probeFloorY(
        this.position.x + this.velocity.x * 0.22,
        this.position.y + 0.03,
        this.position.z + this.velocity.z * 0.22,
        maxProbe,
      );
      if (leadY > highestFloorY) {
        highestFloorY = leadY;
      }
    }
    return clamp(this.position.y - highestFloorY, 0, maxProbe);
  }

  private syncSnapshot(): void {
    const out = this.snapshot;
    out.yaw = this.yaw;
    out.runSpeed = this.runSpeed;
    out.sprintMultiplier = this.sprintMultiplier;
    out.sprintTier = this.sprintTier;
    out.sprintCharge = this.sprintCharge;
    out.speed = this.isOnFoot() ? this.runSpeed : lengthVec3(this.velocity);
    out.mode = this.mode;
    out.move = this.move;
    out.age = this.age;
    out.grounded = this.grounded;
    out.dive = this.diveActive;
    out.anchor = this.zipActive
      ? this.zipAnchor
      : this.anchorActive
        ? this.anchorPoint
        : null;
    out.hand = this.zipActive ? 1 : this.anchorActive ? this.hand : 0;
    out.ropeLength = this.zipActive
      ? distanceVec3(this.position, this.zipAnchor)
      : this.anchorActive
        ? this.ropeLength
        : 0;
    out.tension = this.tension;
    out.slack = this.slack;
    out.flow = this.flow;
    out.airJumpReady = this.airJumpsRemaining > 0;
    out.releaseQuality = this.releaseQuality;
    out.releaseAge = this.releaseAge;
    out.releaseRise = this.releaseRise;
    out.hang = this.hang;
    out.catchSpeed = this.catchSpeed;
    out.catchAge = this.catchAge;
    out.impact = this.impact;
    out.clearance = this.clearance;
    out.drop = this.drop;
    out.wallNormal = this.wallRunActive
      ? this.wallRunNormal
      : this.wallClimbActive
        ? this.wallClimbNormal
        : null;
    out.zipTarget = this.hasZipTarget && !this.zipActive ? this.zipTargetPos : null;
    out.zipPointLaunchReady = this.zipPointLaunchReady || this.pointLaunchGrace > 0;
    out.trickKind = this.trickActive ? this.trickKind : null;
    out.trickProgress = this.trickActive ? this.trickProgress : 0;
    out.trickCombo = this.trickCombo;
    out.waterSkimAge = this.waterSkimAge;
    out.boundaryWarning = this.boundaryWarning;
  }

  public getLastAnchorDistance(): number {
    return this.hasLastAnchor ? distanceVec3(this.position, this.lastAnchorPoint) : Infinity;
  }
}
