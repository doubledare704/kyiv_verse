"""Extract Kyiv vegetation, district, water, rail, road, and parking features from PBF.

Writes compact JSONL to ~/Desktop/kyiv_map/osm_cache/kyiv_env.jsonl (outside repo/public).
Uses the exact same projection as tools/kyiv/extract.py.
"""

import json
from pathlib import Path
import sys

import osmium as osm
from pyproj import Proj
import shapely as sh

PROJECT = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)
FACTORY = osm.geom.WKBFactory()
AREA = osm.osm.AREA

MIN_LON, MAX_LON = 30.20, 30.86
MIN_LAT, MAX_LAT = 50.18, 50.62

DEFAULT_PBF = Path.home() / "Desktop/kyiv_map/osm_cache/kyiv-ukraine.osm.pbf"
DEFAULT_OUT = Path.home() / "Desktop/kyiv_map/osm_cache/kyiv_env.jsonl"

VEG_NATURAL = {"wood", "scrub", "grassland", "wetland", "heath"}
VEG_LANDUSE = {"forest", "grass", "meadow", "orchard"}
VEG_LEISURE = {"park", "garden", "nature_reserve"}


def world(lon, lat):
    x, north = PROJECT(lon, lat)
    return x, -north


def projected(wkb: str):
    return sh.transform(sh.from_wkb(wkb), world, interleaved=False)


def extract(pbf_path: Path, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    area_keys = ("natural", "waterway", "landuse", "leisure", "boundary", "amenity")
    filter_keys = (*area_keys, "barrier", "highway", "railway")

    fp = (
        osm.FileProcessor(str(pbf_path))
        .with_locations("sparse_mem_array")
        .with_areas(osm.filter.KeyFilter(*area_keys))
        .with_filter(osm.filter.EntityFilter(AREA | osm.osm.WAY | osm.osm.NODE))
        .with_filter(osm.filter.EmptyTagFilter())
        .with_filter(osm.filter.KeyFilter(*filter_keys))
    )

    counts: dict[str, int] = {}
    with out_path.open("w") as out:
        for obj in fp:
            tags = obj.tags
            kind = None
            keep: tuple[str, ...] = ()

            if obj.is_node():
                if tags.get("natural") != "tree":
                    continue
                if not obj.location.valid():
                    continue
                lon, lat = obj.location.lon, obj.location.lat
                if not (MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT):
                    continue
                x, z = world(lon, lat)
                geom = sh.Point(float(x), float(z))
                kind = "tree"
                keep = ("genus", "species", "leaf_type", "leaf_cycle", "height", "diameter_crown")

            elif obj.is_way():
                if len(obj.nodes) < 2:
                    continue
                n0 = obj.nodes[0]
                if not n0.location.valid():
                    continue
                if not (MIN_LON <= n0.location.lon <= MAX_LON and MIN_LAT <= n0.location.lat <= MAX_LAT):
                    continue
                if tags.get("natural") == "tree_row":
                    kind = "tree_row"
                    keep = ("genus", "species", "leaf_type", "leaf_cycle", "height")
                elif tags.get("barrier") == "hedge":
                    kind = "hedge"
                    keep = ("height", "width")
                elif tags.get("railway") in ("rail", "tram", "light_rail", "subway"):
                    if tags.get("tunnel") == "yes" or tags.get("layer", "0").startswith("-"):
                        continue
                    kind = "rail"
                    keep = ("railway", "bridge")
                elif "highway" in tags:
                    hw = tags.get("highway")
                    if hw not in (
                        "motorway", "trunk", "primary", "secondary", "tertiary",
                        "residential", "unclassified", "living_street", "pedestrian",
                        "service", "motorway_link", "trunk_link", "primary_link",
                        "secondary_link", "tertiary_link",
                    ):
                        continue
                    if tags.get("tunnel") == "yes":
                        continue
                    kind = "road"
                    keep = ("highway", "lanes", "width", "bridge", "name", "sidewalk")
                else:
                    continue
                try:
                    geom = projected(FACTORY.create_linestring(obj))
                except RuntimeError:
                    continue

            elif obj.is_area():
                outer = next(iter(obj.outer_rings()), None)
                if not outer or not outer[0].location.valid():
                    continue
                if not (MIN_LON <= outer[0].location.lon <= MAX_LON and MIN_LAT <= outer[0].location.lat <= MAX_LAT):
                    continue

                if tags.get("boundary") == "administrative" and tags.get("admin_level") in ("9", "10"):
                    nm = tags.get("name", "")
                    if nm.endswith(" район") or tags.get("admin_level") == "10":
                        kind = "district"
                        keep = ("name", "name:en", "admin_level")
                    else:
                        continue
                elif tags.get("natural") == "water" or tags.get("waterway") == "riverbank":
                    kind = "water"
                    keep = ("natural", "water", "name")
                elif tags.get("amenity") in ("parking", "parking_space"):
                    kind = "parking"
                    keep = ("amenity", "parking")
                elif tags.get("natural") in VEG_NATURAL:
                    kind = f"veg_{tags['natural']}"
                    keep = ("natural", "leaf_type", "leaf_cycle", "name")
                elif tags.get("landuse") in VEG_LANDUSE:
                    kind = f"veg_{tags['landuse']}"
                    keep = ("landuse", "leaf_type", "leaf_cycle", "name")
                elif tags.get("leisure") in VEG_LEISURE:
                    kind = f"veg_{tags['leisure']}"
                    keep = ("leisure", "name")
                else:
                    continue

                try:
                    geom = projected(FACTORY.create_multipolygon(obj))
                except RuntimeError:
                    continue
            else:
                continue

            row = [kind, {k: tags[k] for k in keep if k in tags}, geom.wkb_hex]
            print(json.dumps(row, separators=(",", ":")), file=out)
            counts[kind] = counts.get(kind, 0) + 1

    print(f"Wrote {out_path}", flush=True)
    for k in sorted(counts):
        print(f"  {k}: {counts[k]}", flush=True)


if __name__ == "__main__":
    pbf = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PBF
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_OUT
    extract(pbf, out)
