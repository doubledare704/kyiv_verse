"""Chunks of the Velyka Vasylkivska / Palats Ukraina corridor.

Houses come from HOUSES (way -> spec for palats_ukraina_kit.house) and MODELED
(way -> (build(p), collider(p) or roof height)) of the palats_ukraina_*.py files
next to this one. Buildings listed in neither get a style from their use and storeys.

Blocks are partitioned into pu_even_1..N (west of Velyka Vasylkivska) and
pu_odd_1..N (east of Velyka Vasylkivska) by cross-street z bands:
  1: z < 1680   (south of Olimpiiska to Dilova ~1680)
  2: 1680..1890 (Dilova to Ivan Fedorov ~1890)
  3: 1890..2220 (Ivan Fedorov to Laboratorna ~2220)
  4: 2220..2440 (Laboratorna to Konovaltsia / Volodymyro-Lybidska ~2440)
  5: z >= 2440  (Konovaltsia to Palats Ukraina ~2800+)
"""

from bisect import bisect
import importlib
from pathlib import Path

from khreshchatyk_south import hull
from kit import Part
from palats_ukraina_kit import PLAN, house, ring_of, roofline

HOUSES, MODELED = {}, {}
for file in sorted(Path(__file__).parent.glob("palats_ukraina_*.py")):
    if file.stem not in ("palats_ukraina_kit", "palats_ukraina_quarter"):
        module = importlib.import_module(file.stem)
        for table, name in ((HOUSES, "HOUSES"), (MODELED, "MODELED")):
            found = getattr(module, name, {})
            overlap = found.keys() & (HOUSES.keys() | MODELED.keys())
            assert not overlap, (file.stem, overlap)
            table.update(found)

# Piecewise-linear Velyka Vasylkivska centerline (x, z) matching palats_ukraina.py.
VV_CENTERLINE = (
    (-633.4, 1560.0),
    (-633.7, 1650.0),
    (-632.5, 1750.0),
    (-631.2, 1850.0),
    (-610.0, 1950.0),
    (-581.4, 2050.0),
    (-529.6, 2150.0),
    (-489.7, 2250.0),
    (-440.3, 2350.0),
    (-411.6, 2450.0),
    (-319.7, 2650.0),
    (-283.8, 2750.0),
    (-241.6, 2860.0),
)

# Cross-street z thresholds: Dilova, Ivan Fedorov, Laboratorna, Konovaltsia/Volodymyro-Lybidska.
ROWS = (1680.0, 1890.0, 2220.0, 2440.0)


def vv_x(z: float) -> float:
    """Interpolated x coordinate of Velyka Vasylkivska centerline at game z."""
    if z <= VV_CENTERLINE[0][1]:
        return VV_CENTERLINE[0][0]
    for (x0, z0), (x1, z1) in zip(VV_CENTERLINE, VV_CENTERLINE[1:]):
        if z <= z1:
            t = (z - z0) / (z1 - z0)
            return x0 + (x1 - x0) * t
    return VV_CENTERLINE[-1][0]


def block_of(way) -> str:
    xs, zs = zip(*ring_of(way))
    x, z = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    side = "even" if x < vv_x(z) else "odd"
    band = bisect(ROWS, z) + 1
    return f"pu_{side}_{band}"


BLOCKS: dict[str, list[int]] = {}
for way in PLAN:
    BLOCKS.setdefault(block_of(way), []).append(int(way))


def builders(name: str, ways: list[int]):
    def visual(lod: int):
        p = Part(f"{name}_lod{lod}", lod)
        for way in ways:
            if way in MODELED:
                p.seed = way % 251
                MODELED[way][0](p)
            else:
                house(p, way, **HOUSES.get(way, {}))
        return p

    def collider():
        p = Part(f"{name}_collider", 2)
        for way in ways:
            solid = MODELED[way][1] if way in MODELED else roofline(way, HOUSES.get(way, {}))
            if callable(solid):
                solid(p)
            else:
                hull(p, ring_of(way), solid)
        return p

    return visual, collider


MODELS = {name: builders(name, sorted(ways)) for name, ways in sorted(BLOCKS.items())}
