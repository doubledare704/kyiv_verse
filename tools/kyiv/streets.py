"""Bake street detail chunks against the released terrain and road triangles."""

from collections import Counter
import struct
from pathlib import Path
import sys
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import shapely as sh
from scipy.spatial.transform import Rotation

from build import CENTER, SIZE, HALF
from glb import write
from street_models import library, Model
from verify import decode


class Surface:
    def __init__(self, triangles):
        a, b, c = triangles.transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        keep = np.abs(normal[:, 1]) > 0.0001
        self.index = sh.STRtree(sh.polygons(triangles[keep][:, :, [0, 2]]))
        self.origin = a[keep]
        self.slope = -normal[keep][:, [0, 2]] / normal[keep, 1, None]

    def height(self, point):
        hits = self.index.query(sh.Point(point), predicate="intersects")
        if not len(hits):
            return None
        a = self.origin[hits]
        return float(
            np.max(a[:, 1] + np.sum((point - a[:, [0, 2]]) * self.slope[hits], axis=1))
        )


def stripe(paint, roads, corners):
    heights = [roads.height(q) for q in corners]
    if None in heights or np.ptp(heights) > 0.55:
        return
    base = len(paint.vertices)
    paint.vertices.extend((x, y + 0.035, z) for (x, z), y in zip(corners, heights))
    paint.faces.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])
    paint.colors.extend([(235, 229, 210)] * 4)


EMPTY = np.empty((0, 3, 3))
MAJOR = ("primary", "secondary", "tertiary", "residential", "trunk", "unclassified")


def region_for(key):
    if key == "center":
        return CENTER
    _, i, j = key.split("_")
    x, z = int(i) * SIZE, int(j) * SIZE
    square = sh.box(x - HALF, z - HALF, x + HALF, z + HALF)
    return square.difference(CENTER) if key == "grid_0_0" else square


def surfaces(folder, key):
    meshes = {
        name: v[f]
        for name, v, f in decode(folder / f"kyiv_{key}_visual.glb")
        if name != "wall"
    }

    def collect(*prefixes):
        return np.concatenate(
            [EMPTY]
            + [
                v
                for k, v in meshes.items()
                if k.startswith(prefixes) and k != "Kyiv_roads_pedestrian"
            ]
        )

    ground = Surface(collect("Kyiv_Terrain", "terrain", "park"))
    roads = Surface(collect("road", "Kyiv_roads_"))
    paths = collect("Kyiv_paths", "Kyiv_areas")
    if "Kyiv_roads_pedestrian" in meshes:
        paths = np.concatenate([paths, meshes["Kyiv_roads_pedestrian"]])
    obstacles = collect("roof", "Kyiv_water", "water")
    return (
        ground,
        roads,
        list(sh.polygons(paths[:, :, [0, 2]])),
        list(sh.polygons(obstacles[:, :, [0, 2]])),
    )


def read_features(path, key, region, paths, obstacles):
    lots, lines, crossings, walks = [], [], [], []
    for row in path.read_text().splitlines():
        _, t, wkb = json.loads(row)
        geom = sh.from_wkb(wkb)
        if geom.geom_type == "Point":
            if (
                t.get("natural") == "tree"
                or "entrance" in t
                or t.get("amenity") == "parking_entrance"
            ):
                obstacles.append(
                    geom.buffer(0.8 if t.get("natural") == "tree" else 1.7)
                )
        elif geom.geom_type == "Polygon":
            if "building" in t:
                obstacles.append(geom)
            elif (
                t.get("parking", "surface") in ("surface", "street_side", "lane")
                and geom.is_valid
                and 75 < geom.area < 150000
                and geom.intersects(region)
            ):
                lots.append(geom)
        elif geom.geom_type == "LineString":
            road = t.get("highway")
            if road in ("footway", "pedestrian", "cycleway", "steps", "path", "track"):
                paths.append(geom.buffer(1))
            if (
                t.get("footway") == "crossing"
                and t.get("crossing") not in ("unmarked", "no")
                and t.get("crossing:markings") != "no"
            ):
                crossings.append(geom)
            if road in MAJOR:
                lines.append(
                    (geom, int(t["lanes"]) if t.get("lanes", "").isdigit() else 1)
                )
            if road == "footway" and t.get("footway") == "sidewalk":
                walks.append((geom, "walk"))
            elif key != "center" and road in ("path", "track", "cycleway"):
                walks.append((geom, road))
    return lots, lines, crossings, walks


