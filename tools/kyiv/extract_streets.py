"""Partition grade-level OSM street features with a halo for edge exclusions."""

import json
import sys
from collections import Counter
from pathlib import Path

import osmium as osm
import shapely as sh
from build import CENTER, HALF, SIZE
from extract import factory, projected, world

KEEP = (
    "amenity",
    "highway",
    "footway",
    "crossing",
    "crossing:markings",
    "lanes",
    "width",
    "parking",
    "parking:both",
    "parking:left",
    "parking:right",
    "railway",
    "natural",
    "entrance",
    "shelter",
    "traffic_sign",
    "barrier",
    "building",
    "sidewalk",
    "lit",
    "oneway",
    "public_transport",
    "bus",
)


def extract(source, target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    files = {}
    for entry in json.loads(Path("public/world/manifest.json").read_text())["chunks"]:
        key = entry["id"]
        if key == "center" or key.startswith("grid_"):
            files[key] = (target / f"{key}.jsonl").open("w")
    bounds = sh.box(-24000, -33000, 26000, 24000)
    sh.prepare(CENTER)
    counts = Counter()
    reader = (
        osm.FileProcessor(source)
        .with_locations("sparse_mem_array")
        .with_filter(osm.filter.EntityFilter(osm.osm.NODE | osm.osm.WAY))
        .with_filter(
            osm.filter.KeyFilter(
                "amenity",
                "highway",
                "railway",
                "entrance",
                "natural",
                "traffic_sign",
                "barrier",
                "building",
                "public_transport",
            )
        )
    )
    for obj in reader:
        node = obj.is_node()
        if not node and len(obj.nodes) < 2:
            continue
        loc = obj.location if node else obj.nodes[0].location
        if not loc.valid() or not (30.15 < loc.lon < 30.91 and 50.13 < loc.lat < 50.68):
            continue
        t = obj.tags
        if (
            t.get("layer", "0") != "0"
            or t.get("location") == "underground"
            or any(t.get(k, "no") != "no" for k in ("bridge", "tunnel", "indoor"))
        ):
            continue
        if node:
            if not (
                t.get("highway")
                in ("street_lamp", "traffic_signals", "bus_stop", "crossing")
                or t.get("railway") == "subway_entrance"
                or t.get("amenity") in ("bench", "waste_basket", "parking_entrance")
                or t.get("natural") == "tree"
                or "entrance" in t
                or "traffic_sign" in t
                or t.get("barrier") == "bollard"
                or t.get("public_transport") == "platform"
            ):
                continue
            geom = sh.Point(world(loc.lon, loc.lat))
        else:
            if not (
                "highway" in t
                or t.get("amenity") in ("parking", "parking_space")
                or "building" in t
            ):
                continue
            try:
                geom = projected(factory.create_linestring(obj.nodes))
            except (RuntimeError, osm.InvalidLocationError):
                continue
            if geom.is_ring and (
                "building" in t or t.get("amenity") in ("parking", "parking_space")
            ):
                geom = sh.Polygon(geom)
        if not bounds.intersects(geom):
            continue
        data = (
            json.dumps(
                [obj.id, {k: t[k] for k in KEEP if k in t}, geom.wkb_hex],
                separators=(",", ":"),
            )
            + "\n"
        )
        left, top, right, bottom = geom.bounds
        halo = 24
        for x in range(
            int((left + HALF - halo) // SIZE), int((right + HALF + halo) // SIZE) + 1
        ):
            for z in range(
                int((top + HALF - halo) // SIZE),
                int((bottom + HALF + halo) // SIZE) + 1,
            ):
                key = f"grid_{x}_{z}"
                if key in files:
                    files[key].write(data)
                if x == z == 0:
                    files["center"].write(data)
        counts[geom.geom_type] += 1
    for file in files.values():
        file.close()
    print(counts)


if __name__ == "__main__":
    extract(*sys.argv[1:])
