attribute vec2 aPart;      // x = partId [0=head, 1=torso, 2=arm, 3=leg], y = side [-1=left, 0=center, +1=right]
attribute vec3 aPivot;     // local joint pivot (shoulder/hip) for GPU limb rotation
attribute vec4 aInstCoat;  // rgb = sRGB coat/jacket color, a = walkPhase (radians)
attribute vec4 aInstPants; // rgb = sRGB pants color, a = strideAmp [0..1]

varying vec3 vPoint, vForm, vLocalPos;
varying vec2 vPart;
varying vec4 vCoat, vPants;

void main() {
  mat4 m = modelMatrix;
  #ifdef USE_INSTANCING
    m *= instanceMatrix;
  #endif

  vec3 pos = position;
  vec3 n = normal;

  float part = aPart.x;
  float side = aPart.y;
  float phase = aInstCoat.a;
  float amp = aInstPants.a;

  // GPU walking animation: rotate arms & legs around shoulder/hip pivots with zero CPU skinning.
  float swing = 0.0;
  if (part > 1.5 && part < 2.5) {
    // Arms swing opposite to same-side legs
    swing = sin(phase) * side * 0.62 * amp;
  } else if (part >= 2.5) {
    // Legs swing forward/back
    swing = -sin(phase) * side * 0.56 * amp;
  }

  if (abs(swing) > 0.0001) {
    float c = cos(swing);
    float s = sin(swing);
    vec3 rel = pos - aPivot;
    float ry = rel.y * c - rel.z * s;
    float rz = rel.y * s + rel.z * c;
    pos.y = aPivot.y + ry;
    pos.z = aPivot.z + rz;

    float ny = n.y * c - n.z * s;
    float nz = n.y * s + n.z * c;
    n.y = ny;
    n.z = nz;
  }

  // Subtle gait bounce for head & torso
  float bounce = abs(sin(phase)) * 0.032 * amp;
  if (part < 2.5) {
    pos.y += bounce;
  }

  vec4 worldPos = m * vec4(pos, 1.0);
  mat3 basis = mat3(m);
  vec3 colSq = max(
    vec3(0.0000001),
    vec3(
      dot(basis[0], basis[0]),
      dot(basis[1], basis[1]),
      dot(basis[2], basis[2])
    )
  );

  vPoint = worldPos.xyz;
  vForm = normalize(basis * (n / colSq));
  vLocalPos = position;
  vPart = aPart;
  vCoat = aInstCoat;
  vPants = aInstPants;

  gl_Position = projectionMatrix * viewMatrix * worldPos;
}
