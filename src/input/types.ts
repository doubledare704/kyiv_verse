export type InputDevice = 'keyboard' | 'gamepad' | 'touch';

/**
 * Immutable per-tick gameplay input snapshot consumed by `SwingController`
 * and `SpringCamera`.
 */
export interface InputSnapshot {
  /** Horizontal movement axis in [-1, 1] (right positive). */
  readonly moveX: number;
  /** Forward movement axis in [-1, 1] (forward positive). */
  readonly moveY: number;
  readonly walk: boolean;
  readonly run: boolean;
  /** Jump held state for this fixed tick (edge-counted so brief taps register). */
  readonly jump: boolean;
  /** True on the tick jump transitions from up to down. */
  readonly jumpDown: boolean;
  /** Web-swing grip held state for this fixed tick. */
  readonly grip: boolean;
  /** True on the tick grip transitions from up to down. */
  readonly gripDown: boolean;
  /** True on the tick grip transitions from down to up. */
  readonly gripUp: boolean;
  /** Dive held state for this fixed tick (yields to newly pressed grip). */
  readonly dive: boolean;
  /** Web-zip held state for this fixed tick. */
  readonly zip?: boolean;
  /** True on the tick web-zip transitions from up to down. */
  readonly zipDown?: boolean;
  /** True on the tick air-trick transitions from up to down. */
  readonly trickDown?: boolean;
  /** True when pointer lock is active on the play canvas. */
  readonly pointerLocked: boolean;
  /** True when a touch thumb is actively steering via the swing button. */
  readonly touchAiming: boolean;
  /** Most recently active input device. */
  readonly device: InputDevice;
}

/**
 * Camera look/zoom delta consumed once per animation frame (or per tick).
 */
export interface LookDelta {
  /** Yaw delta in radians. */
  readonly dx: number;
  /** Pitch delta in radians. */
  readonly dy: number;
  /** Boom zoom delta in metres. */
  readonly zoom: number;
  /** True while pointer lock is active. */
  readonly pointerLocked: boolean;
}

export interface InputRigOptions {
  /** Optional container holding `[data-hold="grip" | "jump" | "dive"]` touch buttons. */
  readonly touchContainer?: HTMLElement | null;
  /** Enable automatic pointer lock request on primary mouse click. Defaults to true. */
  readonly enablePointerLock?: boolean;
  /** Mouse/touch look sensitivity multiplier. Defaults to 1. */
  readonly sensitivity?: number;
  /** Invert vertical look axis. Defaults to false. */
  readonly invertY?: boolean;
  /** Optional callback invoked when pause/escape or gamepad Start is pressed. */
  readonly onPauseToggle?: () => void;
  /** Optional callback invoked when R or gamepad View/Back is pressed. */
  readonly onReset?: () => void;
}
