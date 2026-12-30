import type { InputDevice, InputRigOptions, InputSnapshot, LookDelta } from './types.ts';

type ActionKey = 'grip' | 'jump' | 'dive' | 'zip' | 'trick';

interface EdgeButton {
  set(source: string, pressed: boolean): void;
  tick(): boolean;
  readonly value: boolean;
  reset(): void;
}

interface MutableInputSnapshot {
  moveX: number;
  moveY: number;
  walk: boolean;
  run: boolean;
  jump: boolean;
  jumpDown: boolean;
  grip: boolean;
  gripDown: boolean;
  gripUp: boolean;
  dive: boolean;
  zip: boolean;
  zipDown: boolean;
  trickDown: boolean;
  pointerLocked: boolean;
  touchAiming: boolean;
  device: InputDevice;
}

interface MutableLookDelta {
  dx: number;
  dy: number;
  zoom: number;
  pointerLocked: boolean;
}

interface ActivePointer {
  readonly id: number;
  readonly target: HTMLElement;
  role: 'mouse' | 'walk' | 'orbit' | ActionKey;
  x: number;
  y: number;
  ox: number;
  oy: number;
}

// Standard Gamepad API button bit masks
const GP_A = 1 << 0;
const GP_B = 1 << 1;
const GP_X = 1 << 2;
const GP_LB = 1 << 4;
const GP_RB = 1 << 5;
const GP_LT = 1 << 6;
const GP_RT = 1 << 7;
const GP_VIEW = 1 << 8;
const GP_MENU = 1 << 9;

const MOVE_DEADZONE = 0.16;
const AIM_DEADZONE = 0.14;
const MOUSE_YAW_SCALE = 0.0026;
const MOUSE_PITCH_SCALE = 0.00225;
const TOUCH_YAW_SCALE = 0.008;
const TOUCH_PITCH_SCALE = 0.0056;
const ARROW_YAW_RATE = 2.35;
const ARROW_PITCH_RATE = 1.38;
const PAD_YAW_RATE = 2.8;
const PAD_PITCH_RATE = 1.6;
const PAD_ZOOM_RATE = 4.0;
const TOUCH_STICK_DEAD = 4;
const TOUCH_STICK_RADIUS = 46;
const TOUCH_AIM_DEAD = 9;
const TOUCH_AIM_RADIUS = 44;
/** Thumb wobble allowed on an action button before it starts turning the camera. */
const TOUCH_BUTTON_LOOK_SLOP = 8;

const KEY_ACTIONS: Readonly<Record<string, ActionKey>> = {
  KeyE: 'grip',
  Space: 'jump',
  KeyQ: 'dive',
  KeyF: 'zip',
  KeyX: 'trick',
  ControlLeft: 'dive',
  ControlRight: 'dive',
};

const DIRECTION_KEYS: ReadonlySet<string> = new Set([
  'KeyW',
  'KeyA',
  'KeyS',
  'KeyD',
  'KeyC',
  'ShiftLeft',
  'ShiftRight',
  'ArrowLeft',
  'ArrowRight',
  'ArrowUp',
  'ArrowDown',
]);

/**
 * Edge-counted button state: a quick tap between fixed simulation steps
 * still produces at least one full tick, and overlapping input sources
 * (keyboard + gamepad + touch) count as a single continuous hold.
 */
function createEdgeButton(): EdgeButton {
  const sources = new Set<string>();
  let value = false;
  let edges = 0;

  return {
    set(source: string, pressed: boolean): void {
      const wasDown = sources.size > 0;
      if (pressed) {
        sources.add(source);
      } else {
        sources.delete(source);
      }
      if (wasDown !== (sources.size > 0)) {
        edges += 1;
      }
    },
    tick(): boolean {
      if (edges > 0) {
        edges -= 1;
        value = !value;
      }
      return value;
    },
    get value(): boolean {
      return value;
    },
    reset(): void {
      sources.clear();
      value = false;
      edges = 0;
    },
  };
}

