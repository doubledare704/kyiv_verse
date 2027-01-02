# PORTING.md — `swingverse` → `kyiv_verse` Porting Details & File Navigation

Reference guide for the completed port of core gameplay, camera, input, and painterly rendering systems from [`earthtojake/swingverse`](https://github.com/earthtojake/swingverse) (MIT) into **`kyiv_verse`**.

For architectural rules, strict TypeScript conventions, and Blender asset contracts, see [AGENTS.md](./AGENTS.md).

---

## 1. Reference vs. Target Stack

| Area | `swingverse` (reference) | `kyiv_verse` (target) |
|---|---|---|
| Three.js | `0.180.0` | `0.188.0` |
| Bundler | Vite `7.2.2` (`?raw` GLSL) | Vite `8.4.6` (`?raw` GLSL + `src/types/glsl.d.ts`) |
| Language | Vanilla JS | TypeScript `7.1.2` (`strict`, `noUncheckedIndexedAccess`, `noImplicitOverride`, `erasableSyntaxOnly`) |
| Physics & Anchors | Custom analytical AABB/cylinder (`src/game/motion/{geometry,body,hooks}.js`) | `@dimforge/rapier3d-compat` `0.21.0` behind `IPhysicsWorld` |
| World Geometry | Procedural Manhattan/Brooklyn generator (`src/world/`, `src/island/`) | Chunked Blender `.glb` districts (`kyiv_<district>_{visual,collider}.glb`) via `public/world/manifest.json` |
| Audio | Offline FFmpeg synthesis (`scripts/sound/`) | Static `.mp3`/`.ogg` playback via `ThreeAudioManager` (`THREE.AudioListener`) |

---

## 2. File-by-File Porting Map

| `swingverse` source | Action | `kyiv_verse` target | Notes |
|---|---|---|---|
| `src/main.js`, `src/game/play.js` | **Refactor** | [GameLoop.ts](./src/core/GameLoop.ts), [EventBus.ts](./src/core/EventBus.ts), [config.ts](./src/core/config.ts), [main.ts](./src/main.ts) | Fixed-timestep `1/60s` accumulator, typed event bus, dev blockout fallback when `.glb` chunks are absent. |
| `src/game/motion/{geometry,body,hooks}.js` | **Replace w/ Rapier** | [contracts.ts](./src/physics/contracts.ts), [RapierWorld.ts](./src/physics/RapierWorld.ts) | `IPhysicsWorld.raycastInto` and conical fan `findSwingAnchorInto` replace analytical AABB/cylinder `hooks.pick()`. |
| `src/game/motor.js`, `motion/strand.js`, `motion/wallrun.js` | **Port & decouple** | [SwingController.ts](./src/player/SwingController.ts), [tuning.ts](./src/player/tuning.ts), [math.ts](./src/player/math.ts), [types.ts](./src/player/types.ts) | Zero `three` or Rapier imports. Ports pendulum sphere constraint, radial `load`/`work` energy transfer, auto reel-in, occlusion cut, upswing release boost + `follow()` arc turn + `flow` chain, apex hang, dive plunge, skid/roll landings, and wall-running. |
| `src/game/controls.js`, `input/{gamepad,pointers}.js` | **Port & unify** | [InputRig.ts](./src/input/InputRig.ts), [types.ts](./src/input/types.ts) | Unified keyboard/mouse/gamepad/touch snapshots, edge-counted buttons, `gripWins` E/Q overlap handling, pointer-lock + drag fallback, gamepad View/Back reset (`onReset`). |
| `src/game/camera.js`, `src/game/follow.js` | **Port & decouple** | [SpringCamera.ts](./src/camera/SpringCamera.ts) | Sprung world-space chest pivot, `alpha` interpolation, shoulder wall-tuck, roll banking, raycast boom retraction via `IPhysicsWorld`, and speed/dive/swing-driven dynamic FOV. |
| `src/render/wash.{vert,frag}`, `aerial.js`, `shadows.js` | **Port & adapt** | [wash.vert](./src/shaders/wash.vert), [wash.frag](./src/shaders/wash.frag) | Stripped procedural-NYC macros; kept triplanar `strokeSheet` + 16-layer `weave`, surface-locked `halftone()`, `lamplight()`, evening glass, water ripples, and inlined `air()` + analytical `sunlit()`. |
| `src/render/finish.frag`, `finish.js`, `look.js`, `sky.js` | **Port & adapt** | [finish.vert](./src/shaders/finish.vert), [finish.frag](./src/shaders/finish.frag), [PainterlyPipeline.ts](./src/render/PainterlyPipeline.ts) | MSAA HDR `WebGLRenderTarget` + standard `DepthTexture`, 6-level bloom pyramid, `scan()` chromatic slip (actor mask protected), depth-based `outline`/`crease`/`arris` ink lines, 12fps comic `flourishes()`, `filmic()` curve, and procedural sunset/twilight sky dome. |
| `src/render/paper.js`, `swatches.js`, `swatches/*` | **Port & adapt for `.glb`** | [materialBinder.ts](./src/render/materialBinder.ts), [types.ts](./src/render/types.ts) | Procedural 512² `strokeSheet` + 16-layer `DataArrayTexture` `weave`, Blender slot mapping, linear→sRGB conversion, and missing geometry attribute synthesis. |
| `src/game/fiber.js` (+ `fiber/{nib,marks,webs}.js`) | **Port lightweight** | [WebLineView.ts](./src/render/WebLineView.ts) | Pre-allocated camera-facing quad-ribbon web line + foreground player proxy (`coverage = 0.0`). |
| `src/game/motion/{bank,parkour,tether,zip,awning,water,wind,limits}.js` | **Deferred / stub** | — | Not required for core swinging/wall-run slice; add later inside `src/player/` if needed. |
| `src/render/{dust,puddles,gesture}.frag`, `touch.js`, `radiance.js`, `scatter.js`, `canyon.js`, `frame.js` | **Excluded / deferred** | — | `frame.js` private UBO/texture-unit monkey-patching intentionally dropped in favor of standard `ShaderMaterial` uniforms. |
| `src/world/`, `src/island/`, `src/crowd/`, `src/radio/`, `src/jelly/`, `src/game/{routes,courses,closet,dances,signup,stats,attempts,multiplayer}*`, `src/player/{atelier,tailor,wardrobe,people,cut*}`, `scripts/sound/`, `src/delivery.js` | **Explicitly excluded** | [manifest.ts](./src/world/manifest.ts), [ChunkLoader.ts](./src/world/ChunkLoader.ts), [AudioManager.ts](./src/core/AudioManager.ts), [manifest.json](./public/world/manifest.json) | Procedural NYC city, FFmpeg audio synthesis, Cloudflare D1 leaderboards, multiplayer/social, character cloth/outfits, and ECDH/AES-GCM encryption are not ported. |

---

## 3. Codebase File Navigation

```text
public/world/
└── manifest.json                  # Example Kyiv district manifest (maidan, podil, pechersk)

src/
├── main.ts                        # Composition root, game wiring, dev test blockout fallback
├── style.css                      # Canvas / viewport layout styles
├── vite-env.d.ts                  # Vite client env types
├── types/
│   └── glsl.d.ts                  # Module declarations for *.vert, *.frag, *.glsl (?raw)
│
├── core/                          # Loop, config, events, static audio
│   ├── index.ts                   # Barrel exports
│   ├── config.ts                  # CoreConfig, DEFAULT_CORE_CONFIG (fixedDt = 1/60s)
│   ├── EventBus.ts                # Typed EventBus<TEvents>, GameEventMap, EventListener
│   ├── GameLoop.ts                # Fixed-timestep accumulator loop (onFixedUpdate / onRender)
│   ├── FramePacer.ts              # Renders every Nth display refresh that still reaches the target FPS
│   └── AudioManager.ts            # SoundId, IAudioManager, ThreeAudioManager (.mp3/.ogg)
│
├── physics/                       # Rapier WASM adapter (isolated behind contracts)
│   ├── index.ts                   # Barrel exports
│   ├── contracts.ts               # SurfaceTag, Vec3, RaycastHit, AnchorCandidate, IPhysicsWorld (+ zero-alloc *Into variants)
│   └── RapierWorld.ts             # RapierWorld, RapierWorldConfig, trimesh registration, conical swing-anchor search
│
├── player/                        # Engine-agnostic movement (ZERO three/rapier imports)
│   ├── tuning.ts                  # All gravity, ground, jump, air, swing, dive & wall-run constants
│   ├── math.ts                    # Zero-alloc MutableVec3 & scalar helpers
│   ├── types.ts                   # PlayerMode, PlayerMove, SwingHand, PlayerFrameSnapshot
│   └── SwingController.ts         # Pendulum rope solver, dive-to-speed, release boost, wall-run
│
├── input/                         # Unified input sampling
│   ├── types.ts                   # InputDevice, InputSnapshot, LookDelta, InputRigOptions
│   └── InputRig.ts                # Keyboard, mouse (pointer-lock/drag), gamepad, and touch rig
│
├── camera/                        # Third-person spring camera
│   └── SpringCamera.ts            # SpringCamera, SpringCameraResetOptions, dynamic FOV, raycast boom
│
├── world/                         # Chunked Blender .glb streaming
│   ├── index.ts                   # Barrel exports
│   ├── manifest.ts                # ChunkBounds, DistrictChunkDescriptor, WorldManifest, isWorldManifest, fetchWorldManifest
│   └── ChunkLoader.ts             # ChunkLoader, LoadedChunk, TrimeshData, extractMergedTrimesh (GLTFLoader + DRACOLoader)
│
├── render/                        # Read-only Three.js 0.188 painterly renderer
│   ├── types.ts                   # SurfaceType, WeaveKind, RenderFrameSnapshot, typed uniform blocks
│   ├── materialBinder.ts          # createStrokeSheetTexture, createWeaveArrayTexture, resolveSurfaceType, ensureWashGeometryAttributes, bindGlbMaterials
│   ├── PainterlyPipeline.ts       # PainterlyPipeline (sky, MSAA HDR+depth target, bloom pyramid, finish pass)
│   └── WebLineView.ts             # Stylized player proxy + dynamic web-line quad ribbon
│
└── shaders/                       # Raw GLSL (imported via Vite ?raw)
    ├── wash.vert                  # World/actor vertex shader (vPoint, vForm, vTint, vSurface, vBoard, vCard)
    ├── wash.frag                  # Painterly surface wash, triplanar strokes, halftone, aerial haze
    ├── finish.vert                # Fullscreen post-processing quad vertex shader
    └── finish.frag                # Chromatic slip, ink outlines, halftone bloom, comic flourishes, filmic curve
```

### Quick Navigation: "Where do I edit...?"

| Task | Go to |
|---|---|
| Tune swing gravity, speed, launch boost, dive, or wall-run feel | [src/player/tuning.ts](./src/player/tuning.ts) |
| Adjust pendulum, air, dive, or wall-run state logic | [src/player/SwingController.ts](./src/player/SwingController.ts) |
| Change keybindings, gamepad deadzones, or touch actions | [src/input/InputRig.ts](./src/input/InputRig.ts) |
| Change the on-screen touch buttons, highlights or menu | [src/ui/TouchControls.ts](./src/ui/TouchControls.ts), [touchCues.ts](./src/ui/touchCues.ts), [TouchMenu.ts](./src/ui/TouchMenu.ts) |
| Tune camera lag, shoulder offset, roll banking, or dynamic FOV | [src/camera/SpringCamera.ts](./src/camera/SpringCamera.ts) |
| Modify Rapier raycasts or swing-anchor search fan/scoring | [src/physics/RapierWorld.ts](./src/physics/RapierWorld.ts) |
| Add/change district `.glb` chunks | [public/world/manifest.json](./public/world/manifest.json) & [src/world/ChunkLoader.ts](./src/world/ChunkLoader.ts) |
| Map new Blender material slot names to shader weaves | [src/render/materialBinder.ts](./src/render/materialBinder.ts) |
| Adjust painterly lighting, halftone dots, or aerial haze | [src/shaders/wash.frag](./src/shaders/wash.frag) |
| Adjust ink outlines, chromatic slip, bloom, or night grading | [src/shaders/finish.frag](./src/shaders/finish.frag) |
| Register static `.mp3`/`.ogg` sound effects | [src/core/AudioManager.ts](./src/core/AudioManager.ts) |

---

## 4. Architecture & Frame Data Flow

```mermaid
flowchart LR
    Input["InputRig.sample()"] --> Swing["SwingController.step(1/60s)"]
    Physics["RapierWorld (IPhysicsWorld)"] <--> Swing
    Swing --> PlayerSnap["PlayerFrameSnapshot (immutable)"]
    PlayerSnap --> Cam["SpringCamera.update(dt, alpha)"]
    Physics --> Cam
    Cam --> RenderSnap["RenderFrameSnapshot (pre-allocated)"]
    PlayerSnap --> RenderSnap
    RenderSnap --> Web["WebLineView.update()"]
    RenderSnap --> Pipe["PainterlyPipeline.render()"]
```

- **Fixed-timestep simulation:** `GameLoop` steps `SwingController` and `RapierWorld` at `fixedDt = 1/60s` (`maxFixedStepsPerFrame = 5`, `maxFrameDelta = 0.1`).
- **Interpolated rendering:** `SpringCamera` and `main.ts` interpolate `previousPosition → position` by frame `alpha` before updating `RenderFrameSnapshot`.
- **Zero-allocation hot loops:** `RapierWorld` (`raycastInto`/`findSwingAnchorInto`), `SwingController`, `InputRig`, `SpringCamera`, `WebLineView`, `PainterlyPipeline`, and `main.ts` reuse pre-allocated scratch vectors/snapshots every frame.
- **Dev blockout fallback:** When `.glb` files listed in `public/world/manifest.json` are not yet present on disk (404/network error), `src/main.ts` constructs a minimal Kyiv test blockout (`road`, `wall`, `roof`, `glass` slots bound via `bindGlbMaterials` and registered in Rapier via `extractMergedTrimesh` + `registerColliderChunk`).

---

## 5. GLSL & Three.js `0.188` Compatibility Notes

1. **Default `THREE.ShaderMaterial` (WebGL2 shim):** Shaders keep `attribute`/`varying`/`texture2D`/`gl_FragColor` alongside WebGL2 `highp sampler2DArray`, `texture()`, and `dFdx`/`fwidth` without setting `glslVersion: THREE.GLSL3` or using `RawShaderMaterial`. This preserves Three.js `0.188` built-in matrix/attribute injection (`modelMatrix`, `viewMatrix`, `projectionMatrix`, `cameraPosition`, `position`, `normal`, `uv`, `color`).
2. **Removed NYC macros & private internals:** Stripped `RECORDS`, `PIGMENT_TABLE`, `FOLDED_CELL`, `MEMBRANE`, `/* ... */` shader injection markers, and `frame.js` UBO/texture-unit monkey-patching. `air()`, `sunlit()`, and `scatterLight()` are inlined cleanly in `wash.frag`.
3. **Standard depth buffer & HDR target:** `PainterlyPipeline` uses `DepthTexture(w, h, THREE.UnsignedIntType)` with standard depth (`reversedDepthBuffer: false`) and checks `EXT_color_buffer_float` to choose `THREE.HalfFloatType` vs `THREE.UnsignedByteType` for the MSAA render target.
4. **Blender `.glb` color space & attribute synthesis:** `bindGlbMaterials` converts glTF linear base colors to sRGB to match `wash.frag`'s palette math, and synthesizes missing `normal`, `uv`, 3-component `color`, and `surface` (`vec3(kind, glow, grip)`) attributes so `vertexColors: true` never binds an unbound attribute as black `(0, 0, 0)`.
5. **Foreground actor outline channel (`alpha`):** World scenery outputs `alpha = 1.0`, while the player proxy material (`createActorWashMaterial`) sets `coverage = 0.0` (`transparent: false`). `finish.frag` uses `actorMask = clamp(1.0 - center.a, 0.0, 1.0)` to shield the player from chromatic slip and draw crisp foreground ink outlines.
6. **Camera roll preservation:** `PainterlyPipeline.render()` preserves `SpringCamera`'s banking roll by applying `snapshot.cameraRoll` via `this.camera.rotateZ(snapshot.cameraRoll)` immediately after `this.camera.lookAt(...)` (before `updateMatrixWorld()`).
7. **Renamed shadowed GLSL locals:** Renamed locals that shadowed uniforms/names in ANGLE/Metal drivers (`press`→`pressAmt`, `figure`→`actorHold`, `pen`→`actorPen`, `edge`→`nightEdge` in `finish.frag`; `tone`→`farTone` in `wash.frag`) and declared `uniform float time;` explicitly in `finish.frag`.

---

## 6. Blender Material Slot Mapping Quick Reference

`src/render/materialBinder.ts` maps Blender material slot names to `SurfaceType` and the 16-layer `weave` `DataArrayTexture` (`WeaveKind` `0..15`):

| Blender slot (`SurfaceType`) | Default `WeaveKind` | Shader role |
|---|---|---|
| `wall` | Brick (`1`) / Stone (`2`) | Building facades, plaster, masonry |
| `roof` | Tar (`7`) | Flat/sloped rooftops |
| `glass` | Glass (`8`) | Reflective windows & evening interior glow |
| `road` | Asphalt (`12`) | Streets, plazas, sidewalks |
| `water` | Glass (`8`) / Plain (`0`) | Dnipro / fountains with animated horizontal ripples |
| `park` | Leaf (`10`) | Foliage, grass, parks |

Each district pair referenced in `public/world/manifest.json` follows:
- Visual mesh: `kyiv_<district>_visual.glb` → routed to `bindGlbMaterials` → `PainterlyPipeline.scene`
- Collider mesh: `kyiv_<district>_collider.glb` → routed to `extractMergedTrimesh` → `RapierWorld.registerColliderChunk` (temporary collider scene disposed immediately)
