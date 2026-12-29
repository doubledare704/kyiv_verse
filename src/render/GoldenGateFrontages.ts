import * as THREE from 'three';
import { createWashShaderMaterial, ensureWashGeometryAttributes } from './materialBinder';
import { GoldenGateWindows } from './GoldenGateWindows';
import { WeaveKind, type SharedWashUniforms } from './types';

type Style = 'passage' | 'club' | 'classic' | 'gothic' | 'modern' | 'sirotkin' | 'brick' | 'manor' | 'engineers';
// The display index selects shelves, clothing, bottles, baked goods or a café interior.
type Shop = readonly [firstBay: number, bays: number, title: string, paint: string, display: 0 | 1 | 2 | 3 | 4];
interface Front {
  // Endpoints run left to right when seen from the pavement. Heights are absolute.
  edge: readonly [x: number, z: number, grade: number, x2: number, z2: number, grade2: number];
  roof: number;
  bays: number;
  floors: number;
  style: Style;
  color: number;
  balconies: readonly number[];
  shops?: readonly Shop[];
  plate?: string;
}

const green = '#273e37',
  red = '#8d2932',
  coffee = '#462e28',
  slate = '#24303f';
const fronts: Front[] = [
  {
    edge: [-832.69, -390.93, 105, -890.59, -405.31, 106],
    roof: 117.71,
    bays: 20,
    floors: 4,
    style: 'passage',
    color: 0xe6af91,
    balconies: [1, 4, 8, 11, 15, 18],
    plate: 'Лисенка  1',
    shops: [
      [5, 3, 'RITO', red, 1],
      [11, 4, 'OSTERIA  PANTAGRUEL', green, 4],
      [15, 2, 'AROMA KAVA', coffee, 3],
    ],
  },
  {
    edge: [-890.59, -405.31, 106, -903.87, -347.73, 103.4],
    roof: 117.71,
    bays: 19,
    floors: 4,
    style: 'passage',
    color: 0xdeb18d,
    balconies: [2, 6, 9, 12, 16],
    shops: [
      [9, 3, 'ЛЬВІВСЬКІ КРУАСАНИ', coffee, 3],
      [13, 3, 'ЗОЛОТІ ВОРОТА', green, 2],
    ],
  },
  {
    edge: [-773.22, -375.17, 100.4, -801.45, -382.65, 102.5],
    roof: 118.04,
    bays: 10,
    floors: 5,
    style: 'club',
    color: 0xe3ccb3,
    balconies: [2, 7],
    shops: [[3, 3, 'MASSA', coffee, 3]],
  },
  {
    edge: [-781.64, -343.41, 98.2, -773.22, -375.17, 100.4],
    roof: 118.04,
    bays: 11,
    floors: 5,
    style: 'club',
    color: 0xead7c4,
    balconies: [4, 5, 6],
    plate: 'Володимирська  42',
  },
  {
    edge: [-899.24, -437.73, 106, -892.69, -464.62, 106],
    roof: 113.21,
    bays: 9,
    floors: 2,
    style: 'manor',
    color: 0xe6bda8,
    balconies: [],
    plate: 'Лисенка  2',
    shops: [[5, 3, 'BOOK.UA', slate, 0]],
  },
  {
    edge: [-924.18, -334.96, 103.5, -903.25, -426.15, 106],
    roof: 120.7,
    bays: 29,
    floors: 5,
    style: 'engineers',
    color: 0xaca18e,
    balconies: [2, 5, 9, 12, 16, 19, 23, 26],
    plate: 'Лисенка  4',
  },
  {
    edge: [-894.12, -491.89, 106, -868.93, -484.71, 106.9],
    roof: 121.94,
    bays: 10,
    floors: 5,
    style: 'gothic',
    color: 0xe7ac5f,
    balconies: [3, 7],
    plate: 'Ярославів Вал  6',
    shops: [[1, 4, 'PROSTOR', '#ad486a', 0]],
  },
  {
    edge: [-868.93, -484.71, 106.9, -841.64, -476.96, 107],
    roof: 125.63,
    bays: 9,
    floors: 5,
    style: 'modern',
    color: 0xf0d1ac,
    balconies: [1, 2, 6, 7],
    plate: 'Ярославів Вал  4',
  },
  {
    edge: [-841.64, -476.96, 107, -828.75, -473.82, 106.8],
    roof: 123.2,
    bays: 4,
    floors: 5,
    style: 'modern',
    color: 0xd9bd9e,
    balconies: [1],
  },
  {
    edge: [-828.75, -473.82, 106.8, -822.03, -501.65, 105.7],
    roof: 123.57,
    bays: 9,
    floors: 5,
    style: 'modern',
    color: 0xd9bd9e,
    balconies: [1, 5, 7],
  },
  {
    edge: [-800.35, -466.41, 105.2, -754.99, -454.54, 102],
    roof: 118.31,
    bays: 15,
    floors: 4,
    style: 'classic',
    color: 0xe3c395,
    balconies: [1, 4, 7, 10, 13],
    plate: 'Ярославів Вал  2',
    shops: [
      [0, 2, 'PORTA D’ORO', green, 4],
      [2, 2, 'АВІАЦІЯ ГАЛИЧИНИ', slate, 1],
      [5, 3, 'Трішкибільше', coffee, 4],
      [9, 2, 'ВИННА ЛАВКА', red, 2],
      [13, 2, 'ПРОДУКТОВА ЛАВКА', green, 0],
    ],
  },
  {
    edge: [-791.31, -500.92, 104.4, -800.35, -466.41, 105.2],
    roof: 118.31,
    bays: 11,
    floors: 4,
    style: 'classic',
    color: 0xe2c5a1,
    balconies: [1, 5, 9],
  },
  {
    edge: [-754.99, -454.54, 102, -752.48, -456.05, 101.7],
    roof: 118.31,
    bays: 1,
    floors: 4,
    style: 'classic',
    color: 0xf0dec4,
    balconies: [0],
  },
  {
    edge: [-752.48, -456.05, 101.7, -748.53, -471.88, 101.3],
    roof: 118.31,
    bays: 5,
    floors: 4,
    style: 'classic',
    color: 0xe3c395,
    balconies: [1, 3],
    shops: [[2, 2, 'ПІЦЕРІЯ №3', red, 4]],
  },
  {
    edge: [-706.49, -503.59, 103.6, -710.14, -488.61, 102.7],
    roof: 122.06,
    bays: 5,
    floors: 5,
    style: 'sirotkin',
    color: 0xa44f40,
    balconies: [1, 4],
  },
  {
    edge: [-711.05, -488.78, 102.7, -714.23, -475.98, 102.1],
    roof: 122.06,
    bays: 4,
    floors: 5,
    style: 'sirotkin',
    color: 0xa44f40,
    balconies: [1, 3],
  },
  {
    edge: [-713.46, -475.81, 102.1, -719.48, -452.71, 101.5],
    roof: 122.06,
    bays: 7,
    floors: 5,
    style: 'sirotkin',
    color: 0xa44f40,
    balconies: [1, 5],
    plate: 'Володимирська  39',
  },
  {
    edge: [-714.67, -445.04, 101.7, -680.18, -436.22, 100.1],
    roof: 122.06,
    bays: 10,
    floors: 5,
    style: 'sirotkin',
    color: 0xa44f40,
    balconies: [1, 4, 8],
  },
  {
    edge: [-729.49, -424.1, 101.7, -732.68, -410.43, 101.3],
    roof: 111.8,
    bays: 5,
    floors: 3,
    style: 'brick',
    color: 0xb66c57,
    balconies: [2],
    plate: 'Прорізна  27',
  },
  {
    edge: [-713.25, -420.26, 101.6, -729.49, -424.1, 101.7],
    roof: 111.8,
    bays: 6,
    floors: 3,
    style: 'brick',
    color: 0xb66c57,
    balconies: [1, 4],
  },
  {
    edge: [-732.68, -410.43, 101.3, -736.43, -394.72, 100.5],
    roof: 113.62,
    bays: 5,
    floors: 4,
    style: 'brick',
    color: 0xc2836d,
    balconies: [2],
  },
];

