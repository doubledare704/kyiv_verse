import * as THREE from 'three';
import { createWashShaderMaterial } from './materialBinder';
import { WeaveKind, type SharedWashUniforms } from './types';

const columns = 8;
const rows = 6;
const tileWidth = 256;
const tileHeight = 168;
const inset = 3;

type Painter = (ctx: CanvasRenderingContext2D) => void;

function sash(ctx: CanvasRenderingContext2D, variant: number): void {
  const lit = variant === 3;
  const sky = ctx.createLinearGradient(0, 0, 40, 244);
  sky.addColorStop(0, lit ? '#926045' : '#1e2635');
  sky.addColorStop(0.35, lit ? '#e6b47c' : variant === 1 ? '#726758' : '#627789');
  sky.addColorStop(1, lit ? '#875540' : '#292c3c');
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 256, 256);
  ctx.fillStyle = '#161c2b77';
  for (let i = 0; i < 8; i++) ctx.fillRect(i * 34, 120 + (((i + variant) * 29) % 37), 36, 136);
  if (variant !== 2) {
    for (const side of [0, 1]) {
      for (let j = 0; j < 6; j++) {
        ctx.fillStyle = j % 2 ? '#e3ceaf65' : '#bcad9e55';
        ctx.fillRect(side ? 245 - j * 9 : j * 9, 0, 10, 256);
      }
    }
  }
  ctx.fillStyle = '#d1e6f51a';
  ctx.beginPath();
  ctx.moveTo(0, 40);
  ctx.lineTo(255, 115);
  ctx.lineTo(255, 205);
  ctx.lineTo(0, 130);
  ctx.fill();
  for (const [x, y, w, h] of [
    [0, 0, 10, 256],
    [246, 0, 10, 256],
    [121, 0, 14, 256],
    [0, 66, 256, 9],
    [0, 248, 256, 8],
  ] as const) {
    ctx.fillStyle = '#21222b';
    ctx.fillRect(x - 3, y - 2, w + 6, h + 4);
    ctx.fillStyle = variant === 1 ? '#794b32' : '#d5cabb';
    ctx.fillRect(x, y, w, h);
  }
}

