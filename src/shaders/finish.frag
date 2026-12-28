uniform sampler2D film, depths, aura1, aura2, aura3, aura4;
uniform mat4 invProj;
uniform vec2 stepSize;
uniform float nearZ, farZ, focus, paint, night, inkLoad, time;
uniform vec3 sunRay;
uniform vec4 press, extra, burst, dash, panel;

varying vec2 point;

float actorMask;
float beamMask;

float meters(vec2 p) {
  float d = texture2D(depths, p).r;
  #ifdef USE_REVERSED_DEPTH_BUFFER
    return nearZ * farZ / (farZ * d + nearZ * (1.0 - d));
  #else
    return nearZ * farZ / (farZ * (1.0 - d) + nearZ * d);
  #endif
}

float gray(vec3 c) {
  return dot(c, vec3(0.265, 0.61, 0.125));
}

float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

// Analytical atmospheric sun-glow scatter (replaces NYC street-light volume pass).
vec3 scatterLight(vec3 color, vec2 uv, float z) {
  if (z > 3200.0 || paint < 0.001) return color;
  vec3 ray = normalize((invProj * vec4(uv * 2.0 - 1.0, 0.0, 1.0)).xyz);
  float incidence = max(0.0, dot(ray, sunRay));
  float glow = pow(incidence, 7.0);
  float scatter = (0.025 + 0.16 * glow + 0.045 * pow(incidence, 55.0)) * (1.0 - 0.72 * smoothstep(110.0, 765.0, z));
  vec3 light = scatter * vec3(1.0, 0.701, 0.364) * (1.0 - 0.867 * clamp(color, 0.0, 1.0));
  float above = smoothstep(94.0, 628.0, z) * night * (1.0 - actorMask);
  vec3 plate = color * (1.0 - vec3(0.26, 0.165, 0.057) * above);
  return plate + light * (1.0 - night) * (1.0 - actorMask) * smoothstep(1.6, 6.0, z);
}

vec3 filmic(vec3 col) {
  vec3 x = max(vec3(0.0), col - 0.729);
  return min(col, vec3(0.729)) + x / (1.0 + x * 3.44);
}

// Chromatic plate slip away from the focal plane (Spider-Verse print misregistration).
vec3 scan(vec2 p, float z) {
  vec2 px = stepSize;
  float wide = length(p - 0.5) * 1.31;
  float outOf = smoothstep(max(9.0, focus * 2.3), min(280.0, max(80.0, focus * 26.0)), z);
  float tooNear = 1.0 - smoothstep(focus * 0.14, focus * 0.62, z);
  float d = min(1.0, outOf + tooNear);

  float slip = (0.07 + 1.31 * d + 1.9 * tooNear * tooNear + wide * wide * 0.53) * press.y;
  float gap = clamp(slip * paint, 0.0, 4.4);
  vec2 offset = vec2(gap * min(1.3, 1.0 / (stepSize.y * 930.0)), 0.17 * gap) * px;

  vec4 center = texture2D(film, p);
  // Zero alpha = player/actor proxy, one = world scenery, >1 = additive beam.
  actorMask = clamp(1.0 - center.a, 0.0, 1.0);
  beamMask = clamp(center.a - 1.0, 0.0, 1.0);

  vec3 c = center.rgb;
  vec4 l = texture2D(film, p - offset);
  vec4 r = texture2D(film, p + offset);

  float keep = step(0.5, center.a);
  l.rgb = mix(l.rgb, c, max(beamMask, keep * (1.0 - step(0.5, l.a))));
  r.rgb = mix(r.rgb, c, max(beamMask, keep * (1.0 - step(0.5, r.a))));

  vec3 printed = mix(c, vec3(l.r, 0.64 * c.g + 0.18 * (l.g + r.g), r.b), 0.76);
  if (beamMask > 0.001) {
    printed *= 1.0 / max(1.0, mix(1.0, max(max(printed.r, printed.g), printed.b) * 0.88, beamMask));
  }
  return printed;
}

