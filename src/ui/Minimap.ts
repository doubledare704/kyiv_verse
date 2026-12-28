import type { RenderFrameSnapshot } from '../render/types.ts';
import type { WorldManifest } from '../world/manifest.ts';
import { METRO_LINE_BY_ID, METRO_STATIONS } from '../world/metroStations.ts';
import type { PublicTransportSimulation } from '../world/traffic/PublicTransport.ts';
import { FLAG_BRIDGE, type RoadGraph } from '../world/traffic/RoadGraph.ts';

export type MinimapMode = 'normal' | 'wide' | 'hidden';

export interface RadarPoint {
  x: number;
  y: number;
}

interface MinimapLandmark {
  readonly id: string;
  readonly x: number;
  readonly z: number;
  readonly isBridge: boolean;
}

const SIZE_PX = 184;
const RADIUS_PX = SIZE_PX * 0.5;
const INNER_RADIUS_PX = RADIUS_PX - 11;
const MIN_REDRAW_INTERVAL = 1 / 30;
const BASE_RANGE_M = 220;
const MAX_SPEED_RANGE_M = 520;
const WIDE_RANGE_M = 750;

/**
 * Stylized Kyiv Dnipro River channel (world meters: +X east, -Z north),
 * aligned with the released bridge chunk bounds in `public/world/manifest.json`.
 */
const DNIPRO_WEST_BANK: readonly (readonly [number, number])[] = [
  [520, -7800],
  [580, -6100],
  [650, -5150],
  [900, -4320],
  [520, -3300],
  [180, -2700],
  [620, -1400],
  [1800, -650],
  [2440, 220],
  [2800, 1100],
  [3350, 1980],
  [3640, 3150],
  [3100, 4400],
  [2840, 5350],
  [3100, 6800],
  [3600, 8200],
];

const DNIPRO_EAST_BANK: readonly (readonly [number, number])[] = [
  [1250, -7800],
  [1300, -6100],
  [1190, -5080],
  [1850, -4300],
  [2400, -3200],
  [2900, -2200],
  [3350, -1100],
  [3800, -400],
  [4120, 240],
  [4300, 1100],
  [4680, 1980],
  [4980, 3150],
  [4920, 4400],
  [5120, 5350],
  [5300, 6800],
  [5750, 8200],
];

/** Trukhaniv Island approximate polygon for immediate Kyiv silhouette recognition. */
const TRUKHANIV_ISLAND: readonly (readonly [number, number])[] = [
  [920, -3100],
  [1450, -3300],
  [2000, -2700],
  [2250, -1800],
  [2550, -850],
  [2150, -650],
  [1450, -1150],
  [900, -2050],
];

/** Hydropark / Venetian Island approximate polygon. */
const HYDROPARK_ISLAND: readonly (readonly [number, number])[] = [
  [2800, -420],
  [3550, -450],
  [3780, 240],
  [3450, 950],
  [2980, 520],
  [2720, -80],
];

/**
 * Projects a Kyiv world coordinate onto the rotating GTA-style radar canvas.
 * World convention: North is -Z, East is +X; `cameraYaw = 0` looks North (-Z).
 */
export function worldToRadar(
  worldX: number,
  worldZ: number,
  originX: number,
  originZ: number,
  cameraYaw: number,
  scale: number,
  out: RadarPoint,
): RadarPoint {
  const dx = worldX - originX;
  const dz = worldZ - originZ;
  const cos = Math.cos(cameraYaw);
  const sin = Math.sin(cameraYaw);
  out.x = (dx * cos - dz * sin) * scale;
  out.y = (dx * sin + dz * cos) * scale;
  return out;
}

/**
 * Canvas angle (radians, 0 = right, -PI/2 = top) pointing toward true North (-Z).
 */
export function northRimAngle(cameraYaw: number): number {
  return Math.atan2(-Math.cos(cameraYaw), Math.sin(cameraYaw));
}

