import * as THREE from 'three';
import finishVert from '../shaders/finish.vert?raw';
import finishFrag from '../shaders/finish.frag?raw';
import {
  createStrokeSheetTexture,
  createWeaveArrayTexture,
} from './materialBinder';
import type {
  BloomBlitUniforms,
  FinishUniforms,
  FlourishKind,
  PainterlyGain,
  PainterlyQualityLevel,
  PlayerMovementMode,
  RenderFrameSnapshot,
  SharedWashUniforms,
  SkyUniforms,
} from './types';

export interface PainterlyPipelineOptions {
  readonly canvas: HTMLCanvasElement;
  readonly width?: number;
  readonly height?: number;
  readonly pixelRatio?: number;
  readonly quality?: PainterlyQualityLevel;
  readonly camera?: THREE.PerspectiveCamera;
}

const QUALITY_LEVELS: readonly PainterlyGain[] = [
  {
    screen: 0,
    hatch: 0,
    ink: 0.6,
    plates: 0.7,
    ghost: 0,
    group: 0,
    rim: 0.6,
    glass: 1,
    rooms: 1,
    layers: 0,
    glow: 0,
    flourish: 0,
  },
  {
    screen: 0.8,
    hatch: 0.8,
    ink: 1,
    plates: 1,
    ghost: 0.7,
    group: 0,
    rim: 1,
    glass: 1,
    rooms: 1,
    layers: 0,
    glow: 0.7,
    flourish: 1,
  },
  {
    screen: 1,
    hatch: 1,
    ink: 1,
    plates: 1,
    ghost: 1,
    group: 0,
    rim: 1,
    glass: 1,
    rooms: 1,
    layers: 0,
    glow: 1,
    flourish: 1,
  },
];

const HALFTONE_PITCH = 1 / 96;

const BLOOM_FILTER_FRAG = /* glsl */ `
uniform sampler2D source;
uniform vec2 footprint;
uniform bool seed;
varying vec2 point;

vec3 fetchLight(vec2 p) {
  vec4 lit = texture2D(source, p);
  vec3 x = min(vec3(3.75), lit.rgb);
  if (!seed) return x;
  float shaft = clamp(lit.a - 1.0, 0.0, 1.0);
  x *= (1.0 - 0.5 * shaft) / max(1.0, mix(1.0, max(max(x.x, x.y), x.z) * 0.9, shaft));
  float br = dot(x, vec3(0.27, 0.55, 0.18));
  float a = max(max(x.x, x.y), x.z);
  return x * (0.39 * smoothstep(0.66, 1.24, a) + 0.61 * smoothstep(0.60, 1.18, br));
}

void main() {
  vec2 d = footprint;
  vec3 light = fetchLight(point) * 0.36;
  light += 0.16 * (
    fetchLight(point + d)
    + fetchLight(point - d)
    + fetchLight(point + vec2(d.x, -d.y))
    + fetchLight(point + vec2(-d.x, d.y))
  );
  gl_FragColor = vec4(light, 1.0);
}
`;

const SKY_VERT = /* glsl */ `
varying vec3 direction;
void main() {
  direction = position;
  vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0);
  gl_Position = p.xyww;
  #ifdef USE_REVERSED_DEPTH_BUFFER
    gl_Position.z = 0.0;
  #endif
}
`;

