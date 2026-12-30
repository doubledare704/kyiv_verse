"""Survey the quarter between Ploshcha Ukrainskykh Heroiv, Palats Sportu and Olimpiiska. Run from the project root:

python tools/kyiv/olimpiiska.py CENTER.osm SOUTH.osm [--plan]

Writes landmarks/olimpiiska_plan.json, the outline of every mapped building with its street fronts, party walls and named shops,
and clears the generic shells of those buildings from the released tiles. The released files can be baked again.
--plan writes the outlines only.
CENTER.osm is the cached Blosm extract. SOUTH.osm is an Overpass export of the buildings, shops and streets south of it.
Outlines, street and shop names are © OpenStreetMap contributors (ODbL).
"""

import json
from pathlib import Path
import sys

import numpy as np
import osmium as osm
import shapely as sh

sys.path.insert(0, str(Path(__file__).parent / "landmarks"))
from exclude import SHAPES, keep_mask, visual
from exclude_landmarks import decode_draco_prim, load_glb, write_glb_preserving_nodes
from extract import factory, projected

WORLD = Path("public/world")
PLAN = Path(__file__).parent / "landmarks/olimpiiska_plan.json"
# The visible part of the district map, x east and z south in game metres.
AREA = sh.box(-905, 562, 215, 1598)
TILES = ("center", "grid_0_0", "grid_0_1")
STREETS = ("primary", "secondary", "tertiary", "residential", "unclassified", "pedestrian", "living_street")
STADIUM = 1641145  # modeled separately, see skyline.py
TRADES = ("restaurant", "cafe", "bar", "pub", "fast_food", "bank", "pharmacy", "post_office", "dentist", "clinic", "ice_cream")
# 45 m blocks on tiny detected footprints (supplement.py) where the map and photos show no tower.
PHANTOMS = ((-737, 1512), (-572, 1205), (-571, 1194), (-523, 1176), (-370, 1550))
BURIED = ("underground", "bridge", "roof", "garage", "garages")


def read(paths):
    buildings, roads, shops = {}, {}, {}
    for path in paths:
        for o in osm.FileProcessor(path).with_locations().with_areas():
            t = o.tags
            try:
                if o.is_area() and "building" in t:
                    if t["building"] not in BURIED and t.get("location") != "underground":
                        buildings[o.orig_id()] = projected(factory.create_multipolygon(o)), dict(t)
                elif o.is_way() and t.get("highway") in STREETS and "name" in t and "tunnel" not in t and len(o.nodes) > 1:
                    roads[o.id] = projected(factory.create_linestring(o)), t["name"]
                elif o.is_node() and "name" in t and ("shop" in t or t.get("amenity") in TRADES):
                    name = t.get("name:uk", t["name"])
                    if len(name) < 21 and not set(name) & set(",#№"):
                        shops[o.id] = projected(factory.create_point(o)), name
            except RuntimeError:
                continue  # incomplete at the edge of the extract
    return buildings, list(roads.values()), list(shops.values())


def outward(a, b):
    """Unit normal out of a ring whose edges run left to right from outside (see kit.Frame)."""
    d = (b - a) / np.linalg.norm(b - a)
    return np.array([-d[1], d[0]])


def look(a, b, own, solids, tree, lines, names):
    """What a wall faces: a street name, True for a party wall, or None for a yard."""
    n, votes = outward(a, b), []
    for t in (0.2, 0.5, 0.8):
        p = a + (b - a) * t
        if any(solids[i].distance(sh.Point(p + n * 0.5)) < 0.15 for i in tree.query(sh.Point(p).buffer(1)) if i != own):
            votes.append(True)
            continue
        ray = sh.LineString([p + n * 0.6, p + n * 34])
        wall = min([solids[i].distance(sh.Point(p)) for i in tree.query(ray, predicate="intersects") if i != own], default=99)
        street = lines.query(ray, predicate="intersects")
        near = min(street, key=lambda i: lines.geometries[i].distance(sh.Point(p)), default=None)
        votes.append(names[near] if near is not None and lines.geometries[near].distance(sh.Point(p)) < wall else None)
    best = max(set(votes), key=votes.count)
    return best if votes.count(best) > 1 else None


