# AGENTS.md — Kyiv Web-Swinging Game (`swingverse` Port)

## 1. Project Overview & Porting Scope

A browser-based 3D open-world web-swinging game set in **Kyiv**, built with **Vite + TypeScript + Three.js + Rapier** (`@dimforge/rapier3d-compat`).

**Reference codebase:** `earthtojake/swingverse` (MIT). Port only the core gameplay feel and painterly rendering; do not replicate its procedural NYC world or backend infrastructure.

> **Porting details & file navigation:** See [PORTING.md](./PORTING.md) for the completed `swingverse` → `kyiv_verse` file-by-file porting map, full `src/` navigation guide, frame data flow, GLSL/Three.js `0.188` compatibility notes, and Blender material slot mapping.

* **Port & adapt:**
  * `src/render/wash.frag` and `src/render/finish.frag` (Spider-Verse painterly surface wash, ink outlines, depth/chromatic post-processing).
  * Swinging & movement physics (pendulum rope tension, upswing release boost, dive-to-speed conversion, wall-running, dynamic FOV).
  * Third-person spring camera and unified keyboard/gamepad/touch input rig.
* **Explicitly excluded (do NOT port):**
  * `src/world/` procedural Manhattan/Brooklyn generator.
  * Offline FFmpeg procedural audio synthesis.
  * Cloudflare D1 leaderboards and ECDH/AES-GCM asset encryption.

---

## 2. Tech Stack

* **Runtime & Build:** Vite, TypeScript (`strict: true`), `vite-plugin-glsl` (or `src/types/glsl.d.ts` for `.vert`/`.frag` imports).
* **Rendering:** Three.js (`three`, `@types/three`), Draco-compressed `.glb` district chunks from Blender.
* **Physics:** `@dimforge/rapier3d-compat` (WASM) backed by lightweight low-poly collider `.glb` meshes.
* **Audio:** Standard static `.mp3`/`.ogg` assets via Web Audio API / Three.js `AudioListener`.

---

## 3. Architecture & Module Boundaries

Enforce strict unidirectional dependencies. Modules must communicate through typed interfaces, never by reaching into sibling internals.

```text
src/
├── core/       # Game loop, fixed-timestep accumulator, event bus, config
├── input/      # Unified keyboard, gamepad, and touch state snapshots
├── physics/    # Rapier WASM wrapper, collider chunk lifecycle, raycast adapter
├── player/     # Swinging controller, pendulum math, wall-run, state machine
├── camera/     # Third-person spring rig, dynamic FOV, collision avoidance
├── render/     # Three.js scene, wash.frag / finish.frag passes, material binder
├── world/      # District chunk manifest, visual/collider .glb loader & streaming
└── shaders/    # Raw .vert / .frag GLSL files
```

### Hard Boundary Rules

1. `player/` MUST NOT import `@dimforge/rapier3d-compat` or `three` scene graphs directly. It operates strictly on math primitives (`Vec3`) and the `IPhysicsWorld` interface from `physics/`.
2. `render/` MUST NOT mutate gameplay or physics state. It reads immutable frame snapshots (player transform, velocity, rope anchor/state) and updates meshes/uniforms.
3. `world/` owns asset lifecycle. Visual `.glb` meshes go to `render/`; collider `.glb` meshes go to `physics/`. Never run raycasts or collisions against visual meshes.
4. **Fixed-timestep physics:** `player/` and `physics/` step at a fixed `dt` (`1 / 60`); `render/` and `camera/` interpolate per animation frame.

---

## 4. TypeScript & Engineering Conventions