def direction(streets, point):
    if not len(streets):
        return np.array([1.0, 0.0]), np.inf
    line = streets.geometries[streets.nearest(point)]
    d = line.project(point)
    delta = np.array(line.interpolate(d).coords[0]) - point.coords[0]
    distance = np.linalg.norm(delta)
    if distance < 0.1:
        a, b = [line.interpolate(max(0, d + s)).coords[0] for s in (-1, 1)]
        delta = np.array([a[1] - b[1], b[0] - a[0]])
    return delta / max(0.001, np.linalg.norm(delta)), distance


def positions(folder, key, prefix, stride):
    # Main's KPRK and KPRP v1 files share a 32-byte header and an 8-byte cell directory.
    raw = (folder / "environment" / f"{prefix}_{key}.bin").read_bytes()
    magic, version, grid, _, _, count = struct.unpack_from("<4sHHiiI", raw)
    assert version == 1 and magic == {"parked": b"KPRK", "props": b"KPRP"}[prefix]
    offset = 32 + 8 * grid * grid
    assert len(raw) == offset + stride * count
    return (
        np.ndarray(
            (count, 2), dtype="<f4", buffer=raw, offset=offset, strides=(stride, 8)
        )
        if count
        else np.empty((0, 2))
    )


class StreetTile:
    def __init__(self, key, folder, source):
        self.key = key
        self.region = region_for(key)
        sh.prepare(self.region)
        self.ground, self.roads, paths, obstacles = surfaces(folder, key)
        self.lots, self.lines, self.crossings, self.walks = read_features(
            source, key, self.region, paths, obstacles
        )
        self.blocked = sh.STRtree(obstacles)
        self.paths = sh.STRtree(paths)
        self.streets = sh.STRtree([line for line, _ in self.lines])
        self.counts = Counter()

    def parking_signs(self, folder):
        # Center and the surrounding grid ring have overlapping environment bounds.
        keys = (
            ["center", "grid_0_0"] if self.key in ("center", "grid_0_0") else [self.key]
        )

        def index(name, stride):
            return sh.STRtree(
                sh.points(
                    np.concatenate([positions(folder, k, name, stride) for k in keys])
                )
            )

        cars = index("parked", 20)
        props = index("props", 16)
        signs = []
        for lot in self.lots:
            if not cars.query(lot, predicate="intersects").size:
                continue
            for p in sh.segmentize(lot.exterior, 6).coords:
                point = sh.Point(p)
                if not self.region.covers(point.buffer(3)) or any(
                    point.distance(q) < 8 for q in signs
                ):
                    continue
                if any(
                    tree.query(point, predicate="dwithin", distance=r).size
                    for tree, r in [
                        (cars, 3),
                        (props, 1.5),
                        (self.blocked, 0.5),
                        (self.roads.index, 0.5),
                        (self.paths, 0.5),
                    ]
                ):
                    continue
                y = self.ground.height(p)
                if y is None:
                    continue
                toward, _ = direction(self.streets, point)
                rotation = Rotation.from_euler(
                    "y", np.arctan2(toward[0], toward[1])
                ).as_quat()
                signs.append(point)
                yield [p[0], y, p[1]], rotation
                break


def markings(tile):
    crossing_index = sh.STRtree(tile.crossings)
    paint = Model()
    for line, lanes in tile.lines:
        if not 2 <= lanes <= 8:
            continue
        for distance in np.arange(6, line.length - 6, 8):
            a, b = [
                np.array(line.interpolate(distance + d).coords[0])
                for d in (-1.45, 1.45)
            ]
            normal = np.array([a[1] - b[1], b[0] - a[0]]) / 2.9
            for lane in range(1, lanes):
                offset = (lane - lanes / 2) * 3.15
                corners = [
                    q + normal * (offset + w)
                    for q, w in [(a, -0.08), (a, 0.08), (b, 0.08), (b, -0.08)]
                ]
                if not crossing_index.query(
                    sh.Polygon(corners), predicate="dwithin", distance=2.1
                ).size:
                    stripe(paint, tile.roads, corners)
    tile.counts["dashes"] = len(paint.faces) // 2
    # KPRP already renders zebra crossings. Leave the crossing gaps clear.
    return paint


