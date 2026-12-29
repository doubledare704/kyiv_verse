"""Bake the square against released center triangles. Run from the project root.

Coordinates in game metres from © OpenStreetMap contributors (ODbL).
The fountain profile, tree planting and paving patterns are interpretations.
"""

from collections import defaultdict
import json
import math
import struct

import numpy as np
import shapely as sh

from environment.generate_vegetation import SPECIES_IDS, seed_for, write_kveg
from fix_center_ground import WORLD, CENTER_VISUAL
from glb import write
from street_models import Model
from streets import Surface
from verify import decode


def bake(path, models, visual=True):
    layers = {
        name: (np.array(m.vertices), np.array(m.faces)) for name, m in models.items()
    }
    colors = {name: (m.colors, None) for name, m in models.items()}
    write(
        WORLD / f"kyiv_golden_gate_square_{path}.glb",
        layers,
        visual,
        colors if visual else None,
    )


def fountain(models, collider):
    # Cast iron Termen fountain. The level basin sits on a sloped apron.
    x, y, z = -783.39, 103.65, -415.39
    stone, iron = models["landmark_granite"], models["landmark_metal_dark"]

    def profile(model, sections, color, count=48):
        start = len(model.vertices)
        for r, h in sections:
            for i in range(count):
                a = i * math.tau / count
                model.vertices.append((x + math.cos(a) * r, y + h, z + math.sin(a) * r))
                model.colors.append(tuple(bytes.fromhex(color)))
        for j in range(len(sections) - 1):
            for i in range(count):
                a = start + j * count + i
                b = start + j * count + (i + 1) % count
                model.faces.extend([(a, a + count, b), (b, a + count, b + count)])

    profile(
        stone,
        [
            (4.32, -1.1),
            (4.32, 0.04),
            (4.05, 0.04),
            (4.05, 0.29),
            (3.74, 0.29),
            (3.74, -0.1),
        ],
        "746665",
    )
    profile(stone, [(4.12, 0.26), (4.12, 0.39), (3.7, 0.39), (3.7, 0.26)], "b1a198")
    profile(models["landmark_water"], [(3.76, 0.23), (0.36, 0.23)], "498b90")
    patina = "294240"
    profile(
        iron,
        [
            (0.85, 0.1),
            (0.85, 0.44),
            (0.67, 0.55),
            (0.54, 0.6),
            (0.32, 1.59),
            (0.6, 1.75),
            (0.87, 1.8),
            (1.46, 2.08),
            (1.69, 2.42),
            (1.69, 2.54),
            (1.55, 2.54),
            (1.35, 2.27),
            (0.19, 2.2),
            (0.15, 2.84),
            (0.36, 2.98),
            (0.48, 3.24),
            (0.13, 3.26),
            (0.03, 3.62),
        ],
        patina,
    )
    for r, h in [(0.57, 0.67), (0.46, 1.42), (0.62, 1.72), (1.71, 2.5), (0.49, 3.23)]:
        profile(
            iron,
            [(r - 0.07, h - 0.06), (r, h - 0.03), (r, h + 0.04), (r - 0.07, h + 0.07)],
            "527069",
        )
    for a in np.arange(24) * math.tau / 24:

        def rib(radius, h, w):
            return [
                (
                    x + radius * math.cos(a) + w * dx,
                    y + h,
                    z + radius * math.sin(a) + w * dz,
                )
                for dx, dz in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]

        iron.solid(rib(0.85, 1.79, 0.055), rib(1.48, 2.09, 0.07), "405d56")
        iron.solid(rib(1.48, 2.09, 0.07), rib(1.69, 2.44, 0.04), "405d56")
    profile(
        collider,
        [(4.13, -1), (4.13, 0.39), (1.5, 0.39), (1.5, 2.55), (0.01, 2.55)],
        patina,
        20,
    )


