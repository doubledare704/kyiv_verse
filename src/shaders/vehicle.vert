attribute vec2 _veh;       // x = partMask [0=body,1=glass,2=trim/tire,3=headlight,4=taillight,5=taxi/amber], y = aoShade
attribute vec4 aInstMeta;  // rgb = sRGB instance paint color, a = night marker glow [0..1]

#ifdef MOVING_CAR
  attribute vec4 aMotion; // roll angle, wheel radius, half wheelbase, flashing side
  varying float vIndicator;
#endif
#ifdef TRANSIT
  attribute vec2 aPanel;
  attribute vec3 aLeftContact, aRightContact;
  varying vec2 vPanel;
  varying vec3 vLocal;
#endif
varying vec3 vPoint, vForm, vTint;
varying vec2 vVeh;
varying vec4 vMeta;

void main() {
  mat4 m = modelMatrix;
  #ifdef USE_INSTANCING
    m *= instanceMatrix;
  #endif

  vec3 pos = position;
  vec3 n = normal;
  #ifdef MOVING_CAR
    float axle = pos.z < 0.0 ? -aMotion.z : aMotion.z;
    vec2 pivot = vec2(aMotion.y, axle);
    vec2 offset = pos.yz - pivot;
    if (abs(_veh.x - 2.0) < 0.1 && abs(pos.x) > 0.55 &&
        (abs(_veh.y - 0.72) < 0.01 || abs(_veh.y - 0.94) < 0.01) &&
        length(offset) < aMotion.y + 0.01) {
      float c = cos(aMotion.x), s = sin(aMotion.x);
      mat2 roll = mat2(c, -s, s, c);
      pos.yz = pivot + roll * offset;
      n.yz = roll * n.yz;
    }
    vIndicator = pos.x * aMotion.w;
    // Distinguish corner lights from the taxi roof sign sharing part 5.
    if (_veh.x > 4.5 && pos.y < 1.4 && aMotion.w * pos.x <= 0.0) vIndicator = -2.0;
  #endif
  #ifdef TRANSIT
    vPanel = aPanel;
    vLocal = position;
    // Local +Z points aft. Rotate rigid sections at the GLB bellows.
    bool bus = aInstMeta.g == 1.0;
    if (bus || (aInstMeta.g == 5.0 && abs(pos.z) > 4.1)) {
      float hinge = bus ? 1.95 : sign(pos.z) * 4.1;
      vec3 back = pos.z < hinge ? aLeftContact : aRightContact;
      vec3 right = normalize(vec3(back.z, 0.0, -back.x));
      m[3].xyz += (m[2].xyz - back) * hinge;
      m[0].xyz = right;
      m[1].xyz = cross(back, right);
      m[2].xyz = back;
    }
  #endif
  vec4 worldPos = m * vec4(pos, 1.0);
  #ifdef TRANSIT
    // Only the upper rings of the trolley poles move. Retain their cross section.
    if (aInstMeta.g == 2.0 && position.y > 5.0) {
      vec3 tip = position.x < 0.0 ? aLeftContact : aRightContact;
      vec3 rest = vec3(sign(position.x) * 0.32, 5.17, 4.4);
      worldPos.xyz = tip + mat3(m) * (position - rest);
    }
  #endif
  mat3 basis = mat3(m);
  vec3 colSq = max(
    vec3(0.0000001),
    vec3(
      dot(basis[0], basis[0]),
      dot(basis[1], basis[1]),
      dot(basis[2], basis[2])
    )
  );

  vPoint = worldPos.xyz;
  vForm = normalize(basis * (n / colSq));
  // Convert Blender linear vertex color to approximate sRGB to match wash.frag palette math.
  vTint = pow(max(color.rgb, vec3(0.0)), vec3(1.0 / 2.2));
  vVeh = _veh;
  #ifdef TRANSIT
    if (aInstMeta.g >= 4.0 && aInstMeta.b < 0.0 && abs(_veh.x - 3.5) < 0.6) vVeh.x = 7.0 - _veh.x;
  #endif
  vMeta = aInstMeta;

  gl_Position = projectionMatrix * viewMatrix * worldPos;
}
