// Soft art-direction zones in world metres. Fixture type still sets the base temperature.
function influence(dx: number, dz: number, radius: number): number {
  const t = Math.max(0, 1 - (dx * dx + dz * dz) / (radius * radius));
  return t * t * (3 - 2 * t);
}

export function lampWarmth(x: number, z: number, fixture: number): number {
  const historic = Math.max(
    influence(x + 190, z + 160, 1450),
    influence(x + 520, z + 2140, 1600),
  );
  const forest = influence(x + 1100, z - 6400, 2700);
  const waterfront = influence(x + 200, z + 5800, 2400);
  const east = Math.min(1, Math.max(0, (x - 3200) / 2100));
  const warm = historic * 0.58 + forest * 0.22;
  const cool = waterfront * 0.44 + east * 0.56;
  return fixture + (1 - fixture) * warm - fixture * cool;
}
