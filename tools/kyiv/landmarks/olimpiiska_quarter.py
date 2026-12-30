"""Chunks of the quarter around Palats Sportu and Olimpiiska: city blocks between the main streets.

Houses come from HOUSES (way -> spec for olimpiiska_kit.house) and MODELED (way -> (build(p), collider(p) or roof height))
of the olimpiiska_*.py files next to this one. Buildings listed in neither get a style from their use and storeys.
"""

from bisect import bisect
import importlib
from pathlib import Path

from khreshchatyk_south import hull
from kit import Part
from olimpiiska_kit import PLAN, house, ring_of, roofline

HOUSES, MODELED = {}, {}
for file in sorted(Path(__file__).parent.glob("olimpiiska_*.py")):
    if file.stem not in ("olimpiiska_kit", "olimpiiska_quarter"):
        module = importlib.import_module(file.stem)
        for table, name in ((HOUSES, "HOUSES"), (MODELED, "MODELED")):
            found = getattr(module, name, {})
            assert not found.keys() & (HOUSES.keys() | MODELED.keys()), (file.stem, found.keys() & (HOUSES.keys() | MODELED.keys()))
            table.update(found)

# Streets separate the blocks: Antonovycha, Velyka Vasylkivska, Rustaveli, Esplanadna and the stadium, Hospitalna.
COLUMNS = (("antonovycha", -803), ("vasylkivska_even", -632), ("vasylkivska_odd", -465), ("rustaveli", -300), ("stadium", -110), ("hospitalna", 999))
ROWS = {"antonovycha": (790, 1008, 1235), "vasylkivska_even": (730, 870, 1008, 1235, 1445), "vasylkivska_odd": (800, 1008, 1235, 1400),
        "rustaveli": (690, 800, 1008, 1235), "stadium": (800, 1100), "hospitalna": (800, 1060, 1235)}


def block_of(way):
    xs, zs = zip(*ring_of(way))
    x, z = (min(xs) + max(xs)) / 2, (min(zs) + max(zs)) / 2
    name = next(n for n, edge in COLUMNS if x < edge)
    return f"ol_{name}_{bisect(ROWS[name], z) + 1}"


BLOCKS = {}
for way in PLAN:
    BLOCKS.setdefault(block_of(way), []).append(int(way))


def builders(name, ways):
    def visual(lod):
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
