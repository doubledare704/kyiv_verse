"""Prepare the grid tiles that bridges stand on.

python bridge_tiles.py SOURCE_WORLD TARGET_WORLD
SOURCE_WORLD holds the tiles written by ../build.py. Changes, only near modeled bridges:
the river, which follows bumpy radar samples and climbs its banks, becomes level, and the flat road
ribbons that were draped over the water make way for the real decks. Roads and walls on the banks
follow the lower ground. survey.json gets the same levels. Boxes that touch a bridge outline go too:
they are mapped pylons and bridges that the imagery footprints mistook for houses, or in REPLACED.
CUTS lowers ground that would cover a deck.
"""

import json
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import shapely as sh

sys.path.insert(0, str(Path(__file__).parents[1]))
from build import STEP
from center import groups
from glb import DRACO

HERE = Path(__file__).parent
SURVEY = json.loads((HERE / "survey.json").read_text())
WATER = -1.0
# Level from the northernmost to the southernmost bridge, then blending into the original samples.
LEVEL, BLEND = 1500, 2000
# Half of the widest mapped carriageway plus the join between neighboring lanes.
REACH = 8.5
# Water may lap this far up the rim of the center chunk, whose bank is mapped as river.
RIM = 5.5
# A point inside each generic building that a bridge model contains: Dnipro metro station.
REPLACED = [(2389, 438)]
# Radar bumps that would cover a deck: x, z, radius and the height the ground is cut down to.
CUTS = [
    (300, -2890, 45, 3.7),  # Havanskyi, north-east ramp
    (3420, 3600, 45, 8.6), (5100, 2910, 45, 6.4), (5190, 2880, 45, 7.0),  # Darnytskyi
    (15, -3315, 65, 8.4), (2745, -3495, 45, 1.0),  # Podilskyi
    (3105, 120, 35, 8.2),  # Metro, east end
    (2855, 5100, 50, 5.9),  # Pivdennyi, west viaducts
]
GROUND = ("terrain", "park", "water")
SEMANTICS = {0: "POSITION", 2: "COLOR_0", 4: "_FACADE"}
# Grid corner stored at [0, 0] of the height arrays; they cover the whole city.
ORIGIN = np.array((-950, -950))


def rewrite(source, target, edit):
    """Re-encode the layers for which edit(name, points, faces, facade) returns new points and faces."""
    raw = source.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc, payload = json.loads(raw[20 : 20 + size]), raw[28 + size :]
    blobs = [payload[v.get("byteOffset", 0) :][: v["byteLength"]] for v in doc["bufferViews"]]
    changed = False
    for node in doc["nodes"]:
        prim = doc["meshes"][node["mesh"]]["primitives"][0]
        ext = prim["extensions"][DRACO]
        mesh = DracoPy.decode(blobs[ext["bufferView"]])
        extra = {k: mesh.get_attribute_by_unique_id(i)["data"].copy()
                 for k, i in ext["attributes"].items() if k != "POSITION"}
        new = edit(node["name"], mesh.points.astype(float), mesh.faces, extra.get("_FACADE"))
        if new is None:
            continue
        used, index = np.unique(new[1].ravel(), return_inverse=True)
        # Same lattice as glb.write, so untouched corners keep their exact position.
        points = np.ascontiguousarray(np.rint(new[0][used] * 512) / 512, np.float32)
        faces = np.ascontiguousarray(index.reshape(-1, 3), np.uint32)
        more = {}
        if "COLOR_0" in extra:
            more["colors"] = np.ascontiguousarray(extra["COLOR_0"][used])
        if "_FACADE" in extra:
            more["generic_attributes"] = {1: np.ascontiguousarray(extra["_FACADE"][used])}
        blob = DracoPy.encode(points, faces, quantization_bits=21, compression_level=5,
                              quantization_origin=np.floor(points.min(0)).astype(float),
                              quantization_range=(2**21 - 1) / 512, **more)
        back = DracoPy.decode(blob)
        assert len(faces) - len(back.faces) <= max(5, len(faces) * 0.001), (source, node["name"])
        blobs[ext["bufferView"]] = blob
        ext["attributes"] = {SEMANTICS[a["attribute_type"]]: a["unique_id"] for a in back.attributes}
        for accessor in prim["attributes"].values():
            doc["accessors"][accessor]["count"] = len(back.points)
        doc["accessors"][prim["attributes"]["POSITION"]].update(
            min=back.points.min(0).tolist(), max=back.points.max(0).tolist())
        doc["accessors"][prim["indices"]]["count"] = int(back.faces.size)
        changed = True
    if not changed:
        return False
    binary = bytearray()
    for view, blob in zip(doc["bufferViews"], blobs):
        view.update(byteOffset=len(binary), byteLength=len(blob))
        binary += blob + bytes(-len(blob) % 4)
    doc["buffers"] = [dict(byteLength=len(binary))]
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    target.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(text) + len(binary), len(text), b"JSON")
                       + text + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
    return True


