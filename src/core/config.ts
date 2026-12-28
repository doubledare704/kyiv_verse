export interface CoreConfig {
  /** Fixed physics/gameplay simulation timestep in seconds (60 Hz). */
  readonly fixedDt: number;
  /** Maximum frame delta accepted before clamping to prevent spiral of death. */
  readonly maxFrameDelta: number;
  /** Maximum fixed simulation ticks executed in a single animation frame. */
  readonly maxFixedStepsPerFrame: number;
  /** Target render/tick cap when the browser window is focused (0 = uncapped). */
  readonly maxFps: number;
  /** Target render/tick cap when the browser window is unfocused. */
  readonly blurredFps: number;
}

export const DEFAULT_CORE_CONFIG: CoreConfig = {
  fixedDt: 1 / 60,
  maxFrameDelta: 0.1,
  maxFixedStepsPerFrame: 5,
  maxFps: 60,
  blurredFps: 15,
};
