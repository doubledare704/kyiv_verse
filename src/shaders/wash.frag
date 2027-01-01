uniform vec4 uSeason;
uniform float time, wind, paint, night, coverage, cutoff;
uniform vec3 sun;
uniform vec4 tone, grade;
uniform vec2 mist;
uniform sampler2D strokeSheet;

#ifdef CARD
uniform sampler2D card;
#endif

#ifdef SURFACES
uniform highp sampler2DArray weave;
#endif

uniform vec4 lantern[6], flare[6];
uniform int lightCount;

varying vec3 vPoint, vForm, vTint, vSurface, vBoard;
varying vec2 vCard;

// 16 painterly surface presets (matching materialBinder.ts weave layers):
// 0:plain, 1:brick, 2:stone, 3:paint, 4:iron, 5:zinc, 6:wood, 7:tar,
// 8:glass/water, 9:cloth, 10:leaf, 11:paper, 12:asphalt, 13:sand, 14:ceramic, 15:light
const float tileSize[16] = float[16](
  2.0, 2.4, 2.0, 1.6, 1.5, 1.5, 1.5, 2.0,
  3.0, 0.6, 1.0, 1.0, 3.0, 2.0, 1.0, 1.0
);
const float finish[16] = float[16](
  0.11, 0.04, 0.098, 0.24, 0.36, 0.65, 0.135, 0.16,
  0.69, 0.055, 0.152, 0.069, 0.105, 0.048, 0.43, 0.0
);

float gray(vec3 c) {
  return dot(c, vec3(0.265, 0.61, 0.125));
}

// Analytical soft terminator shadow approximation (replaces custom shadow-map pass).
float sunlit(vec3 p, vec3 N) {
  float facing = smoothstep(-0.08, 0.22, dot(N, sun));
  float heightLift = smoothstep(-15.0, 35.0, p.y);
  return mix(0.42 + 0.58 * heightLift, 1.0, facing);
}

// Aerial perspective and stylized distant flat-shading.
vec3 air(vec3 rgb, vec3 worldPoint) {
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

  float shelfB = 0.0;
  if (mist.x > 0.001) {
    float planB = length(worldPoint.xz - cameraPosition.xz);
    float rowB = log2(max(planB, 1.0) / mix(100.0, 190.0, deckB)) * 1.5;
    float backB = floor(rowB);
    shelfB = clamp((backB + smoothstep(0.78, 1.0, rowB - backB)) * 0.2, 0.0, 1.0);
  }
  if (shelfB > 0.001) {
    float topB = max(rgb.r, max(rgb.g, rgb.b));
    float lateB = mix(night, mist.y, shelfB);
    vec3 shadeFlatB = mix(vec3(0.47, 0.37, 0.72), vec3(0.07, 0.09, 0.235), lateB);
    vec3 litFlatB = vec3(1.02, 0.70, 0.52);
    vec3 faceB = cross(dFdx(worldPoint), dFdy(worldPoint));
    faceB *= inversesqrt(dot(faceB, faceB) + 1e-12);
    float levelB = smoothstep(0.5, 0.8, abs(faceB.y));
    float sunnyB = smoothstep(0.0, 0.28, dot(faceB, normalize(sun))) * (1.0 - lateB);
    vec3 roofFlatB = mix(
      shadeFlatB * 0.8,
      shadeFlatB * 1.22 + vec3(0.1, 0.03, 0.0) * (1.0 - lateB),
      smoothstep(0.2, 0.55, topB)
    );
    vec3 flatB = mix(mix(shadeFlatB, litFlatB, sunnyB), roofFlatB, levelB);
    vec3 cellB = floor(worldPoint * vec3(0.17, 0.31, 0.17));
    float pickB = fract(sin(dot(cellB, vec3(12.9898, 78.233, 37.719))) * 43758.5453);
    float sparkB = smoothstep(0.95, 1.4, topB) * step(pickB, mix(0.34, 1.0, lateB));
    rgb = mix(rgb, flatB, mix(0.9, 0.6, lateB) * mist.x * pow(shelfB, 0.7) * (1.0 - sparkB));
  }

  float towerB = deckB * (1.0 - smoothstep(1080.0, 2850.0, reachB));
  float diveB = smoothstep(0.13, 0.92, -rayB.y);
  float columnB = max(0.0, reachB - 4.5) * (1.0 - 0.475 * smoothstep(0.41, 1.0, -rayB.y));
  float distanceB = columnB * (1.0 - towerB * (0.41 + 0.24 * diveB));
  float horizonB = smoothstep(42.0, 510.0, reachB);
  float depthB = distanceB * (0.00357 + lowerB * 0.00228 + sunsetB * 0.00104) / (1.0 + distanceB * 0.00129);
  float hazeB = 1.0 - exp(-depthB * (1.0 - 0.235 * towerB));
  hazeB = 1.0 - (1.0 - hazeB) * (1.0 - 0.55 * mist.x * shelfB * sqrt(shelfB));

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

  float layerB = smoothstep(-36.0, 345.0, worldPoint.y + 0.155 * reachB);
  float rakeB = smoothstep(0.27, 0.99, westB);
  vec3 inkB = mix(vec3(0.072, 0.139, 0.335), vec3(0.172, 0.107, 0.295), acrossB);
  vec3 highB = mix(vec3(0.274, 0.486, 0.742), vec3(0.501, 0.347, 0.632), acrossB);
  vec3 shadeB = mix(inkB, highB, 0.12 + 0.85 * layerB);
  vec3 rimB = mix(vec3(0.203, 0.132, 0.315), vec3(0.814, 0.325, 0.418), layerB);
  vec3 sunsetAirB = mix(shadeB, rimB, rakeB);
  sunsetAirB += vec3(0.366, 0.196, 0.067) * haloB * (0.14 + 0.86 * layerB);
  vec3 indigoB = mix(vec3(0.044, 0.061, 0.194), vec3(0.12, 0.158, 0.375), layerB);
  indigoB += vec3(0.223, 0.071, 0.041) * haloB;
  fogB = mix(fogB, mix(sunsetAirB, indigoB, night), deckB * (1.0 - smoothstep(1170.0, 2670.0, reachB)));

  float glimmerB = smoothstep(0.45, 1.31, max(rgb.r, max(rgb.g, rgb.b)));
  float preserveB = 0.17 * clamp(max(rgb.r, max(rgb.g, rgb.b)) - 1.0, 0.0, 1.0);
  preserveB += glimmerB * towerB * (0.295 + 0.35 * night);
  vec3 washedB = mix(rgb, fogB, hazeB * (1.0 - preserveB));

  if (mist.x > 0.0) {
    float dropB = max(0.0, cameraPosition.y - worldPoint.y);
    float sunkB = mist.x * 0.7 * (1.0 - exp(-dropB * 0.011)) * exp(-max(0.0, worldPoint.y + 21.0) * 0.029);
    vec3 mistB = mix(mix(vec3(0.37, 0.41, 0.80), vec3(0.72, 0.42, 0.64), forwardB), vec3(0.065, 0.10, 0.30), night);
    washedB = mix(washedB, mistB, sunkB * (1.0 - min(1.0, preserveB + 0.5 * glimmerB)));
  }

  vec3 burntB = washedB;
  if (mist.x > 0.0) {
    float burnB = mist.x * sunsetB * (1.0 - night) * (1.0 - exp(-max(0.0, reachB - 30.0) * 0.0026));
    float shadedB = 1.0 - smoothstep(0.3, 0.62, max(washedB.r, max(washedB.g, washedB.b)));
    vec3 emberB = mix(vec3(0.80, 0.47, 0.60), vec3(1.06, 0.68, 0.55), haloB);
    burntB = mix(washedB, emberB, 0.66 * burnB * shadedB * (1.0 - min(1.0, preserveB)));
  }
  return burntB;
}