def layers(path, names):
    found = {}
    rewrite(path, None, lambda n, p, f, _: found.update({n: p[f]}) if n in names else None)
    return found


def mistaken(files):
    """Plans of generic buildings that stand in a bridge outline."""
    outlines = [sh.Polygon(next(iter(b["lines"].values()))) for b in SURVEY.values()]
    outlines = sh.union_all(outlines + [sh.Point(p).buffer(1) for p in REPLACED])
    sh.prepare(outlines)
    found = []
    for path in files:
        for tri in layers(path, ("roof",)).values():
            plan = sh.polygons(tri[:, :, [0, 2]])
            hit = outlines.intersects(plan)
            if hit.any():
                shells = [sh.union_all(plan[ids]) for ids in groups(tri) if hit[ids].any()]
                found += [s.buffer(0.05) for s in shells if s.intersection(outlines).area > 1]
    print("dropped", [f"{p.centroid.x:.0f},{p.centroid.y:.0f}" for p in found])
    return sh.union_all(found)


def lattice(xz):
    """Terrain grid indices, and which positions sit on that grid. Tile (0, 0) joins the center off it."""
    index = np.rint(xz / STEP).astype(int)
    return index - ORIGIN, (np.abs(xz - index * STEP) < 0.01).all(-1)


def surfaces(files):
    """Terrain heights by grid corner, before and after leveling the river near bridges."""
    old = np.full((1900, 1900), np.nan)
    water = []
    for path in files:
        for name, tri in layers(path, GROUND).items():
            index, exact = lattice(tri[:, :, [0, 2]])
            old[tuple(index[exact].T)] = tri[exact][:, 1]
            if name == "water":
                water.append(index[exact.all(1)])
    keys, index = np.unique(np.vstack(water).reshape(-1, 2), axis=0, return_inverse=True)
    index = index.reshape(-1, 3)
    pairs = np.vstack((index[:, :2], index[:, 1:]))
    _, group = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(len(keys),) * 2), False)
    river = keys[group == np.bincount(group).argmax()]
    bridges = sh.union_all([sh.LineString(l) for b in SURVEY.values() for l in b["lines"].values()])
    away = sh.distance(bridges, sh.points((river + ORIGIN) * STEP))
    keep = np.clip((away - LEVEL) / (BLEND - LEVEL), 0, 1)
    new = old.copy()
    at = tuple(river.T)
    new[at] = WATER + (old[at] - WATER) * keep
    return old, new


def cut(grid):
    """A copy with the ground lowered around bridge ends. Models are fitted to the ground before this."""
    grid = grid.copy()
    for x, z, radius, top in CUTS:
        i, j = np.indices((7, 7)).reshape(2, -1) + np.rint(np.array((x, z)) / STEP).astype(int)[:, None] - ORIGIN[:, None] - 3
        near = np.hypot((i + ORIGIN[0]) * STEP - x, (j + ORIGIN[1]) * STEP - z) <= radius
        grid[i[near], j[near]] = np.minimum(grid[i[near], j[near]], top)
    return grid


def banks(path):
    """Water triangles that climb the rim of the center, which stays as it is: they become shore."""
    tri = layers(path, ("water",)).get("water", np.empty((0, 3, 3)))
    rim = ~lattice(tri[:, :, [0, 2]])[1]
    steep = (rim & (tri[:, :, 1] > WATER + RIM)).any(1)
    return steep, tri[steep].reshape(-1, 3)


def height(grid, xz):
    """Surface height at any position, along the terrain's own triangles."""
    cell = np.floor(xz / STEP).astype(int)
    u, v = (xz / STEP - cell).T
    i, j = (cell - ORIGIN).T
    return np.where(u + v <= 1, grid[i, j] * (1 - u - v) + grid[i + 1, j] * u + grid[i, j + 1] * v,
                    grid[i + 1, j + 1] * (u + v - 1) + grid[i + 1, j] * (1 - v) + grid[i, j + 1] * (1 - u))


def drape(old, new, points, faces):
    """Move road ribbons with the ground, then lift them clear of the steeper banks."""
    plan = points[:, [0, 2]]
    move = np.nan_to_num(height(new, plan) - height(old, plan))
    points[:, 1] += move
    weights = np.array([(a, b, 6 - a - b) for a in range(7) for b in range(7 - a)]) / 6
    tri = points[faces[np.abs(move[faces]).max(1) > 0]]
    if not len(tri):
        return False
    spots = np.einsum("sk,tkc->tsc", weights, tri)
    gap = np.nan_to_num(height(new, spots[:, :, [0, 2]].reshape(-1, 2)).reshape(spots.shape[:2]) + 0.12 - spots[:, :, 1])
    lift = {}
    for corners, need in zip(np.rint(tri[:, :, [0, 2]] * 8).astype(int).tolist(), gap.max(1).tolist()):
        for corner in map(tuple, corners):
            lift[corner] = max(lift.get(corner, 0.0), need)
    points[:, 1] += [lift.get(tuple(c), 0.0) for c in np.rint(plan * 8).astype(int).tolist()]
    return True