def gardens(models, triangles, ground):
    # Preserve the Blosm lawn boundaries, including the circular walk by Yaroslav.
    t = triangles
    mid = t.mean(axis=1)
    u = mid[:, 2] - 0.26 * (mid[:, 0] + 820)
    t = t[(mid[:, 0] > -888) & (mid[:, 0] < -750) & (u > -457) & (u < -396)]
    surface = Surface(t)
    lawn = models["landmark_lawn"]
    for tri in t:
        i = len(lawn.vertices)
        lawn.vertices.extend(tri + [0, 0.022, 0])
        lawn.colors.extend([(82, 121, 60)] * 3)
        lawn.faces.append(
            (i, i + 1, i + 2)
            if np.cross(tri[1] - tri[0], tri[2] - tri[0])[1] > 0
            else (i, i + 2, i + 1)
        )
    beds = sh.union_all(surface.index.geometries)
    for polygon in sh.get_parts(beds):
        if polygon.area < 6:
            continue
        ring = polygon.exterior.simplify(0.07)
        for a, b in zip(ring.coords, list(ring.coords)[1:]):
            d = np.subtract(b, a)
            length = np.linalg.norm(d)
            if length < 0.1:
                continue
            n = np.array([-d[1], d[0]]) * 0.075 / length
            points = [a - n, b - n, b + n, a + n]
            top = [(x, ground.height([x, z]) + 0.24, z) for x, z in points]
            models["landmark_granite"].solid(
                [(x, y - 0.29, z) for x, y, z in top], top, "998e81"
            )
    return beds


def streets(models, ground, roads, promenade):
    def strip(a, b, width, lift, color, slot, surface=ground):
        d = np.subtract(b, a)
        length = np.linalg.norm(d)
        n = np.array([-d[1], d[0]]) * width / (2 * length)
        m = models[slot]
        for j, q in enumerate(np.linspace(a, b, math.ceil(length / 1.35) + 1)):
            i = len(m.vertices)
            for p in [q - n, q + n]:
                h = surface.height(p)
                if h is None:
                    h = ground.height(p) + 0.3
                m.vertices.append((p[0], h + lift, p[1]))
                m.colors.append(tuple(bytes.fromhex(color)))
            if j:
                m.faces.extend([(i - 2, i - 1, i), (i, i - 1, i + 1)])
        if lift > 0.31:
            first = i - 2 * math.ceil(length / 1.35)
            for k in range(first, i, 2):
                top = [m.vertices[index] for index in (k, k + 2, k + 3, k + 1)]
                # Skirts cover the Blosm road-to-terrain step.
                for u, v in zip(top, top[1:] + top[:1]):
                    base = len(m.vertices)
                    m.vertices.extend(
                        [u, v, (u[0], u[1] - 0.44, u[2]), (v[0], v[1] - 0.44, v[2])]
                    )
                    m.colors.extend([tuple(bytes.fromhex(color))] * 4)
                    m.faces.extend(
                        [(base, base + 1, base + 2), (base + 1, base + 3, base + 2)]
                    )

    # Granite bands along Zolotovoritskyi passage.
    a, b = np.array([-887.0, -414.27]), np.array([-761.0, -381.34])
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0]])
    for side in (-1, 1):
        for offset, width, color in [(2.89, 0.32, "786458"), (2.6, 0.10, "c8bca4")]:
            shift = n * offset * side
            strip(
                a + shift, b + shift, width, 0.034, color, "landmark_paving", promenade
            )
    # Red and charcoal diamonds in the light paving on Zolotovoritskyi passage.
    # Only the coloured inset stones need new geometry.
    paving = models["landmark_paving"]
    for along in range(421):
        for across in range(-8, 9):
            radius = abs(along % 20 - 10) + abs(across)
            if radius not in (0, 2, 3, 6, 7, 10, 13, 14):
                continue
            center = a + d * (along * 0.305) + n * (across * 0.305)
            corners = [
                center + 0.147 * (d * i + n * j)
                for i, j in [(-1, -1), (-1, 1), (1, 1), (1, -1)]
            ]
            heights = [promenade.height(p) for p in corners]
            if None in heights:
                continue
            index = len(paving.vertices)
            paving.vertices.extend(
                (x, h + 0.027, z) for (x, z), h in zip(corners, heights)
            )
            color = (102, 94, 93) if radius in (0, 10) else (150, 99, 87)
            paving.colors.extend([color] * 4)
            paving.faces.extend(
                [(index, index + 1, index + 2), (index, index + 2, index + 3)]
            )

    # Street axes and zebra centres from OSM. Leave the kerb open across each ramp.
    axes = []
    for a, b, crossings, width in [
        ((-907, -482), (-880.21, -474.31), [(-895.74, -478.21)], 3.5),
        ((-880.21, -474.31), (-819.76, -459.47), [(-832.29, -462.75)], 3.5),
        (
            (-819.76, -459.47),
            (-738.89, -438.61),
            [(-808.91, -456.67), (-752.02, -441.99)],
            3.5,
        ),
        ((-738.89, -438.61), (-709, -431.05), [(-728.23, -435.93)], 3.5),
        (
            (-880.21, -474.31),
            (-913.49, -338.07),
            [(-882.87, -463.59), (-894.21, -416.18)],
            3.5,
        ),
        ((-810, -496), (-819.76, -459.47), [(-817.03, -469.73)], 3.5),
        ((-726, -490), (-738.89, -438.61), [(-736.02, -450.02)], 4),
        ((-738.89, -438.61), (-769, -320), [(-741.06, -429.82)], 4),
    ]:
        d = np.subtract(b, a)
        length = np.linalg.norm(d)
        d /= length
        n = np.array([-d[1], d[0]])
        # Footways in the original centre continue across the asphalt.
        # Resurface only the crosswalk, beneath the streamed zebra paint.
        for c in crossings:
            strip(
                c - d * 2.35,
                c + d * 2.35,
                2 * width,
                0.042,
                "47464f",
                "landmark_asphalt",
                roads,
            )
        axes.extend((c, d, width) for c in crossings)
        for side in [-1, 1]:
            start = 6
            for c in crossings + [b]:
                end = np.dot(np.subtract(c, a), d) - (6 if c == b else 2.1)
                if end > start:
                    for off, w, h, color in [
                        (-0.24, 0.13, 0.025, "c8c1b1"),
                        (0.11, 0.24, 0.38, "968b7d"),
                    ]:
                        p = a + n * side * (width + off)
                        strip(
                            p + d * start,
                            p + d * end,
                            w,
                            h,
                            color,
                            "landmark_paving",
                            roads if off < 0 else ground,
                        )
                if c == b:
                    break
                start = end + 4.2
                p = c + n * side * (width + 0.64)
                for k in range(3):
                    q = p + n * (k - 1) * 0.19
                    strip(
                        q - d * 1.58,
                        q + d * 1.58,
                        0.16,
                        0.33,
                        "d7a34e",
                        "landmark_paving",
                    )
                if abs(c[0] + 739) < 15 and side == (
                    1 if np.linalg.norm(np.subtract(c, b)) < 16 else -1
                ):
                    p = c - d * side * 3.3
                    strip(
                        p + n * side * 0.12,
                        p + n * side * (width - 0.25),
                        0.38,
                        0.05,
                        "e4e0cf",
                        "street_paint",
                        roads,
                    )

    align_props(axes, ground)