function scaleStick(x: number, y: number, deadzone: number): number {
  const dist = Math.hypot(x, y);
  if (dist < deadzone) return 0;
  return Math.min(1, (dist - deadzone) / (1 - deadzone)) / dist;
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
}

function isActionKey(value: string | undefined): value is ActionKey {
  return (
    value === 'grip' ||
    value === 'jump' ||
    value === 'dive' ||
    value === 'zip' ||
    value === 'trick'
  );
}

/**
 * Unified keyboard, mouse/pointer-lock, standard gamepad, and touch input rig.
 * Reuses internal snapshot objects so sampling produces zero per-frame allocations.
 */
export class InputRig {
  private readonly canvas: HTMLCanvasElement;
  private readonly touchContainer: HTMLElement | null;
  private readonly enablePointerLock: boolean;
  private readonly onPauseToggle: (() => void) | undefined;
  private readonly onReset: (() => void) | undefined;
  private readonly abort: AbortController;

  private sensitivity: number;
  private invertY: boolean;
  private paused = false;
  private device: InputDevice = 'keyboard';

  private readonly keys = new Set<string>();
  private readonly buttons: Readonly<Record<ActionKey, EdgeButton>> = {
    grip: createEdgeButton(),
    jump: createEdgeButton(),
    dive: createEdgeButton(),
    zip: createEdgeButton(),
    trick: createEdgeButton(),
  };
  private gripWins = false;

  // Pointer & touch state
  private readonly pointers = new Map<number, ActivePointer>();
  private walkPointer: ActivePointer | null = null;
  private swingPointer: ActivePointer | null = null;
  private pinchPair: [ActivePointer, ActivePointer] | null = null;
  private touchMoveX = 0;
  private touchMoveY = 0;
  private touchRun = false;
  private touchAimX = 0;
  private touchAimY = 0;
  private pointerDx = 0;
  private pointerDy = 0;
  private pointerZoom = 0;
  private pointerLocked = false;

  // Gamepad state
  private gamepadIndex: number | null = null;
  private gamepadRafId: number | null = null;
  private padPrevBits = 0;
  private padBlockedBits = 0;
  private padMoveX = 0;
  private padMoveY = 0;
  private padRun = false;
  private padDx = 0;
  private padDy = 0;
  private padZoom = 0;

  // Reusable zero-allocation output snapshots
  private readonly inputSnapshot: MutableInputSnapshot = {
    moveX: 0,
    moveY: 0,
    walk: false,
    run: false,
    jump: false,
    jumpDown: false,
    grip: false,
    gripDown: false,
    gripUp: false,
    dive: false,
    zip: false,
    zipDown: false,
    trickDown: false,
    pointerLocked: false,
    touchAiming: false,
    device: 'keyboard',
  };

  private readonly lookDelta: MutableLookDelta = {
    dx: 0,
    dy: 0,
    zoom: 0,
    pointerLocked: false,
  };

  constructor(canvas: HTMLCanvasElement, options: InputRigOptions = {}) {
    this.canvas = canvas;
    this.touchContainer = options.touchContainer ?? null;
    this.enablePointerLock = options.enablePointerLock ?? true;
    this.sensitivity = options.sensitivity ?? 1;
    this.invertY = options.invertY ?? false;
    this.onPauseToggle = options.onPauseToggle;
    this.onReset = options.onReset;
    this.abort = new AbortController();

    this.bindEvents();
  }

  /** Touch origin and thumb position of the movement stick while it is held. */
  public get walkStick(): Readonly<Pick<ActivePointer, 'x' | 'y' | 'ox' | 'oy'>> | null {
    return this.walkPointer;
  }

  public setPaused(paused: boolean): void {
    if (this.paused === paused) return;
    this.paused = paused;
    if (paused) {
      if (this.isCanvasPointerLocked()) {
        document.exitPointerLock();
      }
      this.reset();
    }
  }