* **Strictness:** `strict: true`, `noUncheckedIndexedAccess: true`, `noImplicitOverride: true`. Zero `any`—use `unknown` with type guards where needed.
* **Principles:** Prioritize SOLID, KISS, DRY, and YAGNI. Prefer small, composable pure functions for physics math over deep class hierarchies.
* **Self-documenting code:** Use explicit domain names (`upswingLaunchBoost`, `pendulumTension`) over inline comments. Only comment non-obvious math invariants or shader packing layouts.
* **Zero per-frame allocations in hot loops:** Reuse scratch `Vector3` / `Quaternion` / `Ray` instances inside `player/`, `camera/`, and `physics/` update ticks.
* **Shader imports:** Keep GLSL in `src/shaders/*.{vert,frag}`. Type all shader uniform blocks with explicit TypeScript interfaces.

---

## 5. Rapier Adapter Contracts (`src/physics/contracts.ts`)

All physics and web-anchor queries flow through this boundary so `player/` remains engine-agnostic and unit-testable.

```ts
export interface Vec3 {
  readonly x: number;
  readonly y: number;
  readonly z: number;
}

export interface RaycastHit {
  readonly point: Vec3;
  readonly normal: Vec3;
  readonly distance: number;
  readonly surfaceTag: 'building' | 'terrain' | 'bridge' | 'prop';
}

export interface AnchorCandidate {
  readonly point: Vec3;
  readonly normal: Vec3;
  readonly distance: number;
  readonly score: number;
}

export interface ColliderChunkHandle {
  readonly chunkId: string;
  dispose(): void;
}

export interface IPhysicsWorld {
  init(): Promise<void>;
  step(fixedDt: number): void;

  /** Register static trimesh/convex colliders extracted from a collider .glb */
  registerColliderChunk(chunkId: string, vertices: Float32Array, indices: Uint32Array): ColliderChunkHandle;

  /** General-purpose raycast for ground, wall-run, and camera occlusion */
  raycast(origin: Vec3, direction: Vec3, maxDistance: number): RaycastHit | null;

  /** Conical/fan search for valid web-swinging attachment points ahead of the player */
  findSwingAnchor(origin: Vec3, forward: Vec3, maxDistance: number): AnchorCandidate | null;
}
```

---

## 6. Blender-to-Shader Asset Contracts

* **Chunk naming:** `kyiv_<district>_visual.glb` and `kyiv_<district>_collider.glb` referenced via `public/world/manifest.json`.
* **Surface encoding:** Blender exports encode surface types via material slot names (`wall`, `roof`, `glass`, `road`, `water`, `park`) or vertex color channels. `render/materialBinder.ts` maps these slots to `wash.frag` uniforms/attributes on load—do not rely on 4K PBR image textures.
* **Scale & orientation:** 1 unit = 1 meter, Y-up (glTF standard), transforms applied (`Ctrl + A`) before export.

---

## 7. Agent Verification & Guardrails

* Run `npm run typecheck` (`tsc --noEmit`) and `npm run build` after any structural or shader change.
* Never introduce runtime network dependencies, backend databases, or asset encryption.
* Keep `src/player/` physics constants isolated in `src/player/tuning.ts` so feel adjustments never require touching solver logic.


When the user asks to inspect or view a street in Ukraine:
1. GEOCODE FIRST: Use OpenStreetMap (Nominatim) with the Ukrainian street name and city (e.g., "вулиця Сагайдачного, Київ"). If the street was recently renamed and Nominatim returns nothing, query Overpass for `old_name` or nearby intersections.
2. SAMPLE MULTIPLE POINTS: A street name resolves to a single point. For long streets, run an Overpass query to get the street's geometry (start, middle, and end coordinates) so you inspect multiple blocks rather than one spot.
3. FETCH MAPILLARY IMAGERY: Query Mapillary around those coordinates (start with a ~50–100m radius; expand to 200m if coverage is sparse).
4. FILTER BY FRESHNESS & DIRECTION: Prefer images with the most recent `captured_at` timestamp and check `compass_angle` (heading) so you know which direction along the street the camera is facing.
5. REPORT METADATA: Always state the exact coordinates, capture date, and heading alongside your visual analysis of the street.
