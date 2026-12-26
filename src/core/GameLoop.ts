import { DEFAULT_CORE_CONFIG, type CoreConfig } from './config';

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
  private lastTimestampMs = 0;
  private accumulator = 0;

  private readonly tickBound: (timestampMs: number) => void;

  public constructor(callbacks: GameLoopCallbacks, config: CoreConfig = DEFAULT_CORE_CONFIG) {
    this.callbacks = callbacks;
    this.config = config;
    this.tickBound = this.tick.bind(this);
  }

  public start(): void {
    if (this.running) {
      return;
    }
    this.running = true;
    this.lastTimestampMs = performance.now();
    this.accumulator = 0;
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
  }

  public isRunning(): boolean {
    return this.running;
  }

  private tick(timestampMs: number): void {
    if (!this.running) {
      return;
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

    this.rafId = requestAnimationFrame(this.tickBound);
  }
}