  public setSensitivity(sensitivity: number): void {
    this.sensitivity = Math.max(0.1, sensitivity);
  }

  public setInvertY(invertY: boolean): void {
    this.invertY = invertY;
  }

  public reset(): void {
    this.keys.clear();
    this.buttons.grip.reset();
    this.buttons.jump.reset();
    this.buttons.dive.reset();
    this.buttons.zip.reset();
    this.buttons.trick.reset();
    this.gripWins = false;

    for (const active of this.pointers.values()) {
      this.releasePointer(active);
    }
    this.pointers.clear();
    this.walkPointer = null;
    this.swingPointer = null;
    this.pinchPair = null;
    this.touchMoveX = 0;
    this.touchMoveY = 0;
    this.touchRun = false;
    this.touchAimX = 0;
    this.touchAimY = 0;
    this.pointerDx = 0;
    this.pointerDy = 0;
    this.pointerZoom = 0;

    this.padBlockedBits |= this.padPrevBits;
    this.padPrevBits = 0;
    this.padMoveX = 0;
    this.padMoveY = 0;
    this.padRun = false;
    this.padDx = 0;
    this.padDy = 0;
    this.padZoom = 0;
  }

  /**
   * Sample the unified input state for one fixed simulation tick.
   * Advances edge-counted action buttons and returns a reused readonly snapshot.
   */
  public sample(): InputSnapshot {
    const right = this.keys.has('KeyD') ? 1 : 0;
    const left = this.keys.has('KeyA') ? 1 : 0;
    const forward = this.keys.has('KeyW') ? 1 : 0;
    const back = this.keys.has('KeyS') ? 1 : 0;
    const keyboardSteering = right !== 0 || left !== 0 || forward !== 0 || back !== 0;

    const rawX = keyboardSteering ? right - left : this.touchMoveX + this.padMoveX;
    const rawY = keyboardSteering ? forward - back : this.touchMoveY + this.padMoveY;
    const len = Math.max(1, Math.hypot(rawX, rawY));

    const prevJump = this.buttons.jump.value;
    const prevGrip = this.buttons.grip.value;
    const prevDive = this.buttons.dive.value;
    const prevZip = this.buttons.zip.value;
    const prevTrick = this.buttons.trick.value;

    const nextJump = this.buttons.jump.tick();
    const nextGrip = this.buttons.grip.tick();
    const nextDive = this.buttons.dive.tick();
    const nextZip = this.buttons.zip.tick();
    const nextTrick = this.buttons.trick.tick();

    // Overlap is normal when exchanging Q (dive) for E (grip) at the bottom of a dive:
    // honour the newly pressed action before the previous finger lifts.
    if (nextGrip && !prevGrip) {
      this.gripWins = true;
    } else if (nextDive && !prevDive) {
      this.gripWins = false;
    }

    const out = this.inputSnapshot;
    out.moveX = rawX / len;
    out.moveY = rawY / len;
    out.walk = this.keys.has('KeyC');
    out.run =
      this.keys.has('ShiftLeft') ||
      this.keys.has('ShiftRight') ||
      this.touchRun ||
      this.padRun;
    out.jump = nextJump;
    out.jumpDown = nextJump && !prevJump;
    out.grip = nextGrip;
    out.gripDown = nextGrip && !prevGrip;
    out.gripUp = !nextGrip && prevGrip;
    out.dive = nextDive && !(nextGrip && this.gripWins);
    out.zip = nextZip;
    out.zipDown = nextZip && !prevZip;
    out.trickDown = nextTrick && !prevTrick;
    out.pointerLocked = this.isCanvasPointerLocked();
    out.touchAiming = this.swingPointer !== null;
    out.device = this.device;

    return out;
  }

