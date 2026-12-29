"""Street elevations from Klovska to Pecherska. Wall surveys are in game metres."""

import json
from functools import partial
from pathlib import Path

from kit import Frame, Part, GLASS, WINDOW, MASONRY
from khreshchatyk_kit import (
    AWNING,
    AWNING_GREEN,
    BLACK,
    SKY,
    BRICK,
    BROWN,
    CERAMIC,
    CREAM,
    GLASS_PANE,
    GREY,
    OCHRE,
    SAND,
    WHITE,
    shopfront,
)

# OSM way -> house number, storeys, list of [left X/Z, right X/Z, eaves Y,
# evenly spaced terrain samples]. Edges follow the actual compressed shells.
PLAN = json.loads(Path(__file__).with_name("pechersk_plan.json").read_text())
DARK = "landmark_metal_dark"
ZINC = "landmark_metal"
GRANITE = "landmark_granite"
BUFF = "landmark_stone_light"
JACK = 613075986
LESI_7A = 153775527
RENESANS = 147541971
TWINS = {30067543, 30067544}
BLOCKS = {
    "klovska": {23648465: CREAM, 30067543: CERAMIC, 30067544: SAND, 30067545: BUFF},
    "pervomaiskoho": {
        44678767: CERAMIC,
        30963637: CREAM,
        30963643: GREY,
        44678768: BUFF,
        30963647: CERAMIC,
        30963665: SAND,
        30963648: CREAM,
    },
    "jack_house": {JACK: BLACK, RENESANS: BUFF, LESI_7A: BRICK},
    "lesi_ukrainky_north": {
        24696458: BRICK,
        24696459: CREAM,
        24696536: BUFF,
        24696537: GREY,
        50805887: WHITE,
        30272934: CERAMIC,
    },
    "lesi_ukrainky_south": {
        30265041: BUFF,
        30265036: CREAM,
        30265037: SAND,
        30174016: WHITE,
        30174017: CREAM,
        24696915: BUFF,
        30174018: WHITE,
    },
}


def balcony(p, f, x, y, height, width, seed):
    a, b = x - width / 2, x + width / 2
    panel = (WHITE, OCHRE, GREY, BROWN, BUFF, SKY, CREAM)[seed % 7]
    if p.lod:
        p.box(f, a, b, y, y + 1, 0, 0.85, panel, "bu")
        return
    p.box(f, a - 0.06, b + 0.06, y - 0.16, y, 0, 1.03, GREY, "b")
    if seed % 5 < 2 or height > 3.45:
        p.box(f, a, b, y + 0.92, y + 1, 0, 1, DARK, "b")
        for i in range(9):
            u = a + (width - 0.04) * i / 8
            p.box(f, u, u + 0.04, y, y + 0.92, 0.94, 1, DARK, "btu")
        if seed % 2:
            p.box(f, a + 0.12, b - 0.12, y + 0.12, y + 0.78, 1, 1.035, panel, "b")
    else:
        p.box(f, a, b, y, y + 0.9, 0, 1, panel, "b")
        p.box(f, a, b, y + 0.9, y + height - 0.12, 0, 0.98, GLASS_PANE, "bftu")
        p.wall(f.plan(a, 0.98), f.plan(b, 0.98), y + 0.9, y + height - 0.12, GLASS_PANE, WINDOW, (0, 2))
        for i in range(5):
            u = a + (width - 0.06) * i / 4
            p.box(f, u, u + 0.06, y + 0.9, y + height - 0.12, 0.98, 1.02, WHITE if seed % 3 else BROWN, "btu")
        p.box(f, a - 0.05, b + 0.05, y + height - 0.12, y + height - 0.04, 0, 1.07, ZINC, "b")


