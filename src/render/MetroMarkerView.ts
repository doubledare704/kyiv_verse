import * as THREE from 'three';
import {
  METRO_LINE_BY_ID,
  METRO_STATIONS,
  type MetroLineId,
  type MetroStation,
} from '../world/metroStations.ts';

interface MarkerSlot {
  readonly group: THREE.Group;
  readonly ring: THREE.Mesh;
  readonly beacon: THREE.Mesh;
  readonly sprite: THREE.Sprite;
  station: MetroStation | null;
}

const POOL_SIZE = 6;
const VISIBLE_RADIUS = 450;
const VISIBLE_RADIUS_SQ = VISIBLE_RADIUS * VISIBLE_RADIUS;

function createMetroEmblemTexture(color: string): THREE.CanvasTexture {
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (ctx) {
    ctx.clearRect(0, 0, size, size);
    ctx.beginPath();
    ctx.arc(size / 2, size / 2, 54, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.lineWidth = 8;
    ctx.strokeStyle = '#ffffff';
    ctx.stroke();

    ctx.fillStyle = '#ffffff';
    ctx.font = '800 66px system-ui, -apple-system, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('M', size / 2, size / 2 + 3);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * Renders surface `M` beacons and ground rings at nearby Kyiv Metro stations.
 * Uses unlit `MeshBasicMaterial` / `SpriteMaterial` so emblems stay bright in
 * the lightless painterly scene. Zero per-frame allocations.
 */
export class MetroMarkerView {
  readonly group: THREE.Group;

  private readonly ringGeo: THREE.RingGeometry;
  private readonly beaconGeo: THREE.CylinderGeometry;
  private readonly ringMats: Record<MetroLineId, THREE.MeshBasicMaterial>;
  private readonly beaconMats: Record<MetroLineId, THREE.MeshBasicMaterial>;
  private readonly spriteMats: Record<MetroLineId, THREE.SpriteMaterial>;
  private readonly emblemTextures: Record<MetroLineId, THREE.CanvasTexture>;
  private readonly slots: MarkerSlot[] = [];
  private readonly cachedY = new Map<string, number>();
  private readonly resolveGroundY: (x: number, z: number) => number | null;
  private readonly candidateIndices: number[] = [];
  private readonly candidateDists: number[] = [];

  constructor(resolveGroundY: (x: number, z: number) => number | null) {
    this.resolveGroundY = resolveGroundY;
    this.group = new THREE.Group();
    this.group.name = 'kyiv_metro_markers';

    this.ringGeo = new THREE.RingGeometry(4.2, 5.2, 32);
    this.ringGeo.rotateX(-Math.PI / 2);
    this.beaconGeo = new THREE.CylinderGeometry(0.18, 0.45, 7.5, 10, 1, true);

    this.emblemTextures = {
      red: createMetroEmblemTexture(METRO_LINE_BY_ID.red.color),
      blue: createMetroEmblemTexture(METRO_LINE_BY_ID.blue.color),
      green: createMetroEmblemTexture(METRO_LINE_BY_ID.green.color),
    };

    const makeRingMat = (color: number): THREE.MeshBasicMaterial =>
      new THREE.MeshBasicMaterial({
        color,
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.78,
        depthWrite: false,
      });

    const makeBeaconMat = (color: number): THREE.MeshBasicMaterial =>
      new THREE.MeshBasicMaterial({
        color,
        side: THREE.DoubleSide,
        transparent: true,
        opacity: 0.24,
        depthWrite: false,
      });

    const makeSpriteMat = (tex: THREE.CanvasTexture): THREE.SpriteMaterial =>
      new THREE.SpriteMaterial({
        map: tex,
        transparent: true,
        depthTest: true,
      });

    this.ringMats = {
      red: makeRingMat(METRO_LINE_BY_ID.red.colorHex),
      blue: makeRingMat(METRO_LINE_BY_ID.blue.colorHex),
      green: makeRingMat(METRO_LINE_BY_ID.green.colorHex),
    };
    this.beaconMats = {
      red: makeBeaconMat(METRO_LINE_BY_ID.red.colorHex),
      blue: makeBeaconMat(METRO_LINE_BY_ID.blue.colorHex),
      green: makeBeaconMat(METRO_LINE_BY_ID.green.colorHex),
    };
    this.spriteMats = {
      red: makeSpriteMat(this.emblemTextures.red),
      blue: makeSpriteMat(this.emblemTextures.blue),
      green: makeSpriteMat(this.emblemTextures.green),
    };

    for (let i = 0; i < POOL_SIZE; i++) {
      const slotGroup = new THREE.Group();
      slotGroup.visible = false;

      const ring = new THREE.Mesh(this.ringGeo, this.ringMats.green);
      ring.position.y = 0.18;
      slotGroup.add(ring);

      const beacon = new THREE.Mesh(this.beaconGeo, this.beaconMats.green);
      beacon.position.y = 3.85;
      slotGroup.add(beacon);

      const sprite = new THREE.Sprite(this.spriteMats.green);
      sprite.position.y = 8.4;
      sprite.scale.set(3.2, 3.2, 1);
      slotGroup.add(sprite);

      this.group.add(slotGroup);
      this.slots.push({ group: slotGroup, ring, beacon, sprite, station: null });
    }
  }

  update(playerX: number, playerY: number, playerZ: number, timeSec: number): void {
    this.candidateIndices.length = 0;
    this.candidateDists.length = 0;

    for (let i = 0; i < METRO_STATIONS.length; i++) {
      const s = METRO_STATIONS[i]!;
      const dx = s.x - playerX;
      const dz = s.z - playerZ;
      const d2 = dx * dx + dz * dz;
      if (d2 > VISIBLE_RADIUS_SQ) continue;

      let insertAt = this.candidateDists.length;
      if (insertAt < POOL_SIZE || d2 < this.candidateDists[POOL_SIZE - 1]!) {
        while (insertAt > 0 && d2 < this.candidateDists[insertAt - 1]!) {
          insertAt--;
        }
        this.candidateIndices.splice(insertAt, 0, i);
        this.candidateDists.splice(insertAt, 0, d2);
        if (this.candidateIndices.length > POOL_SIZE) {
          this.candidateIndices.length = POOL_SIZE;
          this.candidateDists.length = POOL_SIZE;
        }
      }
    }

    const pulse = 1 + Math.sin(timeSec * 3.2) * 0.08;
    const bob = Math.sin(timeSec * 2.1) * 0.45;

    for (let slotIdx = 0; slotIdx < POOL_SIZE; slotIdx++) {
      const slot = this.slots[slotIdx]!;
      const stIdx = this.candidateIndices[slotIdx];
      if (stIdx === undefined) {
        slot.group.visible = false;
        slot.station = null;
        continue;
      }

      const station = METRO_STATIONS[stIdx]!;
      let groundY = this.cachedY.get(station.id);
      if (groundY === undefined) {
        const resolved = this.resolveGroundY(station.x, station.z);
        if (resolved !== null) {
          groundY = resolved;
          this.cachedY.set(station.id, resolved);
        } else {
          groundY = playerY;
        }
      }

      if (slot.station !== station) {
        slot.station = station;
        slot.ring.material = this.ringMats[station.line];
        slot.beacon.material = this.beaconMats[station.line];
        slot.sprite.material = this.spriteMats[station.line];
      }

      // At street level the physical entrance signs take over from the beacon.
      slot.group.visible = station.id !== 'zoloti_vorota' ||
        this.candidateDists[slotIdx]! > 45 * 45 || playerY > groundY + 20;
      slot.group.position.set(station.x, groundY, station.z);
      slot.ring.scale.set(pulse, 1, pulse);
      slot.sprite.position.y = 8.4 + bob;
    }
  }

  dispose(): void {
    this.ringGeo.dispose();
    this.beaconGeo.dispose();
    for (const key of ['red', 'blue', 'green'] as const) {
      this.ringMats[key].dispose();
      this.beaconMats[key].dispose();
      this.spriteMats[key].dispose();
      this.emblemTextures[key].dispose();
    }
  }
}