const SKY_FRAG = /* glsl */ `
uniform float time, night, paint;
uniform vec3 sun;
varying vec3 direction;

float skySeed(vec3 p) {
  p = fract(p * vec3(0.1142, 0.1031, 0.1227));
  p += dot(p, p.yzx + 29.17);
  return fract((p.x + p.y) * p.z);
}

vec3 twilight(vec3 d, float h) {
  if (h < 0.074) return vec3(0.0);
  vec3 field = d * 148.0;
  vec3 cell = floor(field);
  float spark = skySeed(cell);
  vec3 b = fract(field) - 0.5;
  float pin = 1.0 - smoothstep(0.032, 0.122, length(b));
  float light = pin * smoothstep(0.9, 0.996, spark) * smoothstep(0.076, 0.345, h);
  vec3 lunar = normalize(vec3(0.692, 0.246, 0.761));
  vec3 dl = d - lunar;
  float dist = length(dl);
  float glow = 0.165 * exp(-dist * 10.0) + 0.29 * exp(-dist * 47.0);
  vec3 sphere = dl / 0.0179;
  sphere -= lunar * sqrt(max(0.0, 1.0 - dot(sphere, sphere)));
  float lit = smoothstep(-0.09, 0.12, dot(sphere, sun));
  float bands = sin(1620.0 * dl.x + 3070.0 * dl.y) * 0.023 + cos(892.0 * dl.z - 1051.0 * dl.y) * 0.037;
  float face = (1.0 - smoothstep(0.017, 0.0187, dist)) * (0.115 + (0.89 + bands) * lit);
  return vec3(0.449, 0.638, 0.96) * (glow + light * 0.72) + vec3(1.18, 1.12, 1.04) * face;
}

void main() {
  vec3 ray = normalize(direction);
  vec2 east = ray.xz / max(length(ray.xz), 0.001);
  float height = asin(clamp(ray.y, -1.0, 1.0));
  float glowDir = dot(east, normalize(sun.xz));
  float west = smoothstep(-0.29, 0.66, glowDir);
  float starward = dot(ray, normalize(vec3(sun.x, 0.156, sun.z)));
  float h = smoothstep(-0.12, 0.94, height);

  // Painterly golden-hour Kyiv sky gradient + soft cloud bands.
  float band = 0.5 + 0.5 * sin(ray.x * 5.0 + ray.z * 3.5 + time * 0.03) * cos(ray.y * 9.0 - time * 0.015);
  vec3 celadon = mix(vec3(0.96, 0.674, 0.68), vec3(0.239, 0.292, 0.585), smoothstep(-0.02, 0.83, height));
  vec3 warmCloud = mix(vec3(1.02, 0.58, 0.44), vec3(0.46, 0.34, 0.64), smoothstep(-0.05, 0.58, height));
  vec3 zenith = vec3(0.117, 0.167, 0.406);
  vec3 air = mix(celadon, warmCloud, west * (0.65 + 0.35 * band));
  air = mix(air, zenith, smoothstep(0.38, 1.15, height));

  float nightPhase = max(0.0, glowDir);
  vec3 evening = mix(
    vec3(0.214, 0.314, 0.572) + vec3(0.279, 0.103, 0.052) * pow(nightPhase, 4.0),
    vec3(0.025, 0.071, 0.203),
    smoothstep(-0.055, 0.413, height)
  );
  if (night > 0.001) evening += twilight(ray, height);

  air = mix(air, evening, night);
  float disc = 1.0 - smoothstep(0.000115, 0.000148, 1.0 - starward);
  vec3 sunset = exp((starward - 1.0) * 19.0) * vec3(0.223, 0.117, 0.068)
    + exp((starward - 1.0) * 85.0) * vec3(0.406, 0.195, 0.055)
    + exp((starward - 1.0) * 570.0) * vec3(0.531, 0.34, 0.116);
  air += (sunset + disc * vec3(1.88, 1.70, 1.27)) * (1.0 - night);

  vec3 real = mix(vec3(0.982, 0.716, 0.572), vec3(0.29, 0.47, 0.73), smoothstep(-0.04, 0.65, height));
  real += vec3(0.9, 0.65, 0.37) * (pow(max(0.0, starward), 70.0) + disc);
  air = mix(real * (1.0 - 0.66 * night), air, paint);
  air = mix(air, vec3(0.26, 0.227, 0.446) * (1.0 - 0.68 * night), 1.0 - smoothstep(-0.16, 0.012, height));
  gl_FragColor = vec4(air, 1.0);
}
`;

