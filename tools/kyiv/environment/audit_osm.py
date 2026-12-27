"""Read-only audit of Kyiv OSM vegetation, street furniture, transit, roads, and exclusions.

Uses C++-level osmium.FileProcessor filters (same pattern as tools/kyiv/extract.py)
so scanning the full Ukraine PBF skips untagged nodes without Python overhead.
"""

from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
import osmium as osm
from pyproj import Proj
from scipy.ndimage import map_coordinates
import shapely as sh

PROJECT = Proj(
    "+proj=tmerc +R=6378137 +lat_0=50.44499969482422 +lon_0=30.524999618530273"
)
DATUM = 91
CACHE = Path.home() / "Desktop/kyiv_map/osm_cache"
HGT = Path.home() / "Desktop/kyiv_map/blosm_cache/terrain/N50E030.hgt.gz"
CENTER_VISUAL = Path("public/world/kyiv_center_visual.glb")
MANIFEST = Path("public/world/manifest.json")
SURVEY = Path("tools/kyiv/landmarks/survey.json")
OUTPUT = Path("docs/environment/osm-audit.json")

MIN_LON, MAX_LON = 30.20, 30.86
MIN_LAT, MAX_LAT = 50.18, 50.62

VEG_NATURAL = {"tree", "tree_row", "wood", "scrub", "grassland", "wetland", "heath"}
VEG_LANDUSE = {"forest", "grass", "meadow", "orchard"}
VEG_LEISURE = {"park", "garden", "nature_reserve"}
VEG_TAGS = ("genus", "species", "leaf_type", "leaf_cycle", "height", "diameter_crown")
ROAD_TAGS = ("oneway", "lanes", "turn:lanes", "maxspeed", "surface", "sidewalk", "cycleway", "bridge", "tunnel", "layer")


def world(lon: float, lat: float) -> tuple[float, float]:
    x, north = PROJECT(lon, lat)
    return float(x), float(-north)


def load_districts(jsonl_path: Path):
    names, polys = [], []
    with jsonl_path.open() as f:
        for line in f:
            if not line.startswith('["district"'):
                continue
            _, tags, hex_wkb = json.loads(line)
            name = tags.get("name", "")
            if name.endswith(" район"):
                names.append(name.split()[0])
                polys.append(sh.from_wkb(hex_wkb))
    return names, sh.STRtree(polys)


def district_of(idx, names, x: float, z: float) -> str:
    hits = idx.query(sh.Point(x, z), predicate="within")
    return names[int(hits[0])] if len(hits) else "outskirts"


def load_tile_union(manifest_path: Path):
    doc = json.loads(manifest_path.read_text())
    boxes = []
    landmarks = []
    for c in doc["chunks"]:
        b = c["bounds"]
        if c["id"].startswith("grid_") or c["id"] == "center":
            boxes.append(sh.box(b["min"]["x"], b["min"]["z"], b["max"]["x"], b["max"]["z"]))
        elif c["id"].startswith("landmark_"):
            landmarks.append({
                "id": c["id"],
                "name": c["name"],
                "surfaceTag": c.get("surfaceTag", "building"),
                "min": b["min"],
                "max": b["max"],
                "areaM2": round((b["max"]["x"] - b["min"]["x"]) * (b["max"]["z"] - b["min"]["z"]), 1),
            })
    return sh.union_all(boxes), landmarks


def audit_terrain_delta() -> dict:
    dem = np.frombuffer(gzip.open(HGT).read(), ">i2").reshape(3601, 3601).astype(float) - DATUM
    raw = CENTER_VISUAL.read_bytes()
    json_len = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + json_len])
    payload = raw[28 + json_len :]
    node = next(n for n in doc["nodes"] if n["name"].startswith("Kyiv_Terrain"))
    prim = doc["meshes"][node["mesh"]]["primitives"][0]
    bv = doc["bufferViews"][prim["extensions"]["KHR_draco_mesh_compression"]["bufferView"]]
    start = bv.get("byteOffset", 0)
    mesh = DracoPy.decode(payload[start : start + bv["byteLength"]])
    pts = mesh.points.astype(float)
    sample = pts[::5]
    lon, lat = PROJECT(sample[:, 0], -sample[:, 2], inverse=True)
    hgt_y = map_coordinates(dem, [(51 - lat) * 3600, (lon - 30) * 3600], order=1, mode="nearest")
    delta = sample[:, 1] - hgt_y
    return {
        "centerTerrainVertices": int(len(pts)),
        "centerTerrainTriangles": int(len(mesh.faces)),
        "centerBoundsXZ": {
            "minX": round(float(pts[:, 0].min()), 2),
            "maxX": round(float(pts[:, 0].max()), 2),
            "minZ": round(float(pts[:, 2].min()), 2),
            "maxZ": round(float(pts[:, 2].max()), 2),
        },
        "centerElevY": {
            "min": round(float(pts[:, 1].min()), 2),
            "max": round(float(pts[:, 1].max()), 2),
        },
        "deltaVsHgtBilinearM": {
            "mean": round(float(delta.mean()), 4),
            "absMax": round(float(np.abs(delta).max()), 4),
            "p95Abs": round(float(np.percentile(np.abs(delta), 95)), 4),
        },
    }


