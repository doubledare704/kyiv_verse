attribute vec3 aPoolColor;
varying vec2 vUv;
varying vec3 vColor;
void main() {
  vUv = uv * 2.0 - 1.0;
  vec4 wp = modelMatrix * instanceMatrix * vec4(position, 1.0);
  // Close surfaces receive direct light in wash.frag. Keep flat decals away from the camera on slopes.
  float reach = length(cameraPosition - (modelMatrix * instanceMatrix)[3].xyz);
  vColor = aPoolColor * smoothstep(10.0, 27.0, reach) * (1.0 - smoothstep(145.0, 180.0, reach));
  gl_Position = projectionMatrix * viewMatrix * wp;
}