  /**
   * Consume accumulated pointer deltas and integrate rate-based stick/arrow look
   * over `dt` seconds. Returns a reused readonly `LookDelta`.
   */
  public consumeLook(dt: number): LookDelta {
    const arrowX =
      (this.keys.has('ArrowLeft') ? 1 : 0) - (this.keys.has('ArrowRight') ? 1 : 0);
    const arrowY =
      (this.keys.has('ArrowDown') ? 1 : 0) - (this.keys.has('ArrowUp') ? 1 : 0);

    const touchAimYaw = -this.touchAimX * 2.75 * dt;
    const touchAimPitch = this.touchAimY * 1.6 * dt;

    const rawDx =
      this.pointerDx + touchAimYaw + (arrowX * ARROW_YAW_RATE + this.padDx) * dt;
    const rawDy =
      this.pointerDy + touchAimPitch + (arrowY * ARROW_PITCH_RATE + this.padDy) * dt;
    const rawZoom = this.pointerZoom + this.padZoom * dt;

    this.pointerDx = 0;
    this.pointerDy = 0;
    this.pointerZoom = 0;

    const out = this.lookDelta;
    out.dx = rawDx * this.sensitivity;
    out.dy = rawDy * this.sensitivity * (this.invertY ? -1 : 1);
    out.zoom = rawZoom;
    out.pointerLocked = this.isCanvasPointerLocked();

    return out;
  }

  public dispose(): void {
    this.reset();
    this.abort.abort();
    this.disconnectGamepad();
    if (this.isCanvasPointerLocked()) {
      document.exitPointerLock();
    }
  }

  private isCanvasPointerLocked(): boolean {
    return document.pointerLockElement === this.canvas;
  }

  private bindEvents(): void {
    const signal = this.abort.signal;

    window.addEventListener('keydown', this.handleKeyDown, { signal });
    window.addEventListener('keyup', this.handleKeyUp, { signal, capture: true });
    window.addEventListener('blur', this.handleWindowBlur, { signal });
    window.addEventListener('pagehide', this.handleWindowBlur, { signal });
    document.addEventListener('visibilitychange', this.handleWindowBlur, { signal });

    document.addEventListener('pointerlockchange', this.handlePointerLockChange, { signal });
    window.addEventListener('mousemove', this.handleMouseMove, { signal });
    this.canvas.addEventListener('wheel', this.handleWheel, { signal, passive: false });
    this.canvas.addEventListener('pointerdown', this.handlePointerDown, { signal });
    this.canvas.addEventListener('touchstart', this.preventTouchDefault, {
      signal,
      passive: false,
    });
    if (this.touchContainer) {
      this.touchContainer.addEventListener('pointerdown', this.handlePointerDown, { signal });
      this.touchContainer.addEventListener('touchstart', this.preventTouchDefault, {
        signal,
        passive: false,
      });
    }
    window.addEventListener('pointermove', this.handlePointerMove, { signal });
    window.addEventListener('pointerup', this.handlePointerUp, { signal });
    window.addEventListener('pointercancel', this.handlePointerUp, { signal });
    window.addEventListener('lostpointercapture', this.handlePointerUp, { signal });

    window.addEventListener('gamepadconnected', this.handleGamepadConnected, { signal });
    window.addEventListener('gamepaddisconnected', this.handleGamepadDisconnected, { signal });
  }

  private readonly preventTouchDefault = (e: TouchEvent): void => {
    e.preventDefault();
  };

  private readonly handleWindowBlur = (): void => {
    this.reset();
  };

  private readonly handleKeyDown = (e: KeyboardEvent): void => {
    const code = e.code;

    if (code === 'Tab' || e.metaKey || e.altKey) {
      this.reset();
      return;
    }
    if (e.defaultPrevented || e.isComposing || isEditableTarget(e.target)) {
      return;
    }

    if (code === 'Escape' || code === 'KeyP') {
      if (!e.repeat) {
        e.preventDefault();
        this.onPauseToggle?.();
      }
      return;
    }

    if (code === 'KeyR' && !e.ctrlKey) {
      if (!e.repeat && !this.paused) {
        e.preventDefault();
        this.onReset?.();
      }
      return;
    }

    if (this.paused) return;

    const action = KEY_ACTIONS[code];
    if (!action && !DIRECTION_KEYS.has(code)) return;

    e.preventDefault();
    if (e.repeat) return;

    this.device = 'keyboard';
    if (action) {
      this.buttons[action].set(code, true);
    } else {
      this.keys.add(code);
    }
  };