vec3 lamplight(vec3 p, vec3 n, vec3 eye, vec3 base, float rough) {
  vec3 lit = vec3(0.0);
  for (int i = 0; i < 6; i++) {
    if (i >= lightCount) break;
    vec3 d = lantern[i].xyz - p;
    float rad2 = dot(d, d);
    float fang = max(0.0, 1.0 - rad2 * lantern[i].w);
    vec3 l = d * inversesqrt(0.001 + rad2);
    float hot = max(dot(n, normalize(eye + l)), 0.0);
    hot *= hot;
    hot *= hot;
    hot *= hot;
    vec3 pool = flare[i].rgb * fang * fang * flare[i].w;
    lit += pool * ((0.18 + 0.82 * max(0.0, dot(n, l))) * (0.10 + 0.67 * base) + rough * hot * hot * 0.75);
  }
  float peak = max(lit.r, max(lit.g, lit.b));
  return lit / (1.0 + 1.25 * peak);
}

// Surface-locked halftone dot and hatching screen with octave spacing transitions.
vec3 halftone(vec2 q, vec2 w, float dist) {
  float octave = log2(max(dist, 1.5) * tone.z);
  float fine = floor(octave);
  float between = octave - fine;
  float cell = exp2(fine);
  float grow = exp2(between);
  vec2 g = mat2(0.7071, 0.7071, -0.7071, 0.7071) * q / cell;
  vec2 id = floor(g + 0.5);
  vec2 odd = step(0.25, fract(id * 0.5));
  float spot = length(g - id) / (grow * (1.0 - between * max(odd.x, odd.y)) + 0.0001);
  float line = abs(g.x - id.x) / (grow * (1.0 - between * odd.x) + 0.0001);
  return vec3(spot, line, 0.6 * (w.x + w.y) / (cell * grow));
}

#ifdef FACADE
varying vec4 vFacade;

