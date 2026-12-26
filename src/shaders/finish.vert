varying vec2 point;

void main() {
  point = uv;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}