const ink = 0x302b31,
  stone = 0x786862,
  brass = 0xcfaa67;
type Box = (
  x: number,
  y: number,
  z: number,
  w: number,
  h: number,
  d: number,
  color: number,
  roll?: number,
  pitch?: number,
) => void;

function arch(box: Box, x: number, y: number, r: number, color: number, depth: number): void {
  for (let j = 0; j < 12; j++) {
    const a = ((j + 0.5) * Math.PI) / 12;
    box(x + r * Math.cos(a), y + r * Math.sin(a), depth, 0.16, r * 0.28, 0.15, color, a);
  }
  box(x, y + r, depth + 0.05, 0.22, 0.36, 0.22, color);
}

function balcony(box: Box, x: number, y: number, w: number, paint: number): void {
  box(x, y, 0.68, w + 0.17, 0.16, 1.13, paint);
  for (const dy of [0.15, 0.75, 0.93]) box(x, y + dy, 1.22, w, 0.055, 0.055, ink);
  for (let i = -5; i <= 5; i++) {
    const bx = x + (i * w) / 10;
    box(bx, y + 0.5, 1.22, 0.034, 0.89, 0.038, ink);
    if (i % 2 === 0) box(bx, y + 0.51, 1.23, 0.13, 0.13, 0.045, ink, 0.785);
  }
  for (const s of [-1, 1]) {
    box(x + s * w * 0.5, y + 0.93, 0.77, 0.05, 0.055, 0.93, ink);
    box(x + s * w * 0.5, y + 0.49, 0.77, 0.045, 0.88, 0.045, ink);
    box(x + s * w * 0.34, y - 0.22, 0.6, 0.18, 0.25, 0.76, paint, 0, -0.43);
  }
}

