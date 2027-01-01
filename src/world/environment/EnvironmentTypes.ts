export type Season = 'spring' | 'summer' | 'autumn' | 'winter';

export type EnvironmentQuality = 'low' | 'medium' | 'high' | 'ultra';

export interface QualityPresetConfig {
  readonly id: EnvironmentQuality;
  readonly treeLod0Dist: number;
  readonly treeLod1Dist: number;
  readonly treeLod2Dist: number;
  readonly treeLod3Dist: number;
  readonly maxTreeDist: number;
  readonly groundVegDist: number;
  readonly groundDensity: number;
  readonly clusterMaxDist: number;
  readonly windDetail: number;
  readonly propDensity: number;
  readonly propDistScale: number;
  readonly vehicleLod0Dist: number;
  readonly vehicleMaxDist: number;
  readonly vehicleDensity: number;
  readonly trafficMaxVehicles: number;
  readonly trafficMaxDist: number;
  readonly transitMaxVehicles: number;
  readonly pedestrianMaxCount: number;
  readonly pedestrianMaxDist: number;
}

export const ENVIRONMENT_QUALITY_PRESETS: Readonly<Record<EnvironmentQuality, QualityPresetConfig>> = {
  low: {
    id: 'low',
    treeLod0Dist: 100,
    treeLod1Dist: 200,
    treeLod2Dist: 360,
    treeLod3Dist: 650,
    maxTreeDist: 950,
    groundVegDist: 80,
    groundDensity: 0.35,
    clusterMaxDist: 1400,
    windDetail: 0.5,
    propDensity: 0.5,
    propDistScale: 0.65,
    vehicleLod0Dist: 35,
    vehicleMaxDist: 260,
    vehicleDensity: 0.45,
    trafficMaxVehicles: 45,
    trafficMaxDist: 360,
    transitMaxVehicles: 30,
    pedestrianMaxCount: 80,
    pedestrianMaxDist: 180,
  },
  medium: {
    id: 'medium',
    treeLod0Dist: 150,
    treeLod1Dist: 280,
    treeLod2Dist: 460,
    treeLod3Dist: 850,
    maxTreeDist: 1250,
    groundVegDist: 125,
    groundDensity: 0.65,
    clusterMaxDist: 1700,
    windDetail: 0.85,
    propDensity: 0.8,
    propDistScale: 0.85,
    vehicleLod0Dist: 55,
    vehicleMaxDist: 360,
    vehicleDensity: 0.75,
    trafficMaxVehicles: 75,
    trafficMaxDist: 460,
    transitMaxVehicles: 50,
    pedestrianMaxCount: 150,
    pedestrianMaxDist: 240,
  },
  high: {
    id: 'high',
    treeLod0Dist: 200,
    treeLod1Dist: 360,
    treeLod2Dist: 560,
    treeLod3Dist: 960,
    maxTreeDist: 1500,
    groundVegDist: 175,
    groundDensity: 1.0,
    clusterMaxDist: 2100,
    windDetail: 1.0,
    propDensity: 1.0,
    propDistScale: 1.0,
    vehicleLod0Dist: 70,
    vehicleMaxDist: 460,
    vehicleDensity: 1.0,
    trafficMaxVehicles: 110,
    trafficMaxDist: 560,
    transitMaxVehicles: 70,
    pedestrianMaxCount: 220,
    pedestrianMaxDist: 300,
  },
  ultra: {
    id: 'ultra',
    treeLod0Dist: 240,
    treeLod1Dist: 420,
    treeLod2Dist: 660,
    treeLod3Dist: 1150,
    maxTreeDist: 1800,
    groundVegDist: 220,
    groundDensity: 1.0,
    clusterMaxDist: 2600,
    windDetail: 1.0,
    propDensity: 1.0,
    propDistScale: 1.25,
    vehicleLod0Dist: 100,
    vehicleMaxDist: 600,
    vehicleDensity: 1.0,
    trafficMaxVehicles: 130,
    trafficMaxDist: 680,
    transitMaxVehicles: 80,
    pedestrianMaxCount: 300,
    pedestrianMaxDist: 360,
  },
};

export interface VegetationLodEntry {
  readonly url: string;
  readonly triangles: number;
}

export interface VegetationVariantEntry {
  readonly lod0: VegetationLodEntry;
  readonly lod1: VegetationLodEntry;
  readonly lod2: VegetationLodEntry;
  readonly lod3: VegetationLodEntry;
}

