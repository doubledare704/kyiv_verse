uniform float time, wind, paint, night;
uniform vec3 sun;
uniform vec4 tone, grade, uSeason;
uniform vec2 mist;
uniform sampler2D strokeSheet;
uniform highp sampler2DArray weave;
uniform vec4 lantern[6], flare[6];
uniform int lightCount;

varying vec3 vPoint, vForm, vTint;
varying vec2 vVeg;
varying vec4 vMeta;

float vegGray(vec3 c) {
  return dot(c, vec3(0.265, 0.61, 0.125));
}

float vegSunlit(vec3 p, vec3 N) {
  float facing = smoothstep(-0.1, 0.28, dot(N, sun));
  float heightLift = smoothstep(-10.0, 28.0, p.y);
  return mix(0.46 + 0.54 * heightLift, 1.0, facing);
}

// Cohesive aerial perspective matching wash.frag.
vec3 vegAir(vec3 rgb, vec3 worldPoint) {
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
  float deckB = smoothstep(24.0, 287.0, cameraPosition.y);

  float towerB = deckB * (1.0 - smoothstep(1080.0, 2850.0, reachB));
  float diveB = smoothstep(0.13, 0.92, -rayB.y);
  float columnB = max(0.0, reachB - 4.5) * (1.0 - 0.475 * smoothstep(0.41, 1.0, -rayB.y));
  float distB = columnB * (1.0 - towerB * (0.41 + 0.24 * diveB));
  float horizonB = smoothstep(42.0, 510.0, reachB);
  float depthB = distB * (0.00357 + lowerB * 0.00228 + sunsetB * 0.00104) / (1.0 + distB * 0.00129);
  float hazeB = 1.0 - exp(-depthB * (1.0 - 0.235 * towerB));

  float acrossB = smoothstep(-0.46, 0.64, rayB.x);
  vec3 eastB = mix(vec3(0.286, 0.483, 0.628), vec3(0.383, 0.36, 0.639), acrossB);
  vec3 glowB = mix(eastB, vec3(0.72, 0.42, 0.496), sunsetB);
  glowB = mix(glowB, vec3(0.877, 0.48, 0.546), sunsetB * roofB);
  glowB = mix(glowB, vec3(0.54, 0.629, 0.825) + vec3(0.42, 0.045, -0.16) * sunsetB, horizonB * (0.55 + 0.42 * roofB));
  glowB = mix(glowB, mix(vec3(0.256, 0.4, 0.547), vec3(0.407, 0.307, 0.524), acrossB), lowerB * 0.57);
  glowB += vec3(0.202, 0.174, 0.133) * haloB * (0.25 + roofB * 0.75);

  vec3 darkB = mix(vec3(0.095, 0.102, 0.249), vec3(0.235, 0.208, 0.45), roofB);
  darkB += vec3(0.28, 0.105, 0.024) * haloB;
  vec3 fogB = mix(glowB, darkB, night);
  return mix(rgb, fogB, hazeB * 0.92);
}

// Seasonal foliage tinting driven by species index (0..9) and evergreen flag.
vec3 applySeason(vec3 base, float isLeaf, float colorVar, float species, float isEvergreen) {
  if (isLeaf < 0.2) return base;
  float leafMask = smoothstep(0.2, 0.6, isLeaf);
  // Subtle natural variation per instance
  vec3 varied = base * (1.0 + colorVar * 0.16);
  varied.r += colorVar * 0.035;
  varied.g += colorVar * 0.02;

  if (species < 0.0) {
    vec3 fresh = varied * vec3(1.09, 1.15, 0.91);
    vec3 straw = vegGray(varied) * vec3(1.28, 1.01, 0.58);
    vec3 dormant = vegGray(varied) * vec3(0.86, 0.83, 0.79);
    vec3 seasonal = fresh * uSeason.x + varied * uSeason.y
                  + mix(varied, straw, 0.72) * uSeason.z + dormant * uSeason.w;
    return mix(base, seasonal, leafMask);
  }

  if (isEvergreen > 0.5) {
    // Pines & spruces darken gently in autumn/winter and brighten slightly in spring.
    vec3 springTint = varied * vec3(1.06, 1.12, 0.95);
    vec3 winterTint = varied * vec3(0.76, 0.82, 0.84);
    vec3 seasonal = springTint * uSeason.x + varied * uSeason.y + varied * 0.92 * uSeason.z + winterTint * uSeason.w;
    return mix(base, seasonal, leafMask);
  }

  // Spring: fresh bright green; chestnuts (species 0) get subtle cream blossom lift.
  vec3 springCol = mix(varied, varied * vec3(1.16, 1.24, 0.82), 0.75);
  if (species < 0.5 && colorVar > -0.1) {
    springCol = mix(springCol, vec3(0.90, 0.88, 0.78), 0.14 * smoothstep(0.55, 0.95, isLeaf));
  }

  // Autumn: yellow chestnuts, orange-red maples, golden birches/lindens/poplars.
  vec3 autumnCol = vec3(0.78, 0.56, 0.18); // chestnut / linden default gold
  if (abs(species - 2.0) < 0.5) {
    autumnCol = mix(vec3(0.84, 0.34, 0.14), vec3(0.92, 0.56, 0.16), colorVar + 0.5); // maple
  } else if (abs(species - 4.0) < 0.5) {
    autumnCol = vec3(0.92, 0.76, 0.22); // birch
  } else if (abs(species - 5.0) < 0.5) {
    autumnCol = vec3(0.62, 0.36, 0.16); // oak russet
  } else if (abs(species - 8.0) < 0.5) {
    autumnCol = vec3(0.68, 0.64, 0.24); // willow
  } else if (abs(species - 9.0) < 0.5) {
    autumnCol = vec3(0.74, 0.68, 0.28); // locust
  }
  autumnCol *= 0.85 + 0.35 * vegGray(varied);

  // Winter: muted woody tones on shrunken deciduous tips.
  vec3 winterCol = mix(vec3(0.30, 0.27, 0.25), varied * 0.45, 0.35);

  vec3 blended = springCol * uSeason.x + varied * uSeason.y + autumnCol * uSeason.z + winterCol * uSeason.w;
  return mix(base, blended, leafMask);
}