  private readonly handleKeyUp = (e: KeyboardEvent): void => {
    const code = e.code;
    this.keys.delete(code);
    const action = KEY_ACTIONS[code];
    if (action) {
      this.buttons[action].set(code, false);
    }
  };

  private readonly handlePointerLockChange = (): void => {
    if (this.isCanvasPointerLocked()) {
      if (this.paused) {
        document.exitPointerLock();
        return;
      }
      this.pointerLocked = true;
      for (const active of this.pointers.values()) {
        if (active.role === 'mouse') {
          this.releasePointer(active);
        }
      }
    } else if (this.pointerLocked) {
      this.pointerLocked = false;
      if (!this.paused) {
        this.onPauseToggle?.();
      }
    }
  };

  private readonly handleMouseMove = (e: MouseEvent): void => {
    if (!this.isCanvasPointerLocked() || this.paused) return;
    if (e.movementX === 0 && e.movementY === 0) return;
    // Clamp extreme browser warp spikes on pointer lock transitions
    if (Math.hypot(e.movementX, e.movementY) > 300) return;
    this.pointerDx -= e.movementX * MOUSE_YAW_SCALE;
    this.pointerDy += e.movementY * MOUSE_PITCH_SCALE;
  };

  private readonly handleWheel = (e: WheelEvent): void => {
    if (this.paused) return;
    e.preventDefault();
    const pixels =
      e.deltaY * (e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? window.innerHeight : 1);
    this.pointerZoom += Math.max(-2, Math.min(2, pixels * (e.ctrlKey ? 0.038 : 0.0075)));
  };

  private readonly handlePointerDown = (e: PointerEvent): void => {
    const isTouch = e.pointerType === 'touch';
    if (this.paused || this.pointers.has(e.pointerId)) return;
    if (!isTouch && (e.button === 1 || e.button > 2)) return;

    const targetEl = e.target instanceof HTMLElement ? e.target : this.canvas;
    const holdEl = targetEl.closest<HTMLElement>('[data-hold]');
    const holdRole = holdEl?.dataset['hold'];

    if (!isTouch && this.isCanvasPointerLocked()) return;

    let role: ActivePointer['role'];
    let captureTarget: HTMLElement = this.canvas;

    if (isActionKey(holdRole) && holdEl) {
      if (holdRole === 'grip' && this.swingPointer !== null) return;
      role = holdRole;
      captureTarget = holdEl;
      this.buttons[holdRole].set(`ptr:${e.pointerId}`, true);
    } else if (!isTouch) {
      role = 'mouse';
      if (this.enablePointerLock && e.button === 0 && this.canvas.requestPointerLock) {
        try {
          const maybePromise = this.canvas.requestPointerLock() as unknown;
          if (
            maybePromise !== null &&
            typeof maybePromise === 'object' &&
            'catch' in maybePromise &&
            typeof (maybePromise as { catch: unknown }).catch === 'function'
          ) {
            (maybePromise as Promise<void>).catch(() => {});
          }
        } catch {
          // Fallback to mouse drag look if pointer lock is denied
        }
      }
    } else if (
      this.walkPointer === null &&
      e.clientX < window.innerWidth * 0.47 &&
      e.clientY > window.innerHeight * 0.53
    ) {
      role = 'walk';
    } else {
      if (this.pinchPair !== null) return;
      role = 'orbit';
    }

    const active: ActivePointer = {
      id: e.pointerId,
      target: captureTarget,
      role,
      x: e.clientX,
      y: e.clientY,
      ox: e.clientX,
      oy: e.clientY,
    };

    if (role === 'walk') {
      this.walkPointer = active;
    } else if (role === 'grip') {
      this.swingPointer = active;
    } else if (role === 'orbit') {
      for (const other of this.pointers.values()) {
        if (other.role === 'orbit') {
          this.pinchPair = [other, active];
          break;
        }
      }
    }

    this.pointers.set(e.pointerId, active);
    if (e.isTrusted && captureTarget.setPointerCapture) {
      try {
        captureTarget.setPointerCapture(e.pointerId);
      } catch {
        // Ignore if capture is unsupported
      }
    }

    this.device = isTouch || isActionKey(holdRole) ? 'touch' : 'keyboard';
    e.preventDefault();
  };