// 12fps comic ink flourishes: web catch burst, dive/speed lines, hard landing impact.
vec3 flourishes(vec3 col, vec2 p) {
  float aspect = stepSize.y / stepSize.x;
  float open = 1.0 - actorMask;

  if (burst.w > 0.001) {
    vec2 d = (p - burst.xy) * vec2(aspect, 1.0);
    float r = length(d);
    float a = atan(d.y, d.x) * (13.0 / 6.2832);
    float frame = floor(burst.z * 4.0);
    float ray = floor(a + frame * 0.37);
    float tip = abs(fract(a + frame * 0.37) - 0.5) * 2.0;
    float jag = hash(vec2(ray, frame + 3.0));
    float reach = (0.035 + 0.085 * sqrt(burst.z)) * (0.6 + 0.55 * burst.w);
    float star = reach * (0.42 + tip * (0.5 + 0.9 * jag));
    float fade = (1.0 - burst.z) * (1.0 - burst.z) * min(1.0, burst.w);
    float pen = 0.0026 + 0.004 * (1.0 - burst.z);
    float line = 1.0 - smoothstep(pen, pen * 1.8, abs(r - star));
    float red = 1.0 - smoothstep(pen, pen * 1.8, abs(r - star - 0.0052));
    float blue = 1.0 - smoothstep(pen, pen * 1.8, abs(r - star + 0.0052));
    float flecks = step(0.58, jag) * (1.0 - smoothstep(0.1, 0.22, 1.0 - tip))
      * step(star * 1.25, r) * step(r, star * (1.5 + 0.6 * jag));
    col = mix(col, vec3(1.25, 0.16, 0.42), 0.8 * red * fade * open);
    col = mix(col, vec3(0.1, 0.86, 1.2), 0.8 * blue * fade * open);
    col = mix(col, vec3(1.5, 1.42, 1.2), max(line, flecks) * fade * open);
  }

  if (dash.w > 0.001) {
    vec2 d = (p - dash.xy) * vec2(aspect, 1.0);
    float r = length(d);
    float a = atan(d.y, d.x) * (72.0 / 6.2832);
    float frame = floor(time * 12.0);
    float ray = floor(a);
    float across = abs(fract(a) - 0.5);
    float bunch = floor(ray * 0.25);
    float h = hash(vec2(ray, frame));
    float g = hash(vec2(ray + 31.0, frame));
    float c = hash(vec2(bunch + 19.0, frame));
    float from = 0.44 + 0.32 * hash(vec2(bunch + 7.0, frame)) + 0.05 * g;
    float along = (r - from) / (0.06 + 0.15 * h);
    float body = smoothstep(0.0, 0.3, along) * (1.0 - smoothstep(0.5, 1.0, along));
    float width = (0.0011 + 0.003 * g) * body;
    float line = step(0.58, hash(vec2(bunch, frame))) * step(0.22, h) * step(0.0, along) * step(along, 1.0)
      * (1.0 - smoothstep(width, width + 0.0014, across * r * (6.2832 / 72.0)));
    vec3 tint = c < 0.34 ? vec3(1.42, 1.3, 1.08)
      : c < 0.6 ? vec3(0.3, 1.08, 1.45)
      : c < 0.84 ? vec3(1.45, 0.28, 0.6)
      : vec3(0.07, 0.04, 0.2);
    float clear = smoothstep(0.2, 0.36, length((p - 0.5) * vec2(aspect, 1.0)));
    col = mix(col, tint, 0.82 * line * min(1.0, dash.w) * open * clear);
  }

  if (panel.w > 0.001) {
    vec2 d = (p - panel.xy) * vec2(aspect, 1.0);
    float r = length(d);
    float a = atan(d.y, d.x) * (30.0 / 6.2832);
    float frame = floor(panel.z * 3.0);
    float ray = floor(a + frame * 0.41);
    float across = abs(fract(a + frame * 0.41) - 0.5);
    float h = hash(vec2(ray, frame + 11.0));
    float fade = (1.0 - panel.z) * (1.0 - panel.z) * min(1.0, panel.w);
    float inner = 0.06 + 0.2 * panel.z + 0.07 * h;
    float body = smoothstep(inner, inner + 0.1, r) * (1.0 - smoothstep(inner + 0.1, inner + 0.2 + 0.2 * h, r));
    float wedge = step(0.55, h) * smoothstep(0.0, 0.08, body)
      * (1.0 - smoothstep(0.0, 0.0045 * body + 0.0005, across * r * (6.2832 / 30.0)))
      * step(inner, r) * step(-0.02, d.y + 0.3 * abs(d.x));
    float ring = length(d * vec2(1.0, 2.9));
    float wave = 0.07 + 0.45 * panel.z;
    float shock = (1.0 - smoothstep(0.004, 0.011, abs(ring - wave))) * step(0.35, hash(vec2(floor(a * 0.5), frame)));
    float plain = step(panel.z, 0.34) * min(1.0, panel.w);
    col = mix(col, mix(vec3(0.16, 0.07, 0.38), vec3(1.3, 0.5, 0.36), smoothstep(0.2, 0.5, gray(col))), 0.26 * plain * open);
    col = mix(col, vec3(1.5, 1.36, 1.02), max(wedge * 0.9, shock) * fade * open);
  }

  return col;
}

