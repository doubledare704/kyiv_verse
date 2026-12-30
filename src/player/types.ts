import type { Vec3 } from '../physics/contracts.ts';

export type PlayerMode =
  | 'ground'
  | 'land'
  | 'jump'
  | 'air'
  | 'swing'
  | 'zip'
  | 'wallrun'
  | 'wallclimb';

export type PlayerMove = 'skid' | 'roll' | 'wallrun' | 'wallclimb' | null;

export type AirTrickKind = 'backflip' | 'barrel' | 'corkscrew' | 'dive_twist';

export interface WorldBounds {
  readonly minX: number;
  readonly maxX: number;
  readonly minZ: number;
  readonly maxZ: number;
}

export type SwingHand = -1 | 0 | 1;

/**
 * Immutable frame snapshot emitted by `SwingController` for `SpringCamera`
 * and `src/render/` consumers. Never mutate fields through this interface.
 */
export interface PlayerFrameSnapshot {
  /** Current fixed-step world position (feet). */
  readonly position: Vec3;
  /** Previous fixed-step world position (for per-frame render/camera interpolation). */
  readonly previousPosition: Vec3;
  /** Current linear velocity (m/s). */
  readonly velocity: Vec3;
  /** Character facing yaw in radians (0 = +Z, PI = -Z). */
  readonly yaw: number;
  /** Current scalar speed (horizontal runSpeed on foot, 3D speed in air). */
  readonly speed: number;
  /** Horizontal ground speed (m/s). */
  readonly runSpeed: number;
  /** Active ground sprint multiplier applied on top of `jogSpeed` in [1, 5]. */
  readonly sprintMultiplier: number;
  /** Active sprint tier (1 = base, 2 = ×2, 3 = ×3, 4 = ×5). */
  readonly sprintTier: 1 | 2 | 3 | 4;
  /** Progress toward the next sprint tier in [0, 1]. */
  readonly sprintCharge: number;
  /** Coarse locomotion state. */
  readonly mode: PlayerMode;
  /** Fine locomotion sub-move (`skid`, `roll`, `wallrun`, or `null`). */
  readonly move: PlayerMove;
  /** Seconds spent in current mode. */
  readonly age: number;
  readonly grounded: boolean;
  readonly dive: boolean;
  /** Active web anchor in world space, or `null` when no line is attached. */
  readonly anchor: Vec3 | null;
  /** Active hand holding the line (-1 left, +1 right, 0 none). */
  readonly hand: SwingHand;
  /** Current taut rope length in metres (0 when unattached). */
  readonly ropeLength: number;
  /** Smoothed line tension in [0, 1]. */
  readonly tension: number;
  /** Positive slack distance when swinging over the anchor. */
  readonly slack: number;
  /** True while the mid-air jump is still unused. */
  readonly airJumpReady: boolean;
  /** Momentum chain meter in [0, 1] built by timed upswing releases. */
  readonly flow: number;
  /** Last upswing release quality in [0, 1]. */
  readonly releaseQuality: number;
  /** Seconds elapsed since the last swing release. */
  readonly releaseAge: number;
  /** Upward velocity component earned on the last swing release. */
  readonly releaseRise: number;
  /** Apex hang-time float factor in [0, 1]. */
  readonly hang: number;
  /** Speed at the most recent high-speed dive catch. */
  readonly catchSpeed: number;
  /** Seconds elapsed since the most recent high-speed dive catch. */
  readonly catchAge: number;
  /** Downward impact speed on landing (m/s). */
  readonly impact: number;
  /** Estimated vertical clearance above the ground/roof below (m). */
  readonly clearance: number;
  /** Vertical drop distance from the current flight apex (m). */
  readonly drop: number;
  /** Active wall-run outward normal, or `null` when not wall-running. */
  readonly wallNormal: Vec3 | null;
  /** World-space web-zip target under the player's aim fan, or `null`. */
  readonly zipTarget: Vec3 | null;
  /** True when pressing Jump triggers a Point-Launch boost off the zip target. */
  readonly zipPointLaunchReady: boolean;
  /** Active mid-air trick identifier, or `null`. */
  readonly trickKind: AirTrickKind | null;
  /** Normalized progress of the active air trick in [0, 1]. */
  readonly trickProgress: number;
  /** Current chained air-trick combo count (resets on landing). */
  readonly trickCombo: number;
  /** Seconds elapsed since the most recent Dnipro water skim/bounce. */
  readonly waterSkimAge: number;
  /** World-edge proximity warning in [0, 1] (0 = safely inside Kyiv). */
  readonly boundaryWarning: number;
}
