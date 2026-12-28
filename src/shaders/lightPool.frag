uniform float night;
varying vec2 vUv;
varying vec3 vColor;
void main() {
  float d = dot(vUv, vUv);
  float falloff = exp(-d * 3.8) * (1.0 - smoothstep(0.65, 1.0, d));
  float alpha = falloff * night * 0.35;
  if (alpha < 0.004) discard;
  gl_FragColor = vec4(vColor * alpha, 1.0);
}
