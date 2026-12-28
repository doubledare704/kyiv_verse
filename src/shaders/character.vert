varying vec2 vUv;
varying vec3 vWorldPos;
varying vec3 vWorldNormal;

#include <common>
#include <skinning_pars_vertex>

void main() {
  vUv = uv;

  #include <beginnormal_vertex>
  #include <skinbase_vertex>
  #include <skinnormal_vertex>

  #include <begin_vertex>
  #include <skinning_vertex>

  vec4 worldPosition = modelMatrix * vec4(transformed, 1.0);
  vWorldPos = worldPosition.xyz;
  vWorldNormal = normalize(mat3(modelMatrix) * objectNormal);

  gl_Position = projectionMatrix * viewMatrix * worldPosition;
}