interface FlourishTrack {
  readonly uniform: THREE.IUniform<THREE.Vector4>;
  readonly at: THREE.Vector3;
  start: number;
  readonly life: number;
  power: number;
}

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function smoothstep(x: number, edge0: number, edge1: number): number {
  const t = clamp01((x - edge0) / (edge1 - edge0));
  return t * t * (3 - 2 * t);
}

export class PainterlyPipeline {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene: THREE.Scene;
  readonly camera: THREE.PerspectiveCamera;
  readonly sharedUniforms: SharedWashUniforms;
  readonly finishUniforms: FinishUniforms;

  private readonly strokeSheet: THREE.DataTexture;
  private readonly weave: THREE.DataArrayTexture;
  private readonly hdrTarget: THREE.WebGLRenderTarget;
  private readonly bloomPyramid: readonly THREE.WebGLRenderTarget[];
  private readonly blitUniforms: BloomBlitUniforms;
  private readonly blitMaterial: THREE.ShaderMaterial;
  private readonly finishMaterial: THREE.ShaderMaterial;
  private readonly quadGeometry: THREE.PlaneGeometry;
  private readonly quadMesh: THREE.Mesh;
  private readonly orthoCamera: THREE.OrthographicCamera;
  private readonly skyMesh: THREE.Mesh;
  private readonly skyMaterial: THREE.ShaderMaterial;
  private readonly skyGeometry: THREE.SphereGeometry;

  private readonly gain: PainterlyGain;
  private readonly burstTrack: FlourishTrack;
  private readonly dashTrack: FlourishTrack;
  private readonly panelTrack: FlourishTrack;
  private readonly flourishTracks: readonly FlourishTrack[];

  private qualityLevel: PainterlyQualityLevel;
  private prevMode: PlayerMovementMode = 'ground';
  private fallMomentum = 0;
  private speedLinesSweep = 0;
  private currentTime = 0;

  // Scratch math objects for zero-allocation per-frame updates
  private readonly scratchVec = new THREE.Vector3();
  private readonly scratchSunView = new THREE.Vector3();
  private readonly scratchMat3 = new THREE.Matrix3();

