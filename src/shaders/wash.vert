uniform vec3 sun;
uniform float time, wind, paint, night;

// Per-vertex surface attributes synthesized by materialBinder.ts:
//   surface.x = weave surface kind index (0..15)
//   surface.y = emissive glow (0..n, negative = night-modulated)
//   surface.z = shade/grip multiplier (default 1.0)
attribute vec3 surface;
#ifdef FACADE
attribute vec4 _facade;
varying vec4 vFacade;
#endif

varying vec3 vPoint, vForm, vTint, vSurface, vBoard;
varying vec2 vCard;

void main() {
  mat4 m = modelMatrix;
  vec3 form = normal;
  vec3 pigment = color.rgb;

  #ifdef USE_INSTANCING
    m *= instanceMatrix;
  #endif
  #ifdef USE_INSTANCING_COLOR
    pigment *= instanceColor;
  #endif

  vec4 world = m * vec4(position, 1.0);
  vec3 wp = world.xyz;

  mat3 basis = mat3(m);
  vec3 colSq = max(
    vec3(0.0000001),
    vec3(
      dot(basis[0], basis[0]),
      dot(basis[1], basis[1]),
      dot(basis[2], basis[2])
    )
  );
  vec3 norm = normalize(basis * (form / colSq));

  vPoint = wp;
  #ifdef IN_MOTION
    vBoard = position;
  #else
    vBoard = world.xyz;
  #endif
  vCard = uv;
  vForm = norm;
  #ifdef FACADE
    // Bay and floor coordinates in 1/128 units, floor count, family/seed.
    vFacade = vec4((_facade.xy - vec2(0.0, 8192.0)) / 128.0, _facade.zw);
    // Landmark families (12+) carry final display colors.
    if (_facade.w < 3071.5) pigment = pow(pigment, vec3(0.75));
  #endif
  vTint = pigment;
  vSurface = surface;

  gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
}