void main() {
  vec2 p = point;
  float z = meters(p);
  vec3 col = scan(p, z);

  vec3 veil = texture2D(aura1, p).rgb * 0.13
    + texture2D(aura2, p).rgb * 0.24
    + texture2D(aura3, p).rgb * 0.32
    + texture2D(aura4, p).rgb * 0.35;

  float y = gray(col);
  vec2 px = stepSize;
  vec2 coord = gl_FragCoord.xy;
  float grain = hash(coord);

  // Depth-based ink outlines, concave creases, and lit convex edges.
  float nib = clamp(stepSize.x > stepSize.y ? 0.00091 / stepSize.x : 0.00091 / stepSize.y, 0.95, 2.2);
  float stepX = max(1.0, floor(1.04 * nib + 0.5));
  float stepY = max(1.0, floor(1.15 * nib + 0.5));
  vec2 ex = vec2(px.x * stepX, 0.0);
  vec2 ey = vec2(0.0, px.y * stepY);
  vec4 Z = vec4(meters(p - ex), meters(p + ex), meters(p - ey), meters(p + ey));

  float edges = max(max(Z.x, Z.y), max(Z.z, Z.w)) / max(0.05, z) - 1.0;
  vec4 R = 1.0 / max(Z, vec4(0.05));
  float fold = (R.x + R.y + R.z + R.w - 4.0 / max(0.05, z)) * z / (stepSize.y * stepY);
  float behind = step(min(min(Z.x, Z.y), min(Z.z, Z.w)), z * 0.985);
  float reach = 1.0 - smoothstep(26.0, 92.0, z);

  vec2 away = -sunRay.xy * inversesqrt(dot(sunRay.xy, sunRay.xy) + 0.0001);
  vec4 step4 = smoothstep(vec4(0.07), vec4(0.3), Z / max(0.05, z) - 1.0);
  float lee = dot(step4, 0.4 + 0.6 * max(vec4(0.0), vec4(-away.x, away.x, -away.y, away.y)));
  float outline = min(1.0, lee) * (1.0 - smoothstep(38.0, 120.0, z));
  float crease = smoothstep(0.34, 0.8, fold) * (1.0 - behind) * reach * step(edges, 0.07);
  float arris = smoothstep(0.3, 0.75, -fold) * (1.0 - behind) * reach * step(edges, 0.07);

  float figure = actorMask * (1.0 - smoothstep(2.0, 26.0, z));
  crease = mix(crease, smoothstep(1.3, 3.2, fold) * (1.0 - behind), figure);
  arris *= 1.0 - figure;

  if (figure > 0.01) {
    float grainSize = z * 2.0 * invProj[1].y * stepSize.y * nib;
    float least = max(0.032, 5.0 * grainSize);
    vec4 gap = smoothstep(vec4(least), vec4(least * 2.4), Z - z);
    float limb = dot(gap, 0.45 + 0.55 * max(vec4(0.0), vec4(-away.x, away.x, -away.y, away.y)));
    outline = max(outline, min(1.0, limb) * figure);
  }

  float pen = mix(1.0, 0.34, smoothstep(0.3, 0.72, y)) * (0.82 + 0.18 * grain);
  float inking = press.x * clamp(outline * (0.5 + 0.5 * reach) + 0.7 * crease, 0.0, 1.0) * mix(pen, 1.22, 0.7 * figure);
  float glint = press.x * arris * smoothstep(0.16, 0.5, y) * (1.0 - night) * (1.0 - actorMask);

  vec2 q = coord * clamp(1100.0 * px.y, 0.68, 1.4);
  mat2 tilt = mat2(0.765, 0.644, -0.644, 0.765);
  vec2 page = tilt * q;
  float screen = length(fract(page * 0.199) - 0.5);
  float dots = (1.0 - smoothstep(0.192, 0.34, screen)) - 0.205;
  float mid = 0.15 + 0.85 * smoothstep(0.025, 0.27, y);

  vec3 ink = mix(vec3(0.022, 0.021, 0.078), col * 0.36, 0.43);
  vec3 work = scatterLight(mix(col, ink, inking * 0.74) + glint * col * vec3(0.62, 0.34, 0.2), p, z);
  work += vec3(0.95, 0.81, 1.0) * (grain - 0.5) * (0.016 + 0.010 * mid);

  vec2 vignette = p * (1.0 - p) * 4.0;
  float corner = 1.0 - pow(max(0.0, vignette.x * vignette.y), 0.36);
  work *= 1.0 - 0.19 * corner;
  work += vec3(0.014, 0.003, 0.021) * corner;

  // Screened halftone bloom halo.
  float halo = gray(veil);
  float raster = mix(
    1.0,
    0.5 + 1.3 * smoothstep(-0.12, 0.2, dots + 0.4 * halo),
    press.w * smoothstep(0.02, 0.1, halo) * (1.0 - smoothstep(0.2, 0.6, halo)) * step(z, 3000.0)
  );
  veil = mix(vec3(halo), veil, 1.0 + 0.5 * press.w) * raster;
  work += veil * (0.39 + 0.12 * night) * (1.0 - 0.36 * clamp(work, 0.0, 1.0));

  work = (work - 0.42) * vec3(1.047, 1.049, 1.06) + vec3(0.429, 0.431, 0.429);
  work = mix(vec3(gray(work)), work, 1.011);

  // Renamed from `press` to `pressAmt` to avoid shadowing `uniform vec4 press`.
  float pressAmt = (0.21 + 0.79 * inkLoad) * (1.0 - actorMask) * smoothstep(2.0, 12.0, z) * (1.0 - smoothstep(150.0, 720.0, z));
  float shadow = 1.0 - smoothstep(0.28, 0.67, gray(work));
  work = mix(work, work * vec3(1.12, 1.12, 1.12) - vec3(0.068, 0.058, 0.042) * shadow, pressAmt);

  float tint = gray(work);
  float clip = 1.0 - smoothstep(0.43, 0.88, tint);
  float element = (1.0 - 0.68 * actorMask) * (1.0 - smoothstep(580.0, 2710.0, z));
  float band = 0.585 * element * (1.0 - 0.14 * night);
  work = mix(vec3(tint), work, 1.0 + 0.097 * band);
  work += band * (work - vec3(0.412, 0.407, 0.325)) * vec3(0.13, 0.12, 0.127) * (0.63 + 0.37 * clip);

  float hold = inkLoad * smoothstep(0.055, 0.81, night);
  if (hold > 0.01) {
    float light = gray(work);
    float dusk = 0.842 * hold * (1.0 - actorMask) * (1.0 - smoothstep(285.0, 710.0, z));
    float lamp = smoothstep(0.253, 0.781, light);
    float opal = smoothstep(0.025, 0.19, work.b - work.r);
    vec3 stroke = vec3(0.018, 0.064, 0.117) * opal * (0.38 + 0.62 * smoothstep(0.34, 0.72, work.b));
    vec3 indigo = work * vec3(0.689, 0.765, 0.864) + vec3(-0.013, -0.004, -0.012);
    vec3 cyan = vec3(0.027, 0.213, 0.303) * opal * (1.0 - 0.52 * smoothstep(0.65, 1.05, light));
    indigo += stroke * (0.34 + 0.88 * lamp);
    vec3 back = mix(indigo, work + cyan, lamp);
    work = mix(work, back, dusk);

    float nightEdge = smoothstep(0.101, 0.412, work.b - work.r) * smoothstep(0.463, 0.866, work.b);
    work += vec3(-0.095, 0.106, 0.072) * dusk * nightEdge;

    float actorHold = actorMask * hold * 0.986;
    float orange = smoothstep(0.02, 0.33, work.r - work.g);
    float actorPen = 1.0 - smoothstep(0.16, 0.6, light);
    work *= 1.0 - actorHold * actorPen * (1.0 - orange * 0.69) * vec3(0.26, 0.3, 0.32);
    work += actorHold * orange * vec3(0.064, 0.012, 0.0);
  }

  if (extra.x > 0.001) {
    work = flourishes(work, p);
  }

  col = mix(col, work, paint);
  gl_FragColor = vec4(filmic(max(col, vec3(0.0))), 1.0);
}
