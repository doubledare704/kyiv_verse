import { Vector4 } from 'three';
import type { Season } from '../world/environment/EnvironmentTypes.ts';

const WEIGHTS: Readonly<Record<Season, Vector4>> = {
  spring: new Vector4(1, 0, 0, 0),
  summer: new Vector4(0, 1, 0, 0),
  autumn: new Vector4(0, 0, 1, 0),
  winter: new Vector4(0, 0, 0, 1),
};

export class SeasonBlend {
  private readonly start = new Vector4();
  private progress = 1;
  private readonly weights: Vector4;
  private target: Season;

  constructor(weights: Vector4, initial: Season) {
    this.weights = weights.copy(WEIGHTS[initial]);
    this.target = initial;
  }

  get season(): Season {
    return this.target;
  }

  get hideFlowers(): boolean {
    return this.weights.w === 1;
  }

  set(season: Season, animate: boolean): void {
    this.target = season;
    this.start.copy(this.weights);
    this.progress = animate ? 0 : 1;
    if (!animate) this.weights.copy(WEIGHTS[season]);
  }

  advance(dt: number): void {
    if (this.progress === 1) return;
    const t = Math.min(1, this.progress + dt / 1.5);
    this.progress = t;
    this.weights.lerpVectors(this.start, WEIGHTS[this.target], t * t * (3 - 2 * t));
  }
}
