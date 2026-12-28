attribute vec2 _prop;      // x = emissiveNight [0..2.2], y = surfaceKind [0..3]
attribute vec4 aInstMeta;  // x = colorVar [-0.5..+0.5], y = lamp warmth [0..1] or -1 other, -2 kiosk, -3 shelter, -4 crossing

varying vec3 vPoint, vForm, vTint;
varying vec2 vProp;
varying vec4 vMeta;

void main() {
  mat4 m = modelMatrix;
  #ifdef USE_INSTANCING
    m *= instanceMatrix;
  #endif

  vec4 worldPos = m * vec4(position, 1.0);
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
  vForm = normalize(basis * (normal / colSq));
  // Convert Blender linear vertex color to approximate sRGB to match wash.frag palette math.
  vTint = pow(max(color.rgb, vec3(0.0)), vec3(1.0 / 2.2));
  vProp = _prop;
  vMeta = aInstMeta;
  // Lens heights in traffic_light.glb, from generate_props.py.
  if (aInstMeta.z != 0.0 && _prop.x > 0.1) {
    float lens = position.y > 4.9 ? 1.0 : position.y > 4.6 ? 2.0 : 3.0;
    bool activeLens = position.y > 3.5 ? lens == aInstMeta.z
      : aInstMeta.w >= 0.0 && aInstMeta.z > 0.0 && (position.y < 2.75) == (aInstMeta.w > 0.5);
    vProp.x = activeLens ? -2.0 : -1.0;
  }

  gl_Position = projectionMatrix * viewMatrix * worldPos;
}
