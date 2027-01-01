// Validates the walk of every shipped pedestrian body: decodes its GLB, skins it exactly as
// pedestrian.vert does and checks the gait on the deformed mesh.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

import {
  FLOATS_PER_BONE,
  PEDESTRIAN_BONES,
  WALK_CYCLE_METRES,
  WALK_FRAMES,
  buildWalkTable,
} from '../../src/world/pedestrians/walkCycle.ts';

const root = new URL('../../', import.meta.url);
const catalog = JSON.parse(readFileSync(new URL('public/environment/pedestrians/catalog.json', root), 'utf8'));
const decoderSource = readFileSync(new URL('public/draco/draco_decoder.js', root), 'utf8');
const draco = await new Function('require', '__dirname', `${decoderSource}; return DracoDecoderModule;`)(
  createRequire(import.meta.url),
  '.',
)();

const ARM = { R: [1, 2], L: [3, 4] };
const LEG = { R: [5, 6, 7], L: [8, 9, 10] };
const PHASES = Array.from({ length: 64 }, (_, i) => i / 64);

function decodeMesh(url) {
  const file = readFileSync(new URL(`public${url}`, root));
  const jsonLength = file.readUInt32LE(12);
  const json = JSON.parse(file.subarray(20, 20 + jsonLength));
  const bin = file.subarray(28 + jsonLength);
  const { bufferView, attributes } = json.meshes[0].primitives[0].extensions.KHR_draco_mesh_compression;
  const view = json.bufferViews[bufferView];
  const bytes = bin.subarray(view.byteOffset ?? 0, (view.byteOffset ?? 0) + view.byteLength);

  const decoder = new draco.Decoder();
  const buffer = new draco.DecoderBuffer();
  buffer.Init(new Int8Array(bytes.buffer, bytes.byteOffset, bytes.length), bytes.length);
  const mesh = new draco.Mesh();
  assert.ok(decoder.DecodeBufferToMesh(buffer, mesh).ok(), url);
  const read = (name) => {
    const values = new draco.DracoFloat32Array();
    decoder.GetAttributeFloatForAllPoints(mesh, decoder.GetAttributeByUniqueId(mesh, attributes[name]), values);
    return Float32Array.from({ length: values.size() }, (_, i) => values.GetValue(i));
  };
  const face = new draco.DracoInt32Array();
  const faces = [];
  for (let f = 0; f < mesh.num_faces(); f += 1) {
    decoder.GetFaceFromMesh(mesh, f, face);
    faces.push([face.GetValue(0), face.GetValue(1), face.GetValue(2)]);
  }
  const position = read('POSITION');
  const skin = read('_SKIN');
  const vertices = Array.from({ length: mesh.num_points() }, (_, i) => ({
    rest: [position[i * 3], position[i * 3 + 1], position[i * 3 + 2]],
    a: Math.round(skin[i * 3]),
    b: Math.round(skin[i * 3 + 1]),
    share: Math.min(1, Math.max(0, skin[i * 3 + 2])),
  }));
  return { vertices, faces };
}

/** The shader's blend: two frames, then two bones. */
function transform(table, phase, a, b, share, point) {
  const frame = phase * WALK_FRAMES;
  const from = Math.floor(frame) % WALK_FRAMES;
  const to = (from + 1) % WALK_FRAMES;
  const between = frame - Math.floor(frame);
  const row = PEDESTRIAN_BONES * FLOATS_PER_BONE;
  return [0, 1, 2].map((axis) => {
    let sum = 0;
    for (let k = 0; k < 4; k += 1) {
      const at = (pose, bone) => table[pose * row + bone * FLOATS_PER_BONE + axis * 4 + k];
      const first = at(from, a) + (at(to, a) - at(from, a)) * between;
      const second = at(from, b) + (at(to, b) - at(from, b)) * between;
      sum += (first + (second - first) * share) * (k < 3 ? point[k] : 1);
    }
    return sum;
  });
}

const skinned = (table, vertices, phase) => vertices.map((v) => transform(table, phase, v.a, v.b, v.share, v.rest));
const mean = (values) => values.reduce((sum, v) => sum + v, 0) / values.length;
const weightOn = (v, bones) => (bones.includes(v.a) ? 1 - v.share : 0) + (bones.includes(v.b) ? v.share : 0);
const select = (vertices, bones, min) => vertices.flatMap((v, i) => (weightOn(v, bones) > min ? [i] : []));
const forward = (posed, indices) => mean(indices.map((i) => -posed[i][2]));

function correlation(a, b) {
  const [ma, mb] = [mean(a), mean(b)];
  const dot = (x, mx, y, my) => x.reduce((sum, v, i) => sum + (v - mx) * (y[i] - my), 0);
  return dot(a, ma, b, mb) / Math.sqrt(dot(a, ma, a, ma) * dot(b, mb, b, mb));
}

test('there is a body to validate for each downloaded model', () => {
  assert.deepEqual(catalog.models.map((m) => m.id).sort(), ['casual', 'dreads', 'hoodie', 'streetwear']);
});