def align_props(axes, ground):
    """Retain KPRP ordering and cell membership. Set yaw along each mapped street."""
    path = WORLD / "environment/props_center.bin"
    data = bytearray(path.read_bytes())
    grid = struct.unpack_from("<H", data, 6)[0]
    start = 32 + grid * grid * 8
    for offset in range(start, len(data), 16):
        x, y, z, kind, yaw, scale, color = struct.unpack_from("<fffBBBB", data, offset)
        if kind == 5 and math.hypot(x + 738.89, z + 438.61) < 0.1:
            # Match the original junction node for the cycle, but stand on the pavement.
            x, z = -746.65, -433.42
            y = ground.height([x, z])
        elif kind in (6, 12):
            for c, d, width in axes:
                if abs(x - c[0]) > 0.05 or abs(z - c[1]) > (12 if kind == 6 else 0.05):
                    continue
                angle = math.atan2(-d[0], -d[1])
                if kind == 6:
                    x, z = c + np.array([-d[1], d[0]]) * (width + 1.25) - d * 2.25
                    y = ground.height([x, z])
                else:
                    scale = 255
                yaw = round((angle % math.tau) * 255 / math.tau)
                break
            else:
                continue
        else:
            continue
        struct.pack_into("<fffBBBB", data, offset, x, y, z, kind, yaw, scale, color)
    path.write_bytes(data)


