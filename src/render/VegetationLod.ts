import type { BufferGeometry } from 'three';
import type { QualityPresetConfig } from '../world/environment/EnvironmentTypes.ts';

export const VARIANT_COUNTS = [5, 3, 2, 1] as const;

export function chooseTreeLod(
  distanceSq: number, previous: number, seed: number, preset: QualityPresetConfig,
): number {
  // Stagger neighboring trees and retain the last mesh in a narrow band on either side.
  const bias = 0.92 + seed * (0.16 / 255);
  const d = distanceSq * bias;
  const band = previous === 255 ? 1 : 1.08;
  if (d < preset.treeLod0Dist ** 2 * (previous === 0 ? band : 1 / band)) return 0;
  if (d < preset.treeLod1Dist ** 2 * (previous <= 1 ? band : 1 / band)) return 1;
  if (d < preset.treeLod2Dist ** 2 * (previous <= 2 ? band : 1 / band)) return 2;
  return 3;
}

// The collapsed pools reuse mature meshes for young trees. Fit them to the
// original variant's crown span and height above the trunk base.
export function treeFits(variants: ReadonlyArray<readonly BufferGeometry[]>) {
  const dimensions = variants.map(lods => lods.map(geometry => {
    geometry.computeBoundingBox();
    const { min, max } = geometry.boundingBox!;
    return { span: Math.max(0.01, max.x - min.x, max.z - min.z), height: Math.max(0.01, max.y) };
  }));
  return dimensions.map((variant, index) => VARIANT_COUNTS.map((count, lod) => {
    const source = variant[0]!;
    const mesh = dimensions[index % count]![lod]!;
    return { variant: index % count, width: source.span / mesh.span, height: source.height / mesh.height };
  }));
}

export function includeGround(index: number, seed: number, density: number): boolean {
  // Do not sample every nth entry: adjacent records can alternate plant kinds.
  return density >= 1 || ((Math.imul(index, 1597334677) ^ (seed << 24)) >>> 0) < density * 4294967296;
}
