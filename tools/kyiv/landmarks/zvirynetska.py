"""Lesi Ukrainky Boulevard south of Pecherska, Pryimachenko and Mikhnovskoho."""

from functools import partial
import json
from pathlib import Path

from kit import MASONRY, WINDOW, Frame, Part, PALETTE
from khreshchatyk_kit import BRICK, CERAMIC, CREAM, GREY, SAND, WHITE, GLASS_PANE
from pechersk import BUFF, DARK, GRANITE, apartment, roof, shops

PLAN = json.loads(Path(__file__).with_name("zvirynetska_plan.json").read_text())
TERRA = "landmark_paint_terracotta"
PALETTE[TERRA] = "bb8064"

BLOCKS = {
    "pecherska_towers": {192049460: TERRA, 25896765: TERRA, 25896753: TERRA, 31051214: GREY},
    "lesi_ukrainky_30": {
        154667098: CERAMIC,
        154667088: BUFF,
        31051216: TERRA,
        31051220: SAND,
        31051221: BUFF,
        114514430: GREY,
    },
    "pryimachenko": {
        30387041: CREAM,
        31051219: BUFF,
        31093986: SAND,
        31054768: CERAMIC,
        31093972: SAND,
        31093988: BUFF,
    },
    "pechersk_bridge_approach": {31095019: BUFF, 31095018: WHITE, 31093991: GREY},
    "zvirynetska_metro": {
        31093990: CERAMIC,
        31093989: SAND,
        31093992: BUFF,
        31093996: CERAMIC,
        31098291: CREAM,
        31098290: SAND,
        150695114: DARK,
        150695116: GRANITE,
    },
}


def tower(p, f, way, mat, base, top, floors):
    width = f.length
    n = max(1, round(width / 2.9))
    p.wall(f.plan(0, 0.17), f.plan(width, 0.17), base, top, mat, MASONRY, (0, n), (0, floors), floors)
    p.box(f, 0, width, top - 0.28, top + 0.29, -0.1, 0.43, BUFF, "b")
    if width < 5 or p.lod == 2:
        return
    pitch = (top - base) / floors
    rounded = way in (192049460, 25896765, 25896753)
    if not rounded:
        for u in (0.16, width - 0.54):
            p.box(f, u, u + 0.38, base, top, 0.12, 0.49, BRICK, "b")
        if width < 12:
            return
    # Enclosed bays at 21, 21A and 21B turn the corner on a curved white apron.
    for center in [width * 0.25, width * 0.75] if width > 14 else [width / 2]:
        radius = min(2.22, width * 0.32)
        profile = (
            [(-1, 0.18), (-0.94, 0.76), (-0.72, 1.16), (0.72, 1.16), (0.94, 0.76), (1, 0.18)]
            if rounded
            else [(-1, 0.18), (-1, 0.93), (1, 0.93), (1, 0.18)]
        )
        points = [f.plan(center + u * radius, d) for u, d in profile]
        for i, (a, b) in enumerate(zip(points, points[1:])):
            panes = 2 if i == len(profile) // 2 - 1 else 1
            p.wall(a, b, base, top, GLASS_PANE, WINDOW, (0, panes), (0, floors), floors)
            if p.lod:
                continue
            edge = Frame(a, b)
            for j in range(floors):
                y = base + j * pitch
                p.wall(
                    edge.plan(0, 0.035),
                    edge.plan(edge.length, 0.035),
                    y,
                    y + pitch * 0.37,
                    WHITE if rounded else SAND,
                )
        if not p.lod:
            for j in range(2, floors, 4):
                u = center + radius + 0.16
                if u + 0.7 < width:
                    y = base + j * pitch
                    p.box(f, u, u + 0.7, y, y + 0.48, 0.16, 0.58, WHITE, "b")
                    p.box(f, u + 0.05, u + 0.45, y + 0.06, y + 0.42, 0.58, 0.6, GREY, "b")