  constructor(options: PainterlyPipelineOptions) {
    this.renderer = new THREE.WebGLRenderer({
      canvas: options.canvas,
      antialias: false,
      powerPreference: 'high-performance',
      depth: true,
      stencil: false,
    });
    this.renderer.autoClear = true;
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;

    this.scene = new THREE.Scene();
    this.camera =
      options.camera ??
      new THREE.PerspectiveCamera(50, 16 / 9, 0.15, 4000);

    this.qualityLevel = options.quality ?? 2;
    const preset = QUALITY_LEVELS[this.qualityLevel] ?? QUALITY_LEVELS[2]!;
    this.gain = { ...preset };

    this.strokeSheet = createStrokeSheetTexture();
    this.weave = createWeaveArrayTexture(128);

    const lanterns: THREE.Vector4[] = [];
    const flares: THREE.Vector4[] = [];
    for (let i = 0; i < 6; i++) {
      lanterns.push(new THREE.Vector4(0, 0, 0, 0));
      flares.push(new THREE.Vector4(1, 0.85, 0.65, 0));
    }

    const sunDir = new THREE.Vector3(-0.78, 0.28, -0.56).normalize();

    this.sharedUniforms = {
      uSeason: { value: new THREE.Vector4(0, 1, 0, 0) },
      time: { value: 0 },
      wind: { value: 0.35 },
      paint: { value: 1.0 },
      night: { value: 0.0 },
      sun: { value: sunDir },
      tone: { value: new THREE.Vector4(1, 1, 0.01, 1) },
      grade: { value: new THREE.Vector4(0, 1, 1, 0) },
      mist: { value: new THREE.Vector2(0, 0) },
      strokeSheet: { value: this.strokeSheet },
      weave: { value: this.weave },
      lantern: { value: lanterns },
      flare: { value: flares },
      lightCount: { value: 0 },
    };

    const supportsHalfFloat = this.renderer.extensions.has('EXT_color_buffer_float');
    const targetType = supportsHalfFloat ? THREE.HalfFloatType : THREE.UnsignedByteType;
    const maxSamples = this.renderer.capabilities.maxSamples;
    const samples = this.qualityLevel === 0 ? 0 : Math.min(4, maxSamples);

    const depthTexture = new THREE.DepthTexture(1, 1, THREE.UnsignedIntType);
    depthTexture.minFilter = THREE.NearestFilter;
    depthTexture.magFilter = THREE.NearestFilter;

    this.hdrTarget = new THREE.WebGLRenderTarget(1, 1, {
      type: targetType,
      depthTexture,
      samples,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
    });

    const pyramidTargets: THREE.WebGLRenderTarget[] = [];
    for (let i = 0; i < 6; i++) {
      pyramidTargets.push(
        new THREE.WebGLRenderTarget(1, 1, {
          type: targetType,
          depthBuffer: false,
          minFilter: THREE.LinearFilter,
          magFilter: THREE.LinearFilter,
        }),
      );
    }
    this.bloomPyramid = pyramidTargets;

    this.blitUniforms = {
      source: { value: null },
      footprint: { value: new THREE.Vector2(1, 1) },
      seed: { value: false },
    };

    this.blitMaterial = new THREE.ShaderMaterial({
      name: 'kyiv_bloom_blit',
      vertexShader: finishVert,
      fragmentShader: BLOOM_FILTER_FRAG,
      uniforms: this.blitUniforms,
      depthTest: false,
      depthWrite: false,
    });

    const burstUniform: THREE.IUniform<THREE.Vector4> = {
      value: new THREE.Vector4(0.5, 0.5, 1, 0),
    };
    const dashUniform: THREE.IUniform<THREE.Vector4> = {
      value: new THREE.Vector4(0.5, 0.5, 0, 0),
    };
    const panelUniform: THREE.IUniform<THREE.Vector4> = {
      value: new THREE.Vector4(0.5, 0.5, 1, 0),
    };

    this.burstTrack = {
      uniform: burstUniform,
      at: new THREE.Vector3(),
      start: -10,
      life: 0.3,
      power: 0,
    };
    this.dashTrack = {
      uniform: dashUniform,
      at: new THREE.Vector3(),
      start: -10,
      life: 0.2,
      power: 0,
    };
    this.panelTrack = {
      uniform: panelUniform,
      at: new THREE.Vector3(),
      start: -10,
      life: 0.34,
      power: 0,
    };
    this.flourishTracks = [this.burstTrack, this.dashTrack, this.panelTrack];

    this.finishUniforms = {
      film: { value: this.hdrTarget.texture },
      depths: { value: this.hdrTarget.depthTexture },
      aura1: { value: pyramidTargets[1]!.texture },
      aura2: { value: pyramidTargets[2]!.texture },
      aura3: { value: pyramidTargets[3]!.texture },
      aura4: { value: pyramidTargets[5]!.texture },
      invProj: { value: this.camera.projectionMatrixInverse },
      stepSize: { value: new THREE.Vector2(1, 1) },
      nearZ: { value: this.camera.near },
      farZ: { value: this.camera.far },
      focus: { value: 6.0 },
      paint: this.sharedUniforms.paint,
      night: this.sharedUniforms.night,
      inkLoad: { value: 1.0 },
      time: this.sharedUniforms.time,
      sunRay: { value: new THREE.Vector3(0, 0.3, -0.95) },
      press: { value: new THREE.Vector4(1, 1, 1, 1) },
      extra: { value: new THREE.Vector4(1, 0, 0, 0) },
      burst: burstUniform,
      dash: dashUniform,
      panel: panelUniform,
    };

    this.finishMaterial = new THREE.ShaderMaterial({
      name: 'kyiv_finish',
      vertexShader: finishVert,
      fragmentShader: finishFrag,
      uniforms: this.finishUniforms,
      depthTest: false,
      depthWrite: false,
    });

    this.quadGeometry = new THREE.PlaneGeometry(2, 2);
    this.quadMesh = new THREE.Mesh(this.quadGeometry, this.finishMaterial);
    this.quadMesh.frustumCulled = false;
    this.orthoCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

    const skyUniforms: SkyUniforms = {
      time: this.sharedUniforms.time,
      night: this.sharedUniforms.night,
      paint: this.sharedUniforms.paint,
      sun: this.sharedUniforms.sun,
    };
    this.skyGeometry = new THREE.SphereGeometry(10, 32, 20);
    this.skyMaterial = new THREE.ShaderMaterial({
      name: 'kyiv_sky',
      vertexShader: SKY_VERT,
      fragmentShader: SKY_FRAG,
      uniforms: skyUniforms,
      side: THREE.BackSide,
      depthWrite: false,
    });
    this.skyMesh = new THREE.Mesh(this.skyGeometry, this.skyMaterial);
    this.skyMesh.frustumCulled = false;
    this.skyMesh.renderOrder = 1000;
    this.scene.add(this.skyMesh);

    const initW = options.width ?? (options.canvas.clientWidth || window.innerWidth || 1280);
    const initH = options.height ?? (options.canvas.clientHeight || window.innerHeight || 720);
    const initDpr = options.pixelRatio ?? Math.min(window.devicePixelRatio || 1, 2);
    this.resize(initW, initH, initDpr);
  }

