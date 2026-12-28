import type { IPhysicsWorld, MutableRaycastHit, MutableVec3 } from '../../physics/contracts.ts';

export type StreetGrade = (x: number, y: number, z: number, normal: MutableVec3) => boolean;

/** Only trust shallow terrain near the exported ground height. Cars, roofs and bridges are excluded. */
export function createStreetGrade(world: Pick<IPhysicsWorld, 'raycastInto'>): StreetGrade {
  const origin = { x: 0, y: 0, z: 0 };
  const down = { x: 0, y: -1, z: 0 };
  const hit: MutableRaycastHit = {
    point: { x: 0, y: 0, z: 0 }, normal: { x: 0, y: 1, z: 0 },
    distance: 0, surfaceTag: 'terrain',
  };
  return (x, y, z, normal) => {
    origin.x = x;
    origin.y = y + 0.65;
    origin.z = z;
    if (!world.raycastInto(origin, down, 1.3, hit) ||
        hit.surfaceTag !== 'terrain' || hit.normal.y < 0.96) return false;
    normal.x = hit.normal.x;
    normal.y = hit.normal.y;
    normal.z = hit.normal.z;
    return true;
  };
}
