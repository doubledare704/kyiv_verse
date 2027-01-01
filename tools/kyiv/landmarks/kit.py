"""Small architectural modeling kit on top of bpy.

Authoring uses game metres: x east, y up, z south. Blender stores (x, -z, y), which
the glTF exporter turns back into game coordinates. Every face corner carries _FACADE
(bay, floor, floor count, style * 256 + seed) in the encoding of ../architecture.py.
"""

from functools import lru_cache
import json
import math
import os
from pathlib import Path

import bpy
import numpy as np

HERE = Path(__file__).parent
WORLD = Path(os.environ.get("KYIV_WORLD") or HERE.parents[2] / "public/world")
FOOTPRINTS = json.loads((HERE / "footprints.json").read_text())

# Styles 12+ are landmark surfaces in wash.frag.
GLASS, WINDOW, PLAIN, MASONRY = 12, 13, 14, 15

# Artist-selected sRGB. Weave, gloss and glow live in src/render/materialBinder.ts.
PALETTE = dict(
    landmark_glass_blue="5b86a6",
    landmark_glass_green="4f8f92",
    landmark_glass_dark="2c3946",
    landmark_stone_light="c6bcab",
    landmark_stone_warm="bd9a70",
    landmark_stone_shade="93775a",
    landmark_plaster="cba66c",
    landmark_concrete="b9b8b4",
    landmark_loggia="8e8d8c",
    landmark_metal="a7aeb4",
    landmark_metal_dark="4a5158",
    landmark_gold="a87420",
    landmark_bronze="46564a",
    landmark_roof="6d6f73",
    landmark_roof_tile="8d5446",
    landmark_window="3a4a58",
    landmark_emissive="ffe2a8",
    landmark_emissive_blue="5cc4ff",
    landmark_emissive_green="7dffb0",
    landmark_screen="17191f",
    landmark_granite="4a4644",
    landmark_signage="f2cf3a",
    landmark_signage_blue="4aa3e8",
    landmark_paving="8f8a84",
    landmark_lawn="5d8a48",
    landmark_spruce="2f5a40",
    landmark_water="4a86a0",
    landmark_asphalt="45454b",
    landmark_marking="e6e3d8",
    landmark_ballast="7d7468",
    landmark_steel_white="dfe3e4",
    landmark_steel_grey="8d969b",
    landmark_concrete_dark="86837c",
)


def linear(value):
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def material(name):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    rgb = [linear(v) for v in bytes.fromhex(PALETTE[name])]
    mat.use_nodes = True
    mat.use_backface_culling = True
    node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node.inputs["Base Color"].default_value = (*rgb, 1)
    node.inputs["Roughness"].default_value = 0.25 if "glass" in name else 0.8
    mat.diffuse_color = (*rgb, 1)
    return mat


@lru_cache(None)
def _terrain(tile):
    # The visible mesh, because the collider splits the same grid along other diagonals.
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(WORLD / f"kyiv_{tile}_visual.glb"))
    loaded = [o for o in bpy.data.objects if o not in before]
    # The grid tiles cut parks and water out of their terrain.
    names = ("Kyiv_Terrain",) if tile == "center" else ("terrain", "park", "water")
    tri = []
    for land in (o for o in loaded if o.name.startswith(names)):
        land.data.calc_loop_triangles()
        points = np.array([land.matrix_world @ v.co for v in land.data.vertices])
        index = np.array([t.vertices for t in land.data.loop_triangles])
        tri.append(np.stack([points[:, 0], points[:, 2], -points[:, 1]], 1)[index])
    tri = np.concatenate(tri)
    for obj in loaded:
        bpy.data.objects.remove(obj)
    bpy.data.orphans_purge(do_recursive=True)
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    det = e1[:, 0] * e2[:, 2] - e1[:, 2] * e2[:, 0]
    keep = np.abs(det) > 1e-6
    return tri[keep, 0], e1[keep], e2[keep], det[keep]