function storefront(
  box: Box,
  windows: GoldenGateWindows,
  frame: THREE.Matrix4,
  shop: Shop,
  bay: number,
  pitch: number,
  y: number,
  height: number,
): void {
  const [first, count, label, paint, display] = shop;
  const x = (bay + 0.5) * pitch;
  const width = pitch - 0.24;
  const door = bay === first;
  const h = Math.min(2.78, height - 0.67);
  const color = parseInt(paint.slice(1), 16);
  box(x, y + h / 2, 0.25, width + 0.12, h + 0.15, 0.29, color);
  windows.pane(frame, x, y + h / 2, 0.407, width - 0.18, h - 0.21, door ? 5 : display, true);
  for (const dx of [-0.5, 0, 0.5]) box(x + dx * (width - 0.1), y + h / 2, 0.43, 0.064, h, 0.09, ink);
  box(x, y + h * 0.78, 0.43, width, 0.08, 0.1, ink);
  box(x, y + 0.11, 0.44, width, 0.22, 0.14, color);
  if (door) {
    box(x + 0.14, y + 1.08, 0.53, 0.046, 0.58, 0.09, brass);
    for (let k = 0; k < 4; k++) {
      box(x, y - 0.5 - k * 0.145, 0.57 + k * 0.285, width + 0.11, 1, 0.29, stone);
      box(x, y - 0.015 - k * 0.145, 0.57 + k * 0.285, width + 0.12, 0.05, 0.31, 0xb7a796);
    }
    box(x - 0.14, y + 1.08, 0.53, 0.046, 0.58, 0.09, brass);
    for (const dx of [-1, 1]) box(x + dx * width * 0.42, y + h / 2, 0.46, 0.07, h, 0.1, brass);
  }
  if (bay !== first) return;
  const center = (first + count * 0.5) * pitch;
  const length = pitch * count - 0.13;
  box(center, y + h + 0.34, 0.33, length, 0.64, 0.43, color);
  windows.sign(
    frame,
    center,
    y + h + 0.34,
    0.552,
    Math.min(length - 0.2, label.length * 0.35 + 1.25),
    0.54,
    label,
    paint,
  );
  box(center, y + h + 0.66, 0.36, length, 0.055, 0.52, brass);
  if (display === 4 || display === 3) {
    for (const side of [-1, 1]) {
      const post = center + side * (length * 0.5 - 0.12);
      box(post, y + h - 0.42, 0.9, 0.047, 0.044, 1.06, ink, 0, -0.21);
      box(post, y + h - 0.17, 1.34, 0.05, 0.51, 0.05, ink);
    }
    for (let k = 1; k < count; k++) {
      const planter = (first + k + 0.5) * pitch;
      box(planter, y - 0.29, 0.82, 1.93, 1.13, 0.64, 0x563c30);
      for (let row = 0; row < 3; row++) box(planter, y + 0.08 - row * 0.17, 0.82, 2, 0.135, 0.7, 0x815d45);
      for (let i = -3; i <= 3; i++) {
        const h = 0.42 + 0.17 * Math.cos(k * 4 + i);
        box(planter + i * 0.26, y + 0.36, 0.83, 0.32, h, 0.52, i % 2 ? 0x536439 : 0x394e30, 0.13 * i);
      }
    }
  }
  if (paint === slate || height < 3.2) return;
  const panels = Math.round(length / 0.42);
  for (let i = 0; i < panels; i++) {
    const px = center - length / 2 + ((i + 0.5) * length) / panels;
    const fabric = (paint === green || label === 'RITO') && i % 2 === 0 ? 0xe7d4ab : color;
    box(px, y + h - 0.13, 0.89, length / panels, 0.065, 1.16, fabric, 0, 0.29);
    box(px, y + h - 0.38, 1.44, length / panels, 0.19, 0.06, fabric);
  }
}

