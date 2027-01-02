const WINDOW_TICKS = 64;
/** Share of a refresh that may be missing: keeps a noisy 120 Hz reading at every second refresh. */
const REFRESH_SLACK = 0.15;

/** Most refreshes one frame can span while staying at about `targetFps` or above. */
export function refreshesPerFrame(refreshMs: number, targetFps: number): number {
  return Math.max(1, Math.floor(1000 / targetFps / refreshMs + REFRESH_SLACK));
}

/**
 * Picks the animation frames to render. A display only shows a frame on a whole refresh, so a
 * plain 60 FPS time limit turns 75 Hz into 37.5 FPS and 144 Hz into 48 FPS, and skips a 60 Hz
 * frame that arrives a little early. This renders every Nth refresh instead.
 */
export class FramePacer {
  private readonly gaps = new Float64Array(WINDOW_TICKS);
  private filled = 0;
  private refreshMs = 0;
  private lastTickMs = -1;

  /** Call once per animation frame, rendered or not. */
  public observe(timestampMs: number): void {
    const gap = timestampMs - this.lastTickMs;
    const first = this.lastTickMs < 0;
    this.lastTickMs = timestampMs;
    if (first || gap <= 0) return;
    this.gaps[this.filled++] = gap;
    if (this.filled < WINDOW_TICKS) return;
    // The median ignores both jitter and the occasional late frame.
    this.gaps.sort();
    this.refreshMs = this.gaps[WINDOW_TICKS / 2]!;
    this.filled = 0;
  }

  public shouldRender(elapsedMs: number, targetFps: number): boolean {
    if (targetFps <= 0) return true;
    if (this.refreshMs === 0) return elapsedMs >= (1000 / targetFps) * 0.55;
    // Half a refresh of slack absorbs timestamp jitter in either direction.
    return elapsedMs >= (refreshesPerFrame(this.refreshMs, targetFps) - 0.5) * this.refreshMs;
  }
}
