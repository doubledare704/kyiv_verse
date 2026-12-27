"""Reduce the Ukraine PBF to projected building, land cover and road features."""

import json
import sys
from pathlib import Path

import osmium as osm
import shapely as sh
from pyproj import Proj

# Same spherical transverse Mercator and float32 origin as the Blosm scene.
project = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)
factory = osm.geom.WKBFactory()
AREA = osm.osm.AREA


def world(lon, lat):
    x, north = project(lon, lat)
    return x, -north


def projected(wkb):
    return sh.transform(sh.from_wkb(wkb), world, interleaved=False)


def boundary(path):
    for area in (
        osm.FileProcessor(path).with_areas().with_filter(osm.filter.EntityFilter(AREA))
    ):
        if area.orig_id() == 421866 and not area.from_way():
            city = projected(factory.create_multipolygon(area))
            assert city.is_valid and 800e6 < city.area < 900e6
            return city
    raise ValueError("Missing Kyiv administrative relation 421866")


def extract(source, output):
    areas = (
        "building",
        "building:part",
        "natural",
        "waterway",
        "landuse",
        "leisure",
        "boundary",
    )
    fp = (
        osm.FileProcessor(source)
        .with_locations("sparse_mem_array")
        .with_areas(osm.filter.KeyFilter(*areas))
        .with_filter(osm.filter.EntityFilter(AREA | osm.osm.WAY))
        .with_filter(osm.filter.KeyFilter(*areas, "highway"))
    )
    with Path(output).open("w") as out:
        for obj in fp:
            tags = obj.tags
            if obj.is_way():
                if "highway" not in tags or len(obj.nodes) < 2 or "tunnel" in tags:
                    continue
                node = obj.nodes[0]
                kind = "road"
            else:
                outer = next(iter(obj.outer_rings()), None)
                if not outer:
                    continue
                node = outer[0]
                if (
                    tags.get("building:part", "no") != "no"
                    or tags.get("building", "no") != "no"
                ):
                    if (
                        tags.get("location") == "underground"
                        or tags.get("building") == "underground"
                    ):
                        continue
                    kind = "building"
                elif (
                    tags.get("boundary") == "administrative"
                    and tags.get("admin_level") == "10"
                ):
                    kind = "district"
                elif (
                    tags.get("natural") == "water"
                    or tags.get("waterway") == "riverbank"
                ):
                    kind = "water"
                elif (
                    tags.get("natural") in ("wood", "scrub", "grassland")
                    or tags.get("leisure") in ("park", "garden")
                    or tags.get("landuse") in ("forest", "grass", "meadow")
                ):
                    kind = "park"
                else:
                    continue
            if not node.location.valid() or not (
                30.1 < node.lon < 30.95 and 50.1 < node.lat < 50.7
            ):
                continue
            try:
                geom = projected(
                    factory.create_linestring(obj)
                    if obj.is_way()
                    else factory.create_multipolygon(obj)
                )
            except RuntimeError:
                continue
            keep = (
                "building",
                "building:part",
                "height",
                "building:height",
                "building:levels",
                "roof:height",
                "roof:levels",
                "min_height",
                "building:min_level",
                "highway",
                "lanes",
                "width",
            )
            if kind == "building":
                keep += (
                    "building:colour",
                    "building:color",
                    "building:material",
                    "roof:colour",
                    "roof:color",
                    "roof:material",
                    "roof:shape",
                    "start_date",
                    "building:year",
                    "building:architecture",
                    "addr:street",
                    "office",
                    "shop",
                )
            elif kind == "district":
                keep = ("name", "name:en", "admin_level")
            row = [kind, {k: tags[k] for k in keep if k in tags}, geom.wkb_hex]
            print(json.dumps(row, separators=(",", ":")), file=out)


if __name__ == "__main__":
    extract(*sys.argv[1:])