function buildFront(
  front: Front,
  box: Box,
  windows: GoldenGateWindows,
  frame: THREE.Matrix4,
  length: number,
): void {
  const { style, roof, bays, floors, color, balconies, shops, plate } = front;
  const start = front.edge[2],
    end = front.edge[5];
  const pitch = length / bays;
  const trim = style === 'sirotkin' ? 0xffda91 : style === 'engineers' ? 0xc2b59f : 0xf3e3cc;
  const ornate = style === 'classic' || style === 'sirotkin' || style === 'brick';
  const bottom = Math.min(start, end) - 1;
  const belt = Math.max(start, end) + (style === 'gothic' ? 2.65 : style === 'passage' ? 3.26 : 3.51);
  const rise = (roof - belt - 0.38) / (floors - 1);
  const band = (y: number, h: number, z: number, tint: number) =>
    box(length / 2, y, z / 2, length + 0.07, h, z, tint);
  band((roof + bottom) / 2, roof - bottom, 0.18, color);
  band(
    (bottom + belt) / 2,
    belt - bottom,
    0.24,
    style === 'passage' ? 0xa06657 : style === 'gothic' ? 0xd69782 : color,
  );
  band(belt - 0.16, 0.16, 0.35, stone);
  band(belt, 0.17, 0.48, trim);
  band(roof - 0.43, 0.22, 0.42, trim);
  band(roof - 0.21, 0.12, 0.55, stone);
  band(roof - 0.06, 0.2, 0.64, trim);
  band(roof + 0.07, 0.075, 0.67, 0x5a5655);
  if (style === 'sirotkin') {
    // Return the mansard into the roof, away from the street.
    box(length / 2, roof + 1.23, -0.76, length, 3.13, 0.32, 0x454350, 0, -0.57);
    box(length / 2, roof + 1.24, -2.35, length, 2.45, 1.62, 0x454350);
    for (let i = 1; i < 4; i++) band(belt + i * rise - 0.23, 0.14, 0.38, trim);
    box(length / 2, roof + 2.53, -1.74, length, 0.16, 0.58, 0x68616a);
    for (let j = 1; j < bays; j += 3) {
      const center = (j + 0.5) * pitch;
      box(center, roof + 1.05, -0.46, 1.41, 1.99, 1.12, trim);
      box(center, roof + 1.11, 0.12, 1.12, 1.54, 0.08, ink);
      box(center, roof + 1.11, 0.18, 0.066, 1.55, 0.08, brass);
      for (const side of [-1, 1]) box(center + side * 0.41, roof + 2.14, -0.44, 1, 0.18, 1.46, ink, -side * 0.45);
    }
  }
  if (style === 'classic' && bays === 1) {
    box(length / 2, roof + 0.47, -0.24, length - 0.25, 1, 0.98, trim);
    for (let k = 0; k < 7; k++)
      box(length / 2, roof + 1.02 + k * 0.19, -0.26, 2.57 - k * 0.31, 0.21, 1.3 - k * 0.12, 0x514948);
    box(length / 2, roof + 2.6, -0.26, 0.13, 1.28, 0.13, brass);
  }
  if (style === 'classic' || style === 'club' || style === 'engineers') {
    for (let h = 0.42; h < 2.7; h += 0.41) band(belt - h, 0.025, 0.257, 0x967f6f);
  }
  for (let j = 1; j < floors - 1; j++) band(belt + j * rise, 0.082, 0.255, trim);
  for (let j = 0; j <= bays; j++) {
    const x = j * pitch;
    if (j === 0 || j === bays || (ornate && j % 3 === 1) || (style === 'modern' && j % 3 === 0)) {
      const px = THREE.MathUtils.clamp(x, 0.19, length - 0.19);
      box(px, (roof + belt) / 2, 0.23, 0.38, roof - belt - 0.45, 0.24, trim);
      for (const [y, w] of [
        [belt + 0.22, 0.57],
        [roof - 0.72, 0.57],
        [roof - 0.56, 0.73],
      ] as const)
        box(px, y, 0.31, w, 0.16, 0.32, trim);
      if (ornate) box(px, (roof + belt) / 2, 0.36, 0.075, roof - belt - 1.05, 0.04, color);
    }
    if (j === bays) break;
    const center = x + pitch * 0.5;
    const grade = start + ((end - start) * center) / length;
    const shop = shops?.find(([first, n]) => j >= first && j < first + n);
    const isPortal =
      !shop && (bays > 1 || balconies.length > 0) && (style === 'gothic' ? j === 6 : j === Math.floor(bays / 2));
    const plinth = grade + 0.18;
    if (style === 'gothic' || style === 'modern') {
      if (j === (style === 'gothic' ? 6 : 4) || j === 0) {
        for (const side of [-1, 1]) {
          box(center + side * pitch * 0.45, (belt + roof) / 2, 0.31, 0.19, roof - belt, 0.21, trim);
          box(center + side * pitch * 0.45, roof - 0.5, 0.39, 0.37, 0.64, 0.22, trim);
        }
      }
    }
    box(center, grade - 0.37, 0.15, pitch, 0.99, 0.32, stone);
    if (shop) {
      const y = start + ((end - start) * (shop[0] + shop[1] / 2)) / bays + 0.12;
      storefront(box, windows, frame, shop, j, pitch, y, belt - y);
    } else if (isPortal) {
      const gate = style === 'engineers';
      const w = gate ? 4.2 : Math.min(2.23, pitch - 0.35);
      const top = gate ? belt + 0.25 : belt - 0.98;
      const h = top - grade;
      box(center, grade + h * 0.5, 0.29, w, h, 0.23, gate ? 0x1a1920 : 0x513129);
      for (const side of [-1, 1]) {
        box(center + side * w * 0.51, grade + h * 0.5, 0.33, 0.18, h, 0.26, trim);
        if (!gate) {
          for (const dy of [0.26, 0.73])
            box(center + side * w * 0.24, grade + dy * h, 0.42, w * 0.37, h * 0.37, 0.075, 0x724434);
          box(center + side * 0.11, grade + 1.13, 0.49, 0.055, 0.32, 0.1, brass);
        }
      }
      for (let i = -7; i <= 7; i++) {
        const hcap = Math.sqrt(1 - (i / 7.5) ** 2) * w * 0.5;
        box(center + (i * w) / 15, top + hcap / 2, 0.32, w / 15 + 0.01, hcap, 0.19, ink);
      }
      arch(box, center, top, w / 2, trim, 0.44);
      for (let k = 0; k < 3; k++)
        box(center, grade - 0.28 - k * 0.16, 0.56 + k * 0.28, w + 0.18, 0.59, 0.31, stone);
    } else {
      const h = Math.min(2.18, belt - plinth - 0.84);
      box(center, plinth + h / 2 + 0.37, 0.27, pitch * 0.65, h + 0.2, 0.16, trim);
      windows.pane(frame, center, plinth + h / 2 + 0.37, 0.36, pitch * 0.58, h, j % 3);
      box(center, plinth + 0.31, 0.34, pitch * 0.73, 0.13, 0.29, stone);
    }

    for (let level = 0; level < floors - 1; level++) {
      const y = belt + level * rise;
      const balconyHere =
        balconies.includes(j) && (style !== 'club' || level === 0) && (style !== 'passage' || level < 2);
      const crowned =
        (style === 'modern' && j === Math.floor(bays / 2)) || (style === 'gothic' && (j === 0 || j === 6));
      const archHead = style === 'sirotkin' || style === 'manor' || (crowned && level === floors - 2);
      const w = pitch * (style === 'modern' ? 0.66 : style === 'engineers' ? 0.65 : 0.5);
      const h = rise * (balconyHere ? 0.69 : 0.55);
      const base = y + (balconyHere ? 0.18 : rise * 0.21);
      const top = base + h;
      if (style === 'sirotkin' && level < 3) {
        box(x + 0.12, y + rise * 0.5, 0.26, 0.17, rise - 0.22, 0.32, trim);
        box(x + 0.12, y + rise - 0.48, 0.36, 0.34, 0.21, 0.32, brass);
      }
      const v = (j * 7 + level * 11 + bays) % 13;
      box(center, base + h / 2, 0.22, w + 0.24, h + 0.22, 0.19, trim);
      box(center, base + h / 2, 0.32, w + 0.09, h + 0.06, 0.04, ink);
      windows.pane(frame, center, base + h / 2, 0.346, w, h, v === 0 ? 3 : v % 3);
      box(center, base - 0.09, 0.32, w + 0.44, 0.12, 0.36, trim);
      if (style === 'gothic' && (j === 0 || j === 6) && level >= 1) {
        for (const side of [-1, 1]) {
          const pointedX = center + side * w * 0.255;
          for (const slope of [-1, 1])
            box(pointedX + slope * w * 0.12, top + 0.12, 0.41, w * 0.37, 0.106, 0.17, trim, -slope * 0.78);
        }
        box(center, base + h / 2, 0.4, 0.1, h + 0.18, 0.17, trim);
      } else if (archHead) {
        arch(box, center, top - 0.21, w * 0.55, trim, 0.38);
      } else if (style !== 'engineers') {
        box(center, top + 0.12, 0.31, w + 0.38, 0.14, 0.28, trim);
        if (ornate && level === 0)
          for (const side of [-1, 1])
            box(center + side * w * 0.3, top + 0.27, 0.33, w * 0.63, 0.11, 0.28, trim, -side * 0.28);
      }
      if (style === 'sirotkin' || style === 'modern' || (style === 'classic' && level === 1)) {
        for (const side of [-1, 1]) {
          const px = center + side * (w / 2 + 0.115);
          box(px, base + h / 2, 0.34, 0.114, h + 0.09, 0.17, trim);
          box(px, top - 0.08, 0.37, 0.21, 0.19, 0.21, trim);
        }
        box(center, base - 0.26, 0.24, w * 0.67, 0.17, 0.12, trim);
      }
      if (balconyHere) balcony(box, center, base - 0.1, Math.min(w + 0.51, pitch - 0.11), trim);
      if (crowned && level === floors - 2) {
        const modern = style === 'modern';
        for (const side of [-1, 1]) {
          box(center + side * pitch * 0.46, roof + 0.19, 0.17, 0.28, modern ? 3.1 : 1.46, 0.53, trim);
          box(center + side * pitch * 0.24, roof + 0.95, 0.24, pitch * 0.59, 0.2, 0.53, trim, -side * 0.51);
        }
        box(center, roof + 0.29, 0.09, pitch, 0.94, 0.37, color);
        if (modern) {
          box(center, roof + 1.39, 0.14, 0.42, 1.7, 0.5, trim);
          box(center, roof + 2.21, 0.15, 0.59, 0.18, 0.57, stone);
        }
      }
    }
    for (let k = 0; k < 4; k++) box(x + (pitch * (k + 0.5)) / 4, roof - 0.39, 0.41, 0.15, 0.26, 0.2, trim);
  }
  // Downpipes follow the outer bays and terminate just above the local grade.
  if (bays > 4) {
    const x = length - pitch;
    const height = roof - end - 0.66;
    box(x, end + height / 2 + 0.25, 0.48, 0.105, height, 0.108, 0x66595a);
    for (let k = 0; k < floors; k++) box(x, end + 0.62 + (height * k) / floors, 0.43, 0.16, 0.067, 0.31, stone);
  }
  if (plate) {
    box(0.77, start + 2.62, 0.38, 1.35, 0.41, 0.32, trim);
    windows.sign(frame, 0.77, start + 2.62, 0.55, 1.29, 0.36, plate, '#203857');
  }
}

