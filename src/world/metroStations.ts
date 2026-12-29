export type MetroLineId = 'red' | 'blue' | 'green';

export interface MetroLineMeta {
  readonly id: MetroLineId;
  readonly code: 'M1' | 'M2' | 'M3';
  readonly nameUk: string;
  readonly color: string;
  readonly colorHex: number;
}

export interface MetroStation {
  readonly id: string;
  readonly nameUk: string;
  readonly line: MetroLineId;
  readonly x: number;
  readonly z: number;
  readonly secondaryEntrance?: { readonly x: number; readonly z: number };
}

export interface NearestMetroResult {
  readonly station: MetroStation;
  readonly distance: number;
}

export const METRO_LINES: readonly MetroLineMeta[] = [
  {
    id: 'red',
    code: 'M1',
    nameUk: 'Святошинсько-Броварська',
    color: '#e53935',
    colorHex: 0xe53935,
  },
  {
    id: 'blue',
    code: 'M2',
    nameUk: 'Оболонсько-Теремківська',
    color: '#1e88e5',
    colorHex: 0x1e88e5,
  },
  {
    id: 'green',
    code: 'M3',
    nameUk: 'Сирецько-Печерська',
    color: '#43a047',
    colorHex: 0x43a047,
  },
];

export const METRO_LINE_BY_ID: Readonly<Record<MetroLineId, MetroLineMeta>> = {
  red: METRO_LINES[0]!,
  blue: METRO_LINES[1]!,
  green: METRO_LINES[2]!,
};

/**
 * All 52 real Kyiv Metro stations projected into Kyiv Verse world coordinates
 * (`+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273`, `z = -north`).
 */
