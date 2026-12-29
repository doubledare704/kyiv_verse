import * as THREE from 'three';
import {
  createActorWashMaterial,
  ensureWashGeometryAttributes,
} from './materialBinder';
import { PlayerRig } from './PlayerRig';
import { SkinnedPlayerRig } from './SkinnedPlayerRig';
import type {
  RenderFrameSnapshot,
  SharedWashUniforms,
} from './types';

const WEB_SEGMENTS = 36;
const CAST_FLIGHT_SECONDS = 0.1;
const RECOIL_SECONDS = 0.18;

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
uniform vec3 uTint;
varying float vAlong;

void main() {
  float shimmer = 0.88 + 0.12 * sin(vAlong * 42.0);
  vec3 pearl = mix(vec3(0.76, 0.88, 1.04), vec3(1.18, 1.15, 1.08), uTension) * shimmer * uTint;
  // Alpha = 0.0 keeps the web line in the foreground actor mask so scenery chromatic slip never bleeds over it.
  gl_FragColor = vec4(pearl * uOpacity, 0.0);
}
`;

type WebRibbonUniforms = {
  uOpacity: THREE.IUniform<number>;
  uTension: THREE.IUniform<number>;
  uTint: THREE.IUniform<THREE.Vector3>;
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
  readonly playerRig: PlayerRig;
  readonly skinnedRig: SkinnedPlayerRig;
  readonly playerRoot: THREE.Group;
  readonly webMesh: THREE.Mesh;
  readonly zipReticleMesh: THREE.Mesh;

  private readonly actorMaterial: THREE.ShaderMaterial;
  private readonly webGeometry: THREE.BufferGeometry;
  private readonly webMaterial: THREE.ShaderMaterial;
  private readonly webUniforms: WebRibbonUniforms;
  private readonly webPositions: Float32Array;
  private readonly webPositionAttr: THREE.BufferAttribute;
  private readonly reticleGeometry: THREE.RingGeometry;
  private readonly reticleMaterial: THREE.MeshBasicMaterial;
  private readonly scratchCamPos = new THREE.Vector3();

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
    this.playerRig = new PlayerRig(this.actorMaterial, ensureWashGeometryAttributes);
    this.playerRoot = this.playerRig.root;
    this.group.add(this.playerRoot);

    this.skinnedRig = new SkinnedPlayerRig(sharedUniforms);
    this.group.add(this.skinnedRig.root);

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
      uTint: { value: new THREE.Vector3(1, 1, 1) },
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

    this.reticleGeometry = new THREE.RingGeometry(0.45, 0.62, 4);
    this.reticleMaterial = new THREE.MeshBasicMaterial({
      color: 0x38bdf8,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.9,
      depthTest: false,
      depthWrite: false,
    });
    this.zipReticleMesh = new THREE.Mesh(this.reticleGeometry, this.reticleMaterial);
    this.zipReticleMesh.name = 'kyiv_zip_reticle';
    this.zipReticleMesh.renderOrder = 20;
    this.zipReticleMesh.frustumCulled = false;
    this.zipReticleMesh.visible = false;
    this.group.add(this.zipReticleMesh);
  }

  async loadCharacter(
    id: string,
    url: string,
    webColor?: readonly [number, number, number],
  ): Promise<void> {
    if (webColor) {
      this.webUniforms.uTint.value.set(webColor[0], webColor[1], webColor[2]);
    } else {
      this.webUniforms.uTint.value.set(1, 1, 1);
    }
    await this.skinnedRig.loadCharacter(id, url);
    if (this.skinnedRig.hasActiveCharacter) {
      this.playerRig.root.visible = false;
    }
  }

  /**
   * Updates active player rig (realistic skinned GLB when loaded, else procedural fallback)
   * and dynamic web ribbon strictly from the immutable `RenderFrameSnapshot`. Zero heap allocations.
   */
  update(snapshot: RenderFrameSnapshot): void {
    // 1. Update active character rig and pose
    const handSide = snapshot.webHand;
    if (this.skinnedRig.hasActiveCharacter) {
      this.playerRig.root.visible = false;
      this.skinnedRig.update(snapshot);
      if (!this.skinnedRig.getWristWorldPosition(handSide, this.wrist)) {
        this.wrist.set(
          snapshot.playerPosition.x,
          snapshot.playerPosition.y + 1.25,
          snapshot.playerPosition.z,
        );
      }
    } else {
      this.playerRig.root.visible = true;
      this.playerRig.update(snapshot);
      this.playerRig.getWristWorldPosition(handSide, this.wrist);
    }

    // 1b. Update 3D Web-Zip target reticle (zero allocations)
    const zipTarget = snapshot.zipTarget ?? null;
    if (zipTarget !== null && !snapshot.webActive) {
      this.scratchCamPos.set(
        snapshot.cameraPosition.x,
        snapshot.cameraPosition.y,
        snapshot.cameraPosition.z,
      );
      this.zipReticleMesh.position.set(zipTarget.x, zipTarget.y + 0.35, zipTarget.z);
      this.zipReticleMesh.lookAt(this.scratchCamPos);
      const dist = this.zipReticleMesh.position.distanceTo(this.scratchCamPos);
      const pulse = 1 + 0.14 * Math.sin(snapshot.time * 8.0);
      const s = Math.max(0.6, Math.min(3.5, dist * 0.045)) * pulse;
      this.zipReticleMesh.scale.set(s, s, 1);
      this.reticleMaterial.color.setHex(snapshot.zipPointLaunchReady ? 0xfbbf24 : 0x38bdf8);
      this.zipReticleMesh.visible = true;
    } else {
      this.zipReticleMesh.visible = false;
    }

    const cosYaw = Math.cos(snapshot.playerYaw);
    const sinYaw = Math.sin(snapshot.playerYaw);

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
    this.skinnedRig.dispose();
    this.playerRig.dispose();
    this.actorMaterial.dispose();
    this.webGeometry.dispose();
    this.webMaterial.dispose();
    this.reticleGeometry.dispose();
    this.reticleMaterial.dispose();
  }
}
