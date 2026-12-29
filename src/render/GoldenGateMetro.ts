import * as THREE from 'three';
import { createWashShaderMaterial, ensureWashGeometryAttributes } from './materialBinder';
import { WeaveKind, type SharedWashUniforms } from './types';

// OSM subway entrances 1005420968 and 1662636989. Local +X goes right
// when facing each building, +Z faces the street. Heights match the center GLB.
const entrances = [
  {
    name: 'Zolotovoritskyi',
    x: -811.175, y: 104.36, z: -385.228, yaw: Math.atan2(0.2565, -0.9666),
    left: -10.05, right: 22.25, top: 13.34, bays: 12, portal: 2.1, doors: 6,
    plaster: 0xe2bf78, main: true,
  },
  {
    name: 'Volodymyrska',
    x: -782.147, y: 98.45, z: -341.509, yaw: Math.atan2(0.9666, 0.2565),
    left: -22.37, right: 1.96, top: 12.84, bays: 9, portal: -0.46, doors: 4,
    plaster: 0xb4d3af, main: false,
  },
] as const;

const cream = 0xf1e4ce;
const shade = 0x977e68;
const granite = 0x6d6060;
const iron = 0x322e35;
const bronze = 0x927457;

type Box = (x: number, y: number, z: number, w: number, h: number, d: number,
  color: number, roll?: number, pitch?: number) => void;

function sash(box: Box, x: number, y: number, bay: number, balcony: boolean): void {
  const h = balcony ? 2.33 : 1.89;
  const center = y + (1.89 - h) / 2;
  box(x, center, 0.136, 1.61, h + 0.28, 0.16, cream);
  box(x, center, 0.225, 1.36, h + 0.06, 0.035, iron);
  box(x, center, 0.25, 1.21, h - 0.09, 0.028, bay % 5 === 0 ? 0x70574a : 0x334453);
  box(x, y + 0.61, 0.27, 1.19, 0.51, 0.03, bay % 3 ? 0x657781 : 0x57626c);
  box(x, center, 0.29, 0.069, h, 0.05, cream);
  box(x, y + 0.33, 0.295, 1.29, 0.08, 0.045, cream);
  box(x, y + 1.14, 0.2, 1.84, 0.14, 0.36, cream);
  box(x, center - h / 2 - 0.1, 0.21, 1.74, 0.13, 0.38, cream);
  if (!balcony) return;
  const sill = center - h / 2 - 0.08;
  box(x, sill, 0.57, 2.17, 0.16, 1.07, cream);
  box(x, sill + 0.99, 1.04, 2.07, 0.08, 0.085, iron);
  box(x, sill + 0.31, 1.04, 2.07, 0.045, 0.045, iron);
  for (let i = -5; i <= 5; i++) box(x + i * 0.2, sill + 0.53, 1.04, 0.04, 0.93, 0.04, iron);
  for (const side of [-1, 1]) {
    box(x + side, sill + 0.99, 0.62, 0.07, 0.075, 0.87, iron);
    for (const z of [0.42, 0.62, 0.82]) {
      box(x + side, sill + 0.53, z, 0.04, 0.93, 0.04, iron);
    }
    box(x + side * 0.78, sill - 0.24, 0.42, 0.2, 0.36, 0.6, shade);
  }
}

type Entrance = typeof entrances[number];

function facade(box: Box, site: Entrance): void {
  const width = site.right - site.left;
  const middle = site.left + width / 2;
  const pitch = width / site.bays;
  const course = (y: number, h: number, depth: number, color: number) =>
    box(middle, y, depth / 2, width, h, depth, color);
  course((site.top - 3) / 2, site.top + 3, 0.09, site.plaster);
  course(-1, 3.9, 0.18, granite);
  for (let i = 0; i < 8; i++) course(1.14 + i * 0.39, 0.355, 0.16, site.main ? 0xb8b3a8 : 0xb8c9ae);
  course(4.16, 0.15, 0.2, shade);
  course(4.31, 0.16, 0.42, cream);
  course(site.top - 0.53, 0.22, 0.27, shade);
  course(site.top - 0.32, 0.22, 0.42, cream);
  course(site.top - 0.13, 0.17, 0.55, 0x746965);
  for (let i = 0; i < site.bays; i++) {
    const x = site.left + (i + 0.5) * pitch;
    if (i < 3 && site.main) {
      box(x, 0.07, 0.2, 1.24, 0.46, 0.08, iron);
      for (let j = 0; j < 5; j++) box(x, -0.09 + j * 0.08, 0.25, 1.18, 0.033, 0.04, granite);
    }
    for (const dx of [-0.88, -0.29, 0.29, 0.88]) {
      box(x + dx, site.top - 0.58, 0.22, 0.17, 0.31, 0.3, cream);
    }
    for (let floor = 0; floor < 3; floor++) {
      const balcony = site.main && floor < 2 && (i === 1 || i === 7 || i === 10);
      sash(box, x, 5.88 + floor * (site.top - 7.83) / 2, i + floor * 5, balcony);
    }
    if (Math.abs(x - site.portal) < site.doors * 0.5 + 1.55) continue;
    box(x, 2.42, 0.23, 1.92, 2.6, 0.2, cream);
    box(x, 2.42, 0.35, 1.67, 2.35, 0.07, 0x263540);
    box(x, 3.13, 0.4, 1.55, 0.77, 0.04, 0x4e6166);
    box(x, 2.42, 0.45, 0.09, 2.38, 0.04, iron);
    box(x, 2.7, 0.46, 1.68, 0.08, 0.04, iron);
    box(x, 1.21, 0.32, 2.06, 0.15, 0.46, shade);
  }
  for (const x of [site.left + 0.29, site.right - 0.29]) {
    box(x, (site.top + 4) / 2, 0.16, 0.49, site.top - 4.6, 0.19, cream);
    box(x, 4.58, 0.17, 0.55, 0.34, 0.29, shade);
  }
}