void main() {
  vec3 p = vPoint;
  vec3 toCamera = cameraPosition - p;
  float dist = length(toCamera);

  // Screen-door fade only when clipping right inside a canopy so close leaves stay solid.
  if (dist < 1.6 && vVeg.y > 0.25) {
    vec2 sc = floor(gl_FragCoord.xy);
    float bayer = fract(sin(dot(sc, vec2(12.9898, 78.233))) * 43758.5453);
    if (bayer > smoothstep(0.35, 1.6, dist)) discard;
  }

  vec3 N = normalize(vForm);
  if (!gl_FrontFacing) N = -N;
  vec3 eye = toCamera / max(0.0001, dist);

  float isLeaf = vVeg.y;
  vec3 base = applySeason(vTint, isLeaf, vMeta.y, vMeta.z, vMeta.w);

  // Painterly leaf weave (layer 10) vs bark/wood weave (layer 6)
  vec3 an = abs(N);
  vec2 page = (an.y > max(an.x, an.z)) ? p.xz : (an.z > an.x ? p.xy : p.zy);
  float layer = isLeaf > 0.25 ? 10.0 : 6.0;
  vec4 w = texture(weave, vec3(page * 0.7, layer));
  vec4 b = texture2D(strokeSheet, page * vec2(0.18, 0.16));
  float wash = (b.r - 0.49) * 0.36;
  base *= 1.0 + ((w.r - 0.5) * 0.55 + wash * paint * 0.65);

  float shadow = 1.0;
  if (night < 0.999) shadow = vegSunlit(p, N);
  float bright = (1.0 - night) * shadow;

  float sunDot = dot(N, sun);
  float openSky = clamp(N.y * 0.51 + 0.49, 0.0, 1.0);
  float silk = isLeaf > 0.25 ? 0.50 : 0.0;
  float solid = smoothstep(-0.08, 0.18, sunDot);
  float exposure = mix(max(0.0, sunDot), solid * (0.45 + 0.62 * max(0.0, sunDot)), paint);
  exposure += silk * 0.65 * smoothstep(0.05, 0.55, -sunDot);

  vec3 irradiance = mix(vec3(0.45, 0.36, 0.44), vec3(0.54, 0.72, 0.86), openSky);
  irradiance = mix(irradiance, vec3(0.18, 0.22, 0.46) + vec3(0.08, 0.10, 0.18) * openSky, night);
  vec3 sunColor = mix(vec3(0.92, 0.64, 0.40), vec3(0.94, 0.55, 0.24), paint);

  vec3 lit = base * irradiance + bright * exposure * (base + 0.04) * sunColor;

  // Rim warmth on sunlit leaf edges
  float rim = 1.0 - clamp(dot(eye, N), 0.0, 1.0);
  lit += vec3(0.65, 0.45, 0.20) * bright * rim * rim * isLeaf * 0.22;

  // Subtle local lantern pool response at night
  if (lightCount > 0 && dist < 45.0) {
    vec3 lampLight = vec3(0.0);
    for (int i = 0; i < 6; i++) {
      if (i >= lightCount) break;
      vec3 d = lantern[i].xyz - p;
      float rad2 = dot(d, d);
      float fang = max(0.0, 1.0 - rad2 * lantern[i].w);
      float facing = max(0.0, dot(N, d) * inversesqrt(max(0.001, rad2)));
      float diffuse = mix(0.12 + 0.88 * facing, 0.32 + 0.68 * facing, isLeaf);
      lampLight += flare[i].rgb * fang * fang * flare[i].w * diffuse;
    }
    // Compress overlapping pools together to preserve the lamp hue and crown shading.
    float peak = max(lampLight.r, max(lampLight.g, lampLight.b));
    lit += base * lampLight * (1.0 - smoothstep(34.0, 45.0, dist)) / (1.0 + peak);
  }

  vec3 finalCol = vegAir(max(lit, vec3(0.002)), p);
  gl_FragColor = vec4(finalCol, 1.0);
}