def shops(p, f, y, head, way, number, seed):
    count = max(1, round(f.length / 5.6))
    width = f.length / count
    for i in range(count):
        a, b = i * width, (i + 1) * width
        kind = (i // 3 + seed) % 5
        sign = None
        if i % 3 == 1 and not p.lod:
            sign = ("КАВА", "ОПТИКА", "КВІТИ", "МАРКЕТ", "АПТЕКА")[kind]
            if way == 30174016 and seed == way and i == 1:
                sign = "fashion Market"
            elif way == 30067544 and seed == way and i == 1:
                sign = "КАФЕТЕРІЙ"
        fascia = (BROWN, DARK, AWNING_GREEN, BLACK, AWNING_GREEN)[kind]
        if way in TWINS:
            fascia = "landmark_glass_blue"
        shopfront(
            p,
            f,
            a,
            b,
            y,
            head,
            GRANITE,
            sign,
            fascia=fascia,
            door=i % 3 == 0,
            awning=AWNING if kind == 0 else None,
            depth=0.16,
        )
        if not p.lod and i == 0 and seed == way:
            p.box(f, 0.01, 0.67, y + 1.8, y + 2.24, 0.08, 0.2, DARK, "b")
            p.text(number, f, 0.34, y + 1.9, 0.18, WHITE, 0.02, 0.23)


def apartment(p, f, way, number, floors, mat, top, levels, edge):
    length = f.length
    retail = length > 13 and way not in {30963637, 30963643, 30963647, 44678768, 30963648}
    # Break long runs at shop divisions as the boulevard descends.
    count = max(1, round(length / 28))
    for i in range(count):
        a, b = i * length / count, (i + 1) * length / count
        samples = levels[
            round(i * (len(levels) - 1) / count) : round((i + 1) * (len(levels) - 1) / count) + 1
        ]
        base = sum(samples) / len(samples) + 0.2
        head = min(base + 4, top - 2.1) if retail else base + 0.55
        if head - base < 2.9 and retail:
            head = base + 0.45
        front = Frame(f.plan(a, 0.24), f.plan(b, 0.24))
        w = b - a
        seed = way + edge * 7 + i * 19
        p.seed = seed % 251
        p.box(front, 0, w, min(samples) - 1, base, -0.29, 0, GRANITE, "bu")
        if head - base > 2:
            shops(p, front, base, head, way, number, seed)
        else:
            p.wall(front.plan(0), front.plan(w), base, head, GRANITE)
        rows = max(1, min(floors - int(retail), round((top - head) / 2.75)))
        dy = (top - head) / rows
        cols = max(1, round(w / (3.25 if way in TWINS else 2.95)))
        dx = w / cols
        bays = [((j + 0.21) * dx, (j + 0.79) * dx) for j in range(cols)]
        windows = [(head + (j + 0.23) * dy, head + (j + 0.81) * dy) for j in range(rows)]
        if p.lod:
            p.wall(front.plan(0), front.plan(w), head, top, mat, MASONRY, (0, cols), (0, rows), rows)
        else:
            p.openings(front, 0, w, head, top, bays, windows, mat, depth=0.13)
        if p.lod == 2:
            continue
        p.box(front, 0, w, head - 0.11, head + 0.06, -0.26, 0.14, WHITE, "b")
        for j, (left, r) in enumerate(bays):
            for k, (low, high) in enumerate(windows):
                pattern = seed + 17 * j + 23 * k + k * k
                if way in TWINS and not p.lod:
                    p.box(front, left - 0.16, r + 0.16, high, high + 0.16, 0, 0.21, BUFF, "b")
                if j % (2 if way in TWINS else 4) == 1 and (retail or k > 0) and dy > 2.2:
                    balcony(p, front, (left + r) / 2, head + k * dy + 0.08, dy - 0.11, dx * 0.91, pattern)
                elif not p.lod:
                    p.box(front, left - 0.06, r + 0.06, low - 0.08, low, 0, 0.12, WHITE, "b")
                    if pattern % 9 == 0:
                        p.box(front, left, left + 0.74, low - 0.57, low - 0.12, 0, 0.36, WHITE, "b")
                        p.box(front, left + 0.06, left + 0.44, low - 0.52, low - 0.17, 0.36, 0.38, GREY, "b")
        if not p.lod:
            p.box(front, 0.04, 0.13, base, top, 0, 0.12, ZINC, "b")
            if not retail and cols >= 3:
                u = w / 2
                p.box(front, u - 0.85, u + 0.85, base, base + 2.45, 0, 0.17, DARK, "b")
                p.box(front, u - 0.61, u + 0.61, base + 0.12, base + 2.27, 0.17, 0.21, BROWN, "b")
                p.box(front, u - 1.2, u + 1.2, base + 2.45, base + 2.62, 0, 1.36, ZINC, "b")
    p.box(f, -0.13, length + 0.13, top - 0.24, top + 0.18, -0.22, 0.57, DARK if way in TWINS else BUFF, "b")
    for u in (0, length - 0.025):
        p.box(f, u, u + 0.025, min(levels) - 1, top, -0.04, 0.24, mat, "bf")


def highrise(p, f, way, top, levels, floors):
    base = min(levels) - 1
    width = f.length
    glass = "landmark_glass_dark" if way == JACK else "landmark_glass_blue"
    p.wall(
        f.plan(0, 0.16),
        f.plan(width, 0.16),
        base,
        top,
        glass,
        GLASS,
        (0, round(width / 1.5)),
        (0, floors),
        floors,
    )
    if p.lod == 2:
        return
    for i in range(floors):
        y = top - i * (top - base) / floors
        p.box(f, 0, width, y - 0.21, y, 0, 0.47, WHITE, "b")
    for a, b in ((0.12, 0.35), (0.56, 0.8)):
        left, right = width * a, width * b
        p.box(f, left, right, base, top - 3, 0, 1.15, DARK, "bf")
        p.wall(
            f.plan(left, 1.15),
            f.plan(right, 1.15),
            base,
            top - 3,
            glass,
            GLASS,
            (0, 5),
            (0, floors - 1),
            floors - 1,
        )
        if not p.lod:
            for i in range(1, floors):
                y = top - i * (top - base) / floors
                p.box(f, left, right, y - 0.18, y, 1.15, 1.35, WHITE, "b")
    if way == JACK:
        p.box(f, -0.6, width + 0.6, top - 0.8, top + 0.15, -0.4, 1.45, WHITE, "b")


def dormers(p, f, y, collision):
    length = f.length
    # Hipped roofs over the two longer wings.
    for w, back in ((0.28, -5.8), (-11.88, -5.8)):
        a, b = f(0, y, w), f(length, y, w)
        c, d = f(length - 3, y + 2.75, back), f(3, y + 2.75, back)
        p.face([a, b, c, d] if w > 0 else [b, a, d, c], ZINC)
    for u, tip in ((0, 3), (length, length - 3)):
        a, b = f(u, y, 0.28), f(u, y, -11.88)
        p.face([a, b, f(tip, y + 2.75, -5.8)] if u != 0 else [b, a, f(tip, y + 2.75, -5.8)], ZINC)
    if collision or p.lod == 2:
        return
    n = round(length / 5)
    for j in range(n):
        x = (j + 0.5) * length / n
        p.box(f, x - 1, x + 1, y, y + 1.95, -4.2, -0.34, BUFF, "bu")
        p.wall(f.plan(x - 0.67, -0.31), f.plan(x + 0.67, -0.31), y + 0.22, y + 1.82, GLASS_PANE, WINDOW)
        p.face([f(x - 1.25, y + 1.95, -0.2), f(x + 1.25, y + 1.95, -0.2), f(x, y + 2.63, -0.2)], DARK)
        for side in (-1, 1):
            p.beam(f(x + side * 1.25, y + 1.95, -0.16), f(x, y + 2.63, -0.16), 0.14, BUFF)


def podium(p):
    # The lower retail block projects beyond both towers on the uphill side.
    for left, right, base, top in (
        ((503.27, 1224.68), (520.4, 1226.98), 76, 101.18),
        ((520.4, 1226.98), (521.53, 1194.73), 74, 101.18),
        ((513.83, 1237.5), (503.27, 1224.68), 76, 90.84),
        ((481.9, 1241.98), (491.3, 1254.7), 80, 90.84),
    ):
        f = Frame(left, right)
        n = round((top - base) / 3.7)
        p.wall(
            f.plan(0, 0.2),
            f.plan(f.length, 0.2),
            base - 2,
            top,
            "landmark_glass_dark",
            GLASS,
            (0, round(f.length / 1.8)),
            (0, n),
            n,
        )
        p.box(f, 0, f.length, top - 0.56, top + 0.12, -0.2, 0.48, WHITE, "b")
        if not p.lod:
            for j in range(1, n):
                y = top - j * (top - base) / n
                p.box(f, 0, f.length, y - 0.24, y, 0, 0.35, ZINC, "b")


def residential_tower(p, f, y, edge):
    # Continue above the mapped podium at 7A.
    base = 90.84 if edge == 1 else 101.18
    n = 21
    p.wall(
        f.plan(0, 0.18), f.plan(f.length, 0.18), base, y, BRICK, MASONRY, (0, round(f.length / 3)), (0, n), n
    )
    if p.lod == 2:
        return
    for i in range(n):
        level = y - i * (y - base) / n
        p.box(f, 0, f.length, level - 0.24, level, 0, 0.39, CREAM, "b")
    for x in (0.22 * f.length, 0.78 * f.length):
        p.box(f, x - 1.78, x + 1.78, base, y, 0, 0.88, CREAM, "bf")
        p.wall(
            f.plan(x - 1.78, 0.88),
            f.plan(x + 1.78, 0.88),
            base,
            y,
            "landmark_glass_blue",
            GLASS,
            (0, 3),
            (0, n),
            n,
        )


def roof(p, f, way, y, collider):
    # Only the new rooftop volumes need collision. The district owns the walls.
    center = f.length / 2
    w, h, d = 3, 2.2, 4
    if way in TWINS:
        w, h, d = 4.3, 4.6, 8
    elif way == JACK:
        w, h, d = 12, 3.2, 19
    p.box(f, center - w, center + w, y - 0.15, y + h, -d - 1, -1, CERAMIC if way in TWINS else GREY)
    if collider:
        return
    p.box(f, center - w - 0.34, center + w + 0.34, y + h - 0.32, y + h + 0.09, -d - 1.3, -0.68, DARK)
    if way in TWINS:
        for x in (center - 2.5, center, center + 2.5):
            p.arch(
                f,
                x - 1.18,
                x + 1.18,
                y + 0.1,
                y + 3.6,
                x - 0.72,
                x + 0.72,
                y + 2.42,
                CERAMIC,
                depth=0.18,
                pane=GLASS_PANE,
                base=y + 0.35,
                w=-0.79,
            )

    elif not p.lod:
        p.box(f, center - w + 0.4, center + w - 0.4, y + 0.3, y + h - 0.55, -1, -0.93, DARK, "b")


def build(name, lod):
    collision = lod < 0
    p = Part(name + ("_collider" if collision else f"_lod{lod}"), lod)
    if name == "jack_house" and not collision:
        podium(p)
    for way, mat in BLOCKS[name].items():
        number, floors, lines = PLAN[str(way)]
        for i, (x, z, X, Z, top, levels) in enumerate(lines):
            f = Frame((x, z), (X, Z))
            if (way in TWINS and i == 2) or (floors >= 7 and i == 0 and f.length > 16):
                roof(p, f, way, top, collision)
            if way in TWINS and i == 0:
                dormers(p, f, top, collision)
            if collision:
                continue
            if way == LESI_7A:
                residential_tower(p, f, top, i)
            elif way in (JACK, RENESANS):
                highrise(p, f, way, top, levels, floors)
            else:
                apartment(p, f, way, number, floors, mat, top, levels, i)
    return p


MODELS = {name: (partial(build, name), partial(build, name, -1)) for name in BLOCKS}
