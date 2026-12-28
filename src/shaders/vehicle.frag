uniform float time, paint, night;
uniform vec3 sun;
uniform vec4 tone, grade;
uniform vec2 mist;
uniform sampler2D strokeSheet;
uniform highp sampler2DArray weave;
uniform vec4 lantern[6], flare[6];
uniform int lightCount;

#ifdef MOVING_CAR
  varying float vIndicator;
#endif
#ifdef TRANSIT
  varying vec2 vPanel;
  varying vec3 vLocal;
  // Each octal-style row occupies three bits, most significant row first.
  const int digits[10] = int[10](31599, 11415, 29671, 29647, 23497, 31183, 31215, 29257, 31727, 31695);
  float routePixel(float number, vec2 panel) {
    float count = number >= 10000.0 ? 5.0 : number >= 1000.0 ? 4.0 :
      number >= 100.0 ? 3.0 : number >= 10.0 ? 2.0 : 1.0;
    vec2 grid = panel * vec2(6.0, 6.0) + vec2(2.0 * count - 0.5, 2.5);
    float slot = floor(grid.x * 0.25);
    int x = int(mod(grid.x, 4.0));
    int y = int(floor(grid.y));
    if (slot < 0.0 || slot >= count || x > 2 || y < 0 || y > 4) return 0.0;
    int place = int(count - slot) - 1;
    int divisor = place == 4 ? 10000 : place == 3 ? 1000 : place == 2 ? 100 : place == 1 ? 10 : 1;
    int digit = (int(number + 0.5) / divisor) % 10;
    return float((digits[digit] >> (3 * y + 2 - x)) & 1);
  }
#endif
varying vec3 vPoint, vForm, vTint;
varying vec2 vVeh;
varying vec4 vMeta;