def deepen(old, new, points, facade):
    """Extend walls down to the lowered ground, continuing their floor coordinate."""
    before, after = height(old, points[:, [0, 2]]), height(new, points[:, [0, 2]])
    # Upper building parts start above the ground on purpose and stay there.
    low = np.flatnonzero((after < before - 0.01) & (points[:, 1] <= before + 0.3) & (points[:, 1] > after - 0.2))
    if not len(low):
        return False
    if facade is not None:
        column = lambda i: (*points[i, [0, 2]].tolist(), *facade[i, 2:].tolist())
        top = {column(i): i for i in np.argsort(points[:, 1], kind="stable").tolist()}
        for i in low.tolist():
            j = top[column(i)]
            slope = (float(facade[j, 1]) - facade[i, 1]) / (points[j, 1] - points[i, 1])
            facade[i, 1] = round(max(0, facade[i, 1] + slope * (after[i] - 1 - points[i, 1])))
    points[low, 1] = after[low] - 1
    return True


def on_bridge(tri, line):
    """Ribbon triangles whose corners hug the way and whose long side runs along it."""
    path = sh.LineString(line)
    plan = tri[:, :, [0, 2]]
    ids = np.flatnonzero(((plan > line.min(0) - REACH) & (plan < line.max(0) + REACH)).all((1, 2)))
    ids = ids[(sh.distance(path, sh.points(plan[ids])) < REACH).all(1)]
    if not len(ids):
        return ids
    at = sh.line_locate_point(path, sh.points(plan[ids].mean(1)))
    a, b = (sh.get_coordinates(sh.line_interpolate_point(path, np.clip(at + d, 0, path.length))) for d in (-1, 1))
    way = (b - a) / np.linalg.norm(b - a, axis=1)[:, None]
    side = plan[ids] - np.roll(plan[ids], 1, axis=1)
    side /= np.maximum(1e-9, np.linalg.norm(side, axis=2))[:, :, None]
    return ids[np.abs((side * way[:, None]).sum(2)).max(1) > 0.996]


def run(source, target):
    source, target = Path(source), Path(target)
    files = sorted(source.glob("kyiv_grid_*_visual.glb"))
    old, level = surfaces(files)
    new = cut(level)
    gone = mistaken(files)
    sh.prepare(gone)
    # The first way of each bridge is its outline.
    lines = [np.array(l) for b in SURVEY.values() for l in list(b["lines"].values())[1:]]
    counts = dict(files=0, corners=int((np.abs(new - old) > 0).sum()), ribbons=0)

    def edit(name, points, faces, facade):
        if name in GROUND:
            index, exact = lattice(points[:, [0, 2]])
            moved = points[:, 1].copy()
            moved[exact] = new[tuple(index[exact].T)]
            if np.abs(moved - points[:, 1]).max() < 0.002:
                return None
            points[:, 1] = moved
            if name == "water":
                faces = faces[~shore]
            if name == "terrain" and shore.any():
                index, exact = lattice(slope[:, [0, 2]])
                slope[exact, 1] = new[tuple(index[exact].T)]
                points, faces = np.vstack((points, slope)), np.vstack(
                    (faces, len(points) + np.arange(len(slope)).reshape(-1, 3)))
            return points, faces
        if name == "road":
            drop = np.zeros(len(faces), bool)
            for line in lines:
                drop[on_bridge(points[faces], line)] = True
            faces = faces[~drop]
            if not drape(old, new, points, faces) and not drop.any():
                return None
            counts["ribbons"] += int(drop.sum())
            return points, faces
        if name not in ("wall", "roof", "buildings"):
            return None
        keep = ~gone.contains(sh.points(points[:, [0, 2]]))[faces].all(1)
        lower = name != "roof" and deepen(old, new, points, facade)
        return (points, faces[keep]) if lower or not keep.all() else None

    for file in files:
        for path in (file, file.with_name(file.name.replace("visual", "collider"))):
            shore, slope = banks(path)
            counts["files"] += rewrite(path, target / path.name, edit)
    for bridge in SURVEY.values():
        x, z = np.rint(np.array(bridge["origin"]) / STEP).astype(int) - ORIGIN
        rows, columns = len(bridge["heights"]), len(bridge["heights"][0])
        known = level[x : x + columns, z : z + rows].T
        bridge["heights"] = np.where(np.isnan(known), bridge["heights"], known).round(2).tolist()
    (HERE / "survey.json").write_text(json.dumps(SURVEY, separators=(",", ":")) + "\n")
    print(counts)


if __name__ == "__main__":
    run(*sys.argv[1:])