float roomNoise(vec2 cell, float seed) {
  vec3 q = fract(vec3(cell, seed) * vec3(0.1031, 0.11369, 0.13787));
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

float insetBox(vec2 p, vec2 halfSize, vec2 aa) {
  vec2 m = 1.0 - smoothstep(halfSize - aa, halfSize + aa, abs(p));
  return m.x * m.y;
}

float stripe(float coord, float center, float radius, float aa) {
  return 1.0 - smoothstep(radius-aa, radius+aa, abs(coord-center));
}

// Local coordinates follow each street-facing wall, including oblique and courtyard bays.
void facade(inout vec3 base, out vec3 lamp, inout float glass, float dist, float grain, int style) {
  lamp = vec3(0.0);
  vec2 uv = vFacade.xy;
  vec2 aa = max(fwidth(uv) * 0.58, vec2(0.001));
  float fade = (1.0-smoothstep(300.0, 980.0, dist)) *
               (1.0-smoothstep(0.12, 0.48, max(aa.x, aa.y)));
  if (fade <= 0.0 || style == 0) return;
  if (uv.y < 0.0) {
    base *= mix(1.0, 0.71, fade);
    return;
  }
  float seed = mod(floor(vFacade.w + 0.5), 256.0);
  float story = floor(uv.y);
  vec2 bay = floor(uv);
  vec2 f = fract(uv);
  vec2 q = f - 0.5;
  float room = roomNoise(bay, seed);
  float column = roomNoise(vec2(bay.x, 0.0), seed);
  float fine = (1.0-smoothstep(50.0, 105.0, dist)) * (1.0-smoothstep(0.01,0.065,aa.x));
  float mid = 1.0-smoothstep(170.0, 330.0, dist);
  bool cornice = style == 1 || style == 2 || style == 10;
  bool slab = style == 4 || style == 5 || style == 6 || style == 11;
  bool curtain = style == 7;
  bool shop = story == 0.0 && (cornice || (style == 6 && seed > 145.0));
  bool loggia = story >= 1.0 && slab && mod(bay.x+seed, style == 11 ? 3.0 : 4.0) < 1.0;
  bool balcony = story >= 1.0 && (style == 10 || style == 1 || style == 3) && column > 0.71;
  bool bayGlass = style == 10 && mod(bay.x+seed,5.0)<2.0 && story>=1.0;
  bool arch = style == 1 || (style == 2 && (shop || story == 1.0));
  bool door = shop && mod(bay.x+seed,5.0)<1.0;
  vec3 plaster = base * (0.96 + 0.08 * column);
  if (bayGlass) plaster *= vec3(0.30,0.39,0.48);
  if (style == 2 && mod(bay.x+seed,5.0)<1.0)
    plaster *= vec3(0.78,0.74,0.67);
  if (style == 3) plaster *= 1.0-.29*stripe(f.y,.08,.044,aa.y);

  float joint = max(stripe(abs(q.x),0.5,0.009,aa.x), stripe(abs(q.y),0.5,0.009,aa.y));
  float crown = stripe(uv.y,vFacade.z-0.085,0.075,aa.y);
  if (slab) {
    vec3 accent = seed < 86.0 ? vec3(0.18,0.41,0.48) :
                  seed < 175.0 ? vec3(0.75,0.28,0.13) : vec3(0.84,0.58,0.19);
    if (style == 5) plaster = mix(plaster,vec3(0.035,0.24,0.33),0.89*stripe(f.y,0.145,0.115,aa.y));
    if (style == 6 && mod(bay.x+seed,6.0)<2.0) plaster=mix(plaster,accent,0.76);
    if (style == 11 && loggia) plaster *= vec3(0.60,0.72,0.8);
    plaster *= 1.0 - mid*joint*0.41 + (room-0.5)*0.11;
  } else if (cornice) {
    float band = stripe(f.y,0.09,0.035,aa.y);
    float pier = stripe(abs(q.x),0.46,0.043,aa.x);
    plaster *= 1.0 + 0.25*band + 0.15*pier - 0.27*stripe(f.y,0.036,0.023,aa.y);
    plaster *= 1.0+0.28*crown-0.32*stripe(uv.y,vFacade.z-0.18,0.03,aa.y);
    if (style==2 && story<2.0) plaster *= 1.0-0.26*mid*stripe(fract(f.y*5.0),0.5,0.065,aa.y*5.0);
  } else if (style == 8) {
    plaster *= 1.0 - mid*0.21*stripe(fract(uv.x*6.0),0.5,0.11,aa.x*6.0);
  }
  plaster *= 1.0 - 0.29*(1.0-smoothstep(0.0,0.28,uv.y)) - 0.12*crown;
  float visible = step(0.0,uv.y)*(1.0-step(vFacade.z,uv.y));
  vec2 size = curtain ? vec2(.478,.439) : shop ? vec2(.402,.323) :
              loggia ? vec2(.41,.332) : style == 8 ? vec2(.401,.158) :
              slab ? vec2(.29,.25) : style == 9 ? vec2(.2,.23) : vec2(.222,.307);
  vec2 win = q - vec2(0.0, style == 8 ? .17 : shop ? -.04 : .035);
  if (balcony) size.y += .07;
  if (style == 2 && !shop) size.x = .257;
  if (style == 1 && !shop) size = vec2(.242,.294);
  if (bayGlass) size = vec2(.435,.43);
  if (door) { win.y=q.y+.106; size=vec2(.264,.393); }
  if (arch) {
    float r = min(1.0, abs(win.x)/size.x);
    win.y += smoothstep(.01,.14,win.y) * .16*(1.0-sqrt(max(0.0,1.0-r*r)));
  }
  float reveal = insetBox(win,size+.038,aa);
  float pane = insetBox(win,size,aa);
  vec3 surround = cornice ? plaster*1.18+0.07 : plaster*.68;
  vec3 wall = mix(plaster,surround,reveal*visible);
  if (style == 1) {
    float molding = stripe(win.y,.365,.026,aa.y)*step(abs(win.x),.30);
    wall=mix(wall,vec3(.86,.77,.61),molding*mid);
    wall *= 1.0-.24*stripe(uv.y,vFacade.z-.24,.045,aa.y);
  }
  if (style == 2 && !shop) {
    float pilaster = stripe(abs(q.x),.45,.045,aa.x);
    float cap = insetBox(win-vec2(0.0,.346),vec2(.345,.024),aa);
    wall *= 1.0 + .5*cap + .32*pilaster - .32*stripe(abs(q.x),.39,.018,aa.x);
  }
  if (style == 10 && !bayGlass) wall *= 1.0-.44*stripe(abs(q.x),.47,.033,aa.x);
  if (mid>0.0) {
    float drips = stripe(abs(win.x),size.x,.043,aa.x)*smoothstep(.26,.45,-win.y);
    wall *= 1.0 - (.19+.08*grain)*drips*mid;
  }
  float opening = pane*visible;
  vec3 reflection = mix(vec3(.033,.057,.109),vec3(.16,.32,.45),.14+.64*room+.2*f.y);
  if (curtain) reflection = mix(plaster*.37,vec3(.32,.56,.67),.23+.12*room+.38*f.y+.14*sin(uv.y*1.3+uv.x*.72));
  if (loggia) reflection = mix(reflection,vec3(.36,.39,.4),room*.48);
  if (bayGlass) reflection = mix(reflection, vec3(.08,.19,.29), .47);
  float light = step(curtain ? .82 : .68,room) * night * (.48+.52*column);
  float shade = smoothstep(-size.y, size.y, win.y);
  float frame = 0.0;
  if (mid>0.0) {
    float mullion = (loggia || shop || style==8) ?
      stripe(abs(win.x),.132,.012,aa.x) : stripe(win.x,0.0,.012,aa.x);
    float transom = stripe(win.y,size.y*.42,.012,aa.y);
    if (!curtain) frame = max(mullion,transom)*mid;
    if (bayGlass) frame = max(stripe(abs(win.x),.153,.013,aa.x),transom)*mid;
    if (door) frame = max(frame, insetBox(win-vec2(.064,-.055),vec2(.012,.087),aa));
    float jamb = insetBox(win+vec2(.018,-.023),size-.016,aa);
    reflection *= .61 + .39*jamb;
    float blind = step(.54,room)*smoothstep(.14-aa.y,.14+aa.y,win.y+room*.18-.08);
    if (!curtain) reflection=mix(reflection,vec3(.45,.395,.34),blind*.66);
    float sill = insetBox(win+vec2(0.0,size.y+.046),vec2(size.x+.065,.021),aa);
    wall *= 1.0 + visible*mid*sill*.42;
    if (shop) {
      float signboard = insetBox(q-vec2(.0,.36),vec2(.45,.072),aa);
      vec3 awning=seed<128.0 ? vec3(.08,.25,.22) : vec3(.42,.10,.07);
      if (style == 1) awning += .29*step(.55,fract(f.x*8.0))*fine;
      wall=mix(wall,awning,signboard*mid);
    }
  }
  float rail = 0.0;
  if ((balcony || loggia) && !bayGlass) {
    float ledge = insetBox(q+vec2(.0,.327),vec2(.451,.076),aa);
    float railing = insetBox(q+vec2(.0,.199),vec2(.424,.016),aa);
    float bars = insetBox(q+vec2(.0,.243),vec2(.422,.06),aa) *
                 stripe(fract(uv.x*10.0),.5,.073,aa.x*10.0);
    rail = max(ledge,max(railing,bars*fine))*mid;
    wall *= 1.0-.42*mid*insetBox(q+vec2(.0,.43),vec2(.448,.041),aa);
  }
  float glazing = opening*(1.0-frame)*(1.0-rail);
  vec3 detailed = mix(wall, mix(reflection,vec3(.59,.54,.47),frame*.82),opening);
  detailed = mix(detailed,plaster*.75+.055,rail);
  if (fine>0.0 && !bayGlass && !curtain && !shop && !loggia && room>.73 && story>=1.0) {
    vec2 ac=win-vec2(.367,-.21);
    float unit=insetBox(ac,vec2(.086,.059),aa);
    float fan=1.0-smoothstep(.026,.035+aa.x,length(ac-vec2(.031,0.0)));
    detailed *= 1.0-.46*fine*insetBox(ac+vec2(-.018,.03),vec2(.092,.06),aa);
    detailed=mix(detailed,vec3(.66,.63,.54)*(1.0-fan*.72),unit*fine);
  }
  glass = fade * glazing;
  base = mix(base,detailed,fade);
  lamp = glazing * light * fade * (.74+.28*shade+.08*grain) *
         mix(vec3(2.2,1.12,.42),vec3(.94,1.22,1.78),step(.92,room));
}

// Modeled landmarks: 12 curtain glass, 13 one window pane per cell,
// 14 plain surface, 15 masonry whose distant windows are painted on.
void landmark(inout vec3 base, out vec3 lamp, inout float glass, float grain, int style) {
  lamp = vec3(0.0);
  if (style == 14) return;
  vec2 uv = vFacade.xy;
  vec2 aa = max(fwidth(uv) * 0.58, vec2(0.001));
  float seed = mod(floor(vFacade.w + 0.5), 256.0);
  vec2 cell = floor(uv);
  vec2 f = fract(uv);
  vec2 q = f - 0.5;
  float room = roomNoise(cell, seed);
  float sharp = 1.0 - smoothstep(0.14, 0.55, max(aa.x, aa.y));
  if (style == 12) {
    float story = roomNoise(vec2(3.0, cell.y), seed);
    float office = roomNoise(vec2(floor(cell.x * 0.25), cell.y), seed);
    float mullion = stripe(abs(q.x), 0.5, 0.035, aa.x);
    float slab = stripe(f.y, 0.2, 0.018, aa.y);
    float spandrel = 1.0 - smoothstep(0.2 - aa.y, 0.2 + aa.y, f.y);
    float line = max(mullion, slab) * sharp;
    float rise = clamp(uv.y / vFacade.z, 0.0, 1.0);
    vec3 pane = base * (0.6 + 0.5 * rise) * (0.92 + 0.16 * story);
    pane *= 1.0 + sharp * ((room - 0.5) * 0.34 - 0.2 * spandrel);
    pane = mix(pane, base * 0.75 + 0.16, sharp * 0.55 * step(0.93, room) * step(0.45, f.y));
    base = mix(pane, base * 0.45 + 0.07, line * 0.75);
    glass = 1.0 - 0.75 * line;
    float lit = step(0.6, office) * step(0.22, room) * (1.0 - spandrel) * (1.0 - mullion);
    lit = mix(0.22, lit, sharp);
    lamp = night * lit * (0.3 + 0.45 * room + 0.1 * grain) *
           mix(vec3(0.72, 1.02, 1.32), vec3(1.5, 0.98, 0.46), step(0.62, story));
    return;
  }
  vec2 size = style == 13 ? vec2(0.5) : vec2(0.25, 0.31);
  float opening = style == 13 ? 1.0 : insetBox(q, size, aa);
  vec2 w = q / (2.0 * size);
  vec2 wa = aa / (2.0 * size);
  float frame = max(stripe(abs(w.x), 0.5, 0.055, wa.x), stripe(abs(w.y), 0.5, 0.035, wa.y));
  frame = max(frame, max(stripe(w.x, 0.0, 0.028, wa.x), stripe(w.y, 0.2, 0.02, wa.y))) * sharp;
  vec3 pane = style == 13 ? base : vec3(0.17, 0.21, 0.27);
  pane *= 0.55 + 0.75 * room + 0.35 * w.y;
  float blind = step(0.58, room) * smoothstep(-0.02, 0.02, w.y + 0.55 - room * 0.75);
  pane = mix(pane, vec3(0.52, 0.47, 0.41), blind * 0.6);
  pane = mix(pane, vec3(0.44, 0.38, 0.32), frame);
  base = mix(base, pane, opening * mix(0.55, 1.0, sharp));
  glass = style == 13 ? 0.45 * (1.0 - frame) : 0.0;
  lamp = night * step(0.66, room) * opening * (1.0 - frame) * (0.45 + 0.5 * roomNoise(cell + 7.0, seed)) *
         mix(vec3(1.9, 1.05, 0.42), vec3(0.95, 1.15, 1.5), step(0.93, room));
}
#endif

void main() {
  vec3 p = vPoint;
  vec3 N = normalize(vForm);
  if (!gl_FrontFacing) N = -N;

  int k = clamp(int(vSurface.x + 0.5), 0, 15);
  #ifdef FACADE
    int style = int(floor((vFacade.w + 0.5) / 256.0));
    if (style < 12) k = (style == 3 || style == 8) ? 1 : (style == 2 || style == 10) ? 2 : 3;
  #endif
  vec3 base = vTint;
  float alpha = coverage;

  #ifdef CARD
    vec4 mark = texture2D(card, vCard);
    if (mark.a < cutoff) discard;
    #ifdef CARD_TRANSPARENT
      alpha *= mark.a;
    #endif
    base *= mark.rgb;
  #endif

  // Triplanar projection along the dominant surface normal axis.
  vec3 an = abs(N);
  vec2 page = (an.y > max(an.x, an.z))
    ? vBoard.xz
    : (an.z > an.x ? vBoard.xy : vBoard.zy);

  vec3 toCamera = cameraPosition - p;
  float dist = length(toCamera);
  vec3 eye = toCamera / max(0.0001, dist);

  vec4 w = vec4(0.5);
  #ifdef SURFACES
    vec2 weaveUv = page / tileSize[k];
    // Horizontal reflective surfaces (k == 8, e.g. Dnipro water) drift gently with time.
    if (k == 8 && an.y > 0.7) {
      weaveUv += vec2(time * 0.04, -time * 0.025);
    }
    w = texture(weave, vec3(weaveUv, float(k)));
  #endif

  vec4 b = texture2D(strokeSheet, page * vec2(0.203, 0.174));
  vec4 s = texture2D(strokeSheet, page * vec2(0.051, 0.067) + 0.52);
  float wash = (b.r - 0.49) * 0.39 + (s.g - 0.49) * 0.35 + (b.g - 0.49) * 0.135;
  float chisel = b.b - 0.5;

  vec3 dx = dFdx(p);
  vec3 dy = dFdy(p);
  float height = (w.b - 0.5) * 0.006 + (b.g - 0.5) * 0.005;
  vec3 u1 = cross(dy, N);
  vec3 u2 = cross(N, dx);
  float det = dot(dx, u1);
  vec3 scratch = (dFdx(height) * u1 + dFdy(height) * u2) * sign(det) / max(0.000001, abs(det));
  float relief = (k == 8 || k == 9 || k == 11) ? 0.04 : (k == 5 ? 0.39 : 1.0);
  vec3 n = normalize(N - scratch * relief * (1.0 - smoothstep(8.0, 36.0, dist)));

  float grip = vSurface.z;
  float glow = vSurface.y;
  if (k == 15 && glow == 0.0) glow = 1.0;
  // Down to -1 is floodlit masonry, below that a sign that stays visible by day.
  if (glow < 0.0) glow = -glow * mix(glow < -1.0 ? 0.35 : 0.12, 1.0, night);

  float spec = finish[k] * (w.a * 1.58 + 0.21);
  float glass = k == 8 ? 1.0 : 0.0;

  #ifdef CARD
    if (k == 8 && glow > 0.3 && tone.w > 0.001) {
      float room = fract(dot(floor(vTint * 255.0 + 0.5), vec3(0.1031, 0.11369, 0.13787)) + glow * 7.31);
      float second = fract(room * 17.37 + 0.31);
      vec3 lamp = room < 0.6
        ? mix(vec3(1.12, 0.74, 0.42), vec3(1.1, 0.9, 0.6), second)
        : room < 0.73 ? vec3(0.9, 0.97, 1.1)
        : room < 0.83 ? vec3(0.5, 0.95, 1.06)
        : room < 0.91 ? vec3(1.14, 0.56, 0.84)
        : room < 0.95 ? vec3(0.78, 1.06, 0.56)
        : vec3(1.2, 0.52, 0.3);
      float watching = (room >= 0.73 && room < 0.83)
        ? 0.78 + 0.22 * step(0.42, fract(time * (0.7 + 2.6 * second) + room * 9.0))
        : 1.0;
      base = mix(base, gray(base) * lamp * 1.18, tone.w * 0.66);
      glow *= mix(1.0, (0.52 + 0.95 * second) * watching, tone.w);
    }
  #endif

  #ifdef FACADE
    vec3 windowLight;
    if (style < 12) facade(base, windowLight, glass, dist, wash, style);
    else landmark(base, windowLight, glass, wash, style);
    spec = mix(spec, 0.57, glass);
  #endif
  float strength = mix(1.0, 0.45, glass);
  if (k == 10) {
    // Break up broad lawns with world-locked patches sampled from the existing brush atlas.
    float patchTone = texture2D(strokeSheet, p.xz * 0.006).r - 0.5;
    base *= vec3(0.86, 0.94, 0.86) + patchTone * vec3(0.40, 0.23, 0.26);
    float value = gray(base);
    vec3 straw = value * vec3(1.26, 1.0, 0.62);
    vec3 dormant = value * vec3(0.88, 0.85, 0.81);
    base = base * (uSeason.y + uSeason.x * vec3(1.09, 1.15, 0.91))
         + mix(base, straw, 0.65) * uSeason.z + mix(base, dormant, 0.87) * uSeason.w;
  }
  float silk = k == 10 ? 0.52 : 0.0;
  base *= 1.0 + strength * ((w.r - 0.5) * 0.88 + wash * paint);
  base += strength * (w.g - 0.5) * vec3(0.135, 0.016, -0.10) * (0.38 + 0.62 * base);

  float subtle = 1.0 - smoothstep(0.35, 1.0, glow);
  float sunDot = dot(n, sun);
  float face = dot(N, sun);
  float openSky = clamp(n.y * 0.51 + 0.49, 0.0, 1.0);
  float above = smoothstep(-19.0, 7.0, p.y);
  float pen = (b.a - 0.5) * 0.11 * paint;
  float solid = smoothstep(-0.03, 0.12, face + pen);
  float peak = max(0.0, dot(eye, sun));
  float shadow = 1.0;
  if (subtle > 0.001 && night < 0.999) shadow = sunlit(p, N);
  float bright = (1.0 - night) * shadow;
  float edge = 1.0 - clamp(dot(eye, n), 0.0, 1.0);
  float rim = edge * edge;
  float facing = max(0.0, sunDot);
  float exposure = mix(facing, solid * (0.42 + 0.65 * facing), paint);
  exposure += silk * 0.78 * smoothstep(0.05, 0.5, -sunDot);
  float brightness = bright * exposure;

  // Blue skylight, warm masonry bounce, cool street fill.
  vec3 irradiance = mix(vec3(0.478, 0.343, 0.452), vec3(0.54, 0.713, 0.876), openSky);
  irradiance = mix(irradiance, vec3(0.212, 0.246, 0.505) + vec3(0.086, 0.106, 0.19) * openSky, night);
  irradiance *= mix(vec3(0.768, 0.779, 0.897), vec3(1.0), above);

  float bounced = clamp(-sunDot * 0.35 + 0.38, 0.0, 1.0);
  vec3 bounce = mix(vec3(0.046, 0.019, 0.042), vec3(0.013, 0.098, 0.158), smoothstep(-6.0, 7.0, p.y) * bounced);
  vec3 ambient = base * irradiance + bounce * (0.48 + base * 0.7);
  ambient += vec3(0.064, 0.009, 0.026) * max(0.0, n.x) * (0.52 + 0.48 * above) * (1.0 - night);

  vec3 sunColor = mix(vec3(0.902, 0.617, 0.39), vec3(0.917, 0.52, 0.221), paint);
  vec3 direct = brightness * (base + 0.067) * sunColor;

  float geometric = max(0.0, dot(N, normalize(eye + sun)));
  float radial = dot(n, normalize(eye + sun));
  float specular = pow(max(0.0, radial), mix(23.0, 90.0, glass));
  float ribbon = smoothstep(0.14, 0.37, specular + chisel * 0.29 + b.b * 0.04);
  float kiss = smoothstep(0.935, 0.995, geometric + chisel * 0.035);
  float tap = spec * mix(specular, mix(ribbon * 0.72, specular, 0.52) + kiss * 0.18, paint);

  vec3 skyglaze = vec3(0.163, 0.277, 0.431) * spec * (0.125 + openSky + 0.24 * night) * (0.38 + rim);
  float rose = pow(peak, 6.0);
  vec3 solar = vec3(1.56, 0.767, 0.34) * bright * max(solid, silk * 0.82);
  vec3 glints = solar * (1.545 * tap + rim * rim * (0.062 + spec * 0.45 + rose * 0.29));

  #if defined(CARD) && !defined(CARD_TRANSPARENT)
    if (k == 8) glints *= smoothstep(0.62, 1.0, mark.a);
  #endif

  vec3 fresnel = skyglaze * (0.64 + paint * (b.r - 0.5) * 0.98);
  vec3 lit = ambient + direct + glints + fresnel;

  float sunny = solid * bright;
  vec3 mesh = vec3(1.0, 1.0, 0.01);
  bool screens = tone.x + tone.y > 0.0;
  float printed = 0.0;
  float graze = 0.0;
  float hatching = 0.0;
  vec2 pageStep = vec2(0.0);

  if (screens) {
    printed = (tone.x + tone.y) * (1.0 - smoothstep(260.0, 520.0, dist)) * smoothstep(0.07, 0.3, abs(dot(N, eye)));
    pageStep = fwidth(page);
    vec3 turnOfForm = fwidth(N);
    float turn = turnOfForm.x + turnOfForm.y + turnOfForm.z;
    float curved = smoothstep(0.0008, 0.006, turn);
    // From afar one pixel spans metres, so rolling ground would pass as a rounded form: also test radians per metre.
    // Level ground folds a little along every triangle edge, a form that faces up has to bend more. Metal domes stay as they are.
    float fold = k == 4 || k == 5 ? 1.0 : 1.0 + 9.0 * smoothstep(0.75, 0.92, N.y);
    curved *= smoothstep(0.02, 0.06, turn / max(0.0001, (pageStep.x + pageStep.y) * fold));
    graze = curved * shadow * smoothstep(-0.12, 0.02, sunDot) * (1.0 - smoothstep(0.0, 0.6, sunDot));
    graze *= (1.0 - night) * (1.0 - 0.8 * glass) * subtle;
    float fallen = solid * (1.0 - shadow) * (1.0 - night);
    hatching = fallen * subtle * (1.0 - 0.7 * glass) * (1.0 - smoothstep(70.0, 190.0, dist));
  }

  vec3 lampPool = vec3(0.0);
  float poolRim = 0.0;
  if (lightCount > 0 && dist < 50.0) {
    lampPool = lamplight(p, n, eye, base, spec) * (0.49 + 0.69 * night) * (1.0 - smoothstep(30.0, 50.0, dist));
    if (screens) {
      float pool = gray(lampPool);
      poolRim = smoothstep(0.003, 0.02, pool) * (1.0 - smoothstep(0.04, 0.26, pool));
    }
  }

  if (printed * (tone.x * (graze + poolRim) + tone.y * hatching) > 0.004) {
    mesh = halftone(page, pageStep, dist);
  }

  if (grade.x > 0.001) {
    float shade = (1.0 - clamp(brightness * 1.7, 0.0, 1.0)) * (1.0 - night) * grade.x * strength;
    vec3 cool = mix(vec3(0.50, 0.30, 0.80), vec3(0.34, 0.34, 0.88), openSky * openSky);
    cool = mix(cool, vec3(0.72, 0.24, 0.62), 0.4 * bounced * (1.0 - above));
    float body = gray(lit);
    lit = mix(lit, cool * body * 2.05 + lit * 0.22, 0.50 * shade) + cool * 0.045 * shade * (1.0 - 0.6 * glass);
    float canyonShade = clamp((night - mist.y) * 5.0, 0.0, 1.0) * shade;
    lit += mix(vec3(0.05, 0.035, 0.09), vec3(0.18, 0.15, 0.29), openSky * openSky) * canyonShade * (1.0 - 0.7 * glass);
    vec3 peach = vec3(1.22, 0.80, 0.56) * gray(lit);
    lit = mix(lit, peach, 0.24 * clamp(brightness, 0.0, 1.0) * grade.x * strength * (1.0 - 0.6 * glass));
  }

  if (grade.y > 0.001) {
    float ember = sunny * 4.0 * shadow * (1.0 - shadow) * smoothstep(0.02, 0.2, face);
    lit += grade.y * ember * (base * 0.55 + 0.2) * vec3(1.35, 0.22, 0.06);
  }

  if (glass > 0.5 && grade.z > 0.001 && glow < 0.3) {
    vec3 ray = reflect(-eye, N);
    ray.xy += (w.rg - 0.5) * 0.07;
    if (an.y > 0.7) {
      // Gentle animated ripples on horizontal water surfaces.
      ray.xz += vec2(sin(p.x * 0.35 + time * 1.4), cos(p.z * 0.35 - time * 1.1)) * 0.035;
    }
    vec2 az = ray.xz * inversesqrt(dot(ray.xz, ray.xz) + 0.0001);
    float west = dot(az, normalize(sun.xz)) * 0.5 + 0.5;
    west *= west;
    vec3 low = mix(
      mix(vec3(0.46, 0.47, 0.90), vec3(1.42, 0.60, 0.34), west),
      vec3(0.15, 0.19, 0.46) + vec3(0.34, 0.10, 0.05) * west,
      night
    );
    vec3 high = mix(vec3(0.20, 0.24, 0.58), vec3(0.05, 0.07, 0.21), night);
    float steps = floor(atan(ray.x, ray.z) * 7.0 + floor(p.y * 0.035) * 1.7);
    float skyline = -0.1 + 0.2 * fract(sin(steps * 12.9898) * 43758.5453);
    vec3 mirror = mix(low, high, smoothstep(0.02, 0.62, ray.y));
    float blocks = 1.0 - smoothstep(skyline - 0.012, skyline + 0.012, ray.y);
    mirror = mix(mirror, mix(vec3(0.14, 0.11, 0.34), vec3(0.035, 0.045, 0.12), night) + 0.3 * bounce, blocks * 0.8);
    float bars = sin((page.x + 0.55 * page.y) * 0.21 + dot(eye.xz, vec2(N.z, -N.x)) * 5.0 + eye.y * 3.0);
    mirror += (0.5 * low + 0.1) * (0.22 * smoothstep(0.72, 0.8, bars) + 0.12 * smoothstep(-0.96, -0.9, -bars) * step(bars, -0.9));
    float glance = 1.0 - clamp(dot(eye, N), 0.0, 1.0);
    float amount = grade.z * (0.5 + 0.4 * glance * glance) * mix(1.0, 0.55, smoothstep(160.0, 520.0, dist));
    lit = mix(lit, mirror * (0.74 + 0.52 * w.a), amount) + glints * 0.35 * amount;
  }

  if (tone.x > 0.001 && mesh.z < 0.5) {
    float r = 0.5 * sqrt(graze) * (1.0 - smoothstep(0.22, 0.5, mesh.z));
    float ink = tone.x * printed * (1.0 - smoothstep(r - mesh.z, r + mesh.z, mesh.x)) * smoothstep(0.01, 0.08, graze);
    lit *= mix(vec3(1.0), vec3(0.66, 0.46, 0.62), 0.6 * ink);
  }

  if (tone.y > 0.001 && mesh.z < 0.5) {
    float weight = hatching;
    float r = (0.04 + 0.1 * weight) * (1.0 - smoothstep(0.2, 0.5, mesh.z));
    float ink = tone.y * printed * (1.0 - smoothstep(r - mesh.z, r + mesh.z, mesh.y)) * smoothstep(0.02, 0.2, weight);
    lit *= mix(vec3(1.0), vec3(0.56, 0.5, 0.84), 0.3 * ink);
  }

  if (tone.x > 0.001 && mesh.z < 0.5 && poolRim > 0.01) {
    float r = 0.52 * sqrt(poolRim) * (1.0 - smoothstep(0.22, 0.5, mesh.z));
    lampPool *= 1.0 - 0.8 * tone.x * printed * (1.0 - smoothstep(r - mesh.z, r + mesh.z, mesh.x));
  }

  lit += lampPool;
  vec3 raw = base * (vec3(0.52, 0.51, 0.53) * (0.6 + 0.64 * openSky) + bright * facing * vec3(0.85, 0.76, 0.65)) + 0.012 + glints * 0.57;
  lit = mix(raw, lit, paint);
  lit *= grip;
  lit = mix(lit, base * max(1.0, glow), clamp(glow, 0.0, 1.0));

  #ifdef FACADE
    lit += windowLight;
  #endif
  vec3 rooftops = air(max(lit, vec3(0.002)), p);
  float neighborhood = paint * smoothstep(112.0, 313.0, cameraPosition.y) * smoothstep(286.0, 732.0, dist);
  vec3 result = rooftops;
  if (neighborhood > 0.0) {
    float shadeLift = 1.0 - smoothstep(86.0, 206.0, p.y);
    float blueShift = neighborhood * shadeLift * smoothstep(-292.0, -138.0, p.z);
    float warmth = smoothstep(0.26, 0.79, 0.38 + (vTint.r - vTint.b) * 1.41 + dot(n, sun) * 0.28);
    vec3 burnt = mix(vec3(0.062, 0.039, 0.082), vec3(0.321, 0.066, 0.024), warmth);
    vec3 farTone = rooftops * mix(vec3(0.82, 0.645, 0.71), vec3(0.79, 0.574, 0.664), warmth);
    farTone += burnt * (1.0 - night) * (0.06 + 0.29 * max(0.0, n.y) + 0.27 * warmth);
    result = mix(rooftops, farTone, 0.15 * blueShift * (1.0 - night));
    float story = smoothstep(54.0, 161.0, p.y);
    float rake = smoothstep(0.216, 0.927, dot(n, sun));
    result += neighborhood * (1.0 - night) * rake * story * vec3(0.125, 0.027, 0.014);
    result += neighborhood * night * vec3(0.003, 0.004, 0.014);
  }

  gl_FragColor = vec4(result, alpha);
}
