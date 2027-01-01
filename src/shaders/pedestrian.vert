uniform highp sampler2D boneMap; // walkCycle.ts table: 3 texels per bone across, one pose per row
attribute vec3 color;
attribute vec3 _skin;  // bone A, bone B, share of B
attribute vec2 aWalk;  // x = gait phase (radians), y = stride amplitude [0..1]

varying vec3 vPoint, vForm, vTint;

const int FRAMES = 32; // row FRAMES is the standing pose

vec4 boneRow(int bone, int pose, int axis) {
  return texelFetch(boneMap, ivec2(bone * 3 + axis, pose), 0);
}

void main() {
  mat4 m = modelMatrix;
  #ifdef USE_INSTANCING
    m *= instanceMatrix;
  #endif

  int boneA = int(_skin.x + 0.5);
  int boneB = int(_skin.y + 0.5);
  float share = clamp(_skin.z, 0.0, 1.0);
  float frame = fract(aWalk.x / 6.28318530718) * float(FRAMES);
  int from = int(frame) % FRAMES;
  int to = (from + 1) % FRAMES;
  float between = fract(frame);
  float walking = smoothstep(0.05, 0.6, aWalk.y);

  vec4 rows[3];
  for (int axis = 0; axis < 3; axis++) {
    vec4 a = mix(boneRow(boneA, from, axis), boneRow(boneA, to, axis), between);
    vec4 b = mix(boneRow(boneB, from, axis), boneRow(boneB, to, axis), between);
    rows[axis] = mix(boneRow(boneA, FRAMES, axis), mix(a, b, share), walking);
  }
  vec4 local = vec4(position, 1.0);
  vec3 pos = vec3(dot(rows[0], local), dot(rows[1], local), dot(rows[2], local));
  vec3 n = vec3(dot(rows[0].xyz, normal), dot(rows[1].xyz, normal), dot(rows[2].xyz, normal));

  vec4 worldPos = m * vec4(pos, 1.0);
  vPoint = worldPos.xyz;
  vForm = normalize(mat3(m) * n); // instances scale uniformly
  // Convert Blender linear vertex color to approximate sRGB to match wash.frag palette math.
  vTint = pow(max(color, vec3(0.0)), vec3(1.0 / 2.2));

  gl_Position = projectionMatrix * viewMatrix * worldPos;
}
