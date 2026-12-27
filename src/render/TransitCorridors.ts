import * as THREE from 'three';
import type { ParsedTransitRoutes } from '../world/traffic/PublicTransport.ts';
import { PlatformClearance, type TramPlatform } from '../world/traffic/TramPlatforms.ts';

const WIRE_HEIGHT = 5.17;
const WIRE_OFFSET = 0.32;
const CAPACITY = 4096;

function pool(name: string, color: number): THREE.InstancedMesh<THREE.BoxGeometry, THREE.MeshBasicMaterial> {
  const mesh = new THREE.InstancedMesh(
    new THREE.BoxGeometry(), new THREE.MeshBasicMaterial({ color }), CAPACITY,
  );
  mesh.name = name;
  mesh.count = 0;
  mesh.frustumCulled = false;
  mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  return mesh;
}

/** Bounded visual pools following the same elevated KTRN polylines as vehicles. */
export class TransitCorridors {
  readonly platforms = pool('tram_platforms', 0xa89c85);
  private readonly clearance: PlatformClearance;
  private lastVersion = -1;
  private readonly primary = { length: 0, shift: 0 };
  private readonly opposite = { length: 0, shift: 0 };
  private readonly incline = new THREE.Matrix4();
  private readonly stops: readonly TramPlatform[];
  readonly rails = pool('tram_rails', 0x777e87);
  readonly wires = pool('trolley_wires', 0x34323c);
  private readonly routes: ParsedTransitRoutes;
  private readonly start = new THREE.Vector3();
  private readonly end = new THREE.Vector3();
  private readonly tangent = new THREE.Vector3();
  private readonly axis = new THREE.Vector3(0, 0, 1);
  private readonly rotation = new THREE.Quaternion();
  private readonly scale = new THREE.Vector3();
  private readonly matrix = new THREE.Matrix4();
  private lastX = Infinity;
  private lastZ = Infinity;
  private lastRadius = 0;

  constructor(routes: ParsedTransitRoutes, stops: readonly TramPlatform[] = [], clearance = new PlatformClearance()) {
    this.clearance = clearance;
    this.stops = stops;
    this.routes = routes;
  }

  private offsetPoint(out: THREE.Vector3, i: number, first: number, last: number, width: number, height: number): void {
    const p = this.routes.points;
    const a = Math.max(first, i - 3);
    const b = Math.min(last, i + 3);
    const dx = p[b]! - p[a]!;
    const dz = p[b + 2]! - p[a + 2]!;
    const f = width / Math.max(0.001, Math.hypot(dx, dz));
    out.set(p[i]! - dz * f, p[i + 1]! + height, p[i + 2]! + dx * f);
  }

  // Interpolate the actual wire endpoints, including lateral shifts at bends.
  contact(route: number, distance: number, dir: number, side: number, out: THREE.Vector3): void {
    const r = this.routes;
    const first = r.pointOffset[route]!;
    const last = first + r.pointCountPerRoute[route]! - 1;
    const d = THREE.MathUtils.clamp(distance - dir * 4.4, 0, r.lengthMeters[route]!);
    let low = first;
    let high = last;
    while (high - low > 1) {
      const mid = (low + high) >>> 1;
      if (r.cumDist[mid]! < d) low = mid;
      else high = mid;
    }
    const width = WIRE_OFFSET * dir * side;
    this.offsetPoint(out, low * 3, first * 3, last * 3, width, WIRE_HEIGHT);
    this.offsetPoint(this.end, high * 3, first * 3, last * 3, width, WIRE_HEIGHT);
    const span = r.cumDist[high]! - r.cumDist[low]!;
    out.lerp(this.end, (d - r.cumDist[low]!) / Math.max(0.001, span));
  }

  update(x: number, z: number, radius: number): void {
    if (this.lastVersion === this.clearance.version && radius === this.lastRadius &&
        Math.abs(x - this.lastX) < 25 && Math.abs(z - this.lastZ) < 25) return;
    this.lastVersion = this.clearance.version;
    this.lastX = x;
    this.lastZ = z;
    this.lastRadius = radius;
    this.platforms.count = 0;
    for (const stop of this.stops) {
      if ((stop.x - x) ** 2 + (stop.z - z) ** 2 > radius ** 2 || this.platforms.count >= CAPACITY) continue;
      this.clearance.fit(stop, 1, this.primary);
      this.opposite.length = 0;
      if (stop.reversible && this.primary.length < 14) this.clearance.fit(stop, -1, this.opposite);
      const flip = this.opposite.length > this.primary.length;
      const { length, shift } = flip ? this.opposite : this.primary;
      if (!length) continue;
      const offset = flip ? -2.95 : 2.95;
      this.matrix.makeRotationY(stop.yaw).multiply(this.incline.makeRotationZ(stop.slope));
      this.matrix.scale(this.scale.set(length, 0.32, 2.8));
      this.matrix.setPosition(
        stop.x + stop.nx * offset + stop.nz * shift,
        stop.y - 0.01 + Math.tan(stop.slope) * shift,
        stop.z + stop.nz * offset - stop.nx * shift,
      );
      this.platforms.setMatrixAt(this.platforms.count++, this.matrix);
    }
    this.platforms.instanceMatrix.needsUpdate = true;
    this.rails.count = this.wires.count = 0;
    const r = this.routes;
    for (let k = 0; k < r.routeCount; k++) {
      const mode = r.mode[k]!;
      if (mode !== 2 && mode !== 4 && mode !== 5) continue;
      const wire = mode === 2;
      const mesh = wire ? this.wires : this.rails;
      const reach = wire ? radius * 0.65 : radius;
      if (r.minX[k]! > x + reach || r.maxX[k]! < x - reach ||
          r.minZ[k]! > z + reach || r.maxZ[k]! < z - reach) continue;
      const first = r.pointOffset[k]! * 3;
      const last = first + (r.pointCountPerRoute[k]! - 1) * 3;
      const p = r.points;
      for (let i = first; i < last && mesh.count < CAPACITY; i += 3) {
        const dx = (p[i]! + p[i + 3]!) * 0.5 - x;
        const dz = (p[i + 2]! + p[i + 5]!) * 0.5 - z;
        if (dx * dx + dz * dz > reach * reach) continue;
        for (let side = -1; side <= 1; side += 2) {
          const width = side * (wire ? WIRE_OFFSET : 0.762);
          // KTRN tram centres follow the rail head. Trolley poles end 5.17 m above the route.
          const height = wire ? WIRE_HEIGHT : -0.0425;
          this.offsetPoint(this.start, i, first, last, width, height);
          this.offsetPoint(this.end, i + 3, first, last, width, height);
          this.tangent.subVectors(this.end, this.start);
          const length = this.tangent.length();
          if (length < 0.01 || mesh.count >= CAPACITY) continue;
          this.rotation.setFromUnitVectors(this.axis, this.tangent.normalize());
          const size = wire ? 0.036 : 0.085;
          this.scale.set(size, size, length + size);
          this.matrix.compose(this.start.lerp(this.end, 0.5), this.rotation, this.scale);
          mesh.setMatrixAt(mesh.count++, this.matrix);
        }
      }
    }
    this.rails.instanceMatrix.needsUpdate = true;
    this.wires.instanceMatrix.needsUpdate = true;
  }

  dispose(): void {
    for (const mesh of [this.rails, this.wires, this.platforms]) {
      mesh.removeFromParent();
      mesh.geometry.dispose();
      mesh.material.dispose();
      mesh.dispose();
    }
  }
}