def main():
    pbf = CACHE / "kyiv-ukraine.osm.pbf"
    jsonl = CACHE / "kv-arch-osm.jsonl"
    if not jsonl.exists():
        jsonl = CACHE / "kyiv-all.jsonl"
    if not pbf.exists() or not jsonl.exists():
        print(f"Missing cache files in {CACHE}", file=sys.stderr)
        sys.exit(1)

    names, d_index = load_districts(jsonl)
    tile_union, landmarks = load_tile_union(MANIFEST)
    sh.prepare(tile_union)

    veg_counts = Counter()
    veg_by_district = defaultdict(Counter)
    veg_tag_fill = Counter()
    veg_tree_total = 0
    props_counts = Counter()
    props_by_district = defaultdict(Counter)
    road_classes = Counter()
    road_tag_fill = Counter()
    road_total = 0
    transit_routes = Counter()
    key_genera = Counter()
    key_species = Counter()
    key_leaf_types = Counter()
    sample_coords = {}

    filter_keys = (
        "natural", "landuse", "leisure", "barrier",
        "highway", "traffic_sign", "amenity", "railway",
        "public_transport", "parking:lane", "parking:left", "parking:right", "parking:both",
        "route",
    )

    print(f"Scanning {pbf} with C++ KeyFilter...", flush=True)
    fp = (
        osm.FileProcessor(str(pbf))
        .with_locations("sparse_mem_array")
        .with_filter(osm.filter.EmptyTagFilter())
        .with_filter(osm.filter.KeyFilter(*filter_keys))
    )

    for obj in fp:
        tags = obj.tags
        if obj.is_node():
            if not obj.location.valid():
                continue
            lon, lat = obj.location.lon, obj.location.lat
            if not (MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT):
                continue
            nat = tags.get("natural")
            hw = tags.get("highway")
            am = tags.get("amenity")
            rw = tags.get("railway")
            pt_tag = tags.get("public_transport")
            if not (
                nat == "tree"
                or hw in ("street_lamp", "traffic_signals", "crossing", "bus_stop")
                or "traffic_sign" in tags
                or am in ("bench", "waste_basket", "recycling", "bicycle_parking", "parking", "parking_entrance")
                or rw in ("subway_entrance", "tram_stop")
                or pt_tag is not None
            ):
                continue
            x, z = world(lon, lat)
            if not tile_union.contains(sh.Point(x, z)):
                continue
            d = district_of(d_index, names, x, z)
            if nat == "tree":
                veg_counts["node:natural=tree"] += 1
                veg_by_district[d]["tree"] += 1
                veg_tree_total += 1
                for k in VEG_TAGS:
                    if k in tags:
                        veg_tag_fill[k] += 1
                if "genus" in tags:
                    key_genera[tags["genus"].lower()] += 1
                if "species" in tags:
                    key_species[tags["species"].lower()] += 1
                if "leaf_type" in tags:
                    key_leaf_types[tags["leaf_type"].lower()] += 1
            if hw in ("street_lamp", "traffic_signals", "crossing", "bus_stop"):
                props_counts[f"highway={hw}"] += 1
                props_by_district[d][hw] += 1
            if "traffic_sign" in tags:
                props_counts["traffic_sign"] += 1
                props_by_district[d]["traffic_sign"] += 1
            if am in ("bench", "waste_basket", "recycling", "bicycle_parking", "parking", "parking_entrance"):
                props_counts[f"amenity={am}"] += 1
                props_by_district[d][am] += 1
            if rw in ("subway_entrance", "tram_stop"):
                props_counts[f"railway={rw}"] += 1
                props_by_district[d][rw] += 1
            if pt_tag:
                props_counts[f"public_transport={pt_tag}"] += 1

        elif obj.is_way():
            if len(obj.nodes) < 2:
                continue
            n0 = obj.nodes[0]
            if not n0.location.valid():
                continue
            lon, lat = n0.location.lon, n0.location.lat
            if not (MIN_LON <= lon <= MAX_LON and MIN_LAT <= lat <= MAX_LAT):
                continue
            hw = tags.get("highway")
            nat = tags.get("natural")
            lu = tags.get("landuse")
            leis = tags.get("leisure")
            bar = tags.get("barrier")
            am = tags.get("amenity")
            rw = tags.get("railway")
            has_parking = any(k in tags for k in ("parking:lane", "parking:left", "parking:right", "parking:both"))
            if not (hw or nat in VEG_NATURAL or lu in VEG_LANDUSE or leis in VEG_LEISURE or bar == "hedge" or am in ("parking", "parking_space") or rw == "tram" or has_parking):
                continue
            x, z = world(lon, lat)
            if not tile_union.contains(sh.Point(x, z)):
                continue
            d = district_of(d_index, names, x, z)
            if nat in VEG_NATURAL:
                veg_counts[f"way:natural={nat}"] += 1
                veg_by_district[d][f"natural={nat}"] += 1
            if lu in VEG_LANDUSE:
                veg_counts[f"way:landuse={lu}"] += 1
                veg_by_district[d][f"landuse={lu}"] += 1
            if leis in VEG_LEISURE:
                veg_counts[f"way:leisure={leis}"] += 1
                veg_by_district[d][f"leisure={leis}"] += 1
            if bar == "hedge":
                veg_counts["way:barrier=hedge"] += 1
                veg_by_district[d]["hedge"] += 1
            if am in ("parking", "parking_space"):
                props_counts[f"way:amenity={am}"] += 1
                props_by_district[d][f"way:{am}"] += 1
            if has_parking:
                props_counts["way:parking:*"] += 1
            if rw == "tram":
                props_counts["way:railway=tram"] += 1
                props_by_district[d]["tram_way"] += 1
            if hw:
                road_total += 1
                road_classes[hw] += 1
                for k in ROAD_TAGS:
                    if k in tags:
                        road_tag_fill[k] += 1
                if tags.get("bridge") == "yes":
                    road_tag_fill["bridge=yes"] += 1
                if tags.get("tunnel") == "yes":
                    road_tag_fill["tunnel=yes"] += 1
            nm = tags.get("name")
            if nm in ("Хрещатик", "Контрактова площа", "Оболонська набережна", "проспект Петра Григоренка", "Голосіївський проспект"):
                sample_coords[nm] = {"x": round(x, 1), "z": round(z, 1), "lon": round(lon, 5), "lat": round(lat, 5)}

        elif obj.is_relation():
            rt = tags.get("route")
            if rt in ("bus", "trolleybus", "tram"):
                network = tags.get("network", "").lower()
                if "київ" in network or "kyiv" in network or "киев" in network:
                    transit_routes[f"route={rt}:kyiv_tagged"] += 1
                elif not network:
                    transit_routes[f"route={rt}:untagged"] += 1

    terrain_audit = audit_terrain_delta()
    bridges = []
    if SURVEY.exists():
        sdoc = json.loads(SURVEY.read_text())
        for bname, info in sdoc.items():
            if isinstance(info, dict) and "origin" in info:
                bridges.append({"name": bname, "origin": info["origin"]})

    report = {
        "source": str(pbf),
        "districtCount": len(names),
        "districts": sorted(names),
        "vegetation": {
            "counts": dict(sorted(veg_counts.items())),
            "treeNodeTotal": veg_tree_total,
            "treeTagFillCounts": dict(veg_tag_fill),
            "treeTagFillRates": {
                k: round(veg_tag_fill[k] / veg_tree_total, 4) if veg_tree_total else 0
                for k in VEG_TAGS
            },
            "topGenera": key_genera.most_common(15),
            "topSpecies": key_species.most_common(15),
            "leafTypes": dict(key_leaf_types),
            "byDistrict": {d: dict(sorted(c.items())) for d, c in sorted(veg_by_district.items())},
        },
        "streetFurnitureAndTransit": {
            "counts": dict(sorted(props_counts.items())),
            "byDistrict": {d: dict(sorted(c.items())) for d, c in sorted(props_by_district.items())},
        },
        "roads": {
            "totalWays": road_total,
            "byHighwayClass": dict(road_classes.most_common(25)),
            "tagFillCounts": dict(sorted(road_tag_fill.items())),
            "tagFillRates": {
                k: round(road_tag_fill[k] / road_total, 4) if road_total else 0
                for k in ROAD_TAGS
            },
        },
        "transitRouteRelations": dict(sorted(transit_routes.items())),
        "terrain": terrain_audit,
        "exclusions": {
            "landmarkCount": len(landmarks),
            "landmarks": landmarks,
            "surveyBridges": bridges,
        },
        "sampleCoords": sample_coords,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {OUTPUT}", flush=True)
    print("Trees:", veg_tree_total, "Roads:", road_total,
          "Lamps:", props_counts["highway=street_lamp"],
          "Bus stops:", props_counts["highway=bus_stop"],
          "Signals:", props_counts["highway=traffic_signals"],
          "Tram ways:", props_counts["way:railway=tram"])
    print("Terrain delta vs HGT bilinear:", terrain_audit["deltaVsHgtBilinearM"])


if __name__ == "__main__":
    main()