  setQuality(level: PainterlyQualityLevel): void {
    this.qualityLevel = level;
    const preset = QUALITY_LEVELS[level];
    if (preset) {
      Object.assign(this.gain, preset);
    }
  }

  getQuality(): PainterlyQualityLevel {
    return this.qualityLevel;
  }

  setPaint(amount: number): void {
    this.sharedUniforms.paint.value = clamp01(amount);
  }

  private nightTarget = 0;

  setNight(amount: number, animate = false): void {
    this.nightTarget = clamp01(amount);
    if (!animate) this.sharedUniforms.night.value = this.nightTarget;
  }

  advanceNight(dt: number): number {
    const night = this.sharedUniforms.night;
    const step = dt / 1.2;
    night.value = night.value < this.nightTarget
      ? Math.min(this.nightTarget, night.value + step)
      : Math.max(this.nightTarget, night.value - step);
    return night.value;
  }

  setSunDirection(x: number, y: number, z: number): void {
    this.sharedUniforms.sun.value.set(x, y, z).normalize();
  }

  triggerFlourish(kind: FlourishKind, worldX: number, worldY: number, worldZ: number, strength = 1): void {
    if (!(strength > 0) || this.gain.flourish <= 0) return;
    const track =
      kind === 'burst'
        ? this.burstTrack
        : kind === 'lines'
          ? this.dashTrack
          : this.panelTrack;
    track.at.set(worldX, worldY, worldZ);
    track.start = this.currentTime;
    track.power = Math.min(1.5, strength);
  }

  resize(width: number, height: number, pixelRatio = this.renderer.getPixelRatio()): void {
    const safeW = Math.max(1, Math.floor(width));
    const safeH = Math.max(1, Math.floor(height));
    const dpr = Math.max(1, Math.min(pixelRatio, 2));

    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(safeW, safeH, false);

    this.camera.aspect = safeW / safeH;
    this.camera.updateProjectionMatrix();

    const bufferW = Math.max(1, Math.floor(safeW * dpr));
    const bufferH = Math.max(1, Math.floor(safeH * dpr));

    this.hdrTarget.setSize(bufferW, bufferH);
    for (let i = 0; i < this.bloomPyramid.length; i++) {
      const target = this.bloomPyramid[i];
      if (target) {
        target.setSize(Math.max(1, bufferW >> (i + 1)), Math.max(1, bufferH >> (i + 1)));
      }
    }
    this.finishUniforms.stepSize.value.set(1 / bufferW, 1 / bufferH);
  }

