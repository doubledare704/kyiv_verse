"""Spatial chunks for the Hrushevskoho -> Sahaidachnoho corridor."""

from __future__ import annotations

from hrushevskoho_podil_blocks import HOUSES
from hrushevskoho_podil_kit import C, PLAN, base_level, box_building, ring_of, roofline
from hrushevskoho_podil_sights import MODELED
from khreshchatyk_south import hull
from kit import Part, elevation


def _chunk_of(way: str) -> str:
    ring = ring_of(way)
    cz = sum(z for _, z in ring) / len(ring)
    if cz >= -420:
        return "hp_hrush_upper"
    if cz >= -860:
        return "hp_hrush_lower"
    if cz >= -1410:
        return "hp_volodymyrskyi"
    return "hp_poshtova_sahaidachnoho"


BLOCKS: dict[str, list[int]] = {}
for way in PLAN:
    BLOCKS.setdefault(_chunk_of(way), []).append(int(way))


def _generic_house(p: Part, way: int):
    rec = PLAN[str(way)]
    spec = HOUSES.get(way, {})
    ring = ring_of(way)
    floors = spec.get("floors") or rec.get("levels") or 4
    top = base_level(ring) + floors * 3.35 + 0.6
    # Cycle pleasant authentic Kyiv stucco colors for unspecified neighbors
    palette_cycle = (C["hrush4_cream"], C["warm_cream"], C["grey_stucco"], C["ochre_podil"], C["pink_podil"])
    wall = spec.get("wall") or palette_cycle[way % len(palette_cycle)]
    trim = spec.get("trim") or C["white"]
    plinth = spec.get("plinth") or C["granite"]
    roof = spec.get("roof") or C["roof"]
    box_building(p, ring, top, wall, trim, roof, plinth, floors=int(floors))


def _builders(name: str, ways: list[int]):
    def visual(lod: int):
        p = Part(f"{name}_lod{lod}", lod)
        for way in ways:
            if way in MODELED:
                p.seed = way % 251
                MODELED[way][0](p)
            else:
                _generic_house(p, way)
        return p

    def collider():
        p = Part(f"{name}_collider", 2)
        for way in ways:
            if way in MODELED:
                MODELED[way][1](p)
            else:
                hull(p, ring_of(way), roofline(way, HOUSES.get(way, {})))
        return p

    return visual, collider


MODELS = {name: _builders(name, ways) for name, ways in BLOCKS.items()}