def paving(tile):
    mesh = Model()
    crossings = sh.STRtree(tile.crossings)
    styles = {
        "walk": (1.0, (155, 147, 140)),
        "path": (0.68, (155, 129, 95)),
        "track": (1.45, (146, 124, 99)),
        "cycleway": (1.1, (141, 76, 64)),
    }
    for walk, kind in tile.walks:
        width, color = styles[kind]
        points = np.array(
            sh.segmentize(sh.remove_repeated_points(walk, 0.05), 6).coords
        )
        delta = np.diff(points, axis=0)
        length_m = np.linalg.norm(delta, axis=1)
        normals = delta[:, ::-1] * [-1, 1] / np.maximum(length_m[:, None], 0.001)
        # Share corners at bends and cap the miter on hairpins.
        joins = np.vstack([normals[0], normals[:-1] + normals[1:], normals[-1]])
        joins /= np.maximum(
            0.65, np.sum(joins * np.vstack([normals, normals[-1]]), axis=1)
        )[:, None]
        for i, (a, b) in enumerate(zip(points, points[1:])):
            length = length_m[i]
            if length < 0.3:
                continue
            left, right = joins[i] * width, joins[i + 1] * width
            corners = [a - left, a + left, b + right, b - right]
            shape = sh.Polygon(corners)
            if (
                not shape.is_valid
                or not tile.region.covers(shape)
                or any(
                    idx.query(shape, predicate="intersects").size
                    for idx in (tile.blocked, tile.roads.index)
                )
            ):
                continue
            heights = [tile.ground.height(p) for p in corners]
            if None in heights or np.ptp(heights) > 1.25:
                continue
            if tile.key != "center":
                base = len(mesh.vertices)
                mesh.vertices.extend(
                    (x, h + 0.11, z) for (x, z), h in zip(corners, heights)
                )
                faces = [(base, base + 1, base + 2), (base, base + 2, base + 3)]
                mesh.faces.extend(faces)
                mesh.colors.extend([color] * 4)
                tile.counts[kind + "_m"] += round(length, 2)
            if kind != "walk":
                continue
            toward, distance = direction(tile.streets, sh.Point((a + b) / 2))
            normal = normals[i]
            if normal @ toward < 0:
                normal, left, right = -normal, -left, -right
            if (
                distance > 18
                or normal @ toward < 0.7
                or crossings.query(shape, predicate="dwithin", distance=2).size
            ):
                continue
            curb = [a + left * 0.86, a + left, b + right, b + right * 0.86]
            if not sh.is_ccw(sh.LinearRing(curb)):
                curb.reverse()
            levels = [tile.ground.height(p) for p in curb]
            if None in levels:
                continue
            mesh.solid(
                [(x, h - 0.025, z) for (x, z), h in zip(curb, levels)],
                [(x, h + 0.19, z) for (x, z), h in zip(curb, levels)],
                "bcb5ac",
            )
            tile.counts["curb_m"] += round(length, 2)
    return mesh


def bake(args):
    key, source, folder, out = args
    tile = StreetTile(key, folder, source / f"{key}.jsonl")
    signs = list(tile.parking_signs(folder))
    models = {}
    instances = {}
    if signs:
        models["street_parking_sign"] = library()["street_parking_sign"]
        instances["street_parking_sign"] = {key: signs}
        tile.counts["parking_sign"] = len(signs)
    models["street_paint"] = markings(tile)
    models["street_paving"] = paving(tile)
    models = {k: m for k, m in models.items() if m.faces}
    if not models:
        return key, None, {}
    name = f"streets_{key}"
    visual = f"kyiv_{name}_visual.glb"
    write(
        out / visual,
        {k: (np.array(m.vertices), np.array(m.faces)) for k, m in models.items()},
        True,
        {k: (m.colors, None) for k, m in models.items()},
        instances=instances,
    )
    x, z, u, v = tile.region.bounds
    entry = dict(
        id=name,
        name=f"Street details {key}",
        visualUrl=f"/world/{visual}",
        colliderUrl=None,
        bounds=dict(
            min=dict(x=int(np.floor(x)), y=-50, z=int(np.floor(z))),
            max=dict(x=int(np.ceil(u)), y=250, z=int(np.ceil(v))),
        ),
        surfaceTag="prop",
    )
    return key, entry, {k: round(v, 2) for k, v in tile.counts.items()}


def generate(source, out, *keys):
    folder = Path("public/world")
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    manifest = json.loads((folder / "manifest.json").read_text())
    base = [
        entry for entry in manifest["chunks"] if not entry["id"].startswith("streets_")
    ]
    tiles = [
        entry["id"]
        for entry in base
        if entry["id"] == "center" or entry["id"].startswith("grid_")
    ]
    summary = {}
    total = Counter()
    entries = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for key, entry, counts in pool.map(
            bake, [(k, Path(source), folder, out) for k in keys or tiles]
        ):
            summary[key] = counts
            total.update(counts)
            if entry:
                entries.append(entry)
            if keys or len(summary) % 20 == 0:
                print(len(summary), key, counts, flush=True)
    print(len(entries), total)
    if keys:
        return
    manifest["chunks"] = base + entries
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    (out / "streets.json").write_text(
        json.dumps(
            dict(totals={k: round(v, 2) for k, v in total.items()}, tiles=summary),
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    generate(*sys.argv[1:])
