"""Build square city tiles around the retained Blosm center, in game metres."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import mapbox_earcut
import numpy as np
import shapely as sh
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.ndimage import map_coordinates

from architecture import Architecture, wall_data
from extract import boundary, project, world
from glb import write
from heights import estimate, number

SIZE = 2100
STEP = 30
N = SIZE // STEP
HALF = SIZE // 2
DATUM = 91
COLS = np.arange(1843, 1938)
ROWS = np.arange(1965, 2032)


def inner_edge():
    col = np.concatenate(
        [COLS[:-1], np.full(66, COLS[-1]), COLS[:0:-1], np.full(66, COLS[0])]
    )
    row = np.concatenate(
        [np.full(94, ROWS[0]), ROWS[:-1], np.full(94, ROWS[-1]), ROWS[:0:-1]]
    )
    return np.column_stack(world(30 + col / 3600, 51 - row / 3600))


CENTER = sh.Polygon(inner_edge())
# Independent Draco grids can round opposite sides away from each other.
# Extend the perimeter under Blosm by 2–3 cm without moving the outer square.
JOIN_EDGE = inner_edge() * (1 - 0.025 / HALF)


def elevation(dem, xz):
    lon, lat = project(xz[:, 0], -xz[:, 1], inverse=True)
    return map_coordinates(
        dem, [(51 - lat) * 3600, (lon - 30) * 3600], order=1, mode="nearest"
    )


def xyz(xz, y):
    return np.column_stack((xz[:, 0], y, xz[:, 1]))


def triangulate(poly):
    rings = [np.array(r.coords)[:-1] for r in [poly.exterior, *poly.interiors]]
    xz = np.vstack(rings)
    ends = np.cumsum([len(r) for r in rings], dtype=np.uint32)
    tris = mapbox_earcut.triangulate_float64(xz, ends).reshape(-1, 3)[:, ::-1]
    return xz, tris, ends


def terrain(dem, left, top):
    axis = np.arange(N + 1) * STEP
    x, z = np.meshgrid(left + axis, top + axis)
    if left == top == -HALF:
        # The source terrain ends on a geographic sample grid, not a projected square.
        border = np.concatenate(
            [
                np.column_stack((x[0], z[0])),
                np.column_stack((x[1:, -1], z[1:, -1])),
                np.column_stack((x[-1, -2::-1], z[-1, -2::-1])),
                np.column_stack((x[-2:0:-1, 0], z[-2:0:-1, 0])),
            ]
        )
        # Zip both boundaries in order. A generic tessellator drops collinear
        # samples, creating height cracks against the adjacent terrain.
        points = np.vstack((border, JOIN_EDGE))
        triangles = []
        start = 0
        for side, count in enumerate((94, 66, 94, 66)):
            i = j = 0
            while i < N or j < count:
                outer = (side * N + i) % len(border)
                inner = len(border) + (start + j) % 320
                if j == count or (i < N and (i + 1) * count <= (j + 1) * N):
                    triangles.append((outer, inner, (outer + 1) % len(border)))
                    i += 1
                else:
                    triangles.append(
                        (outer, inner, len(border) + (start + j + 1) % 320)
                    )
                    j += 1
            start += count
        faces = np.array(triangles)
    else:
        points = np.column_stack((x.ravel(), z.ravel()))
        a = np.arange(len(points)).reshape(x.shape)[:-1, :-1].ravel()
        faces = np.vstack(
            [
                np.column_stack((a, a + N + 1, a + 1)),
                np.column_stack((a + 1, a + N + 1, a + N + 2)),
            ]
        )
    return xyz(points, elevation(dem, points)), faces


class Mesh:
    def __init__(self):
        self.points = []
        self.faces = []
        self.size = 0
        self.colors = []
        self.facades = []

    def add(self, points, faces):
        if len(faces):
            self.points.append(points)
            self.faces.append(faces + self.size)
            self.size += len(points)

    def attributes(self):
        return (
            (np.vstack(self.colors), np.vstack(self.facades) if self.facades else None)
            if self.colors
            else None
        )

    def arrays(self):
        return (
            (np.vstack(self.points), np.vstack(self.faces)) if self.size else ([], [])
        )


def extrude(dem, feature, walls, roofs, solid):
    poly, tags, height, design = feature
    xz, faces, ends = triangulate(sh.orient_polygons(poly))
    base = elevation(dem, xz)
    bottom = number(tags.get("min_height")) or 3.1 * number(
        tags.get("building:min_level")
    )
    ground = float(np.median(base))
    low = ground + bottom if 0 < bottom < height else min(base) - 1
    high = max(ground + height, max(base) + 1)
    roof = xyz(xz, high * np.ones(len(xz)))
    roofs.add(roof, faces)
    if len(faces):
        roofs.colors.append(np.broadcast_to(design[1], (len(roof), 3)))
    n = len(xz)
    a = np.arange(n)
    b = a + 1
    b[ends - 1] = np.r_[0, ends[:-1]]
    vertices = np.vstack((xyz(xz, np.full(n, low)), roof))
    sides = np.vstack(
        (np.column_stack((a, a + n, b)), np.column_stack((b, a + n, b + n)))
    )
    solid.add(vertices, np.vstack((sides, faces + n)))
    # Split corners so Three computes flat wall normals.
    wall = vertices[np.column_stack((a, a + n, b, b + n)).ravel()]
    lengths = np.linalg.norm(xz[b] - xz, axis=1)
    bays = np.where(lengths < 1.3, 0, np.maximum(1, np.rint(lengths / design[2])))
    u = (bays[:, None] * [0, 0, 1, 1]).ravel()
    walls.colors.append(np.broadcast_to(design[0], (len(wall), 3)))
    walls.facades.append(wall_data(u, wall[:, 1], max(ground, low), high, design))
    walls.add(
        wall,
        (4 * a[:, None] + [0, 1, 2, 2, 1, 3]).reshape(-1, 3),
    )


def streets(dem, roads, terrain_points, left, top):
    mesh = Mesh()
    for line, width in roads:
        xz = np.array(sh.segmentize(line, 12).coords)
        delta = np.diff(xz, axis=0)
        normal = (
            delta[:, ::-1]
            * [1, -1]
            * (0.5 * width / np.maximum(0.001, np.linalg.norm(delta, axis=1)))[:, None]
        )
        points = np.vstack(
            (xz[:-1] - normal, xz[:-1] + normal, xz[1:] - normal, xz[1:] + normal)
        )
        a = np.arange(len(delta))
        n = len(a)
        faces = np.vstack(
            (
                np.column_stack((a, a + n, a + 2 * n)),
                np.column_stack((a + 2 * n, a + n, a + 3 * n)),
            )
        )
        if left == top == -HALF:
            heights = elevation(dem, points)  # environment/grade_roads.py drapes these over the border triangles
        else:
            uv = ((points - [left, top]) / STEP).clip(0, N - 1e-8)
            cell = uv.astype(int)
            u, v = (uv - cell).T
            base = cell[:, 0] + (N + 1) * cell[:, 1]
            h = terrain_points[:, 1]
            heights = np.where(
                u + v <= 1,
                h[base] * (1 - u - v) + h[base + 1] * u + h[base + N + 1] * v,
                h[base + N + 2] * (u + v - 1)
                + h[base + 1] * (1 - v)
                + h[base + N + 1] * (1 - u),
            )
        mesh.add(xyz(points, heights + 0.2), faces[:, ::-1])
    return mesh.arrays()


def read_features(path, region):
    buildings, roads, cover = [], [], []
    sh.prepare(region)
    for line in Path(path).open():
        kind, tags, hex_wkb = json.loads(line)
        geom = sh.from_wkb(hex_wkb)
        if not region.intersects(geom):
            continue
        if kind == "district":
            continue
        if kind == "road":
            road = tags.get("highway")
            if road not in (
                "primary",
                "secondary",
                "tertiary",
                "trunk",
                "motorway",
                "residential",
                "unclassified",
                "living_street",
                "pedestrian",
                "service",
                "motorway_link",
                "primary_link",
                "trunk_link",
                "secondary_link",
            ):
                continue
            default = 4 if road in ("service", "living_street") else 7
            width = min(
                28,
                number(tags.get("width")) or number(tags.get("lanes")) * 3.3 or default,
            )
            roads.append((geom, width))
        elif kind != "building":
            cover.append((geom, 2 if kind == "water" else 1))
        else:
            for poly in sh.get_parts(geom if geom.is_valid else geom.buffer(0)):
                if (
                    poly.area >= 1
                    and region.intersects(poly)
                    and not CENTER.contains(poly.representative_point())
                ):
                    buildings.append((poly, tags))
    return buildings, roads, cover


def without_outlines(buildings):
    # Detailed parts supersede an enclosing footprint, but retain uncovered wings.
    parts = [
        poly for poly, tags in buildings if tags.get("building:part", "no") != "no"
    ]
    index = sh.STRtree(parts)
    for poly, tags in buildings:
        if tags.get("building:part", "no") != "no":
            yield poly, tags
            continue
        inside = [
            parts[i]
            for i in index.query(poly)
            if poly.contains(parts[i].representative_point())
        ]
        if inside:
            remainder = poly.difference(sh.union_all(inside))
            for p in sh.get_parts(remainder):
                if p.geom_type == "Polygon" and p.area > max(2, 0.01 * poly.area):
                    yield p, tags
        else:
            yield poly, tags


def layer_mesh(vertices, faces):
    if not len(faces):
        return [], []
    used, ids = np.unique(faces.ravel(), return_inverse=True)
    return vertices[used], ids.reshape(-1, 3)


def run(features, boundary_path, hgt, output):
    folder = Path(output)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((Path("public/world") / "manifest.json").read_text())
    manifest["chunks"] = [next(c for c in manifest["chunks"] if c["id"] == "center")]
    city = boundary(boundary_path)
    dem = (
        np.frombuffer(gzip.open(hgt).read(), ">i2").reshape(3601, 3601).astype(float)
        - DATUM
    )
    tiles = {}
    for i in range(-12, 13):
        for j in range(-12, 16):
            left, top = i * SIZE - HALF, j * SIZE - HALF
            square = sh.box(left, top, left + SIZE, top + SIZE)
            if city.intersects(square):
                tiles[i, j] = square
    region = sh.union_all(list(tiles.values()))
    assert region.covers(city)
    print("Tiles", len(tiles), "city km²", city.area / 1e6, flush=True)
    buildings, roads, cover = read_features(features, region)
    print("Read", len(buildings), len(roads), len(cover), flush=True)
    architecture = Architecture(features)
    buildings = list(without_outlines(buildings))
    by_tile = defaultdict(list)
    counts = Counter()
    in_city = Counter()
    supplemental = 0
    sh.prepare(city)
    for idx, height, source in estimate(buildings):
        poly, tags = buildings[idx]
        pt = poly.representative_point()
        key = ((pt.x + HALF) // SIZE, (pt.y + HALF) // SIZE)
        if key not in tiles:
            key = next(k for k, square in tiles.items() if square.intersects(poly))
        by_tile[key].append((poly, tags, height, architecture.design(pt, tags, height)))
        counts[source] += 1
        supplemental += tags.get("source") == "microsoft"
        if city.covers(pt):
            in_city[source] += 1
    print(counts, flush=True)
    road_index = sh.STRtree([r[0] for r in roads])
    cover_index = sh.STRtree([r[0] for r in cover])
    stats = dict(
        boundary="OSM relation 421866",
        cityKm2=round(city.area / 1e6, 3),
        tileSize=SIZE,
        squares=len(tiles),
        heightSources=dict(counts),
        insideBoundary=dict(in_city),
        microsoftFootprints=supplemental,
        centerBlosmBuildings=1684,
        styles=architecture.styles,
        districts=architecture.districts,
        mappedColors=architecture.mapped,
    )
    for k, (key, square) in enumerate(tiles.items()):
        if k % 25 == 0:
            print(k, key, flush=True)
        left, top, right, bottom = square.bounds
        tile = f"grid_{key[0]}_{key[1]}"
        points, faces = terrain(dem, left, top)
        shapes = sorted(
            [cover[i] for i in cover_index.query(square)], key=lambda x: x[1]
        )
        if shapes:
            pixels = rasterize(
                shapes, out_shape=(N, N), transform=Affine(STEP, 0, left, 0, STEP, top)
            )
            cells = (
                ((points[faces].mean(1)[:, [0, 2]] - [left, top]) / STEP)
                .astype(int)
                .clip(0, N - 1)
            )
            types = pixels[cells[:, 1], cells[:, 0]]
        else:
            types = np.zeros(len(faces))
        visual = {
            name: layer_mesh(points, faces[types == code])
            for code, name in enumerate(["terrain", "park", "water"])
        }
        road_segments = []
        for idx in sorted(road_index.query(square)):
            line, width = roads[idx]
            clipped = line.intersection(square)
            if key == (0, 0):
                clipped = clipped.difference(CENTER)
            for seg in sh.get_parts(clipped):
                if seg.geom_type == "LineString" and seg.length > 0.1:
                    road_segments.append((seg, width))
        visual["road"] = streets(dem, road_segments, points, left, top)
        walls, roofs, solid = Mesh(), Mesh(), Mesh()
        for feature in by_tile[key]:
            extrude(dem, feature, walls, roofs, solid)
        visual.update(wall=walls.arrays(), roof=roofs.arrays())
        collider = dict(terrain=(points, faces), buildings=solid.arrays())
        stem = f"kyiv_{tile}"
        write(
            folder / f"{stem}_visual.glb",
            visual,
            True,
            {"wall": walls.attributes(), "roof": roofs.attributes()},
        )
        write(folder / f"{stem}_collider.glb", collider, False)
        vertices = np.vstack([v for v, f in visual.values() if len(f)])
        bounds = {
            label: dict(zip("xyz", map(int, vals)))
            for label, vals in [
                ("min", np.floor(vertices.min(0))),
                ("max", np.ceil(vertices.max(0))),
            ]
        }
        manifest["chunks"].append(
            dict(
                id=tile,
                name=f"Kyiv {key[0]}, {key[1]}",
                visualUrl=f"/world/{stem}_visual.glb",
                colliderUrl=f"/world/{stem}_collider.glb",
                bounds=bounds,
                surfaceTag="building",
            )
        )
    (folder / "coverage.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False) + "\n"
    )
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    run(*sys.argv[1:])