def plant(beds, ground):
    """Add to existing KVEG cells so seasonal materials, LOD and wind stay shared."""
    folder = WORLD / "environment"
    path = folder / "veg_center.bin"
    manifest = json.loads((folder / "manifest.json").read_text())
    entry = next(t for t in manifest["tiles"] if t["id"] == "center")
    raw = path.read_bytes()
    _, _, grid, ox, oz, nt, ng, nc, _ = struct.unpack_from("<IHHiiIIII", raw)
    directory = list(struct.iter_unpack("<IIIIII", raw[32 : 32 + 24 * grid**2]))
    offset = 32 + 24 * grid**2

    def unpack(fmt, count, index):
        nonlocal offset
        end = offset + struct.calcsize(fmt) * count
        rows = list(struct.iter_unpack(fmt, raw[offset:end]))
        offset = end
        return [rows[c[index] : c[index] + c[index + 1]] for c in directory]

    trees = unpack("<fffHHBBBB", nt, 0)
    ground_cover = unpack("<fffBBBB", ng, 2)
    clusters = unpack("<fffBBBB", nc, 4)
    assert offset == len(raw)

    def cell(x, z):
        return int((z - oz) // 210) * grid + int((x - ox) // 210)

    canopy = [
        (-874, -454),
        (-881, -432),
        (-870, -419),
        (-852, -414),
        (-864, -456),
        (-851, -452),
        (-831, -449.5),
        (-805, -441),
        (-790, -434),
        (-763, -424),
        (-768, -414),
        (-792, -399),
        (-803, -405),
        (-796, -429),
        (-841, -412),
    ]
    for i, (x, z) in enumerate(canopy):
        assert sh.contains_xy(beds, x, z), (x, z)
        rows = trees[cell(x, z)]
        if any(math.hypot(x - r[0], z - r[2]) < 4 for r in rows):
            continue
        sd = seed_for(x, z, 11)
        sp = (0, 1, 2, 0, 5)[i % 5]
        rows.append(
            (
                x,
                ground.height([x, z]) - 0.12,
                z,
                sd & 65535,
                16800 + sd % 6100,
                sp,
                (sd >> 16) % 5,
                (sd >> 20) & 255,
                sd >> 24,
            )
        )
        manifest["speciesCounts"][SPECIES_IDS[sp]] += 1
    inner = beds.buffer(-0.85)
    for x in range(-885, -755, 2):
        for z in range(-461, -388, 2):
            sd = seed_for(x, z, 49)
            if sd % 5 > 1 or not sh.contains_xy(inner, x, z):
                continue
            if math.hypot(x + 825, z + 429) < 16:
                continue
            rows = ground_cover[cell(x, z)]
            if any(math.hypot(x - r[0], z - r[2]) < 1 for r in rows):
                continue
            kind = (0, 1, 2, 9, 10, 11, 12)[(sd >> 8) % 7]
            rows.append(
                (
                    x,
                    ground.height([x, z]) - 0.01,
                    z,
                    kind,
                    sd & 255,
                    80 + sd % 60,
                    (sd >> 16) & 255,
                )
            )
    size, nt, ng, _ = write_kveg(path, ox, oz, trees, ground_cover, clusters)
    for key, total, value in [
        ("bytes", "totalBytes", size),
        ("treeCount", "totalTrees", nt),
        ("groundCount", "totalGround", ng),
    ]:
        manifest[total] += value - entry[key]
        entry[key] = value
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    meshes = {
        name: v[f]
        for name, v, f in decode(CENTER_VISUAL)
        if name not in ("wall", "roof")
    }
    ground = Surface(meshes["Kyiv_Terrain"])
    roads = Surface(
        np.concatenate(
            [
                t
                for name, t in meshes.items()
                if name.startswith("Kyiv_roads_") and name != "Kyiv_roads_pedestrian"
            ]
        )
    )
    models = defaultdict(Model)
    collider = Model()
    fountain(models, collider)
    beds = gardens(models, meshes["Kyiv_vegetation"], ground)
    plant(beds, ground)
    streets(models, ground, roads, Surface(meshes["Kyiv_roads_pedestrian"]))
    bake("visual", models)
    bake("collider", {"fountain": collider}, False)