  /**
   * Renders one frame strictly from the immutable `RenderFrameSnapshot`.
   * Performs zero heap allocations.
   */
  render(snapshot: RenderFrameSnapshot): void {
    this.currentTime = snapshot.time;
    this.sharedUniforms.time.value = snapshot.time;

    // Update camera from immutable snapshot
    this.camera.position.set(
      snapshot.cameraPosition.x,
      snapshot.cameraPosition.y,
      snapshot.cameraPosition.z,
    );
    this.camera.lookAt(
      snapshot.cameraLookAt.x,
      snapshot.cameraLookAt.y,
      snapshot.cameraLookAt.z,
    );
    if (snapshot.cameraRoll) {
      this.camera.rotateZ(snapshot.cameraRoll);
    }
    if (Math.abs(this.camera.fov - snapshot.cameraFov) > 0.01) {
      this.camera.fov = snapshot.cameraFov;
      this.camera.updateProjectionMatrix();
    }
    this.camera.updateMatrixWorld();

    // Update view-space sun ray for ink shadow weight & atmospheric glow
    this.scratchMat3.setFromMatrix4(this.camera.matrixWorldInverse);
    this.scratchSunView
      .copy(this.sharedUniforms.sun.value)
      .applyMatrix3(this.scratchMat3)
      .normalize();
    this.finishUniforms.sunRay.value.copy(this.scratchSunView);

    this.finishUniforms.nearZ.value = this.camera.near;
    this.finishUniforms.farZ.value = this.camera.far;
    this.finishUniforms.focus.value = Math.max(0.6, snapshot.focusDistance);

    // Update painterly look uniforms
    const paint = this.sharedUniforms.paint.value;
    const fovScale = 2 * Math.tan((this.camera.fov * Math.PI) / 360);
    this.sharedUniforms.tone.value.set(
      this.gain.screen * paint,
      this.gain.hatch * paint,
      fovScale * HALFTONE_PITCH,
      this.gain.rooms * paint,
    );
    this.sharedUniforms.grade.value.set(
      this.gain.group * paint,
      this.gain.rim * paint,
      this.gain.glass * paint,
      this.gain.layers * paint,
    );
    this.sharedUniforms.mist.value.set(
      this.gain.layers * paint,
      this.sharedUniforms.night.value,
    );
    this.finishUniforms.press.value.set(
      this.gain.ink,
      this.gain.plates,
      this.gain.ghost,
      this.gain.glow,
    );
    this.finishUniforms.extra.value.set(this.gain.flourish * paint, 0, 0, 0);

    // Auto-drive comic flourishes from snapshot motion state
    this.updateFlourishes(snapshot, paint);

    // 1. Render main scene into HDR color + depth target
    this.renderer.setRenderTarget(this.hdrTarget);
    this.renderer.render(this.scene, this.camera);

    // 2. 6-level bloom downsample pyramid
    let readTarget: THREE.WebGLRenderTarget = this.hdrTarget;
    this.quadMesh.material = this.blitMaterial;
    for (let i = 0; i < this.bloomPyramid.length; i++) {
      const level = this.bloomPyramid[i];
      if (!level) continue;
      const isSeed = readTarget === this.hdrTarget;
      const radius = isSeed ? 0.86 : 1.14;
      this.blitUniforms.source.value = readTarget.texture;
      this.blitUniforms.seed.value = isSeed;
      this.blitUniforms.footprint.value.set(
        radius / Math.max(1, readTarget.width),
        radius / Math.max(1, readTarget.height),
      );
      this.renderer.setRenderTarget(level);
      this.renderer.render(this.quadMesh, this.orthoCamera);
      readTarget = level;
    }

    // 3. Fullscreen Spider-Verse finish pass to screen
    this.quadMesh.material = this.finishMaterial;
    this.renderer.setRenderTarget(null);
    this.renderer.render(this.quadMesh, this.orthoCamera);
  }