  private readonly handlePointerMove = (e: PointerEvent): void => {
    const active = this.pointers.get(e.pointerId);
    if (!active) return;

    const oldX = active.x;
    const oldY = active.y;
    active.x = e.clientX;
    active.y = e.clientY;

    if (active === this.walkPointer) {
      this.updateTouchStick(active, true);
      return;
    }
    if (active === this.swingPointer) {
      this.updateTouchStick(active, false);
      return;
    }

    if (active.role === 'orbit' && this.pinchPair !== null) {
      const other = this.pinchPair[0] === active ? this.pinchPair[1] : this.pinchPair[0];
      const prevDist = Math.hypot(other.x - oldX, other.y - oldY);
      const nextDist = Math.hypot(other.x - active.x, other.y - active.y);
      this.pointerZoom += (prevDist - nextDist) * 0.018;
      return;
    }

    // Mouse drag, empty-screen drag, or a thumb sliding off a held action button.
    if (
      isActionKey(active.role) &&
      Math.hypot(active.x - active.ox, active.y - active.oy) < TOUCH_BUTTON_LOOK_SLOP
    ) {
      return;
    }
    const isMouse = active.role === 'mouse';
    if (isMouse && this.isCanvasPointerLocked()) return;
    if (isMouse && e.buttons === 0) {
      this.releasePointer(active);
      return;
    }
    this.pointerDx -= (active.x - oldX) * (isMouse ? MOUSE_YAW_SCALE : TOUCH_YAW_SCALE);
    this.pointerDy += (active.y - oldY) * (isMouse ? MOUSE_PITCH_SCALE : TOUCH_PITCH_SCALE);
  };

  private readonly handlePointerUp = (e: PointerEvent): void => {
    const active = this.pointers.get(e.pointerId);
    if (!active) return;
    this.releasePointer(active);
  };

  private updateTouchStick(active: ActivePointer, isWalk: boolean): void {
    const dx = active.x - active.ox;
    const dy = active.y - active.oy;
    const dist = Math.hypot(dx, dy);
    const dead = isWalk ? TOUCH_STICK_DEAD : TOUCH_AIM_DEAD;
    const radius = isWalk ? TOUCH_STICK_RADIUS : TOUCH_AIM_RADIUS;
    const unit = Math.min(1, Math.max(0, (dist - dead) / (radius - dead)));
    const scale = unit / Math.max(1, dist);

    if (isWalk) {
      if (dist > radius + 8) {
        active.ox = active.x - (dx * (radius + 8)) / dist;
        active.oy = active.y - (dy * (radius + 8)) / dist;
      }
      this.touchRun = unit > (this.touchRun ? 0.72 : 0.91);
      this.touchMoveX = dx * scale;
      this.touchMoveY = -dy * scale;
    } else {
      this.touchAimX = dx * scale * unit;
      this.touchAimY = dy * scale * unit;
    }
  }

  private releasePointer(active: ActivePointer): void {
    this.pointers.delete(active.id);
    if (active.target.hasPointerCapture?.(active.id)) {
      try {
        active.target.releasePointerCapture(active.id);
      } catch {
        // Ignore already-released capture
      }
    }

    if (active === this.walkPointer) {
      this.walkPointer = null;
      this.touchMoveX = 0;
      this.touchMoveY = 0;
      this.touchRun = false;
    } else if (active.role === 'orbit') {
      this.pinchPair = null;
    } else if (isActionKey(active.role)) {
      if (active === this.swingPointer) {
        this.swingPointer = null;
        this.touchAimX = 0;
        this.touchAimY = 0;
      }
      this.buttons[active.role].set(`ptr:${active.id}`, false);
    }
  }

