import type { InputRig } from '../input/InputRig';
import type { RenderFrameSnapshot } from '../render/types';
import { readTouchCues, type TouchCues } from './touchCues.ts';

const LEARNED_KEY = 'kyiv_verse_swung';
/** Matches the input rig's stick travel. */
const KNOB_TRAVEL = 46;

function readLearned(): boolean {
  try {
    return window.localStorage.getItem(LEARNED_KEY) === '1';
  } catch {
    return false;
  }
}

/**
 * Visual side of the touch buttons and movement stick. `InputRig` owns the input itself;
 * this only reflects state: pressed buttons, traversal cues and the stick position.
 */
export class TouchControls {
  private readonly root: HTMLElement | null;
  private readonly input: InputRig;
  private readonly stick: HTMLElement | null;
  private readonly knob: HTMLElement | null;
  private readonly jumpButton: HTMLElement | null;
  private readonly cues: TouchCues = {
    airborne: false,
    swing: 'idle',
    zipReady: false,
    jump: 'idle',
  };
  private stickHeld = false;

  constructor(root: HTMLElement | null, input: InputRig) {
    this.root = root;
    this.input = input;
    this.stick = root?.querySelector('.touch-stick') ?? null;
    this.knob = this.stick?.querySelector('i') ?? null;
    this.jumpButton = root?.querySelector('[data-hold="jump"]') ?? null;
    if (!root) return;

    root.classList.toggle('coach', !readLearned());
    root.addEventListener('contextmenu', (e) => e.preventDefault());
    for (const button of root.querySelectorAll<HTMLElement>('[data-hold]')) {
      button.addEventListener('pointerdown', () => button.classList.add('pressed'));
      for (const type of ['pointerup', 'pointercancel', 'lostpointercapture'] as const) {
        button.addEventListener(type, () => button.classList.remove('pressed'));
      }
    }
  }

  update(snapshot: RenderFrameSnapshot): void {
    const root = this.root;
    if (!root) return;

    const cues = readTouchCues(snapshot, this.cues);
    this.set('airborne', cues.airborne ? '1' : '0');
    this.set('swing', cues.swing);
    this.set('zip', cues.zipReady ? 'ready' : 'none');
    if (root.dataset['jump'] !== cues.jump && this.jumpButton) {
      this.jumpButton.textContent = cues.jump === 'launch' ? 'Launch' : 'Jump';
    }
    this.set('jump', cues.jump);

    if ((cues.swing === 'attached' || cues.swing === 'release') && root.classList.contains('coach')) {
      root.classList.remove('coach');
      try {
        window.localStorage.setItem(LEARNED_KEY, '1');
      } catch {
        // Ignore storage errors (private mode, etc.)
      }
    }
    this.updateStick();
  }

  private set(key: string, value: string): void {
    if (this.root && this.root.dataset[key] !== value) {
      this.root.dataset[key] = value;
    }
  }

  private updateStick(): void {
    const stick = this.stick;
    const knob = this.knob;
    if (!stick || !knob) return;

    const held = this.input.walkStick;
    if (!held) {
      if (this.stickHeld) {
        this.stickHeld = false;
        stick.removeAttribute('style');
        stick.classList.remove('held');
        knob.removeAttribute('style');
      }
      return;
    }

    this.stickHeld = true;
    stick.classList.add('held');
    stick.style.left = `${held.ox}px`;
    stick.style.top = `${held.oy}px`;
    const dx = held.x - held.ox;
    const dy = held.y - held.oy;
    const scale = Math.min(1, KNOB_TRAVEL / Math.max(1, Math.hypot(dx, dy)));
    knob.style.transform = `translate(${dx * scale}px, ${dy * scale}px)`;
  }
}
