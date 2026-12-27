attribute vec2 _veh;       // x = partMask [0=body,1=glass,2=trim/tire,3=headlight,4=taillight,5=taxi/amber], y = aoShade
attribute vec4 aInstMeta;  // rgb = sRGB instance paint color, a = night marker glow [0..1]

varying vec3 vPoint, vForm, vTint;
varying vec2 vVeh;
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
  vVeh = _veh;
  vMeta = aInstMeta;

  gl_Position = projectionMatrix * viewMatrix * worldPos;
}
