import * as THREE from 'three';
import {
  createActorWashMaterial,
  ensureWashGeometryAttributes,
} from './materialBinder';
import {
  WeaveKind,
  type RenderFrameSnapshot,
  type SharedWashUniforms,
  type SurfaceBindingSpec,
} from './types';

const WEB_SEGMENTS = 36;
const CAST_FLIGHT_SECONDS = 0.1;
const RECOIL_SECONDS = 0.18;

const ACTOR_SUIT_PRIMARY: SurfaceBindingSpec = {
  kind: WeaveKind.Cloth,
  glow: 0,
  grip: 1.0,
  defaultColor: [0.84, 0.14, 0.22],
};

const ACTOR_SUIT_SECONDARY: SurfaceBindingSpec = {
  kind: WeaveKind.Cloth,
  glow: 0,
  grip: 1.0,
  defaultColor: [0.11, 0.14, 0.34],
};

const WEB_RIBBON_VERT = /* glsl */ `
attribute float aWidth;
attribute float aAlong;
varying float vAlong;

void main() {
  vAlong = aAlong;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const WEB_RIBBON_FRAG = /* glsl */ `
uniform float uOpacity;
uniform float uTension;
varying float vAlong;

void main() {
  float shimmer = 0.88 + 0.12 * sin(vAlong * 42.0);
  vec3 pearl = mix(vec3(0.76, 0.88, 1.04), vec3(1.18, 1.15, 1.08), uTension) * shimmer;
  // Alpha = 0.0 keeps the web line in the foreground actor mask so scenery chromatic slip never bleeds over it.
  gl_FragColor = vec4(pearl * uOpacity, 0.0);
}
`;

type WebRibbonUniforms = {
  uOpacity: THREE.IUniform<number>;
  uTension: THREE.IUniform<number>;
};

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function smoothstep(x: number, edge0: number, edge1: number): number {
  const t = clamp01((x - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
}

/**
 * Renders the stylized player proxy (using `coverage = 0.0` so `finish.frag`
 * applies crisp foreground comic outlines) and the dynamic web-line ribbon
 * purely from immutable `RenderFrameSnapshot`s with zero per-frame allocations.
 */
export class WebLineView {
  readonly group: THREE.Group;
  readonly playerRoot: THREE.Group;
  readonly webMesh: THREE.Mesh;

  private readonly actorMaterial: THREE.ShaderMaterial;
  private readonly webGeometry: THREE.BufferGeometry;
  private readonly webMaterial: THREE.ShaderMaterial;
  private readonly webUniforms: WebRibbonUniforms;
  private readonly webPositions: Float32Array;
  private readonly webPositionAttr: THREE.BufferAttribute;
  private readonly disposedGeometries: THREE.BufferGeometry[] = [];

  // Persistent web-line animation state (visual only; never mutates gameplay)
  private active = false;
  private age = 0;
  private recoil = 0;
  private reach = 0;
  private smoothedTension = 0;
  private smoothedSlack = 0;
  private readonly tip = new THREE.Vector3();
  private readonly wrist = new THREE.Vector3();
  private readonly tangent = new THREE.Vector3();
  private readonly aside = new THREE.Vector3(1, 0, 0);
  private readonly up = new THREE.Vector3(0, 1, 0);
  private readonly drop = new THREE.Vector3();
  private readonly viewDir = new THREE.Vector3();
  private readonly ribbonSide = new THREE.Vector3();
  private readonly samplePoint = new THREE.Vector3();

  constructor(sharedUniforms: SharedWashUniforms) {
    this.group = new THREE.Group();
    this.group.name = 'kyiv_player_and_web';

    this.actorMaterial = createActorWashMaterial(sharedUniforms, 'kyiv_runner_actor');
    this.playerRoot = this.buildPlayerProxy();
    this.group.add(this.playerRoot);

    // Pre-allocate ribbon geometry: (WEB_SEGMENTS + 1) * 2 vertices
    const vertexCount = (WEB_SEGMENTS + 1) * 2;
    this.webPositions = new Float32Array(vertexCount * 3);
    const widths = new Float32Array(vertexCount);
    const alongs = new Float32Array(vertexCount);
    const indices = new Uint16Array(WEB_SEGMENTS * 6);

    for (let i = 0; i <= WEB_SEGMENTS; i++) {
      const s = i / WEB_SEGMENTS;
      alongs[i * 2] = s;
      alongs[i * 2 + 1] = s;
      widths[i * 2] = -1;
      widths[i * 2 + 1] = 1;
    }

    for (let i = 0; i < WEB_SEGMENTS; i++) {
      const base = i * 2;
      const idx = i * 6;
      indices[idx] = base;
      indices[idx + 1] = base + 1;
      indices[idx + 2] = base + 2;
      indices[idx + 3] = base + 1;
      indices[idx + 4] = base + 3;
      indices[idx + 5] = base + 2;
    }

    this.webGeometry = new THREE.BufferGeometry();
    this.webPositionAttr = new THREE.BufferAttribute(this.webPositions, 3);
    this.webPositionAttr.setUsage(THREE.DynamicDrawUsage);
    this.webGeometry.setAttribute('position', this.webPositionAttr);
    this.webGeometry.setAttribute('aWidth', new THREE.BufferAttribute(widths, 1));
    this.webGeometry.setAttribute('aAlong', new THREE.BufferAttribute(alongs, 1));
    this.webGeometry.setIndex(new THREE.BufferAttribute(indices, 1));

    this.webUniforms = {
      uOpacity: { value: 0 },
      uTension: { value: 0 },
    };

    this.webMaterial = new THREE.ShaderMaterial({
      name: 'kyiv_web_ribbon',
      vertexShader: WEB_RIBBON_VERT,
      fragmentShader: WEB_RIBBON_FRAG,
      uniforms: this.webUniforms,
      side: THREE.DoubleSide,
      transparent: false,
      depthWrite: true,
    });

    this.webMesh = new THREE.Mesh(this.webGeometry, this.webMaterial);
    this.webMesh.name = 'kyiv_web_line';
    this.webMesh.frustumCulled = false;
    this.webMesh.visible = false;
    this.group.add(this.webMesh);
  }

  private buildPlayerProxy(): THREE.Group {
    const root = new THREE.Group();
    root.name = 'kyiv_player_proxy';

    const addPart = (
      geometry: THREE.BufferGeometry,
      spec: SurfaceBindingSpec,
      x: number,
      y: number,
      z: number,
    ): THREE.Mesh => {
      ensureWashGeometryAttributes(geometry, spec);
      this.disposedGeometries.push(geometry);
      const mesh = new THREE.Mesh(geometry, this.actorMaterial);
      mesh.position.set(x, y, z);
      root.add(mesh);
      return mesh;
    };

    // Compact articulated runner silhouette (~1.75m tall, origin at feet)
    addPart(new THREE.CapsuleGeometry(0.19, 0.42, 6, 12), ACTOR_SUIT_PRIMARY, 0, 1.05, 0);
    addPart(new THREE.SphereGeometry(0.145, 12, 10), ACTOR_SUIT_PRIMARY, 0, 1.54, 0.02);
    addPart(new THREE.CapsuleGeometry(0.065, 0.44, 4, 8), ACTOR_SUIT_SECONDARY, -0.27, 1.02, 0.04);
    addPart(new THREE.CapsuleGeometry(0.065, 0.44, 4, 8), ACTOR_SUIT_SECONDARY, 0.27, 1.02, 0.04);
    addPart(new THREE.CapsuleGeometry(0.085, 0.56, 4, 8), ACTOR_SUIT_SECONDARY, -0.11, 0.42, 0);
    addPart(new THREE.CapsuleGeometry(0.085, 0.56, 4, 8), ACTOR_SUIT_SECONDARY, 0.11, 0.42, 0);

    return root;
  }

  /**
   * Updates player proxy transform and dynamic web ribbon strictly from
   * the immutable `RenderFrameSnapshot`. Zero heap allocations.
   */
  update(snapshot: RenderFrameSnapshot): void {
    // 1. Update player proxy transform
    this.playerRoot.position.set(
      snapshot.playerPosition.x,
      snapshot.playerPosition.y,
      snapshot.playerPosition.z,
    );

    const speed = Math.hypot(
      snapshot.playerVelocity.x,
      snapshot.playerVelocity.y,
      snapshot.playerVelocity.z,
    );
    const leanPitch = snapshot.diving
      ? 0.85
      : snapshot.mode === 'swing'
        ? Math.min(0.45, speed * 0.012)
        : snapshot.playerPitch * 0.35;

    this.playerRoot.rotation.set(leanPitch, snapshot.playerYaw, 0, 'YXZ');

    // Compute world-space wrist anchor on the active hand
    const handSide = snapshot.webHand;
    const cosYaw = Math.cos(snapshot.playerYaw);
    const sinYaw = Math.sin(snapshot.playerYaw);
    this.wrist.set(
      snapshot.playerPosition.x + handSide * 0.28 * cosYaw,
      snapshot.playerPosition.y + 1.25,
      snapshot.playerPosition.z - handSide * 0.28 * sinYaw,
    );

    // 2. Update web ribbon state
    const anchor = snapshot.webActive ? snapshot.webAnchor : null;
    const castNew =
      anchor !== null &&
      (!this.active ||
        (this.tip.x - anchor.x) ** 2 +
          (this.tip.y - anchor.y) ** 2 +
          (this.tip.z - anchor.z) ** 2 >
          0.0001);

    if (castNew && anchor !== null) {
      this.active = true;
      this.age = 0;
      this.recoil = 0;
      this.reach = 0;
      this.smoothedTension = 0;
      this.smoothedSlack = 0;
      this.tip.set(anchor.x, anchor.y, anchor.z);
      this.aside.set(handSide * cosYaw, 0, -handSide * sinYaw).normalize();
    } else if (anchor === null && this.active) {
      this.active = false;
      this.recoil = 0;
    }

    if (!this.active && this.reach <= 0.0001) {
      this.webMesh.visible = false;
      return;
    }

    const dt = Math.max(0, snapshot.dt);
    this.tangent.subVectors(this.tip, this.wrist);
    const length = this.tangent.length();
    if (length < 0.08) {
      this.active = false;
      this.reach = 0;
      this.webMesh.visible = false;
      return;
    }
    this.tangent.multiplyScalar(1 / length);

    // Parallel-transport frame so the web does not twist abruptly through the bottom of a swing
    this.aside.addScaledVector(this.tangent, -this.aside.dot(this.tangent));
    if (this.aside.lengthSq() < 0.002) {
      this.aside.set(0, 1, 0).cross(this.tangent).multiplyScalar(handSide);
    }
    this.aside.normalize();
    this.up.crossVectors(this.tangent, this.aside).multiplyScalar(handSide).normalize();

    if (this.active) {
      this.age += dt;
      this.smoothedTension += (snapshot.webTension - this.smoothedTension) * (1 - Math.exp(-29 * dt));
      this.smoothedSlack += (snapshot.webSlack - this.smoothedSlack) * (1 - Math.exp(-12 * dt));
      const p = Math.min(1, this.age / CAST_FLIGHT_SECONDS);
      this.reach = p * (0.46 + 0.54 * p + 0.73 * p * (1 - p));
    } else {
      const prevFree = this.recoil;
      this.recoil = Math.min(1, this.recoil + dt / RECOIL_SECONDS);
      const ratio = (1 - this.recoil * this.recoil) / Math.max(0.0001, 1 - prevFree * prevFree);
      this.reach *= ratio * ratio;
      this.smoothedTension *= Math.exp(-21 * dt);
      if (this.recoil >= 1 || this.reach <= 0.001) {
        this.reach = 0;
        this.webMesh.visible = false;
        return;
      }
    }

    const span = this.reach * length;
    const opacity = 1 - smoothstep(this.recoil, 0.68, 0.99);
    const castTime = this.age / CAST_FLIGHT_SECONDS;
    const throwBend =
      Math.min(3.7, 0.105 * length) * this.reach * (1 - smoothstep(castTime, 0.45, 1.09));
    const curl = Math.sin(Math.PI * this.recoil) * Math.min(3.5, 0.12 * length) * (1 - this.recoil * this.recoil);
    const off = 1 - this.smoothedTension;
    const dip = Math.min(0.3 * length, Math.sqrt(Math.max(0, 0.375 * length * this.smoothedSlack)));
    const wave = snapshot.time * 4.2 + handSide * 1.73;

    this.drop.set(0, -1, 0).addScaledVector(this.tangent, this.tangent.y);

    // Camera-facing ribbon width vector
    this.viewDir.set(
      snapshot.cameraPosition.x - this.wrist.x,
      snapshot.cameraPosition.y - this.wrist.y,
      snapshot.cameraPosition.z - this.wrist.z,
    );
    this.ribbonSide.crossVectors(this.tangent, this.viewDir);
    if (this.ribbonSide.lengthSq() < 0.0001) {
      this.ribbonSide.copy(this.aside);
    } else {
      this.ribbonSide.normalize();
    }

    for (let i = 0; i <= WEB_SEGMENTS; i++) {
      const q = i / WEB_SEGMENTS;
      const angle = Math.PI * q;
      const loose = Math.sin(angle);
      const arc = 4 * q * (1 - q) * throwBend;
      const twist = angle * (1.12 + 0.81 * this.recoil) - 3.2 * this.recoil;
      const flutter = 0.012 * off * loose;

      this.samplePoint
        .copy(this.wrist)
        .addScaledVector(this.tangent, span * q)
        .addScaledVector(
          this.aside,
          0.91 * arc + curl * q * Math.sin(twist) + flutter * Math.sin(8 * angle - wave),
        )
        .addScaledVector(
          this.up,
          0.35 * arc + curl * q * 0.57 * (0.43 + Math.cos(twist)) + flutter * Math.cos(7 * angle + wave),
        )
        .addScaledVector(this.drop, 4 * q * (1 - q) * dip);

      const halfWidth = (0.018 + 0.01 * (1 - q)) * (this.active ? 1 : 1 - 0.5 * this.recoil);
      const vIdx = i * 6;
      const sx = this.ribbonSide.x * halfWidth;
      const sy = this.ribbonSide.y * halfWidth;
      const sz = this.ribbonSide.z * halfWidth;

      this.webPositions[vIdx] = this.samplePoint.x - sx;
      this.webPositions[vIdx + 1] = this.samplePoint.y - sy;
      this.webPositions[vIdx + 2] = this.samplePoint.z - sz;

      this.webPositions[vIdx + 3] = this.samplePoint.x + sx;
      this.webPositions[vIdx + 4] = this.samplePoint.y + sy;
      this.webPositions[vIdx + 5] = this.samplePoint.z + sz;
    }

    this.webPositionAttr.needsUpdate = true;
    this.webUniforms.uOpacity.value = opacity;
    this.webUniforms.uTension.value = clamp01(this.smoothedTension);
    this.webMesh.visible = true;
  }

  dispose(): void {
    for (const geom of this.disposedGeometries) {
      geom.dispose();
    }
    this.disposedGeometries.length = 0;
    this.actorMaterial.dispose();
    this.webGeometry.dispose();
    this.webMaterial.dispose();
  }
}