function clamp(v: number, lo: number, hi: number): number {
  return v < lo ? lo : v > hi ? hi : v;
}

/**
 * GTA-style circular rotating radar minimap in the bottom-left corner.
 * Reads only immutable frame snapshots, streamed `RoadGraph` tiles, and
 * active `PublicTransportSimulation` agents. Zero per-frame allocations.
 */
export class Minimap {
  private readonly container: HTMLElement | null;
  private readonly canvas: HTMLCanvasElement | null;
  private readonly ctx: CanvasRenderingContext2D | null;
  private readonly landmarks: MinimapLandmark[] = [];

  private mode: MinimapMode = 'normal';
  private currentRange = BASE_RANGE_M;
  private lastDrawTime = -1;
  private readonly scratchPoint: RadarPoint = { x: 0, y: 0 };

  constructor(container: HTMLElement | null, canvas: HTMLCanvasElement | null) {
    this.container = container;
    this.canvas = canvas;
    this.ctx = canvas ? canvas.getContext('2d') : null;

    if (this.canvas && this.ctx) {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.canvas.width = Math.round(SIZE_PX * dpr);
      this.canvas.height = Math.round(SIZE_PX * dpr);
      this.canvas.style.width = `${SIZE_PX}px`;
      this.canvas.style.height = `${SIZE_PX}px`;
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
  }

  setLandmarks(manifest: WorldManifest): void {
    this.landmarks.length = 0;
    for (const chunk of manifest.chunks) {
      if (!chunk.id.startsWith('landmark_')) continue;
      if (chunk.id === 'landmark_surrounding_buildings') continue;
      const b = chunk.bounds;
      const x = (b.min.x + b.max.x) * 0.5;
      const z = (b.min.z + b.max.z) * 0.5;
      const isBridge =
        chunk.id.includes('bridge') ||
        chunk.id.includes('paton') ||
        chunk.id.includes('pivdennyi') ||
        chunk.id.includes('pivnichnyi') ||
        chunk.id.includes('darnyts') ||
        chunk.id.includes('podilskyi') ||
        chunk.id.includes('rybalskyi') ||
        chunk.id.includes('metro') ||
        chunk.id.includes('parkovyi') ||
        chunk.id.includes('glass') ||
        chunk.id.includes('venetian') ||
        chunk.id.includes('havanskyi');
      this.landmarks.push({ id: chunk.id, x, z, isBridge });
    }
  }

  getMode(): MinimapMode {
    return this.mode;
  }

  cycleMode(): MinimapMode {
    if (this.mode === 'normal') {
      this.mode = 'wide';
    } else if (this.mode === 'wide') {
      this.mode = 'hidden';
    } else {
      this.mode = 'normal';
    }
    if (this.container) {
      this.container.style.display = this.mode === 'hidden' ? 'none' : 'block';
    }
    this.lastDrawTime = -1;
    return this.mode;
  }

  update(
    snapshot: RenderFrameSnapshot,
    roadGraph: RoadGraph | null,
    transitSim: PublicTransportSimulation | null,
  ): void {
    if (this.mode === 'hidden' || !this.ctx) {
      return;
    }

    const dt = clamp(snapshot.dt, 0.001, 0.1);
    const speed = Math.hypot(
      snapshot.playerVelocity.x,
      snapshot.playerVelocity.y,
      snapshot.playerVelocity.z,
    );
    const targetRange =
      this.mode === 'wide'
        ? WIDE_RANGE_M
        : BASE_RANGE_M + clamp((speed - 6) / 38, 0, 1) * (MAX_SPEED_RANGE_M - BASE_RANGE_M);
    this.currentRange += (targetRange - this.currentRange) * (1 - Math.exp(-3.5 * dt));

    if (this.lastDrawTime >= 0 && snapshot.time - this.lastDrawTime < MIN_REDRAW_INTERVAL) {
      return;
    }
    this.lastDrawTime = snapshot.time;

    const ctx = this.ctx;
    const cx = RADIUS_PX;
    const cy = RADIUS_PX;
    const px = snapshot.playerPosition.x;
    const pz = snapshot.playerPosition.z;
    const camYaw = snapshot.cameraYaw ?? 0;
    const scale = INNER_RADIUS_PX / this.currentRange;
    const rangeSq = (this.currentRange * 1.15) ** 2;

    ctx.clearRect(0, 0, SIZE_PX, SIZE_PX);

    // Outer dark bezel
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, RADIUS_PX - 1, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(10, 15, 26, 0.88)';
    ctx.fill();
    ctx.restore();

    // Clipped radar interior
    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, INNER_RADIUS_PX, 0, Math.PI * 2);
    ctx.clip();

    // Background slate
    ctx.fillStyle = '#111827';
    ctx.fillRect(0, 0, SIZE_PX, SIZE_PX);

    // Subtle distance rings
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.12)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, INNER_RADIUS_PX * 0.5, 0, Math.PI * 2);
    ctx.stroke();

    // Apply radar camera rotation around center so "up" matches camera forward
    ctx.save();
    ctx.translate(cx, cy);

    // Layer 1: Dnipro River & islands
    this.drawDnipro(ctx, px, pz, camYaw, scale);

    // Layer 2: Streamed road network (minor roads first, major/bridges on top)
    if (roadGraph) {
      this.drawRoads(ctx, roadGraph, px, pz, camYaw, scale, rangeSq);
    }

    // Layer 3: Landmarks & bridges
    for (let i = 0; i < this.landmarks.length; i++) {
      const lm = this.landmarks[i]!;
      const dx = lm.x - px;
      const dz = lm.z - pz;
      if (dx * dx + dz * dz > rangeSq) continue;
      const p = worldToRadar(lm.x, lm.z, px, pz, camYaw, scale, this.scratchPoint);
      ctx.fillStyle = lm.isBridge ? 'rgba(125, 211, 252, 0.85)' : 'rgba(244, 114, 182, 0.9)';
      ctx.beginPath();
      ctx.arc(p.x, p.y, lm.isBridge ? 2.5 : 3.2, 0, Math.PI * 2);
      ctx.fill();
    }

    // Layer 3b: Kyiv Metro stations (line-colored M circles)
    for (let i = 0; i < METRO_STATIONS.length; i++) {
      const st = METRO_STATIONS[i]!;
      const dx = st.x - px;
      const dz = st.z - pz;
      if (dx * dx + dz * dz > rangeSq * 1.15) continue;
      const p = worldToRadar(st.x, st.z, px, pz, camYaw, scale, this.scratchPoint);
      ctx.beginPath();
      ctx.arc(p.x, p.y, 6, 0, Math.PI * 2);
      ctx.fillStyle = METRO_LINE_BY_ID[st.line].color;
      ctx.fill();
      ctx.lineWidth = 1.25;
      ctx.strokeStyle = '#ffffff';
      ctx.stroke();

      ctx.fillStyle = '#ffffff';
      ctx.font = '800 7px system-ui, -apple-system, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText('M', p.x, p.y + 0.5);
    }

    // Layer 4: Nearby public transport vehicles
    if (transitSim) {
      const agents = transitSim.getAgents();
      ctx.fillStyle = '#fbbf24';
      for (let i = 0; i < agents.length; i++) {
        const a = agents[i]!;
        if (!a.active) continue;
        const dx = a.currPos.x - px;
        const dz = a.currPos.z - pz;
        if (dx * dx + dz * dz > rangeSq) continue;
        const p = worldToRadar(a.currPos.x, a.currPos.z, px, pz, camYaw, scale, this.scratchPoint);
        ctx.beginPath();
        ctx.arc(p.x, p.y, 2.2, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Layer 5: Active web anchor pulse dot
    if (snapshot.webActive && snapshot.webAnchor) {
      const p = worldToRadar(
        snapshot.webAnchor.x,
        snapshot.webAnchor.z,
        px,
        pz,
        camYaw,
        scale,
        this.scratchPoint,
      );
      const pulse = 3.2 + Math.sin(snapshot.time * 12) * 1.1;
      ctx.strokeStyle = 'rgba(244, 63, 94, 0.7)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(p.x, p.y, pulse + 2, 0, Math.PI * 2);
      ctx.stroke();

      ctx.fillStyle = '#fb7185';
      ctx.beginPath();
      ctx.arc(p.x, p.y, 2.6, 0, Math.PI * 2);
      ctx.fill();
    }

    // Layer 6: Subtle camera FOV wedge pointing up
    const fovGrad = ctx.createRadialGradient(0, 0, 2, 0, 0, 34);
    fovGrad.addColorStop(0, 'rgba(226, 232, 240, 0.22)');
    fovGrad.addColorStop(1, 'rgba(226, 232, 240, 0.0)');
    ctx.fillStyle = fovGrad;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, 34, -Math.PI * 0.5 - 0.45, -Math.PI * 0.5 + 0.45);
    ctx.closePath();
    ctx.fill();

    // Layer 7: Player directional chevron
    const relX = Math.sin(snapshot.playerYaw - camYaw);
    const relY = Math.cos(snapshot.playerYaw - camYaw);
    const chevronAngle = Math.atan2(relY, relX) + Math.PI * 0.5;
    ctx.save();
    ctx.rotate(chevronAngle);
    ctx.fillStyle = '#f8fafc';
    ctx.strokeStyle = '#0f172a';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(0, -7.5);
    ctx.lineTo(5.2, 5.5);
    ctx.lineTo(0, 2.6);
    ctx.lineTo(-5.2, 5.5);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();

    ctx.restore(); // undo translate(cx, cy)
    ctx.restore(); // undo circle clip

    // Outer inner-rim ring
    ctx.strokeStyle = 'rgba(148, 163, 184, 0.32)';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(cx, cy, INNER_RADIUS_PX, 0, Math.PI * 2);
    ctx.stroke();

    // Outer momentum / flow progress ring
    const flowLevel = clamp(snapshot.flow ?? speed / 42, 0, 1);
    if (flowLevel > 0.01) {
      const start = -Math.PI * 0.5;
      ctx.strokeStyle = '#ef4444';
      ctx.lineWidth = 3;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.arc(cx, cy, INNER_RADIUS_PX + 4.5, start, start + Math.PI * 2 * flowLevel);
      ctx.stroke();
    }

    // Orbiting North ('N') badge on rim
    const nAngle = northRimAngle(camYaw);
    const nx = cx + Math.cos(nAngle) * (INNER_RADIUS_PX + 1);
    const ny = cy + Math.sin(nAngle) * (INNER_RADIUS_PX + 1);

    ctx.fillStyle = '#0f172a';
    ctx.strokeStyle = '#e2e8f0';
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.arc(nx, ny, 8.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#f8fafc';
    ctx.font = 'bold 10px system-ui, -apple-system, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('N', nx, ny + 0.5);
  }

  private drawDnipro(
    ctx: CanvasRenderingContext2D,
    px: number,
    pz: number,
    camYaw: number,
    scale: number,
  ): void {
    // River channel polygon (west bank forward, east bank backward)
    ctx.beginPath();
    for (let i = 0; i < DNIPRO_WEST_BANK.length; i++) {
      const pt = DNIPRO_WEST_BANK[i]!;
      const p = worldToRadar(pt[0], pt[1], px, pz, camYaw, scale, this.scratchPoint);
      if (i === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    }
    for (let i = DNIPRO_EAST_BANK.length - 1; i >= 0; i--) {
      const pt = DNIPRO_EAST_BANK[i]!;
      const p = worldToRadar(pt[0], pt[1], px, pz, camYaw, scale, this.scratchPoint);
      ctx.lineTo(p.x, p.y);
    }
    ctx.closePath();
    ctx.fillStyle = '#1d3a5c';
    ctx.fill();

    // Islands painted back over river water
    ctx.fillStyle = '#162432';
    this.fillWorldPolygon(ctx, TRUKHANIV_ISLAND, px, pz, camYaw, scale);
    this.fillWorldPolygon(ctx, HYDROPARK_ISLAND, px, pz, camYaw, scale);
  }

  private fillWorldPolygon(
    ctx: CanvasRenderingContext2D,
    poly: readonly (readonly [number, number])[],
    px: number,
    pz: number,
    camYaw: number,
    scale: number,
  ): void {
    ctx.beginPath();
    for (let i = 0; i < poly.length; i++) {
      const pt = poly[i]!;
      const p = worldToRadar(pt[0], pt[1], px, pz, camYaw, scale, this.scratchPoint);
      if (i === 0) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    }
    ctx.closePath();
    ctx.fill();
  }

  private drawRoads(
    ctx: CanvasRenderingContext2D,
    roadGraph: RoadGraph,
    px: number,
    pz: number,
    camYaw: number,
    scale: number,
    rangeSq: number,
  ): void {
    const pad = this.currentRange * 1.15;
    const minVisX = px - pad;
    const maxVisX = px + pad;
    const minVisZ = pz - pad;
    const maxVisZ = pz + pad;

    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    // Two-pass batching: minor streets first, then major avenues & bridges
    for (let pass = 0; pass < 2; pass++) {
      ctx.beginPath();
      for (const tile of roadGraph.getTiles()) {
        // Quick tile AABB rejection (KRGD tiles are 2100 m wide)
        if (
          tile.originX > maxVisX ||
          tile.originX + 2100 < minVisX ||
          tile.originZ > maxVisZ ||
          tile.originZ + 2100 < minVisZ
        ) {
          continue;
        }
        const laneCount = tile.laneCount;
        const pts = tile.points;
        for (let i = 0; i < laneCount; i++) {
          const rClass = tile.roadClass[i]!;
          const isBridge = (tile.flags[i]! & FLAG_BRIDGE) !== 0;
          const isMajor = rClass <= 1 || isBridge;
          if ((pass === 0) === isMajor) continue;

          // Only draw lane 0 of two-way pairs to avoid double-stroking
          if (tile.laneIndex[i]! > 0 && !isMajor) continue;

          const mdx = tile.midX[i]! - px;
          const mdz = tile.midZ[i]! - pz;
          if (mdx * mdx + mdz * mdz > rangeSq * 1.6) continue;

          const off = tile.pointOffset[i]!;
          const cnt = tile.pointCountPerLane[i]!;
          if (cnt < 2) continue;

          const p0 = worldToRadar(pts[off * 3]!, pts[off * 3 + 2]!, px, pz, camYaw, scale, this.scratchPoint);
          ctx.moveTo(p0.x, p0.y);
          const stride = cnt > 12 ? 2 : 1;
          for (let j = stride; j < cnt; j += stride) {
            const idx = (off + j) * 3;
            const pj = worldToRadar(pts[idx]!, pts[idx + 2]!, px, pz, camYaw, scale, this.scratchPoint);
            ctx.lineTo(pj.x, pj.y);
          }
          if ((cnt - 1) % stride !== 0) {
            const last = (off + cnt - 1) * 3;
            const pl = worldToRadar(pts[last]!, pts[last + 2]!, px, pz, camYaw, scale, this.scratchPoint);
            ctx.lineTo(pl.x, pl.y);
          }
        }
      }
      if (pass === 0) {
        ctx.strokeStyle = 'rgba(100, 116, 139, 0.38)';
        ctx.lineWidth = 1.0;
      } else {
        ctx.strokeStyle = 'rgba(203, 213, 225, 0.72)';
        ctx.lineWidth = 2.0;
      }
      ctx.stroke();
    }
  }

  dispose(): void {
    this.landmarks.length = 0;
  }
}