  private readonly handleGamepadConnected = (e: GamepadEvent): void => {
    const gp = e.gamepad;
    if (this.gamepadIndex !== null || gp.mapping !== 'standard' || gp.axes.length < 4) {
      return;
    }
    this.gamepadIndex = gp.index;
    this.gamepadRafId = requestAnimationFrame(this.pollGamepad);
  };

  private readonly handleGamepadDisconnected = (e: GamepadEvent): void => {
    if (e.gamepad.index === this.gamepadIndex) {
      this.disconnectGamepad();
    }
  };

  private disconnectGamepad(): void {
    if (this.gamepadIndex === null) return;
    if (this.gamepadRafId !== null) {
      cancelAnimationFrame(this.gamepadRafId);
      this.gamepadRafId = null;
    }
    this.buttons.grip.set('pad', false);
    this.buttons.jump.set('pad', false);
    this.buttons.dive.set('pad', false);
    this.buttons.zip.set('pad', false);
    this.buttons.trick.set('pad', false);
    this.gamepadIndex = null;
    this.padPrevBits = 0;
    this.padBlockedBits = 0;
    this.padMoveX = 0;
    this.padMoveY = 0;
    this.padRun = false;
    this.padDx = 0;
    this.padDy = 0;
    this.padZoom = 0;
  }

  private readonly pollGamepad = (): void => {
    if (this.gamepadIndex === null) return;
    const pads = navigator.getGamepads?.();
    const gp = pads?.[this.gamepadIndex];
    if (!gp || !gp.connected) {
      this.disconnectGamepad();
      return;
    }

    this.gamepadRafId = requestAnimationFrame(this.pollGamepad);
    if (!document.hasFocus()) return;

    let bits = 0;
    const count = Math.min(16, gp.buttons.length);
    for (let i = 0; i < count; i += 1) {
      const btn = gp.buttons[i];
      if (btn && (btn.pressed || btn.value > 0.3)) {
        bits |= 1 << i;
      }
    }

    this.padBlockedBits &= bits;
    bits &= ~this.padBlockedBits;
    const down = bits & ~this.padPrevBits;
    this.padPrevBits = bits;

    const lx = gp.axes[0] ?? 0;
    const ly = gp.axes[1] ?? 0;
    const rx = gp.axes[2] ?? 0;
    const ry = gp.axes[3] ?? 0;

    const moveScale = scaleStick(lx, ly, MOVE_DEADZONE);
    const aimScale = scaleStick(rx, ry, AIM_DEADZONE);

    if (moveScale > 0 || aimScale > 0 || down !== 0) {
      this.device = 'gamepad';
    }

    if ((down & GP_MENU) !== 0) {
      this.onPauseToggle?.();
      return;
    }
    if ((down & GP_VIEW) !== 0) {
      this.onReset?.();
      return;
    }

    if (this.paused) return;

    this.padMoveX = lx * moveScale;
    this.padMoveY = -ly * moveScale;
    this.padDx = -rx * aimScale * PAD_YAW_RATE;
    this.padDy = ry * aimScale * PAD_PITCH_RATE;
    this.padZoom = -((bits & GP_RB) !== 0 ? 1 : 0) * PAD_ZOOM_RATE;
    this.padRun = (bits & GP_LT) !== 0;

    this.buttons.grip.set('pad', (bits & GP_RT) !== 0);
    this.buttons.jump.set('pad', (bits & GP_A) !== 0);
    this.buttons.dive.set('pad', (bits & GP_B) !== 0);
    this.buttons.zip.set('pad', (bits & GP_LB) !== 0);
    this.buttons.trick.set('pad', (bits & GP_X) !== 0);
  };
}