def galleries(p, f, way, number, mat, floors, top, levels):
    # Broad pale balcony ribbons near Pechersk bridge. Each section steps with the hill.
    runs = max(1, round(f.length / 23))
    for j in range(runs):
        frame = Frame(f.plan(j * f.length / runs, 0.27), f.plan((j + 1) * f.length / runs, 0.27))
        w = frame.length
        ground = levels[round((j + 0.5) * (len(levels) - 1) / runs)] + 0.2
        p.box(frame, 0, w, min(levels) - 1, ground, -0.3, 0, GRANITE, "bu")
        shops(p, frame, ground, ground + 3.85, way, number, way + 7 * j)
        base = ground + 3.85
        n = floors - 1
        dy = (top - base) / n
        p.wall(frame.plan(0), frame.plan(w), base, top, mat, MASONRY, (0, round(w / 3)), (0, n), n)
        p.box(frame, 0, w, top - 0.18, top + 0.2, -0.4, 0.5, WHITE, "b")
        if p.lod == 2:
            continue
        for k in range(n):
            y = base + k * dy
            a, b = (0.08 * w, 0.7 * w) if j % 2 else (0.3 * w, 0.92 * w)
            p.box(frame, a, b, y, y + 0.92, 0, 1.12, WHITE if k % 4 else BUFF, "b")
            if not p.lod:
                p.box(frame, a, b, y + 0.92, y + dy, 0, 1.04, DARK, "bftu")
                for i in range(4):
                    left = a + (b - a) * i / 4
                    r = left + (b - a) / 4
                    if (i + 3 * k + j) % 7:
                        p.wall(
                            frame.plan(left, 1.04),
                            frame.plan(r, 1.04),
                            y + 0.92,
                            y + dy,
                            GLASS_PANE,
                            WINDOW,
                            (0, 2),
                            (k, k + 1),
                            n,
                        )
                    p.box(frame, left, left + 0.09, y + 0.92, y + dy, 0.97, 1.1, WHITE, "btu")


def retail(p, f, way, number, mat, top, levels, edge):
    low = min(levels) - 0.5
    if way == 154667088:
        # Curved podium stepping up from the boulevard at 23B.
        p.wall(
            f.plan(0, 0.18),
            f.plan(f.length, 0.18),
            low,
            top,
            "landmark_glass_blue",
            WINDOW,
            (0, max(1, round(f.length / 1.6))),
            (0, 3),
            3,
        )
        for j in range(3):
            y = top - j * 3.1
            if y > low:
                p.box(f, -0.08, f.length + 0.08, y - 0.45, y + 0.1, -0.2, 0.47, mat, "b")
        return
    front = Frame(f.plan(0, 0.29), f.plan(f.length, 0.29))
    y = sum(levels) / len(levels) + 0.15
    p.box(front, 0, f.length, low, y, -0.31, 0, mat, "bu")
    shops(p, front, y, top + 0.35, way, number, way + edge * 7)
    p.box(f, -0.1, f.length + 0.1, top + 0.34, top + 0.49, -0.18, 0.69, DARK, "b")


def build(name, lod):
    collision = lod < 0
    p = Part(name + ("_collider" if collision else f"_lod{lod}"), lod)
    for way, mat in BLOCKS[name].items():
        number, floors, lines = PLAN[str(way)]
        base = min(min(line[-1]) for line in lines) - 0.35
        longest = max(lines, key=lambda line: (line[2] - line[0]) ** 2 + (line[3] - line[1]) ** 2)
        for edge, line in enumerate(lines):
            x, z, x1, z1, top, levels = line
            f = Frame((x, z), (x1, z1))
            if line is longest and floors >= 6:
                roof(p, f, way, top, collision)
            if collision:
                continue
            p.seed = (way + edge * 11) % 251
            if floors <= 3:
                retail(p, f, way, number, mat, top, levels, edge)
            elif name == "pechersk_bridge_approach" and f.length > 22:
                galleries(p, f, way, number, mat, floors, top, levels)
            elif floors >= 14:
                tower(p, f, way, mat, base, top, floors)
            else:
                apartment(p, f, way, number, floors, mat, top, levels, edge)
    return p


MODELS = {name: (partial(build, name), partial(build, name, -1)) for name in BLOCKS}