function turret(group: THREE.Group, uniforms: SharedWashUniforms): void {
  // Rounded Sirotkin House corner and copper lantern above the mansard.
  const material = createWashShaderMaterial(uniforms, { name: 'sirotkin_roof' });
  const profile = new THREE.LatheGeometry(
    [
      [4.95, 0],
      [5.2, 0.25],
      [4.8, 0.45],
      [3.9, 3.2],
      [2.3, 5.6],
      [1.7, 5.9],
      [1.7, 6.3],
      [1.12, 6.5],
      [1.12, 7.4],
      [1.35, 7.55],
      [0.64, 8.18],
      [0.18, 8.7],
      [0.055, 10.3],
      [0, 10.4],
    ].map(([x, y]) => new THREE.Vector2(x, y)),
    16,
  );
  ensureWashGeometryAttributes(profile, {
    kind: WeaveKind.Zinc,
    glow: -0.14,
    grip: 1,
    defaultColor: [0.24, 0.27, 0.29],
  });
  const mesh = new THREE.Mesh(profile, material);
  mesh.position.set(-714.1, 121.9, -450.38);
  group.add(mesh);
}

export function createGoldenGateFrontages(uniforms: SharedWashUniforms): THREE.LOD {
  const group = new THREE.Group();
  group.name = 'golden_gate_frontages';
  const windows = new GoldenGateWindows();
  const transforms: THREE.Matrix4[] = [];
  const colors: number[] = [];
  const add = (front: Front) => {
    const [x, z, , x2, z2] = front.edge;
    const frame = new THREE.Matrix4().makeRotationY(Math.atan2(z - z2, x2 - x)).setPosition(x, 0, z);
    const box: Box = (u, y, d, w, h, length, color, roll = 0, pitch = 0) => {
      const m = new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(pitch, 0, roll));
      m.scale(new THREE.Vector3(w, h, length)).setPosition(u, y, d);
      transforms.push(m.premultiply(frame));
      colors.push(color);
    };
    buildFront(front, box, windows, frame, Math.hypot(x2 - x, z2 - z));
  };
  fronts.forEach(add);
  const corner = [
    [-719.48, -452.71],
    [-719.38, -449.87],
    [-718.07, -447.15],
    [-714.67, -445.04],
  ] as const;
  for (let i = 0; i < corner.length - 1; i++) {
    const [x, z] = corner[i]!,
      [x2, z2] = corner[i + 1]!;
    add({
      edge: [x, z, 101.6, x2, z2, 101.6],
      roof: 122.06,
      bays: 1,
      floors: 5,
      style: 'sirotkin',
      color: 0xa44f40,
      balconies: i === 1 ? [0] : [],
    });
  }
  const geometry = new THREE.BoxGeometry();
  ensureWashGeometryAttributes(geometry, { kind: WeaveKind.Paint, glow: -0.24, grip: 1, defaultColor: [1, 1, 1] });
  const blocks = new THREE.InstancedMesh(
    geometry,
    createWashShaderMaterial(uniforms, { name: 'golden_gate_masonry' }),
    transforms.length,
  );
  const tint = new THREE.Color();
  for (let i = 0; i < transforms.length; i++) {
    blocks.setMatrixAt(i, transforms[i]!);
    blocks.setColorAt(i, tint.setHex(colors[i]!).convertLinearToSRGB());
  }
  group.add(blocks, windows.mesh(uniforms));
  turret(group, uniforms);
  const lod = new THREE.LOD();
  lod.position.set(-808, 110, -420);
  group.position.copy(lod.position).negate();
  lod.addLevel(group, 0);
  lod.addLevel(new THREE.Group(), 380, 0.12);
  return lod;
}
