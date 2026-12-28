uniform float time, wind, paint, night;
uniform float uWindDetail, uGroundReach;
uniform vec4 uSeason; // (spring, summer, autumn, winter)

attribute vec2 _veg;       // x = windBendWeight [0..1], y = leafFlutterWeight [0..1]
attribute vec4 aInstMeta;  // x = windPhase, y = colorVar [-0.5..0.5], z = species (-1 ground, -2 winter-hidden), w = evergreen + 2 * woodland

varying vec3 vPoint, vForm, vTint;
varying vec2 vVeg;
varying vec4 vMeta;

void main() {
  mat4 m = modelMatrix;
  #ifdef USE_INSTANCING
    m *= instanceMatrix;
  #endif

  vec3 origin = m[3].xyz;
  vec3 localPos = position;
  bool ground = aInstMeta.z < 0.0;
  if (aInstMeta.z < -1.5) localPos *= 1.0 - uSeason.w;
  float anchored = smoothstep(0.0, ground ? 0.45 : 2.0, localPos.y);
  float bendWeight = _veg.x * anchored;
  float flutterWeight = _veg.y;
  float isEvergreen = mod(aInstMeta.w, 2.0);
  if (ground) {
    float reach = length(origin.xz - cameraPosition.xz);
    localPos *= 1.0 - smoothstep(0.76 * uGroundReach, uGroundReach, reach);
  } else if (aInstMeta.w > 1.5) {
    localPos.xz *= 1.0 + 0.28 * smoothstep(0.18, 0.65, bendWeight);
  }

  // Winter leaf drop: smoothly shrink deciduous foliage clusters while keeping trunks/branches & conifers.
  if (!ground && flutterWeight > 0.25 && isEvergreen < 0.5 && uSeason.w > 0.001) {
    float dropScale = mix(1.0, 0.08, uSeason.w);
    // Keep position grounded near branch center by compressing radial canopy slightly toward trunk axis.
    localPos.xz *= mix(1.0, dropScale, smoothstep(0.25, 0.75, flutterWeight));
    localPos.y *= mix(1.0, mix(1.0, 0.68, uSeason.w), smoothstep(0.4, 0.9, flutterWeight));
  }

  vec4 worldPos = m * vec4(localPos, 1.0);
  vec3 wp = worldPos.xyz;

  // Distance attenuation for GPU wind animation so distant forests stay cheap and calm.
  float camDist = length(wp - cameraPosition);
  float windFade = (1.0 - smoothstep(160.0, 420.0, camDist)) * uWindDetail;
  if (windFade > 0.001 && bendWeight > 0.001) {
    float phase = aInstMeta.x;
    // A travelling gust front shared by adjacent crowns, with local branch motion.
    float along = dot(origin.xz, vec2(0.8, 0.6));
    float front = smoothstep(0.45, 1.0, sin(time * 0.51 - along * 0.042));
    float gust = 0.55 * sin(time * 0.85 - along * 0.065) + 0.8 * front
               + 0.22 * sin(time * 1.9 + phase + wp.x * 0.08);
    float swayAmt = wind * windFade * bendWeight * (ground ? 0.28 : 0.68);
    float crosswind = cos(time * 0.7 + phase + origin.z * 0.022) * 0.28;
    wp.xz += (vec2(0.8, 0.6) * gust + vec2(-0.6, 0.8) * crosswind) * swayAmt;

    if (flutterWeight > 0.1 && camDist < 120.0) {
      float flutter = sin(time * 4.4 + wp.x * 1.7 + wp.z * 1.3 + phase * 2.0);
      float fAmt = wind * windFade * anchored * flutterWeight * 0.095 * (1.0 - smoothstep(60.0, 120.0, camDist));
      wp.y += flutter * fAmt;
      wp.x += cos(time * 3.8 + wp.y * 1.9 + phase) * fAmt * 0.65;
    }
  }

  mat3 basis = mat3(m);
  vec3 colSq = max(
    vec3(0.0000001),
    vec3(
      dot(basis[0], basis[0]),
      dot(basis[1], basis[1]),
      dot(basis[2], basis[2])
    )
  );

  vPoint = wp;
  vForm = normalize(basis * (normal / colSq));
  // Convert Blender/glTF linear vertex colors to approximate sRGB to match wash.frag palette math.
  vec3 baseTint = pow(max(color.rgb, vec3(0.0)), vec3(1.0 / 2.2));
  #ifdef USE_INSTANCING_COLOR
    baseTint *= instanceColor;
  #endif
  vTint = baseTint;
  vVeg = _veg;
  vMeta = vec4(aInstMeta.xyz, isEvergreen);

  gl_Position = projectionMatrix * viewMatrix * vec4(wp, 1.0);
}
