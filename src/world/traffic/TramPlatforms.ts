import type { ParsedPropTile } from '../environment/EnvironmentTypes.ts';
import { sampleTramPose, type ParsedTransitRoutes } from './PublicTransport.ts';

export interface TramPlatform {
  readonly x: number;
  readonly y: number;
  readonly z: number;
  readonly nx: number;
  readonly nz: number;
  readonly yaw: number;
  readonly slope: number;
  readonly reversible: boolean;
}

// A tram_stop node often sits directly on a rail. Choose the outside of
// parallel tracks so the boarding area stays clear of both running lines.
export function tramPlatforms(routes: ParsedTransitRoutes): TramPlatform[] {
  const stops: TramPlatform[] = [];
  const pos = { x: 0, y: 0, z: 0 };
  const dir = { ...pos };
  const rear = { ...pos };
  for (let r = 0; r < routes.routeCount; r++) {
    if (routes.mode[r]! < 4) continue;
    for (let s = 0; s < routes.stopCountPerRoute[r]!; s++) {
      const d = routes.stopDists[routes.stopOffset[r]! + s]!;
      sampleTramPose(routes, r, d, pos, dir, rear);
      const { x, y, z } = pos;
      const length = Math.hypot(dir.x, dir.z);
      if (!length || stops.some(p => Math.hypot(x - p.x, z - p.z) < 2)) continue;
      let nx = -dir.z / length;
      let nz = dir.x / length;
      let left = Infinity;
      let right = Infinity;
      for (let k = 0; k < routes.routeCount; k++) {
        if (routes.mode[k]! < 4 || routes.minX[k]! > x + 10 || routes.maxX[k]! < x - 10 ||
            routes.minZ[k]! > z + 10 || routes.maxZ[k]! < z - 10) continue;
        const first = routes.pointOffset[k]! * 3;
        const end = first + routes.pointCountPerRoute[k]! * 3;
        for (let i = first; i < end; i += 3) {
          const dx = routes.points[i]! - x;
          const dz = routes.points[i + 2]! - z;
          if (Math.abs(dx * nz - dz * nx) > 7 || Math.abs(routes.points[i + 1]! - y) > 2) continue;
          const lateral = dx * nx + dz * nz;
          if (lateral > 1) right = Math.min(right, lateral);
          if (lateral < -1) left = Math.min(left, -lateral);
        }
      }
      if (Math.max(left, right) < 5.5) continue;
      if (right < left) {
        nx = -nx;
        nz = -nz;
      }
      stops.push({
        x, y, z, nx, nz, yaw: Math.atan2(nx, nz),
        slope: Math.atan2(dir.y, length) * (right < left ? -1 : 1),
        reversible: Math.min(left, right) >= 5.5,
      });
    }
  }
  return stops;
}

interface Obstacle {
  readonly x: number;
  readonly z: number;
  readonly radius: number;
}

export class PlatformClearance {
  private readonly obstacles = new Map<string, Obstacle[]>();
  private revision = 0;

  get version(): number {
    return this.revision;
  }

  addTile(tile: ParsedPropTile): void {
    const items: Obstacle[] = [];
    for (let i = 0; i < tile.propCount; i++) {
      const kind = tile.propKind[i]!;
      if (kind !== 13 && kind !== 14 && kind !== 15) continue;
      items.push({
        x: tile.propPos[3 * i]!,
        z: tile.propPos[3 * i + 2]!,
        radius: (kind === 15 ? 3.7 : 2.7) * tile.propScale[i]!,
      });
    }
    this.obstacles.set(tile.id, items);
    this.revision++;
  }

  removeTile(id: string): void {
    if (this.obstacles.delete(id)) this.revision++;
  }

  fit(stop: TramPlatform, side: number, out: { length: number; shift: number }): void {
    let min = -7;
    let max = 7;
    for (const items of this.obstacles.values()) {
      for (const item of items) {
        const dx = item.x - stop.x;
        const dz = item.z - stop.z;
        const lateral = Math.abs(dx * stop.nx + dz * stop.nz - 2.75 * side);
        if (lateral > item.radius + 1.4) continue;
        const along = dx * stop.nz - dz * stop.nx;
        if (along > 0) max = Math.min(max, along - item.radius);
        else min = Math.max(min, along + item.radius);
      }
    }
    out.length = max - min < 4 ? 0 : max - min;
    out.shift = (min + max) / 2;
  }
}