vec3 vehAir(vec3 rgb, vec3 worldPoint) {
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
  vec3 V = normalize(cameraPosition - p);

  float part = vVeh.x;
  float ao = vVeh.y;
  float nightMarker = vMeta.a;

  // Determine base albedo by partMask:
  // 0 = body paint (multiplied by instance color), 1 = glass, 2 = trim/tire/plate,
  // 3 = headlight, 4 = taillight, 5 = taxi sign / amber
  vec3 base = vTint;
  if (part < 0.5) {
    base = vMeta.rgb * (0.78 + 0.24 * ao);
  } else if (part < 1.5) {
    base = mix(vec3(0.11, 0.16, 0.25), vec3(0.46, 0.60, 0.78), pow(1.0 - max(0.0, dot(N, V)), 2.5));
  }

  // Painterly weave & brush wash subtle breakup matching materialBinder.ts
  vec3 an = abs(N);
  vec2 page = (an.y > max(an.x, an.z)) ? p.xz : (an.z > an.x ? p.xy : p.zy);
  float layer = part < 0.5 ? 3.0 : part < 1.5 ? 8.0 : 4.0;
  vec4 w = texture(weave, vec3(page * 0.9, layer));
  vec4 b = texture2D(strokeSheet, page * vec2(0.24, 0.21));
  base *= 1.0 + ((w.r - 0.5) * 0.26 + (b.r - 0.49) * 0.18 * paint);

  float sunDot = dot(N, sun);
  float openSky = clamp(N.y * 0.5 + 0.5, 0.0, 1.0);
  float bright = (1.0 - night) * smoothstep(-0.08, 0.25, sunDot);
  vec3 irradiance = mix(vec3(0.45, 0.37, 0.46), vec3(0.56, 0.72, 0.86), openSky);
  irradiance = mix(irradiance, vec3(0.18, 0.22, 0.46) + vec3(0.08, 0.10, 0.18) * openSky, night);
  vec3 sunColor = mix(vec3(0.92, 0.64, 0.40), vec3(0.94, 0.55, 0.24), paint);

  vec3 lit = base * irradiance + bright * (base + 0.04) * sunColor;

  // Stylized specular highlight for painted body & glass
  if (part < 1.5) {
    vec3 H = normalize(sun + V);
    float specPow = part < 0.5 ? 24.0 : 42.0;
    float specAmt = part < 0.5 ? 0.28 : 0.48;
    float spec = pow(max(0.0, dot(N, H)), specPow) * specAmt * (1.0 - night * 0.65);
    lit += sunColor * spec;
  }

  // Receive nearby street lamp pools at night (top-6 lantern/flare uniforms)
  if (night > 0.01 && lightCount > 0) {
    for (int i = 0; i < 6; i++) {
      if (i >= lightCount) break;
      vec3 lp = lantern[i].xyz;
      vec3 toL = lp - p;
      float distSq = dot(toL, toL);
      float att = max(0.0, 1.0 - distSq * lantern[i].w);
      if (att > 0.001) {
        vec3 ld = toL * inversesqrt(distSq + 0.001);
        float ndl = clamp(dot(N, ld) * 0.6 + 0.4, 0.0, 1.0);
        lit += base * flare[i].rgb * (att * att * ndl * flare[i].w * 0.48);
      }
    }
  }

  // Emissive lights:
  // nightMarker <= 1.2: parked (0 = dark, 1 = soft night marker)
  // nightMarker 1.5..2.5: moving normal (headlights + taillights at night)
  // nightMarker >= 2.5: moving braking (headlights at night + bright red brake lights day & night)
  if (part > 2.5 && part < 3.5) {
    // Headlight
    float moving = nightMarker > 1.5 ? 1.0 : 0.0;
    float glow = moving > 0.5 ? night * 1.95 : night * nightMarker * 1.15;
    lit = mix(lit, vec3(1.0, 0.95, 0.80) * (1.0 + glow), clamp(glow * 0.9, 0.0, 1.0));
  } else if (part > 3.5 && part < 4.5) {
    // Taillight / brake light
    float braking = nightMarker >= 2.5 ? 1.0 : 0.0;
    float moving = nightMarker > 1.5 ? 1.0 : 0.0;
    float glow = braking > 0.5
      ? mix(1.45, 2.25, night)
      : moving > 0.5
        ? night * 1.35
        : night * (0.14 + nightMarker * 0.95);
    lit = mix(lit, vec3(0.98, 0.12, 0.10) * (1.0 + glow), clamp(glow * 0.9, 0.0, 1.0));
  } else if (part > 4.5 && part < 5.5) {
    // Taxi roof sign / amber corner / transit route LED matrix
    float glow = night * 0.85 + 0.18;
    lit = mix(lit, vec3(1.0, 0.78, 0.18) * (1.0 + glow * 0.7), clamp(glow * 0.82, 0.0, 1.0));
  } else if (part > 5.5) {
    // Transit passenger cabin windows: cool dark glass by day, warm lit interiors at night
    vec3 darkGlass = mix(vec3(0.11, 0.16, 0.25), vec3(0.36, 0.48, 0.62), pow(1.0 - max(0.0, dot(N, V)), 2.2));
    vec3 warmInterior = vec3(1.0, 0.81, 0.50) * (0.95 + 0.17 * max(0.0, dot(N, V)));
    lit = mix(darkGlass, warmInterior, night * 0.90);
  }

  #ifdef MOVING_CAR
    if (vIndicator < -1.5) lit = base * 0.3;
    if (part > 2.5 && part < 5.5 && vIndicator > 0.32) lit = vec3(2.1, 0.68, 0.04);
  #endif
  #ifdef TRANSIT
    // Signed direction times (2 + boarding side). Only open at a fitted deck.
    if (vMeta.g >= 4.0 && abs(vLocal.x) > 1.2 && abs(vLocal.z) < 0.68 && vLocal.y < 2.55) {
      bool boarding = (abs(vMeta.b) - 2.0) * vLocal.x > 0.0;
      bool frame = abs(vLocal.z) > 0.59 || vLocal.y > 2.45;
      lit = frame ? vec3(0.12, 0.11, 0.10) :
        boarding ? vec3(0.62, 0.45, 0.26) * (0.45 + night) :
        abs(vLocal.z) < 0.035 ? vec3(0.04) : vec3(0.10, 0.17, 0.22);
    }
    if (abs(part - 5.0) < 0.1) {
      lit = vec3(0.045, 0.038, 0.028) + vec3(1.65, 0.82, 0.09) * routePixel(vMeta.r, vPanel);
    }
  #endif
  vec3 finalCol = vehAir(max(lit, vec3(0.002)), p);
  gl_FragColor = vec4(finalCol, 1.0);
}