function volodymyrskaArch(box: Box, x: number): void {
  for (let i = -10; i <= 10; i++) {
    const angle = i * 0.101;
    const dx = Math.sin(angle) * 2.55;
    const y = 1.59 + Math.cos(angle) * 2.55;
    box(x + dx, y, 0.59, 0.273, 0.41, 0.49, i % 2 ? cream : 0xe8d9c1, -angle);
    box(x + dx * 0.89, 1.44 + y / 2, 0.41, 0.24, y - 2.88, 0.24, 0x263c46);
  }
  box(x, 4.16, 0.74, 0.34, 0.63, 0.43, cream);
  for (const side of [-1, 1]) {
    box(x + side * 2.14, 1.75, 0.63, 0.43, 2.5, 0.26, cream);
    box(x + side * 2.14, 2.97, 0.68, 0.61, 0.2, 0.39, cream);
    for (let i = 0; i < 3; i++) {
      box(x + side * (0.3 + i * 0.5), 3.64, 0.55, 0.05, 0.63 - i * 0.16, 0.08, bronze, -side * 0.25);
    }
  }
  box(x, 3.23, 0.61, 3.82, 0.64, 0.44, iron);
  box(x - 3.09, 3.36, 0.6, 0.1, 0.09, 0.9, iron);
}

function vestibule(box: Box, site: Entrance): void {
  const x = site.portal;
  const width = site.doors * 0.95;
  const rise = site.main ? 0.18 : 0;
  box(x, 1.51, 0.23, width + 0.46, 3.64, 0.25, iron);
  for (let i = 0; i < site.doors; i++) {
    const door = x - width / 2 + (i + 0.5) * 0.95;
    box(door, 1.14, 0.38, 0.91, 2.29, 0.12, bronze);
    box(door, 1.21, 0.46, 0.77, 1.95, 0.06, i % 3 ? 0x293640 : 0x3d454b);
    box(door, 1.88, 0.5, 0.75, 0.52, 0.03, 0x516670);
    box(door, 1.05 + rise, 0.55, 0.84, 0.083, 0.08, 0xd5ba88);
    box(door, 0.12 + rise, 0.46, 0.86, 0.18, 0.04, granite);
    box(door, 2.62, 0.4, 0.86, 0.54, 0.12, 0x74574a);
    box(door, 2.66, 0.47, 0.64, 0.075, 0.035, 0xffd791);
  }
  for (const side of [-1, 1]) {
    const jamb = x + side * (width / 2 + 0.24);
    box(jamb, 1.42, 0.405, 0.43, 3.86, 0.6, granite);
    box(jamb, 0.27 + rise, 0.43, 0.56, 0.56, 0.69, shade);
    box(jamb, 2.93, 0.47, 0.55, 0.18, 0.68, bronze);
  }
  if (site.main) {
    box(x, 3.42, 0.49, width + 1, 0.94, 0.69, iron);
    box(x, 3.95, 0.72, width + 1.35, 0.17, 1.39, bronze);
    box(x, 3.82, 1.34, width + 1.31, 0.13, 0.16, iron);
    box(x, 2.99, 0.82, width + 1, 0.07, 0.15, bronze);
  } else {
    volodymyrskaArch(box, x);
  }
  const mx = site.main ? x : x - 3.09;
  const my = site.main ? 4.81 : 3.36;
  const scale = site.main ? 1 : 0.69;
  for (const side of [-1, 1]) {
    if (site.main) box(x + side * 0.56, 4.35, 1.04, 0.075, 0.73, 0.08, iron);
    box(mx + side * 0.65 * scale, my, 1.15, 0.27 * scale, 1.16 * scale, 0.23, 0x00b075, side * 0.22);
    box(mx + side * 0.27 * scale, my + 0.13 * scale, 1.15, 0.26 * scale, 0.99 * scale, 0.23, 0x00b075, -side * 0.57);
    box(mx + side * 0.76 * scale, my - 0.53 * scale, 1.15, 0.53 * scale, 0.17 * scale, 0.23, 0x00b075);
  }
  if (site.main) {
    const plaque = x - width / 2 - 0.9;
    box(plaque, 2.14, 0.23, 0.67, 0.91, 0.12, 0x264570);
    for (let line = 0; line < 6; line++) {
      box(plaque, 2.43 - line * 0.09, 0.30, line % 3 ? 0.42 : 0.52, 0.025, 0.03, cream);
    }
    // Six low courses and a sloping left approach follow the mapped steps.
    box(x - width / 2 - 0.52, rise - 0.25, 2.55, 1.24, 0.2, 2.75, 0xb6a9a2, 0, 0.16);
    box(x - width / 2 - 0.52, rise - 0.85, 2.55, 1.22, 1.35, 2.72, granite, 0, 0.16);
    for (let i = 0; i < 6; i++) {
      box(x + 0.44, rise - 0.73 - i * 0.065, 1.56 + i * 0.36, width + 0.67, 1.46, 0.36, 0x9b8c82);
      box(x + 0.44, rise - 0.04 - i * 0.065, 1.74 + i * 0.36, width + 0.68, 0.084, 0.06, granite);
    }
  } else {
    box(x, -0.57, 1.59, width + 1.57, 0.89, 0.38, granite);
    box(x, -0.72, 1.97, width + 1.62, 0.88, 0.38, 0x978981);
  }
  box(x, rise - 0.71, 0.7, width + 1.54, 1.46, 1.4, 0xa7998d);
}