export interface VegetationSpeciesEntry {
  readonly index: number;
  readonly id: string;
  readonly uk: string;
  readonly evergreen: boolean;
  readonly baseHeight: number;
  readonly crownRadius: number;
  readonly trunkRadius: number;
  readonly variants: readonly VegetationVariantEntry[];
}

export interface VegetationGroundEntry {
  readonly index: number;
  readonly id: string;
  readonly kind: string;
  readonly hideInWinter: boolean;
  readonly url: string;
  readonly triangles: number;
}

export interface VegetationCatalog {
  readonly version: number;
  readonly species: readonly VegetationSpeciesEntry[];
  readonly ground: readonly VegetationGroundEntry[];
}

export interface EnvironmentTileEntry {
  readonly id: string;
  readonly minX: number;
  readonly minZ: number;
  readonly maxX: number;
  readonly maxZ: number;
  readonly url: string;
  readonly bytes: number;
  readonly treeCount: number;
  readonly groundCount: number;
  readonly clusterCount: number;
}

export interface EnvironmentManifest {
  readonly version: number;
  readonly tileSize: number;
  readonly cellGrid: number;
  readonly cellSize: number;
  readonly totalTrees: number;
  readonly totalGround: number;
  readonly totalClusters: number;
  readonly totalBytes: number;
  readonly speciesCounts: Readonly<Record<string, number>>;
  readonly tiles: readonly EnvironmentTileEntry[];
}

export interface VegetationCellSlice {
  readonly cellIndex: number;
  readonly cx: number;
  readonly cz: number;
  readonly centerX: number;
  readonly centerZ: number;
  readonly treeOffset: number;
  readonly treeCount: number;
  readonly groundOffset: number;
  readonly groundCount: number;
  readonly clusterOffset: number;
  readonly clusterCount: number;
}

/**
 * Compact Structure-of-Arrays representation parsed directly from `veg_<tileId>.bin`
 * for zero-allocation iteration in `VegetationRenderer` and `EnvironmentColliders`.
 */
export interface ParsedVegetationTile {
  readonly id: string;
  readonly originX: number;
  readonly originZ: number;
  readonly cellGrid: number;
  readonly cells: readonly VegetationCellSlice[];
  readonly treeCount: number;
  readonly treePos: Float32Array;       // length = treeCount * 3 (x, y, z)
  readonly treeYaw: Float32Array;       // radians
  readonly treeScale: Float32Array;     // uniform scale
  readonly treeSpecies: Uint8Array;     // 0..9
  readonly treeVariant: Uint8Array;     // 0..4
  readonly treeColorVar: Uint8Array;    // 0..255
  readonly treeWindPhase: Uint8Array;   // 0..255

  readonly groundCount: number;
  readonly groundPos: Float32Array;     // length = groundCount * 3
  readonly groundKind: Uint8Array;      // index into catalog.ground
  readonly groundYaw: Float32Array;     // radians
  readonly groundScale: Float32Array;   // uniform scale
  readonly groundColorVar: Uint8Array;  // 0..255

  readonly clusterCount: number;
  readonly clusterPos: Float32Array;    // length = clusterCount * 3
  readonly clusterRadius: Float32Array; // metres
  readonly clusterHeight: Float32Array; // metres
  readonly clusterType: Uint8Array;     // 0=deciduous, 1=conifer, 2=mixed, 3=willow
  readonly clusterColorVar: Uint8Array; // 0..255
}

export const KVEG_MAGIC = 0x4745564b; // "KVEG" little-endian
export const KVEG_VERSION = 1;
export const KPRP_MAGIC = 0x5052504b; // "KPRP" little-endian
export const KPRP_VERSION = 1;
export const KPRK_MAGIC = 0x4b52504b; // "KPRK" little-endian
export const KPRK_VERSION = 1;
export const KRGD_MAGIC = 0x4447524b; // "KRGD" little-endian
export const KRGD_VERSION = 1;
export const KTRN_MAGIC = 0x4e52544b; // "KTRN" little-endian
export const KTRN_VERSION = 1;
export const SEASON_ORDER: readonly Season[] = ['spring', 'summer', 'autumn', 'winter'];
export const QUALITY_ORDER: readonly EnvironmentQuality[] = ['low', 'medium', 'high', 'ultra'];

export interface PropCatalogEntry {
  readonly index: number;
  readonly id: string;
  readonly category: 'lighting' | 'traffic' | 'transit' | 'urban';
  readonly url: string;
  readonly triangles: number;
  readonly cullDist: number;
  readonly isLamp: boolean;
  readonly lightHeight: number;
  readonly lightWarmth: number;
  readonly colliderRadius: number;
  readonly colliderHeight: number;
}

