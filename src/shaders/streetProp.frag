uniform float time, paint, night;
uniform vec3 sun;
uniform vec4 tone, grade;
uniform vec2 mist;
uniform sampler2D strokeSheet;
uniform highp sampler2DArray weave;
uniform vec4 lantern[6], flare[6];
uniform int lightCount;

varying vec3 vPoint, vForm, vTint;
varying vec2 vProp;
varying vec4 vMeta;

vec3 propAir(vec3 rgb, vec3 worldPoint) {
  vec3 rayB = worldPoint - cameraPosition;
  float reachB = length(rayB);
  rayB *= 1.0 / max(0.025, reachB);
  vec2 azB = rayB.xz * inversesqrt(dot(rayB.xz, rayB.xz) + 0.00001);
  float westB = dot(azB, normalize(sun.xz)) * smoothstep(0.025, 0.682, length(rayB.xz));
  float forwardB = clamp(westB * 0.5 + 0.5, 0.0, 1.0);
  float sunsetB = pow(forwardB, 4.0);
  float haloB = pow(max(0.0, dot(rayB, normalize(vec3(sun.x, 0.115, sun.z)))), 9.0);
  float roofB = smoothstep(-21.0, 34.0, min(worldPoint.y, (worldPoint.y + cameraPosition.y) * 0.5));
  float lowerB = 1.0 - smoothstep(-25.0, 5.0, worldPoint.y);
  float distB = max(0.0, reachB - 4.5);
  float horizonB = smoothstep(42.0, 510.0, reachB);
  float depthB = distB * (0.00357 + lowerB * 0.00228 + sunsetB * 0.00104) / (1.0 + distB * 0.00129);
  float hazeB = 1.0 - exp(-depthB);

  float acrossB = smoothstep(-0.46, 0.64, rayB.x);
  vec3 eastB = mix(vec3(0.286, 0.483, 0.628), vec3(0.383, 0.36, 0.639), acrossB);
  vec3 glowB = mix(eastB, vec3(0.72, 0.42, 0.496), sunsetB);
  glowB = mix(glowB, vec3(0.877, 0.48, 0.546), sunsetB * roofB);
  glowB = mix(glowB, vec3(0.54, 0.629, 0.825) + vec3(0.42, 0.045, -0.16) * sunsetB, horizonB * (0.55 + 0.42 * roofB));
  glowB += vec3(0.202, 0.174, 0.133) * haloB * (0.25 + roofB * 0.75);

  vec3 darkB = mix(vec3(0.095, 0.102, 0.249), vec3(0.235, 0.208, 0.45), roofB);
  darkB += vec3(0.28, 0.105, 0.024) * haloB;
  vec3 fogB = mix(glowB, darkB, night);
  return mix(rgb, fogB, hazeB * 0.90);
}

void main() {
  vec3 p = vPoint;
  vec3 N = normalize(vForm);
  if (!gl_FrontFacing) N = -N;

  float emissiveNight = vProp.x;
  float kind = vProp.y;
  float colorVar = vMeta.x;
  vec3 base = vTint * (1.0 + colorVar * 0.10);

  // Painterly weave layer matching materialBinder.ts: 0=iron(4), 1=stone(2), 2=paint(3), 3=glass(8)
  float layer = kind < 0.5 ? 4.0 : kind < 1.5 ? 2.0 : kind < 2.5 ? 3.0 : 8.0;
  vec3 an = abs(N);
  vec2 page = (an.y > max(an.x, an.z)) ? p.xz : (an.z > an.x ? p.xy : p.zy);
  vec4 w = texture(weave, vec3(page * 0.85, layer));
  vec4 b = texture2D(strokeSheet, page * vec2(0.22, 0.19));
  float wash = (b.r - 0.49) * 0.30;
  base *= 1.0 + ((w.r - 0.5) * 0.42 + wash * paint * 0.5);

  float sunDot = dot(N, sun);
  float openSky = clamp(N.y * 0.5 + 0.5, 0.0, 1.0);
  float bright = (1.0 - night) * smoothstep(-0.08, 0.25, sunDot);
  vec3 irradiance = mix(vec3(0.45, 0.37, 0.46), vec3(0.56, 0.72, 0.86), openSky);
  irradiance = mix(irradiance, vec3(0.18, 0.22, 0.46) + vec3(0.08, 0.10, 0.18) * openSky, night);
  vec3 sunColor = mix(vec3(0.92, 0.64, 0.40), vec3(0.94, 0.55, 0.24), paint);

  vec3 lit = base * irradiance + bright * (base + 0.04) * sunColor;

  float fixture = vMeta.y;
  bool shelter = abs(fixture + 3.0) < 0.5;
  if (night > 0.0 && emissiveNight == 0.0) {
    if (shelter) lit += base * vec3(0.22, 0.18, 0.10) * night;
    if (fixture < -3.5) lit += base * vec3(0.28, 0.26, 0.14) * night;
    vec3 incident = vec3(0.0);
    for (int i = 0; i < 6; i++) {
      if (i >= lightCount) break;
      vec3 d = lantern[i].xyz - p;
      float r2 = dot(d, d);
      float falloff = max(0.0, 1.0 - r2 * lantern[i].w);
      float facing = max(0.0, dot(N, d) * inversesqrt(r2 + 0.001));
      incident += flare[i].rgb * flare[i].w * falloff * falloff * (0.18 + facing * 0.62);
    }
    float response = kind > 2.5 ? 0.32 : 1.0;
    lit += response * base * incident / (1.0 + max(incident.r, max(incident.g, incident.b)));
  }

  // Preserve the independent traffic signal phases and daytime sign visibility.
  if (emissiveNight < 0.0) {
    lit = base * (emissiveNight < -1.5 ? 1.65 : 0.075);
  } else if (emissiveNight > 0.01 && fixture >= 0.0) {
    vec3 bulb = mix(vec3(0.72, 0.91, 1.0), vec3(1.0, 0.72, 0.34), fixture);
    lit = mix(lit, bulb * 1.52, night);
  } else if (emissiveNight > 1.0 && abs(fixture + 2.0) < 0.5) {
    float open = smoothstep(-0.32, -0.26, colorVar);
    lit = mix(lit, base * mix(0.15, 1.24, open), night);
  } else if (emissiveNight > 1.0 && shelter) {
    lit = mix(lit, base * vec3(1.16, 1.08, 0.94), night);
  } else if (emissiveNight > 0.01) {
    float dayKeep = emissiveNight > 1.9 ? 0.42 : 0.12;
    float glowAmt = emissiveNight * mix(dayKeep, 1.0, night);
    lit = mix(lit, base * (1.2 + glowAmt * 0.95), clamp(glowAmt * 0.75, 0.0, 1.0));
  }

  vec3 finalCol = propAir(max(lit, vec3(0.002)), p);
  gl_FragColor = vec4(finalCol, 1.0);
}