// Cutting the arms free of the scan leaves openings, and the importer must close them.
for (const model of catalog.models) {
  test(`${model.id} has no hole in the body`, () => {
    const { vertices, faces } = decodeMesh(model.lod0.url);
    const points = new Map();
    const point = vertices.map((v) => {
      const key = v.rest.map((x) => x.toFixed(3)).join();
      if (!points.has(key)) points.set(key, points.size);
      return points.get(key);
    });
    const edges = new Map();
    for (const face of faces) {
      for (let k = 0; k < 3; k += 1) {
        const [i, j] = [face[k], face[(k + 1) % 3]];
        if (point[i] === point[j]) continue;
        const key = [point[i], point[j]].sort((a, b) => a - b).join();
        const length = Math.hypot(...vertices[i].rest.map((v, axis) => v - vertices[j].rest[axis]));
        edges.set(key, { length, uses: (edges.get(key)?.uses ?? 0) + 1 });
      }
    }
    const open = [...edges.values()].filter((e) => e.uses === 1).reduce((sum, e) => sum + e.length, 0);
    assert.ok(open < 1.5, `${open.toFixed(2)} m of open edge`);
  });
}

for (const model of catalog.models) {
  for (const lod of [model.lod0, model.lod1]) {
    const name = lod.url.split('/').pop();

    test(`${name} walks normally`, (t) => {
      const table = buildWalkTable(model.joints);
      const { vertices, faces } = decodeMesh(lod.url);
      const poses = PHASES.map((phase) => skinned(table, vertices, phase));

      // Feet touch the ground: never buried, never floating.
      const lowest = poses.map((posed) => Math.min(...posed.map((p) => p[1])));
      t.diagnostic(`lowest point ${Math.min(...lowest).toFixed(3)} .. ${Math.max(...lowest).toFixed(3)} m`);
      assert.ok(Math.min(...lowest) > -0.035, 'a foot sinks into the pavement');
      assert.ok(Math.max(...lowest) < 0.03, 'both feet leave the pavement');

      // A planted foot does not skate while the body moves over it.
      for (const [side, offset] of [['R', 0], ['L', 0.5]]) {
        const sole = select(vertices, [LEG[side][2]], 0.95).filter((i) => vertices[i].rest[1] < 0.03);
        assert.ok(sole.length > 0, `no ${side} sole`);
        const planted = PHASES.map((p) => (p + offset) % 1).filter((p) => (p + offset) % 1 > 0.12 && (p + offset) % 1 < 0.38);
        const drift = Math.max(...sole.map((i) => {
          const v = vertices[i];
          const world = planted.map((p) => -transform(table, p, v.a, v.b, v.share, v.rest)[2]
            + ((p + offset) % 1) * WALK_CYCLE_METRES);
          return Math.max(...world) - Math.min(...world);
        }));
        t.diagnostic(`${side} sole slides ${(drift * 100).toFixed(1)} cm while planted`);
        assert.ok(drift < 0.02, `${side} foot skates`);
      }

      // The legs alternate, and each swinging arm goes against the leg on its side.
      const feet = { R: select(vertices, [LEG.R[2]], 0.9), L: select(vertices, [LEG.L[2]], 0.9) };
      const footPath = { R: poses.map((p) => forward(p, feet.R)), L: poses.map((p) => forward(p, feet.L)) };
      assert.ok(footPath.R[0] - footPath.L[0] > 0.4, 'the right foot does not lead at the start');
      assert.ok(footPath.L[32] - footPath.R[32] > 0.4, 'the left foot does not lead half a cycle later');
      let swingingArms = 0;
      for (const side of ['R', 'L']) {
        const hand = select(vertices, [ARM[side][1]], 0.9);
        if (hand.length === 0) continue;
        swingingArms += 1;
        const path = poses.map((p) => forward(p, hand));
        assert.ok(Math.max(...path) - Math.min(...path) > 0.2, `${side} arm barely swings`);
        assert.ok(correlation(path, footPath[side]) < -0.85, `${side} arm swings with its own leg`);
      }
      // The man in streetwear keeps one hand on his bag strap.
      assert.equal(swingingArms, model.id === 'streetwear' ? 1 : 2);

      // Knees bend forwards only.
      for (const side of ['R', 'L']) {
        const [thigh, shin] = LEG[side];
        const bend = Math.min(...PHASES.map((phase) => {
          const joint = (key, bone) => transform(table, phase, bone, bone, 0, model.joints[`${key}${side}`]);
          const [hip, knee, ankle] = [joint('hip', thigh), joint('knee', thigh), joint('ankle', shin)];
          const along = (hip[1] - knee[1]) / (hip[1] - ankle[1]);
          return -knee[2] + (hip[2] + (ankle[2] - hip[2]) * along);
        }));
        assert.ok(bend > -0.01, `${side} knee bends backwards by ${(-bend * 100).toFixed(1)} cm`);
      }

      // No limb is torn away or stretched into a web.
      let edges = 0;
      let stretched = 0;
      let worst = 0;
      for (const posed of poses.filter((_, i) => i % 4 === 0)) {
        for (const face of faces) {
          for (let k = 0; k < 3; k += 1) {
            const [i, j] = [face[k], face[(k + 1) % 3]];
            const grown = Math.hypot(...posed[i].map((v, axis) => v - posed[j][axis]))
              - Math.hypot(...vertices[i].rest.map((v, axis) => v - vertices[j].rest[axis]));
            edges += 1;
            if (grown > 0.04) stretched += 1;
            worst = Math.max(worst, grown);
          }
        }
      }
      t.diagnostic(`edges stretched over 4 cm: ${((stretched / edges) * 100).toFixed(3)} %, worst ${(worst * 100).toFixed(1)} cm`);
      assert.ok(stretched / edges < 0.005, 'the mesh is stretching');
      assert.ok(worst < 0.18, 'a triangle bridges two limbs');
    });
  }
}