export interface PropCatalog {
  readonly version: number;
  readonly props: readonly PropCatalogEntry[];
}

export interface PropTileEntry {
  readonly id: string;
  readonly minX: number;
  readonly minZ: number;
  readonly maxX: number;
  readonly maxZ: number;
  readonly url: string;
  readonly bytes: number;
  readonly propCount: number;
  readonly lampCount: number;
}

export interface PropManifest {
  readonly version: number;
  readonly tileSize: number;
  readonly cellGrid: number;
  readonly cellSize: number;
  readonly totalProps: number;
  readonly totalLamps: number;
  readonly totalBytes: number;
  readonly kindCounts: Readonly<Record<string, number>>;
  readonly tiles: readonly PropTileEntry[];
}

export interface PropCellSlice {
  readonly cellIndex: number;
  readonly centerX: number;
  readonly centerZ: number;
  readonly propOffset: number;
  readonly propCount: number;
}

export interface ParsedPropTile {
  readonly id: string;
  readonly originX: number;
  readonly originZ: number;
  readonly cellGrid: number;
  readonly cells: readonly PropCellSlice[];
  readonly propCount: number;
  readonly lampCount: number;
  readonly propPos: Float32Array;
  readonly propKind: Uint8Array;
  readonly propYaw: Float32Array;
  readonly propScale: Float32Array;
  readonly propColorVar: Uint8Array;
}

export interface VehicleLodEntry {
  readonly url: string;
  readonly triangles: number;
}

export interface VehicleCatalogEntry {
  readonly index: number;
  readonly id: string;
  readonly category: 'passenger' | 'taxi' | 'commercial';
  readonly length: number;
  readonly width: number;
  readonly height: number;
  readonly weight: number;
  readonly isTaxi: boolean;
  readonly wheelRadius: number;
  /** Axles sit at ∓halfWheelbase on local Z. */
  readonly halfWheelbase: number;
  readonly lod0: VehicleLodEntry;
  readonly lod1: VehicleLodEntry;
}

export interface VehicleCatalog {
  readonly version: number;
  readonly vehicles: readonly VehicleCatalogEntry[];
}

export interface ParkedTileEntry {
  readonly id: string;
  readonly minX: number;
  readonly minZ: number;
  readonly maxX: number;
  readonly maxZ: number;
  readonly url: string;
  readonly bytes: number;
  readonly vehicleCount: number;
  readonly lotCount: number;
  readonly curbCount: number;
}

export interface ParkedManifest {
  readonly version: number;
  readonly tileSize: number;
  readonly cellGrid: number;
  readonly cellSize: number;
  readonly totalVehicles: number;
  readonly totalLotVehicles: number;
  readonly totalCurbVehicles: number;
  readonly totalBytes: number;
  readonly kindCounts: Readonly<Record<string, number>>;
  readonly tiles: readonly ParkedTileEntry[];
}

export interface ParkedCellSlice {
  readonly cellIndex: number;
  readonly centerX: number;
  readonly centerZ: number;
  readonly offset: number;
  readonly count: number;
}

export interface ParsedParkedTile {
  readonly id: string;
  readonly originX: number;
  readonly originZ: number;
  readonly cellGrid: number;
  readonly cells: readonly ParkedCellSlice[];
  readonly vehicleCount: number;
  readonly lotCount: number;
  readonly curbCount: number;
  readonly pos: Float32Array;      // length = vehicleCount * 3 (x, y, z)
  readonly yaw: Float32Array;      // radians
  readonly pitch: Float32Array;    // radians
  readonly roll: Float32Array;     // radians
  readonly kind: Uint8Array;       // 0..9
  readonly colorIdx: Uint8Array;   // 0..15
  readonly flags: Uint8Array;      // bit 0 = subtle night marker
}

export interface TransitCatalogEntry {
  readonly index: number;
  readonly id: string;
  readonly mode: 'bus' | 'trolleybus' | 'marshrutka' | 'tram';
  readonly length: number;
  readonly width: number;
  readonly height: number;
  readonly cruiseMs: number;
  readonly lod0: VehicleLodEntry;
  readonly lod1: VehicleLodEntry;
}

export interface TransitCatalog {
  readonly version: number;
  readonly transit: readonly TransitCatalogEntry[];
}
