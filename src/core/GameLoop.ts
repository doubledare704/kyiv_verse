import { DEFAULT_CORE_CONFIG, type CoreConfig } from './config.ts';

export interface GameLoopCallbacks {
  readonly onFixedUpdate: (fixedDt: number) => void;
  readonly onRender: (alpha: number, frameDt: number) => void;
}

/**
 * Fixed-timestep game loop accumulator.
 * Physics and gameplay step at `config.fixedDt` (default 1/60s);
 * camera and renderer interpolate using `alpha` in `[0, 1)`.
 */
export class GameLoop {
  private readonly config: CoreConfig;
  private readonly callbacks: GameLoopCallbacks;

  private rafId: number | null = null;
  private running = false;
  private hidden = false;
  private blurred = false;
  private lastTimestampMs = 0;
  private accumulator = 0;

  private readonly tickBound: (timestampMs: number) => void;
  private readonly onVisibilityChangeBound: () => void;
  private readonly onBlurBound: () => void;
  private readonly onFocusBound: () => void;

  public constructor(callbacks: GameLoopCallbacks, config: CoreConfig = DEFAULT_CORE_CONFIG) {
    this.callbacks = callbacks;
    this.config = config;
    this.tickBound = this.tick.bind(this);
    this.onVisibilityChangeBound = () => {
      if (typeof document === 'undefined') return;
      this.hidden = document.hidden;
      if (!this.hidden) {
        this.lastTimestampMs = performance.now();
        this.accumulator = 0;
      }
    };
    this.onBlurBound = () => {
      this.blurred = true;
    };
    this.onFocusBound = () => {
      this.blurred = false;
    };
  }

  public start(): void {
    if (this.running) {
      return;
    }
    this.running = true;
    this.lastTimestampMs = performance.now();
    this.accumulator = 0;
    if (typeof document !== 'undefined') {
      this.hidden = document.hidden;
      this.blurred = !document.hasFocus();
      document.addEventListener('visibilitychange', this.onVisibilityChangeBound);
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('blur', this.onBlurBound);
      window.addEventListener('focus', this.onFocusBound);
    }
    this.rafId = requestAnimationFrame(this.tickBound);
  }

  public stop(): void {
    if (!this.running) {
      return;
    }
    this.running = false;
    if (this.rafId !== null) {
      cancelAnimationFrame(this.rafId);
      this.rafId = null;
    }
    if (typeof document !== 'undefined') {
      document.removeEventListener('visibilitychange', this.onVisibilityChangeBound);
    }
    if (typeof window !== 'undefined') {
      window.removeEventListener('blur', this.onBlurBound);
      window.removeEventListener('focus', this.onFocusBound);
    }
  }

  public isRunning(): boolean {
    return this.running;
  }

  private tick(timestampMs: number): void {
    if (!this.running) {
      return;
    }

    this.rafId = requestAnimationFrame(this.tickBound);

    if (this.hidden) {
      this.lastTimestampMs = timestampMs;
      this.accumulator = 0;
      return;
    }

    const targetFps = this.blurred ? this.config.blurredFps : this.config.maxFps;
    if (targetFps > 0) {
      // 0.92 tolerance avoids skipping frames on 60 Hz panels while halving 120 Hz ProMotion to 60 FPS.
      const minIntervalMs = (1000 / targetFps) * 0.92;
      if (timestampMs - this.lastTimestampMs < minIntervalMs) {
        return;
      }
    }

    const rawDelta = (timestampMs - this.lastTimestampMs) * 0.001;
    this.lastTimestampMs = timestampMs;

    const frameDt =
      rawDelta > this.config.maxFrameDelta
        ? this.config.maxFrameDelta
        : rawDelta < 0
          ? 0
          : rawDelta;

    this.accumulator += frameDt;

    const fixedDt = this.config.fixedDt;
    let steps = 0;
    while (this.accumulator >= fixedDt && steps < this.config.maxFixedStepsPerFrame) {
      this.callbacks.onFixedUpdate(fixedDt);
      this.accumulator -= fixedDt;
      steps += 1;
    }

    // Drop excess accumulated time if we hit the step cap to avoid permanent lag.
    if (steps === this.config.maxFixedStepsPerFrame && this.accumulator > fixedDt) {
      this.accumulator = fixedDt;
    }

    const alpha = this.accumulator / fixedDt;
    this.callbacks.onRender(alpha, frameDt);
  }
}