function stationBoard(uniforms: SharedWashUniforms): THREE.ShaderMaterial {
  const canvas = document.createElement('canvas');
  canvas.width = 1024;
  canvas.height = 144;
  const ctx = canvas.getContext('2d')!;
  ctx.fillStyle = '#171c24';
  ctx.fillRect(0, 0, 1024, 144);
  ctx.fillStyle = '#00bc76';
  ctx.fillRect(0, 134, 1024, 10);
  ctx.textAlign = 'center';
  ctx.fillStyle = '#fff5da';
  ctx.font = '700 98px sans-serif';
  ctx.fillText('ЗОЛОТІ ВОРОТА', 512, 101, 950);
  const card = new THREE.CanvasTexture(canvas);
  card.anisotropy = 4;
  const material = createWashShaderMaterial(uniforms, { card, name: 'zoloti_vorota_signage' });
  const releaseBoard = () => {
    material.removeEventListener('dispose', releaseBoard);
    card.dispose();
  };
  material.addEventListener('dispose', releaseBoard);
  return material;
}

export function createGoldenGateMetro(uniforms: SharedWashUniforms): THREE.Group {
  const root = new THREE.Group();
  root.name = 'zoloti_vorota_entrances';
  const cube = new THREE.BoxGeometry();
  const board = new THREE.PlaneGeometry();
  ensureWashGeometryAttributes(cube, { kind: WeaveKind.Paint, glow: -0.35, grip: 1, defaultColor: [1, 1, 1] });
  ensureWashGeometryAttributes(board, { kind: WeaveKind.Plain, glow: -1.4, grip: 1, defaultColor: [1, 1, 1] });
  const material = createWashShaderMaterial(uniforms, { name: 'zoloti_vorota_masonry' });
  const sign = stationBoard(uniforms);
  for (const site of entrances) {
    const group = new THREE.Group();
    group.name = site.name;
    group.position.set(site.x, site.y, site.z);
    group.rotation.y = site.yaw;
    const transforms: THREE.Matrix4[] = [];
    const colors: THREE.Color[] = [];
    const box: Box = (x, y, z, w, h, d, color, roll = 0, pitch = 0) => {
      const transform = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(pitch, 0, roll));
      transform.scale(new THREE.Vector3(w, h, d)).setPosition(x, y, z);
      transforms.push(transform);
      colors.push(new THREE.Color(color).convertLinearToSRGB());
    };
    facade(box, site);
    vestibule(box, site);
    const building = new THREE.InstancedMesh(cube, material, transforms.length);
    transforms.forEach((m, i) => {
      building.setMatrixAt(i, m);
      building.setColorAt(i, colors[i]!);
    });
    const label = new THREE.Mesh(board, sign);
    label.scale.set(site.main ? 6.52 : 3.76, site.main ? 0.75 : 0.58, 1);
    label.position.set(site.portal, site.main ? 3.42 : 3.23, 0.85);
    group.add(building, label);
    root.add(group);
  }
  return root;
}