export const METRO_STATIONS: readonly MetroStation[] = [
  // M1 Red — 18 stations
  { id: 'akademmistechko', nameUk: 'Академмістечко', line: 'red', x: -12053.4, z: -2218.0 },
  { id: 'zhytomyrska', nameUk: 'Житомирська', line: 'red', x: -11318.5, z: -1247.8 },
  { id: 'sviatoshyn', nameUk: 'Святошин', line: 'red', x: -9496.7, z: -1433.5 },
  { id: 'nyvky', nameUk: 'Нивки', line: 'red', x: -8554.0, z: -1520.9 },
  { id: 'beresteiska', nameUk: 'Берестейська', line: 'red', x: -7462.5, z: -1563.8 },
  { id: 'shuliavska', nameUk: 'Шулявська', line: 'red', x: -5634.6, z: -1082.8 },
  { id: 'politekhnichnyi_instytut', nameUk: 'Політехнічний інститут', line: 'red', x: -4153.6, z: -647.3 },
  { id: 'vokzalna', nameUk: 'Вокзальна', line: 'red', x: -2601.8, z: 355.5 },
  { id: 'universytet', nameUk: 'Університет', line: 'red', x: -1346.9, z: 100.0 },
  { id: 'teatralna', nameUk: 'Театральна', line: 'red', x: -496.2, z: -0.1 },
  { id: 'khreshchatyk', nameUk: 'Хрещатик', line: 'red', x: -163.0, z: -244.9 },
  { id: 'arsenalna', nameUk: 'Арсенальна', line: 'red', x: 1439.1, z: 88.8 },
  { id: 'dnipro', nameUk: 'Дніпро', line: 'red', x: 2438.9, z: 444.7 },
  { id: 'hidropark', nameUk: 'Гідропарк', line: 'red', x: 3700.4, z: -90.4 },
  { id: 'livoberezhna', nameUk: 'Лівобережна', line: 'red', x: 5195.5, z: -770.7 },
  { id: 'darnytsia', nameUk: 'Дарниця', line: 'red', x: 6229.9, z: -1194.8 },
  { id: 'chernihivska', nameUk: 'Чернігівська', line: 'red', x: 7476.6, z: -1686.3 },
  { id: 'lisova', nameUk: 'Лісова', line: 'red', x: 8489.2, z: -2166.5 },

  // M2 Blue — 18 stations
  { id: 'heroiv_dnipra', nameUk: 'Героїв Дніпра', line: 'blue', x: -1868.4, z: -8638.8 },
  { id: 'minska', nameUk: 'Мінська', line: 'blue', x: -1868.8, z: -7481.0 },
  { id: 'obolon', nameUk: 'Оболонь', line: 'blue', x: -1904.6, z: -6289.9 },
  { id: 'pochaina', nameUk: 'Почайна', line: 'blue', x: -1919.4, z: -4609.0 },
  { id: 'tarasa_shevchenka', nameUk: 'Тараса Шевченка', line: 'blue', x: -1388.6, z: -3117.2 },
  { id: 'kontraktova_ploshcha', nameUk: 'Контрактова площа', line: 'blue', x: -602.3, z: -2237.6 },
  { id: 'poshtova_ploshcha', nameUk: 'Поштова площа', line: 'blue', x: 0.0, z: -1558.5 },
  { id: 'maidan_nezalezhnosti', nameUk: 'Майдан Незалежності', line: 'blue', x: -35.4, z: -567.8 },
  { id: 'ploshcha_ukrainskykh_heroiv', nameUk: 'Площа Українських Героїв', line: 'blue', x: -595.5, z: 589.9 },
  { id: 'olimpiiska', nameUk: 'Олімпійська', line: 'blue', x: -609.8, z: 1424.8 },
  { id: 'palats_ukraina', nameUk: 'Палац «Україна»', line: 'blue', x: -312.1, z: 2705.0 },
  { id: 'lybidska', nameUk: 'Либідська', line: 'blue', x: -14.2, z: 3606.7 },
  { id: 'demiivska', nameUk: 'Деміївська', line: 'blue', x: -581.8, z: 4475.0 },
  { id: 'holosiivska', nameUk: 'Голосіївська', line: 'blue', x: -1185.0, z: 5276.4 },
  { id: 'vasylkivska', nameUk: 'Васильківська', line: 'blue', x: -2611.6, z: 5765.7 },
  { id: 'vystavkovyi_tsentr', nameUk: 'Виставковий центр', line: 'blue', x: -3371.7, z: 7000.9 },
  { id: 'ipodrom', nameUk: 'Іподром', line: 'blue', x: -4011.1, z: 7668.4 },
  { id: 'teremky', nameUk: 'Теремки', line: 'blue', x: -5020.2, z: 8691.6 },

  // M3 Green — 16 stations
  { id: 'syrets', nameUk: 'Сирець', line: 'green', x: -6659.2, z: -3510.8 },
  { id: 'dorohozhychi', nameUk: 'Дорогожичі', line: 'green', x: -5356.0, z: -3197.6 },
  { id: 'lukianivska', nameUk: 'Лук’янівська', line: 'green', x: -3054.2, z: -1915.6 },
  { id: 'zoloti_vorota', nameUk: 'Золоті ворота', line: 'green', x: -813.5, z: -390.9,
    secondaryEntrance: { x: -782.15, z: -341.51 } },
  { id: 'palats_sportu', nameUk: 'Палац спорту', line: 'green', x: -283.6, z: 734.7 },
  { id: 'klovska', nameUk: 'Кловська', line: 'green', x: 468.0, z: 890.5 },
  { id: 'pecherska', nameUk: 'Печерська', line: 'green', x: 971.6, z: 1948.0 },
  { id: 'zvirynetska', nameUk: 'Звіринецька', line: 'green', x: 1390.3, z: 2994.3 },
  { id: 'vydubychi', nameUk: 'Видубичі', line: 'green', x: 2540.2, z: 4775.0 },
  { id: 'slavutych', nameUk: 'Славутич', line: 'green', x: 5620.6, z: 5663.1 },
  { id: 'osokorky', nameUk: 'Осокорки', line: 'green', x: 6464.9, z: 5506.3 },
  { id: 'pozniaky', nameUk: 'Позняки', line: 'green', x: 7770.2, z: 5237.4 },
  { id: 'kharkivska', nameUk: 'Харківська', line: 'green', x: 9039.9, z: 4912.5 },
  { id: 'vyrlytsia', nameUk: 'Вирлиця', line: 'green', x: 10046.9, z: 4632.4 },
  { id: 'boryspilska', nameUk: 'Бориспільська', line: 'green', x: 11253.1, z: 4630.0 },
  { id: 'chervonyi_khutir', nameUk: 'Червоний хутір', line: 'green', x: 12046.4, z: 4016.0 },
];

export const METRO_STATIONS_BY_LINE: Readonly<Record<MetroLineId, readonly MetroStation[]>> = {
  red: METRO_STATIONS.filter((s) => s.line === 'red'),
  blue: METRO_STATIONS.filter((s) => s.line === 'blue'),
  green: METRO_STATIONS.filter((s) => s.line === 'green'),
};

export const METRO_DEFAULT_STATION_ID = 'zoloti_vorota';

export function findNearestMetroStation(
  x: number,
  z: number,
  maxDistance = 24,
): NearestMetroResult | null {
  let bestStation: MetroStation | null = null;
  let bestDistSq = maxDistance * maxDistance;
  for (let i = 0; i < METRO_STATIONS.length; i++) {
    const s = METRO_STATIONS[i]!;
    const dx = s.x - x;
    const dz = s.z - z;
    let d2 = dx * dx + dz * dz;
    if (s.secondaryEntrance) {
      const ex = s.secondaryEntrance.x - x;
      const ez = s.secondaryEntrance.z - z;
      d2 = Math.min(d2, ex * ex + ez * ez);
    }
    if (d2 <= bestDistSq) {
      bestDistSq = d2;
      bestStation = s;
    }
  }
  if (!bestStation) return null;
  return { station: bestStation, distance: Math.sqrt(bestDistSq) };
}
