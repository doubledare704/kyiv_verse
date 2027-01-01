import { markInstances } from './InstancedPool.ts';
import * as THREE from 'three';
import { routeDistance, TRANSIT_MAX_AGENTS, type ParsedTransitRoutes } from '../world/traffic/PublicTransport.ts';
import { PlatformClearance, type TramPlatform } from '../world/traffic/TramPlatforms.ts';

const WIRE_HEIGHT = 5.17;
const WIRE_OFFSET = 0.32;
const LONGEST_ARM = 11; // ARM in roadside.py and its reach past the wires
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
  private readonly platformsRange = { start: 0, count: 0 };
  readonly platforms = pool('tram_platforms', 0xa89c85);
  private readonly clearance: PlatformClearance;
  private lastVersion = -1;
  private readonly primary = { length: 0, shift: 0 };
  private readonly opposite = { length: 0, shift: 0 };
  private readonly incline = new THREE.Matrix4();
  private readonly stops: readonly TramPlatform[];
  private readonly railsRange = { start: 0, count: 0 };
  readonly rails = pool('tram_rails', 0x777e87);
  readonly wheels = new THREE.InstancedMesh(
    new THREE.CylinderGeometry(0.29, 0.29, 0.135, 12),
    new THREE.MeshBasicMaterial({ color: 0x363944 }), TRANSIT_MAX_AGENTS * 4);
  private readonly supportsRange = { start: 0, count: 0 };
  readonly supports = pool('trolley_supports', 0x575864);
  private readonly sag: Float32Array;
  private readonly poles: Float32Array;
  private readonly wiresRange = { start: 0, count: 0 };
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

  constructor(routes: ParsedTransitRoutes, stops: readonly TramPlatform[] = [], clearance = new PlatformClearance(),
    poles: Float32Array = new Float32Array()) {
    this.poles = poles;
    this.wheels.name = 'tram_wheels';
    this.wheels.frustumCulled = false;
    this.wheels.count = 0;
    this.clearance = clearance;
    this.stops = stops;
    this.routes = routes;
    this.sag = new Float32Array(routes.cumDist.length);
    for (let k = 0; k < routes.routeCount; k++) {
      if (routes.mode[k] !== 2) continue;
      let anchor = routes.pointOffset[k]!;
      const last = anchor + routes.pointCountPerRoute[k]! - 1;
      const d = routes.cumDist;
      for (let j = anchor + 1; j <= last; j++) {
        if (j !== last && d[j]! - d[anchor]! < 28) continue;
        const span = d[j]! - d[anchor]!;
        for (let i = anchor + 1; i < j; i++) {
          const t = (d[i]! - d[anchor]!) / Math.max(span, 0.001);
          this.sag[i] = Math.min(0.14, span * 0.005) * 4 * t * (1 - t);
        }
        anchor = j;
      }
    }
  }

  private offsetPoint(out: THREE.Vector3, i: number, first: number, last: number, width: number, height: number): void {
    const p = this.routes.points;
    const closed = p[first] === p[last] && p[first + 2] === p[last + 2];
    const a = i > first ? i - 3 : closed ? last - 3 : first;
    const b = i < last ? i + 3 : closed ? first + 3 : last;
    const dx = p[b]! - p[a]!;
    const dz = p[b + 2]! - p[a + 2]!;
    const f = width / Math.max(0.001, Math.hypot(dx, dz));
    out.set(p[i]! - dz * f, p[i + 1]! + height - (height === WIRE_HEIGHT ? this.sag[i / 3]! : 0), p[i + 2]! + dx * f);
  }

  /** Each record is the foot of a pole and the far end of its arm, or of the cable to the pole across the street. */
  private addSupports(x: number, z: number, reach: number): void {
    const p = this.poles;
    for (let i = 0; i < p.length && this.supports.count + 2 <= CAPACITY; i += 6) {
      if ((p[i]! - x) ** 2 + (p[i + 2]! - z) ** 2 > reach * reach) continue;
      const top = p[i + 4]!;
      const height = top - p[i + 1]! + 0.06;
      this.matrix.makeScale(0.13, height, 0.13).setPosition(p[i]!, p[i + 1]! + height / 2, p[i + 2]!);
      this.supports.setMatrixAt(this.supports.count++, this.matrix);
      this.start.set(p[i]!, top, p[i + 2]!);
      this.tangent.set(p[i + 3]!, top, p[i + 5]!).sub(this.start);
      const length = this.tangent.length();
      if (length < 0.01) continue; // the cable belongs to the other pole
      const cable = length > LONGEST_ARM;
      this.rotation.setFromUnitVectors(this.axis, this.tangent.normalize());
      this.start.addScaledVector(this.tangent, length / 2);
      this.matrix.compose(this.start, this.rotation, this.scale.set(cable ? 0.036 : 0.09, cable ? 0.036 : 0.12, length));
      this.supports.setMatrixAt(this.supports.count++, this.matrix);
    }
  }

  // Solve the GLB rod length against the same piecewise-linear wire used for drawing.
  collector(route: number, distance: number, dir: number, side: number,
    transform: THREE.Matrix4, out: THREE.Vector3): void {
    this.start.set(side * WIRE_OFFSET, 3.32, -0.2).applyMatrix4(transform);
    let lo = 0;
    let hi = this.routes.loop[route] ? 8 : Math.min(8, dir > 0 ? distance : this.routes.lengthMeters[route]! - distance);
    for (let i = 0; i < 12; i++) {
      const lag = (lo + hi) * 0.5;
      this.trackPoint(route, distance - dir * lag, WIRE_OFFSET * dir * side, WIRE_HEIGHT, out);
      if (out.distanceToSquared(this.start) < 4.6 ** 2 + 1.85 ** 2) lo = lag;
      else hi = lag;
    }
  }

  addWheels(route: number, distance: number): void {
    const modern = this.routes.mode[route] === 5;
    for (let axle = -1; axle <= 1; axle += 2) {
      for (let side = -1; side <= 1; side += 2) {
        const d = distance + axle * (modern ? 8.2 : 4);
        this.trackPoint(route, d, side * 0.762, 0, this.start);
        this.trackPoint(route, d, -side * 0.762, 0, this.tangent);
        this.tangent.sub(this.start).normalize();
        this.matrix.makeRotationY(Math.atan2(-this.tangent.z, this.tangent.x))
          .multiply(this.incline.makeRotationZ(Math.PI / 2));
        this.start.y += 0.29;
        this.wheels.setMatrixAt(this.wheels.count++, this.matrix.setPosition(this.start));
      }
    }
  }

  private trackPoint(route: number, distance: number, width: number, height: number, out: THREE.Vector3): void {
    const r = this.routes;
    const first = r.pointOffset[route]!;
    const last = first + r.pointCountPerRoute[route]! - 1;
    const d = routeDistance(r, route, distance);
    let low = first;
    let high = last;
    while (high - low > 1) {
      const mid = (low + high) >>> 1;
      if (r.cumDist[mid]! < d) low = mid;
      else high = mid;
    }
    this.offsetPoint(out, low * 3, first * 3, last * 3, width, height);
    this.offsetPoint(this.end, high * 3, first * 3, last * 3, width, height);
    const span = r.cumDist[high]! - r.cumDist[low]!;
    out.lerp(this.end, (d - r.cumDist[low]!) / Math.max(0.001, span));
  }

  // Test the actual trimmed deck in its local frame, including streamed obstructions.
  boardingSide(x: number, y: number, z: number, yaw: number): number {
    const m = this.platforms.instanceMatrix.array;
    for (let i = 0; i < this.platforms.count * 16; i += 16) {
      const dx = m[i + 12]! - x;
      const dy = m[i + 13]! - y;
      const dz = m[i + 14]! - z;
      const length = Math.hypot(m[i]!, m[i + 1]!, m[i + 2]!);
      const along = (dx * m[i]! + dy * m[i + 1]! + dz * m[i + 2]!) / length;
      const height = (dx * m[i + 4]! + dy * m[i + 5]! + dz * m[i + 6]!) / 0.32;
      const lateral = dx * Math.cos(yaw) - dz * Math.sin(yaw);
      if (Math.abs(along) + 0.7 <= length / 2 && Math.abs(height) < 0.25 &&
          Math.abs(Math.abs(lateral) - 2.75) < 0.22) return Math.sign(lateral);
    }
    return 0;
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
      const offset = flip ? -2.75 : 2.75;
      this.matrix.makeRotationY(stop.yaw).multiply(this.incline.makeRotationZ(stop.slope));
      this.matrix.scale(this.scale.set(length, 0.32, 2.8));
      this.matrix.setPosition(
        stop.x + stop.nx * offset + stop.nz * shift,
        stop.y - 0.01 + Math.tan(stop.slope) * shift,
        stop.z + stop.nz * offset - stop.nx * shift,
      );
      this.platforms.setMatrixAt(this.platforms.count++, this.matrix);
    }
    markInstances(this.platforms.instanceMatrix, this.platforms.count, this.platformsRange);
    this.rails.count = this.wires.count = this.supports.count = 0;
    this.addSupports(x, z, radius * 0.65);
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
    markInstances(this.rails.instanceMatrix, this.rails.count, this.railsRange);
    markInstances(this.supports.instanceMatrix, this.supports.count, this.supportsRange);
    markInstances(this.wires.instanceMatrix, this.wires.count, this.wiresRange);
  }

  dispose(): void {
    for (const mesh of [this.rails, this.wires, this.supports, this.platforms, this.wheels]) {
      mesh.removeFromParent();
      mesh.geometry.dispose();
      mesh.material.dispose();
      mesh.dispose();
    }
  }
}