def ground(x, z):
    """Visible terrain height below a game position, in the center or the tiles south of it."""
    for tile in ("center", "grid_0_0", "grid_0_1", "grid_0_-1", "grid_1_0"):
        a, e1, e2, det = _terrain(tile)
        dx, dz = x - a[:, 0], z - a[:, 2]
        s = (dx * e2[:, 2] - dz * e2[:, 0]) / det
        t = (e1[:, 0] * dz - e1[:, 2] * dx) / det
        hits = np.flatnonzero((s >= -1e-6) & (t >= -1e-6) & (s + t <= 1 + 1e-6))
        if len(hits):
            hit = hits[0]
            return float(a[hit, 1] + s[hit] * e1[hit, 1] + t[hit] * e2[hit, 1])
    raise ValueError(f"no terrain at {x:.0f}, {z:.0f}")


def footprint(group, way):
    return oriented([tuple(p) for p in FOOTPRINTS[group][str(way)][0]])


def oriented(poly):
    """Order a ring so each edge, seen from outside, runs left to right."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in edges(poly))
    return list(poly) if area < 0 else list(poly)[::-1]


def edges(poly, closed=True):
    return list(zip(poly, poly[1:] + poly[:1] if closed else poly[1:]))


def clip(poly, point, normal):
    """Keep the side of a line its normal points to."""
    side = lambda p: (p[0] - point[0]) * normal[0] + (p[1] - point[1]) * normal[1]
    out = []
    for a, b in edges(poly):
        sa, sb = side(a), side(b)
        if sa >= 0:
            out.append(a)
        if sa * sb < 0:
            out.append(lerp(a, b, sa / (sa - sb)))
    return out


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def dist(a, b):
    return math.dist(a, b)


def offset(poly, amount, closed=True):
    """Miter offset outward (positive) for an oriented ring or open left-to-right line."""
    out = []
    n = len(poly)
    for i, p in enumerate(poly):
        before = poly[i - 1] if closed or i else None
        after = poly[(i + 1) % n] if closed or i < n - 1 else None
        normals = []
        for a, b in ((before, p), (p, after)):
            if a and b:
                length = dist(a, b)
                normals.append((-(b[1] - a[1]) / length, (b[0] - a[0]) / length))
        nx = sum(v[0] for v in normals) / len(normals)
        nz = sum(v[1] for v in normals) / len(normals)
        scale = amount / max(0.25, nx * nx + nz * nz)
        out.append((p[0] + nx * scale, p[1] + nz * scale))
    return out


def smooth_line(points, step):
    """Centripetal-style resample of an open curve through its survey points."""
    pts = [np.array(p, float) for p in points]
    pts = [2 * pts[0] - pts[1], *pts, 2 * pts[-1] - pts[-2]]
    dense = []
    for a, b, c, d in zip(pts, pts[1:], pts[2:], pts[3:]):
        for t in np.linspace(0, 1, 12, endpoint=False):
            dense.append(
                0.5
                * (
                    2 * b
                    + (c - a) * t
                    + (2 * a - 5 * b + 4 * c - d) * t**2
                    + (3 * b - a - 3 * c + d) * t**3
                )
            )
    dense = np.array([*dense, pts[-2]])
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
    at = np.linspace(0, run[-1], max(2, round(run[-1] / step) + 1))
    return [(float(np.interp(s, run, dense[:, 0])), float(np.interp(s, run, dense[:, 1]))) for s in at]


def circle(cx, cz, r, n, start=0.0):
    return oriented(
        [
            (cx + r * math.cos(start + 2 * math.pi * i / n), cz + r * math.sin(start + 2 * math.pi * i / n))
            for i in range(n)
        ]
    )


class Frame:
    """Facade coordinates: u right, y up, w out of the wall, seen from outside."""

    def __init__(self, p, q, y=0.0):
        self.length = dist(p, q)
        self.p, self.y = p, y
        self.u = ((q[0] - p[0]) / self.length, (q[1] - p[1]) / self.length)
        self.w = (-self.u[1], self.u[0])

    def plan(self, u, w=0.0):
        return (
            self.p[0] + self.u[0] * u + self.w[0] * w,
            self.p[1] + self.u[1] * u + self.w[1] * w,
        )

    def __call__(self, u, y, w=0.0):
        x, z = self.plan(u, w)
        return (x, self.y + y, z)


class Part:
    """Accumulates faces, then becomes one editable Blender object."""

    def __init__(self, name, lod, seed=7):
        self.name, self.lod, self.seed = name, lod, seed
        self.points, self.faces, self.slots = [], [], []
        self.smooth, self.facade, self.names = [], [], []

    def face(self, points, mat, style=PLAIN, uv=None, floors=1, smooth=False):
        start = len(self.points)
        self.points.extend(points)
        self.faces.append(range(start, start + len(points)))
        if mat not in self.names:
            self.names.append(mat)
        self.slots.append(self.names.index(mat))
        self.smooth.append(smooth)
        tail = (floors, style * 256 + self.seed)
        for u, v in uv or [(0, 0)] * len(points):
            self.facade.append((u * 128, v * 128 + 8192, *tail))

    def wall(self, p, q, y0, y1, mat, style=PLAIN, bays=(0, 1), rows=(0, 1), floors=1, smooth=False):
        """Quad seen from outside with p on the left."""
        self.face(
            [(p[0], y0, p[1]), (q[0], y0, q[1]), (q[0], y1, q[1]), (p[0], y1, p[1])],
            mat, style,
            [(bays[0], rows[0]), (bays[1], rows[0]), (bays[1], rows[1]), (bays[0], rows[1])],
            floors, smooth,
        )

    def cap(self, poly, y, mat, up=True):
        ring = [(x, y, z) for x, z in poly]
        self.face(ring if up else ring[::-1], mat)

    def prism(self, poly, y0, y1, mat, top=None, bottom=None, closed=True, smooth=False, **facade):
        """Walls along a ring. facade: width, floors, style draws bays in the shader."""
        run = 0.0
        width = facade.get("width")
        for a, b in edges(poly, closed):
            if width:
                step = dist(a, b) / width
                step = step if smooth else max(1, round(step))
                floors = facade["floors"]
                base = facade.get("base", 0)
                self.wall(a, b, y0, y1, mat, facade["style"], (run, run + step),
                          (base, floors), floors, smooth)
                run += step
            else:
                self.wall(a, b, y0, y1, mat, smooth=smooth)
        if top:
            self.cap(poly, y1, top)
        if bottom:
            self.cap(poly, y0, bottom, up=False)

    def box(self, frame, u0, u1, y0, y1, w0, w1, mat, skip="", top=None):
        """skip lists hidden sides: l r b(ack) f(ront) t(op) u(nderside)."""
        f = frame
        sides = dict(
            f=[(u0, y0, w1), (u1, y0, w1), (u1, y1, w1), (u0, y1, w1)],
            b=[(u1, y0, w0), (u0, y0, w0), (u0, y1, w0), (u1, y1, w0)],
            l=[(u0, y0, w0), (u0, y0, w1), (u0, y1, w1), (u0, y1, w0)],
            r=[(u1, y0, w1), (u1, y0, w0), (u1, y1, w0), (u1, y1, w1)],
            t=[(u0, y1, w1), (u1, y1, w1), (u1, y1, w0), (u0, y1, w0)],
            u=[(u0, y0, w0), (u1, y0, w0), (u1, y0, w1), (u0, y0, w1)],
        )
        for key, ring in sides.items():
            if key not in skip:
                self.face([f(*p) for p in ring], top if key == "t" and top else mat)

    def sweep(self, poly, y, profile, mat, closed=True):
        """Sweep (out, up) points, listed bottom to top, along a plan line."""
        rings = [offset(poly, out, closed) for out, _ in profile]
        for (r0, (_, h0)), (r1, (_, h1)) in zip(zip(rings, profile), zip(rings[1:], profile[1:])):
            for (a, b), (c, d) in zip(edges(r0, closed), edges(r1, closed)):
                self.face([(a[0], y + h0, a[1]), (b[0], y + h0, b[1]),
                           (d[0], y + h1, d[1]), (c[0], y + h1, c[1])], mat)

    def lathe(self, cx, cz, profile, n, mat, smooth=True, flute=0.0, squash=(1, 1)):
        """Revolve (radius, y) points listed bottom to top."""
        rings = []
        for r, y in profile:
            ring = []
            for i in range(n):
                a = 2 * math.pi * i / n
                k = r * (1 - flute * (i % 2))
                ring.append((cx + k * math.cos(a) * squash[0], y, cz - k * math.sin(a) * squash[1]))
            rings.append(ring)
        for (lo, a), (hi, b) in zip(zip(rings, profile), zip(rings[1:], profile[1:])):
            for i in range(n):
                j = (i + 1) % n
                if a[0] < 1e-4:
                    self.face([lo[i], hi[j], hi[i]], mat, smooth=smooth)
                elif b[0] < 1e-4:
                    self.face([lo[i], lo[j], hi[i]], mat, smooth=smooth)
                else:
                    self.face([lo[i], lo[j], hi[j], hi[i]], mat, smooth=smooth)

    def beam(self, a, b, size, mat, n=4):
        """Straight strut between two game points."""
        a, b = np.array(a, float), np.array(b, float)
        axis = (b - a) / np.linalg.norm(b - a)
        side = np.cross(axis, (0, 1, 0) if abs(axis[1]) < 0.9 else (1, 0, 0))
        side /= np.linalg.norm(side)
        other = np.cross(axis, side)
        ring = [
            (side * math.cos(t) + other * math.sin(t)) * size / 2
            for t in (2 * math.pi * (i + 0.5) / n for i in range(n))
        ]
        for i in range(n):
            j = (i + 1) % n
            self.face([tuple(a + ring[i]), tuple(a + ring[j]), tuple(b + ring[j]), tuple(b + ring[i])], mat)
        self.face([tuple(b + r) for r in ring], mat)

    def openings(self, frame, u0, u1, y0, y1, cols, rows, wall, depth=0.3,
                 pane="landmark_window", reveal="landmark_stone_shade", skip=(), sill=None):
        """A masonry wall with a regular grid of windows.

        LOD0 recesses each pane, LOD1 keeps it flush, LOD2 leaves one shaded quad.
        cols and rows are (from, to) in frame metres.
        """
        f = frame
        def quad(a, b, c, d, mat, w=0.0, **kw):
            self.face([f(a, c, w), f(b, c, w), f(b, d, w), f(a, d, w)], mat, **kw)
        if self.lod == 2:
            quad(u0, u1, y0, y1, wall, style=MASONRY, floors=len(rows),
                 uv=[(0, 0), (len(cols), 0), (len(cols), len(rows)), (0, len(rows))])
            return
        at = u0
        for i, (a, b) in enumerate(cols):
            quad(at, a, y0, y1, wall)
            at = b
            low = y0
            for j, (c, d) in enumerate(rows):
                if (i, j) in skip:
                    continue
                quad(a, b, low, c, wall)
                low = d
                back = -depth if self.lod == 0 else 0.0
                e = 0.004
                quad(a, b, c, d, pane, back, style=WINDOW, floors=len(rows),
                     uv=[(i + e, j + e), (i + 1 - e, j + e), (i + 1 - e, j + 1 - e), (i + e, j + 1 - e)])
                if self.lod == 0:
                    self.face([f(a, c, 0), f(b, c, 0), f(b, c, back), f(a, c, back)], reveal)
                    self.face([f(a, d, back), f(b, d, back), f(b, d, 0), f(a, d, 0)], reveal)
                    self.face([f(a, c, 0), f(a, c, back), f(a, d, back), f(a, d, 0)], reveal)
                    self.face([f(b, c, back), f(b, c, 0), f(b, d, 0), f(b, d, back)], reveal)
                    if sill:
                        self.box(f, a - 0.12, b + 0.12, c - 0.16, c, 0, 0.16, sill, "bu")
            quad(a, b, low, y1, wall)
        quad(at, u1, y0, y1, wall)

    def arch(self, frame, u0, u1, y0, y1, a, b, spring, wall, depth=1.0,
             reveal="landmark_stone_shade", pane=None, n=8, base=None, w=0.0):
        """Wall bay [u0, u1] with a round-headed opening [a, b]; spring is the arch start."""
        f = frame
        base = y0 if base is None else base
        c, r = (a + b) / 2, (b - a) / 2
        n = n if self.lod == 0 else max(4, n // 2)
        arc = [(c - r * math.cos(math.pi * i / n), spring + r * math.sin(math.pi * i / n)) for i in range(n + 1)]
        def quad(p0, p1, q1, q0):
            self.face([f(*p0, w), f(*p1, w), f(*q1, w), f(*q0, w)], wall)
        quad((u0, y0), (a, y0), (a, y1), (u0, y1))
        quad((b, y0), (u1, y0), (u1, y1), (b, y1))
        if base > y0:
            quad((a, y0), (b, y0), (b, base), (a, base))
        for p, q in zip(arc, arc[1:]):
            quad(p, q, (q[0], y1), (p[0], y1))
        ring = [(a, base), *arc, (b, base)]
        for p, q in zip(ring, ring[1:]):
            self.face([f(*q, w), f(*p, w), f(*p, w - depth), f(*q, w - depth)], reveal)
        if pane:
            hi = spring + r
            self.face([f(*p, w - depth) for p in ring[::-1]], pane, WINDOW,
                      [((p[0] - a) / (b - a) * 0.99 + 0.005, (p[1] - base) / (hi - base) * 0.99 + 0.005)
                       for p in ring[::-1]])

    def text(self, value, frame, u, y, height, mat, depth=0.25, w=0.3, align="CENTER"):
        """Extruded lettering facing out of a frame."""
        curve = bpy.data.curves.new("sign", "FONT")
        curve.body, curve.size, curve.align_x = value, height * 1.4, align
        curve.extrude = depth / 2 if self.lod == 0 else 0
        curve.resolution_u = 2 if self.lod == 0 else 1
        obj = bpy.data.objects.new("sign", curve)
        bpy.context.scene.collection.objects.link(obj)
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        for poly in mesh.polygons:
            pts = [mesh.vertices[i].co for i in poly.vertices]
            self.face([frame(u + p.x, y + p.y, w + p.z) for p in pts], mat)
        bpy.data.objects.remove(obj)
        bpy.data.curves.remove(curve)

    def finish(self, collection):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(x, -z, y) for x, y, z in self.points], [], self.faces)
        for name in self.names:
            mesh.materials.append(material(name))
        mesh.polygons.foreach_set("material_index", self.slots)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        data = mesh.attributes.new("_FACADE", "FLOAT_COLOR", "CORNER")
        data.data.foreach_set("color", np.array(self.facade, np.float32).ravel())
        # Weld shared corners so curved walls shade smoothly; sharp faces stay flat.
        import bmesh

        bm = bmesh.new()
        bm.from_mesh(mesh)
        flat = [f for f in bm.faces if f.calc_area() < 1e-6]
        bmesh.ops.delete(bm, geom=flat, context="FACES")
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)
        return obj


def cells(start, end, count, width):
    """count equal bays between start and end, each with a centered opening."""
    bay = (end - start) / count
    return [(start + bay * (i + 0.5) - width / 2, start + bay * (i + 0.5) + width / 2) for i in range(count)]


def railing(part, line, y, height=1.1, step=2.5, mat="landmark_metal", closed=False):
    """Open balustrade: posts and two rails, only in the closest detail level."""
    if part.lod:
        return
    for a, b in edges(line, closed):
        n = max(1, round(dist(a, b) / step))
        for i in range(n):
            p = lerp(a, b, i / n)
            part.beam((p[0], y, p[1]), (p[0], y + height, p[1]), 0.08, mat)
        for h in (height, height * 0.5):
            part.beam((a[0], y + h, a[1]), (b[0], y + h, b[1]), 0.07, mat)


def mast(part, x, z, y0, y1, width, red="landmark_signage"):
    """Lattice antenna, a single strut far away."""
    if part.lod:
        part.beam((x, y0, z), (x, y1, z), width * 0.6, "landmark_metal", 3)
        return
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    n = max(3, round((y1 - y0) / (width * 1.6)))
    def at(k, i):
        s = width / 2 * (1 - 0.6 * i / n)
        return (x + corners[k % 4][0] * s, y0 + (y1 - y0) * i / n, z + corners[k % 4][1] * s)
    for k in range(4):
        part.beam(at(k, 0), at(k, n), 0.12, "landmark_metal")
        for i in range(n):
            part.beam(at(k, i), at(k + 1, i + 1), 0.07, "landmark_metal", 3)


def drape(part, poly, lift, mat):
    """Pave a polygon parallel to the terrain, cut along the terrain's own triangles."""
    a, e1, e2, _ = _terrain("center")
    corners = np.stack([a, a + e1, a + e2], 1)
    xs, zs = [p[0] for p in poly], [p[1] for p in poly]
    near = (
        (corners[:, :, 0].max(1) > min(xs)) & (corners[:, :, 0].min(1) < max(xs))
        & (corners[:, :, 2].max(1) > min(zs)) & (corners[:, :, 2].min(1) < max(zs))
    )
    for tri in corners[near]:
        plan = oriented([(p[0], p[2]) for p in tri])
        piece = poly
        for p, q in edges(plan):
            piece = clip(piece, p, (q[1] - p[1], -(q[0] - p[0])))
            if len(piece) < 3:
                break
        else:
            normal = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            height = lambda x, z: tri[0][1] - (normal[0] * (x - tri[0][0]) + normal[2] * (z - tri[0][2])) / normal[1]
            part.face([(x, height(x, z) + lift, z) for x, z in piece], mat)