  private updateFlourishes(snapshot: RenderFrameSnapshot, paint: number): void {
    const dt = snapshot.dt;
    const vx = snapshot.playerVelocity.x;
    const vy = snapshot.playerVelocity.y;
    const vz = snapshot.playerVelocity.z;
    const speed = Math.hypot(vx, vy, vz);

    if (snapshot.mode === 'swing' && this.prevMode !== 'swing' && this.fallMomentum > 26) {
      const anchor = snapshot.webAnchor ?? snapshot.playerPosition;
      this.triggerFlourish(
        'burst',
        anchor.x,
        anchor.y,
        anchor.z,
        smoothstep(this.fallMomentum, 26, 58) * 0.75 + 0.35,
      );
    }

    if (snapshot.mode === 'land' && this.prevMode !== 'land' && snapshot.landingImpact > 19) {
      this.triggerFlourish(
        'impact',
        snapshot.playerPosition.x,
        snapshot.playerPosition.y,
        snapshot.playerPosition.z,
        smoothstep(snapshot.landingImpact, 19, 44) * 0.9 + 0.3,
      );
    }

    const aloft = snapshot.mode === 'air' || snapshot.mode === 'jump';
    const divingFast = snapshot.diving && aloft && vy < -24;
    const flying = aloft || snapshot.mode === 'swing';
    const pace = divingFast
      ? smoothstep(speed, 34, 70)
      : flying
        ? 0.55 * smoothstep(speed, 50, 76)
        : 0;

    if (dt > 0) {
      const rate = pace > this.speedLinesSweep ? 5 : 9;
      this.speedLinesSweep += (pace - this.speedLinesSweep) * (1 - Math.exp(-dt * rate));
    }

    if (this.speedLinesSweep > 0.02 && speed > 0.001) {
      const invSpeed = 60 / speed;
      this.dashTrack.at.set(
        this.camera.position.x + vx * invSpeed,
        this.camera.position.y + vy * invSpeed,
        this.camera.position.z + vz * invSpeed,
      );
      this.dashTrack.start = snapshot.time;
      this.dashTrack.power = this.speedLinesSweep;
    }

    this.prevMode = snapshot.mode;
    this.fallMomentum = snapshot.mode === 'swing' ? 0 : Math.max(0, -vy) * 0.6 + speed * 0.4;

    for (let i = 0; i < this.flourishTracks.length; i++) {
      const track = this.flourishTracks[i];
      if (!track) continue;
      const age = (snapshot.time - track.start) / track.life;
      const live = age >= 0 && age < 1;
      track.uniform.value.z = live ? age : 1;
      track.uniform.value.w = live ? track.power * this.gain.flourish * paint : 0;
      if (live) {
        this.scratchVec.copy(track.at).project(this.camera);
        const behind = this.scratchVec.z > 1;
        track.uniform.value.x = behind ? 0.5 : this.scratchVec.x * 0.5 + 0.5;
        track.uniform.value.y = behind ? 0.5 : this.scratchVec.y * 0.5 + 0.5;
      }
    }
  }

  dispose(): void {
    this.hdrTarget.depthTexture?.dispose();
    this.hdrTarget.dispose();
    for (const level of this.bloomPyramid) {
      level.dispose();
    }
    this.blitMaterial.dispose();
    this.finishMaterial.dispose();
    this.quadGeometry.dispose();
    this.skyMaterial.dispose();
    this.skyGeometry.dispose();
    this.strokeSheet.dispose();
    this.weave.dispose();
    this.renderer.dispose();
  }
}