def trade(ring, sides, shape, shops):
    """Named shops of every street front as (position 0..1, name), left to right."""
    walls = [sh.LineString(e) for e, s in zip(zip(ring, ring[1:] + ring[:1]), sides) if isinstance(s, str)]
    found = [{} for _ in walls]
    for point, name in shops:
        if walls and shape.distance(point) < 3:
            k = min(range(len(walls)), key=lambda i: walls[i].distance(point))
            if walls[k].distance(point) < 14:
                found[k].setdefault(name, round(walls[k].project(point, normalized=True), 3))
    return [sorted((u, name) for name, u in q.items()) for q in found]


def survey(buildings, roads, shops):
    taken = {int(i) for name in ("khreshchatyk", "gulliver", "parus") for i in SHAPES[name]} | {STADIUM}
    done = sh.union_all([sh.Polygon(r[0]).buffer(-0.5) for name in ("khreshchatyk", "gulliver", "parus") for r in SHAPES[name].values()])
    solids = [g for g, _ in buildings.values()]
    tree = sh.STRtree(solids)
    lines = sh.STRtree([g for g, _ in roads])
    names = [n for _, n in roads]
    plan = {}
    for own, (way, (shape, tags)) in enumerate(buildings.items()):
        middle = shape.representative_point()
        if way in taken or not AREA.contains(middle) or shape.area < 22 or shape.intersection(done).area > shape.area * 0.4:
            continue
        # An outline drawn inside a larger one is a part of that building.
        if any(solids[i].area > shape.area and solids[i].buffer(0.3).covers(shape) for i in tree.query(shape) if i != own):
            continue
        body = max(sh.get_parts(shape), key=lambda g: g.area)
        ring = [np.array(c) for c in body.exterior.simplify(0.25).coords[:-1]]
        if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) > 0:
            ring = ring[::-1]  # same winding as kit.oriented
        sides = [look(a, b, own, solids, tree, lines, names) if np.linalg.norm(b - a) > 2.5 else None
                 for a, b in zip(ring, ring[1:] + ring[:1])]
        entry = dict(ring=np.round(ring, 2).tolist(), sides=sides, holes=[
            np.round(h.coords[:-1], 2).tolist() for h in body.interiors if sh.Polygon(h).area > 40])
        trades = trade(ring, sides, shape, shops)
        if any(trades):
            entry["shops"] = trades
        for key, tag in (("street", "addr:street"), ("number", "addr:housenumber"), ("levels", "building:levels"), ("height", "height"),
                         ("name", "name"), ("kind", "building")):
            if tag in tags:
                entry[key] = tags[tag]
        plan[str(way)] = entry
    return plan


def clear(tile, shapes):
    """Drop the generic shells that stand inside the given outlines from one tile."""
    path = WORLD / f"kyiv_{tile}_visual.glb"
    visual(path, path, shapes, False)
    path = WORLD / f"kyiv_{tile}_collider.glb"
    doc, payload = load_glb(path)
    node = next(n for n in doc["nodes"] if n["name"] == "buildings")
    mesh, _ = decode_draco_prim(doc, payload, doc["meshes"][node["mesh"]]["primitives"][0])
    points, faces = mesh.points.astype(float), mesh.faces
    triangles = points[faces]
    keep = keep_mask(triangles, shapes, True)
    print(tile, "collider triangles removed", int((~keep).sum()), "of", len(keep))
    if keep.all():
        return
    used, ids = np.unique(faces[keep], return_inverse=True)
    write_glb_preserving_nodes(path, {"buildings": (points[used], ids.reshape(-1, 3))}, False, None, doc, payload, {"buildings"})


if __name__ == "__main__":
    buildings, roads, shops = read([a for a in sys.argv[1:] if a != "--plan"])
    plan = survey(buildings, roads, shops)
    PLAN.write_text("{\n" + ",\n".join(f'"{k}":{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in sorted(plan.items(), key=lambda q: int(q[0]))) + "\n}\n")
    print("buildings", len(plan), "with a street front", sum(any(isinstance(s, str) for s in v["sides"]) for v in plan.values()))
    if "--plan" not in sys.argv:
        outlines = [buildings[int(k)][0].buffer(0.8) for k in plan] + [sh.Point(p).buffer(9) for p in PHANTOMS]
        for tile in TILES:
            clear(tile, sh.get_parts(sh.union_all(outlines)).tolist())
