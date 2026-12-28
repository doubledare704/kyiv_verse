uniform sampler2D uMap;
uniform float uAlphaCutoff;
uniform vec3 sun;
uniform vec4 tone;
uniform float night;
uniform float paint;
uniform vec4 lantern[6];
uniform vec4 flare[6];
uniform int lightCount;

varying vec2 vUv;
varying vec3 vWorldPos;
varying vec3 vWorldNormal;

void main() {
  vec4 texel = texture2D(uMap, vUv);
  if (uAlphaCutoff > 0.0 && texel.a < uAlphaCutoff) discard;
  vec3 albedo = texel.rgb;
  vec3 n = normalize(vWorldNormal);
  vec3 viewDir = normalize(cameraPosition - vWorldPos);

  // Soft wrap directional sunlight so realistic faces stay readable without harsh black shadows
  vec3 sunDir = normalize(sun);
  float ndl = dot(n, sunDir);
  float wrapSun = smoothstep(-0.55, 0.75, ndl);

  // Hemisphere sky / ground bounce matching Kyiv's warm day & cool twilight
  float hemi = 0.5 + 0.5 * n.y;
  vec3 daySky = vec3(0.95, 0.96, 1.0);
  vec3 dayGround = vec3(0.62, 0.54, 0.48);
  vec3 nightSky = vec3(0.28, 0.36, 0.58);
  vec3 nightGround = vec3(0.14, 0.14, 0.2);

  vec3 skyCol = mix(daySky, nightSky, night);
  vec3 groundCol = mix(dayGround, nightGround, night);
  vec3 ambient = mix(groundCol, skyCol, hemi) * mix(0.88, 0.62, night);

  vec3 sunCol = mix(vec3(1.18, 1.05, 0.92), vec3(0.36, 0.46, 0.72), night);
  vec3 direct = sunCol * wrapSun * mix(0.68, 0.32, night);

  // Top-6 nearby street lamps at night (packed matching wash.frag)
  vec3 localLight = vec3(0.0);
  if (night > 0.01 && lightCount > 0) {
    for (int i = 0; i < 6; i++) {
      if (i >= lightCount) break;
      vec3 toLamp = lantern[i].xyz - vWorldPos;
      float d2 = dot(toLamp, toLamp);
      float invR2 = max(0.0, lantern[i].w);
      float atten = 1.0 / (1.0 + d2 * invR2);
      float facing = 0.35 + 0.65 * max(0.0, dot(n, normalize(toLamp + vec3(0.0, 0.001, 0.0))));
      localLight += flare[i].rgb * flare[i].w * atten * facing * 0.55;
    }
    localLight = localLight / (1.0 + localLight * 0.65);
  }

  // Subtle rim highlight so the silhouette pops cleanly against buildings and sky
  float rim = pow(clamp(1.0 - max(0.0, dot(n, viewDir)), 0.0, 1.0), 3.0);
  vec3 rimCol = mix(vec3(1.0, 0.92, 0.84), vec3(0.55, 0.72, 1.0), night) * rim * 0.22;

  vec3 lit = albedo * (ambient + direct + localLight * night) + rimCol;

  // Keep output mildly boosted with subtle painterly contrast matching Kyiv wash
  float contrast = mix(1.0, 1.05, paint);
  lit = max(vec3(0.0), lit * contrast * (0.95 + 0.08 * tone.x));

  // Alpha = 0.0 keeps the character in the foreground actor mask (no chromatic slip, crisp comic ink outline)
  gl_FragColor = vec4(lit, 0.0);
}