def planter(part, poly, height, wall, fill, step=5.0):
    """Raised bed or curb whose rim follows the ground."""
    ring = []
    for a, b in edges(poly):
        n = max(1, round(dist(a, b) / step))
        ring += [lerp(a, b, i / n) for i in range(n)]
    for a, b in edges(ring):
        ya, yb = ground(*a), ground(*b)
        part.face([(a[0], ya - 0.4, a[1]), (b[0], yb - 0.4, b[1]), (b[0], yb + height, b[1]), (a[0], ya + height, a[1])], wall)
    drape(part, poly, height, fill)


def dentils(part, line, y, step, size, out, mat, closed=True):
    """Row of cornice brackets, closest detail level only."""
    if part.lod:
        return
    for a, b in edges(line, closed):
        f = Frame(a, b)
        for u, v in cells(0, f.length, max(1, round(f.length / step)), size):
            part.box(f, u, v, y, y + size * 1.2, 0, out, mat, "bt")


def elevation(part, a, b, y0, y1, wall, bay, width, first, pitch, height, pair=0.0, count=None, **kw):
    """Regular masonry front: rows of windows every pitch metres, from the first sill up."""
    f = Frame(a, b)
    if f.length < bay * 0.75:
        part.wall(a, b, y0, y1, wall)
        return
    cols = cells(0, f.length, max(1, round(f.length / bay)), width)
    if pair:
        cols = [c for l, r in cols for c in ((l, (l + r - pair) / 2), ((l + r + pair) / 2, r))]
    rows = []
    y = first
    while y + height < y1 - 0.3 and (count is None or len(rows) < count):
        rows.append((y, y + height))
        y += pitch
    part.openings(f, 0, f.length, y0, y1, cols, rows, wall, **kw)


def body(part, frame, sections, n, mat, smooth=True):
    """Loft ellipses (u, y, w, radius_u, radius_w), listed bottom to top, for sculpture."""
    rings = []
    for u, y, w, ru, rw in sections:
        rings.append([
            frame(u + ru * math.cos(t), y, w + rw * math.sin(t))
            for t in (2 * math.pi * i / n for i in range(n))
        ])
    for lo, hi in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            part.face([lo[j], lo[i], hi[i], hi[j]], mat, smooth=smooth)
    part.face(rings[-1][::-1], mat)


def sheet(part, frame, points, mat, thick=0.12):
    """Thin two-sided plate of (u, y, w) points."""
    part.face([frame(*p) for p in points], mat)
    part.face([frame(u, y, w - thick) for u, y, w in points[::-1]], mat)