function display(ctx: CanvasRenderingContext2D, kind: number): void {
  ctx.fillStyle = '#18202a';
  ctx.fillRect(0, 0, 256, 256);
  const colors = ['#bf664d', '#e2b976', '#3c7471', '#d5cab3', '#8c4342'];
  for (let i = 0; i < 3; i++) {
    const x = 42 + i * 85;
    ctx.fillStyle = '#191c21';
    ctx.fillRect(x, 0, 2, 46);
    ctx.fillStyle = '#f9ce80';
    ctx.shadowBlur = 20;
    ctx.shadowColor = '#ffb358';
    ctx.beginPath();
    ctx.arc(x, 46, 11, Math.PI, 2 * Math.PI);
    ctx.fill();
    ctx.shadowBlur = 0;
  }
  if (kind === 4 || kind === 5) {
    // Deeper, darker vestibules alternate with backlit restaurant booths.
    ctx.fillStyle = '#594337';
    ctx.fillRect(10, 78, 236, 146);
    ctx.fillStyle = '#282331';
    ctx.fillRect(20, 89, 216, 122);
    if (kind === 4) {
      for (const x of [53, 178]) {
        ctx.fillStyle = '#814837';
        ctx.fillRect(x - 27, 154, 72, 60);
        ctx.fillStyle = '#d3ae80';
        ctx.fillRect(x, 146, 7, 68);
        ctx.fillStyle = '#f8daa9';
        ctx.fillRect(x - 45, 143, 94, 9);
        ctx.fillStyle = '#828853';
        ctx.fillRect(x, 115, 8, 27);
        ctx.fillStyle = '#eece8a';
        ctx.fillRect(x - 6, 124, 20, 18);
        ctx.fillStyle = '#faf1c8';
        ctx.fillRect(x + 24, 132, 6, 10);
      }
    } else {
      ctx.fillStyle = '#b69569';
      ctx.fillRect(24, 91, 205, 4);
      ctx.fillStyle = '#93a6ab';
      ctx.fillRect(26, 101, 201, 4);
      ctx.fillStyle = '#f8e6bf';
      ctx.fillRect(80, 117, 96, 29);
      ctx.fillStyle = '#2c3134';
      ctx.font = 'bold 17px sans-serif';
      ctx.fillText('ВІДЧИНЕНО', 81, 138, 94);
    }
  } else if (kind === 1) {
    for (const x of [62, 181]) {
      ctx.fillStyle = '#cbaf93';
      ctx.beginPath();
      ctx.ellipse(x, 86, 12, 16, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = x === 62 ? '#bf9072' : '#d6cdba';
      ctx.fillRect(x - 24, 104, 48, 88);
      ctx.fillStyle = '#504351';
      ctx.fillRect(x - 22, 183, 44, 56);
    }
  } else {
    for (let row = 0; row < 4; row++) {
      const y = 110 + row * 38;
      for (let i = 0; i < 14; i++) {
        const h = 13 + ((row * 3 + i * 7) % 18);
        ctx.fillStyle = colors[(row * 3 + i * 2) % 5]!;
        const x = 13 + 16.5 * i;
        if (kind === 2) {
          ctx.fillRect(x, y - h, 10, h);
          ctx.fillRect(x + 3, y - h - 6, 4, 7);
          ctx.fillStyle = '#e6c58f';
          ctx.fillRect(x, y - 13, 10, 7);
        } else if (kind === 3) {
          ctx.beginPath();
          ctx.ellipse(x, y - 6, 8, 5, -0.25, 0, Math.PI * 2);
          ctx.fill();
        } else ctx.fillRect(x, y - h, 14, h);
      }
      ctx.fillStyle = '#966c47';
      ctx.fillRect(0, y, 256, 5);
    }
  }
  const reflection = ctx.createLinearGradient(55, 0, 165, 256);
  reflection.addColorStop(0, '#7896b467');
  reflection.addColorStop(0.53, '#92b0c03c');
  reflection.addColorStop(0.54, '#44425355');
  reflection.addColorStop(1, '#26202b55');
  ctx.fillStyle = reflection;
  ctx.fillRect(0, 0, 256, 256);
}

// One atlas and a single indexed mesh for all panes, fascia lettering and enamel plates.
export class GoldenGateWindows {
  private readonly positions: number[] = [];
  private readonly uvs: number[] = [];
  private readonly surfaces: number[] = [];
  private readonly indices: number[] = [];
  private readonly tiles = new Map<string, number>();
  private readonly canvas = document.createElement('canvas');

  constructor() {
    this.canvas.width = 2048;
    this.canvas.height = 1024;
  }

  private tile(key: string, draw: Painter): number {
    const cached = this.tiles.get(key);
    if (cached !== undefined) return cached;
    const index = this.tiles.size;
    if (index >= rows * columns) throw new Error('Golden Gate window atlas full');
    const ctx = this.canvas.getContext('2d')!;
    ctx.save();
    ctx.translate((index % columns) * tileWidth, Math.floor(index / columns) * tileHeight);
    ctx.scale(tileWidth / 256, tileHeight / 256);
    ctx.beginPath();
    ctx.rect(0, 0, 256, 256);
    ctx.clip();
    draw(ctx);
    ctx.restore();
    this.tiles.set(key, index);
    return index;
  }

  pane(
    frame: THREE.Matrix4,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    variant: number,
    shop = false,
  ): void {
    const index = shop
      ? this.tile('shop' + variant, (ctx) => display(ctx, variant))
      : this.tile('sash' + variant, (ctx) => sash(ctx, variant));
    this.quad(frame, x, y, z, w, h, index, shop ? -0.78 : variant === 3 ? -0.85 : 0);
  }

  sign(
    frame: THREE.Matrix4,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    text: string,
    paint: string,
  ): void {
    const index = this.tile(text, (ctx) => {
      ctx.fillStyle = paint;
      ctx.fillRect(0, 0, 256, 256);
      ctx.fillStyle = '#ffedc9';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = 'bold 60px ' + (paint === '#273e37' ? 'Georgia' : 'Arial');
      ctx.scale(1, 2.5);
      ctx.fillText(text, 128, 54, 232);
    });
    this.quad(frame, x, y, z, w, h, index, -0.95);
  }

  private quad(
    frame: THREE.Matrix4,
    x: number,
    y: number,
    z: number,
    w: number,
    h: number,
    index: number,
    glow: number,
  ): void {
    const i = this.positions.length / 3;
    for (const [u, v] of [
      [0, 0],
      [1, 0],
      [1, 1],
      [0, 1],
    ] as const) {
      const p = new THREE.Vector3(x + (u - 0.5) * w, y + (v - 0.5) * h, z).applyMatrix4(frame);
      this.positions.push(p.x, p.y, p.z);
      this.uvs.push(
        ((index % columns) * tileWidth + inset + (tileWidth - 2 * inset) * u) / this.canvas.width,
        1 -
          (Math.floor(index / columns) * tileHeight + inset + (tileHeight - 2 * inset) * (1 - v)) /
            this.canvas.height,
      );
      this.surfaces.push(WeaveKind.Plain, glow, 1);
    }
    this.indices.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }

  mesh(uniforms: SharedWashUniforms): THREE.Mesh {
    const geometry = new THREE.BufferGeometry();
    geometry.setIndex(this.indices);
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(this.positions, 3));
    geometry.setAttribute('uv', new THREE.Float32BufferAttribute(this.uvs, 2));
    geometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(this.positions.length).fill(1), 3));
    geometry.setAttribute('surface', new THREE.Float32BufferAttribute(this.surfaces, 3));
    geometry.computeVertexNormals();
    const card = new THREE.CanvasTexture(this.canvas);
    card.anisotropy = 4;
    const material = createWashShaderMaterial(uniforms, { card, name: 'golden_gate_windows' });
    material.addEventListener('dispose', () => card.dispose());
    return new THREE.Mesh(geometry, material);
  }
}
