"""House builder for the Velyka Vasylkivska / Palats Ukraina corridor.

Every building of palats_ukraina_plan.json becomes `house(p, way, **spec)`.
Exposes the same API as olimpiiska_kit.py (`PLAN`, `C`, `PALETTE`, `house`, `resolve`,
`ring_of`, `sides_of`, `fronts_of`, `roofline`, `front`, `yard_wall`, `lid`,
`ground_floor`, `trades`, `pavement`) PLUS `dress`, `stacks`, `railed`, `arcade`,
`oriels`, `shop_strip`, `creeper`, `strips`, `fire_wall`.

Does NOT mutate `olimpiiska_kit.PLAN`. All new palette entries use the prefix
`landmark_paint_pu_` so `src/render/materialBinder.ts` auto-binds and merges them.
"""

import json
import math
from pathlib import Path
import random

from khreshchatyk_baseina import arc_crest, glazed, rhythm
from khreshchatyk_kit import BLACK, BROWN, GLASS_PANE, LIT, RED, WHITE, pilasters
from khreshchatyk_south import (
    aprons,
    at,
    balusters,
    chimneys,
    corbels,
    erker,
    facade,
    hood,
    hull,
    keystones,
    ledge,
    pane,
    pipes,
    quad,
    quoins,
    street,
)
from khreshchatyk_vasylkivska import board, conditioners, gable, ivy, portal, storeys
from kit import GLASS, MASONRY, PALETTE, Frame, cells, dist, edges, elevation, ground, mast, offset
from maidan import GRANITE, METAL, ROOF, STEEL, TILE, balcony, lowest, slope_roof

PLAN = json.loads(Path(__file__).with_name("palats_ukraina_plan.json").read_text(encoding="utf-8"))

# Palats Ukraina corridor palette (slightly greyed sRGB; sunset light warms everything).
PAINT = dict(
    # Requested landmark & corridor colors
    dusty_pink="c9988d",
    butter_yellow="e5d088",
    teal="2f5d5b",
    toronto_stone="9c968b",
    cream_ceramic="d5ccb4",
    red_granite="6f4944",
    gothic_stone="b4a790",
    gothic_weathered="8f8474",
    limestone_bright="dcd7c8",
    gold_anodized="c8a556",
    # Core architectural neutrals & washes
    cream="d9cba6",
    butter="d9bf7c",
    lemon="dccb8c",
    honey="c79a5b",
    apricot="cf9468",
    coral="bd7a62",
    brick="9b5a45",
    darkbrick="75473b",
    buffbrick="b79b72",
    greybrick="8f8a80",
    rose="cfa9a0",
    mauve="a58d92",
    mint="a9c0a6",
    sage="87a08a",
    sky="9db7c6",
    azure="7296b0",
    pearl="c9c6bd",
    stone="b5ab98",
    ash="96938d",
    graphite="55565a",
    white="e4e0d6",
    panel="cdccc6",
    sand="c6ae86",
    umber="84684e",
    green="4d7263",
    wine="743b3a",
    ochre="bd8a3e",
    copper="6f9384",
    navy="33496c",
    orange="c9702f",
    minted="7dbd9d",
    mintwhite="d3e2d6",
    bluehouse="8ea5ba",
    bluetrim="c2ccd6",
    lilac="a3a1b0",
    lilacdark="7f7e90",
    peach="d8a258",
    khaki="a5936f",
    chestnut="7d6a50",
    taupebrick="98836f",
    blush="c9adab",
    redbrick="a4513a",
    salmonyard="c9805f",
    slab="d9cfae",
    smoke="7f7d80",
    strawy="d8cb93",
    limewall="82ad6c",
)
PALETTE.update({f"landmark_paint_pu_{k}": v for k, v in PAINT.items()})
C = {k: f"landmark_paint_pu_{k}" for k in PAINT}
C.update(
    tin=METAL,
    roof=ROOF,
    tile=TILE,
    steel=STEEL,
    granite=GRANITE,
    black=BLACK,
    brown=BROWN,
    red=RED,
    lit=LIT,
    glass_blue="landmark_glass_blue",
    glass_green="landmark_glass_green",
    glass_dark="landmark_glass_dark",
    concrete="landmark_concrete",
)

COMMON = dict(
    floors=None,
    base=None,
    top=None,
    wall="cream",
    trim="white",
    low=None,
    back=None,
    window=(1.3, 1.8, 0.9),
    step=2.9,
    groups=None,
    crowns=None,
    decor="",
    cornice=0.5,
    balconies=(),
    crests=(),
    ground=None,
    signs=(),
    fascia=None,
    ink="white",
    awning=None,
    roof="tin",
    rise=1.8,
    chimneys=True,
    clutter=True,
    mansard=0.0,
)
STYLES = dict(
    tenement=dict(
        COMMON,
        low_height=4.3,
        pitch=3.8,
        window=(1.15, 2.15, 0.75),
        step=2.35,
        crowns=("ledge", "pediment", "flat", "flat"),
        decor="courses pilasters corbels",
        cornice=0.7,
    ),
    stalin=dict(
        COMMON,
        low_height=4.6,
        pitch=3.35,
        window=(1.45, 1.75, 0.9),
        step=3.0,
        wall="buffbrick",
        decor="courses quoins corbels",
        cornice=0.9,
        roof="tile",
    ),
    soviet=dict(
        COMMON,
        low_height=3.3,
        pitch=2.95,
        window=(1.55, 1.5, 0.85),
        step=3.1,
        wall="greybrick",
        trim="panel",
        cornice=0.25,
        roof="flat",
        chimneys=False,
    ),
    office=dict(
        COMMON,
        low_height=4.4,
        pitch=3.5,
        window=(2.2, 2.0, 0.8),
        step=2.9,
        wall="panel",
        trim="white",
        decor="bands",
        cornice=0.2,
        roof="flat",
        chimneys=False,
    ),
    glass=dict(
        COMMON,
        low_height=4.8,
        pitch=3.7,
        wall="glass_blue",
        trim="steel",
        step=1.6,
        cornice=0.2,
        roof="flat",
        chimneys=False,
    ),
    tower=dict(
        COMMON,
        low_height=4.6,
        pitch=3.05,
        wall="sand",
        trim="white",
        step=3.1,
        cornice=0.4,
        roof="flat",
        chimneys=False,
    ),
    yard=dict(
        COMMON,
        low_height=3.4,
        pitch=3.4,
        window=(1.15, 1.8, 0.8),
        step=2.9,
        wall="buffbrick",
        cornice=0.35,
        roof="tin",
    ),
    shed=dict(
        COMMON,
        low_height=3.6,
        pitch=3.0,
        wall="pearl",
        trim="ash",
        cornice=0.15,
        roof="flat",
        chimneys=False,
        clutter=False,
    ),
)


def ring_of(way):
    return [tuple(q) for q in PLAN[str(way)]["ring"]]


def sides_of(way):
    return PLAN[str(way)]["sides"]


def fronts_of(way):
    """Street walls as (left, right) edges, in ring order."""
    return [e for e, s in zip(edges(ring_of(way)), sides_of(way)) if isinstance(s, str)]


def pavement(line):
    """Highest ground along open walls, half a metre in front of them."""
    out = []
    for a, b in line:
        f = Frame(a, b)
        n = max(1, round(f.length / 5))
        out += [ground(*f.plan(f.length * i / n, 0.5)) for i in range(n + 1)]
    return max(out)


def levels_of(way):
    try:
        return max(1, round(float(PLAN[str(way)].get("levels", ""))))
    except ValueError:
        return None


def auto(way):
    """Style of a building without a photograph, from its use, size and storeys."""
    entry, n = PLAN[str(way)], levels_of(way)
    ring = ring_of(way)
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in edges(ring))) / 2
    rnd = random.Random(int(way))
    if n is None:
        n = 1 if area < 180 else 2 if area < 500 else 3
    if n >= 12:
        return dict(style="tower", floors=n, wall=rnd.choice(("sand", "apricot", "cream", "pearl")))
    if n == 1 or area < 90:
        return dict(style="shed", floors=n, wall=rnd.choice(("pearl", "stone", "buffbrick", "sage")))
    if entry.get("kind") in ("office", "commercial", "retail") and n >= 5:
        return dict(style="office", floors=n, wall=rnd.choice(("panel", "stone", "pearl")))
    if n >= 8:
        return dict(style="soviet", floors=n, wall=rnd.choice(("greybrick", "panel", "sand")))
    if fronts_of(way) and entry.get("kind") == "apartments":
        return dict(style="tenement", floors=n, wall=rnd.choice(("cream", "butter", "rose", "mint", "honey", "pearl")))
    return dict(style="yard", floors=n, wall=rnd.choice(("buffbrick", "cream", "stone", "honey", "pearl", "brick")))


def resolve(way, spec):
    """Full spec with the levels worked out: base, eaves and floors."""
    spec = dict(spec or {})
    guess = auto(way)
    style = spec.pop("style", None) or guess["style"]
    unknown = set(spec) - set(STYLES[style])
    assert not unknown, (way, unknown)
    o = {**STYLES[style], **(guess if guess["style"] == style else {}), **{k: v for k, v in spec.items() if v is not None}, "style": style}
    o["floors"] = spec.get("floors") or levels_of(way) or guess["floors"]
    if o["base"] is None:
        o["base"] = pavement(fronts_of(way) or [max(edges(ring_of(way)), key=lambda e: dist(*e))])
    o["eaves"] = o["base"] + (o["top"] or o["low_height"] + (o["floors"] - 1) * o["pitch"])
    if o["top"] and o["floors"] > 1:
        o["pitch"] = (o["top"] - o["low_height"]) / (o["floors"] - 1)
    return o


def narrow(ring):
    """Typical wing width of a plan."""
    area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in edges(ring))) / 2
    return 2 * area / sum(dist(*e) for e in edges(ring))


# ------------------------------------------------------------------ parts of a front


def per_front(value, k):
    return value[k % len(value)] if isinstance(value, list) else value


RETAIL = (
    "Велика Васильківська вулиця",
    "вулиця Антоновича",
    "Ділова вулиця",
    "вулиця Івана Федорова",
    "Лабораторна вулиця",
    "вулиця Євгена Коновальця",
    "Володимиро-Либідська вулиця",
    "Предславинська вулиця",
    "вулиця Василя Тютюнника",
)
BOARDS = (
    ("graphite", "white"),
    ("navy", "white"),
    ("wine", "cream"),
    ("green", "cream"),
    ("cream", "wine"),
    ("white", "graphite"),
    ("brown", "butter"),
    ("black", "honey"),
    ("orange", "white"),
    ("azure", "white"),
)


def trades(way, k, length, o):
    """Bay letters and signs of a front from the mapped shops, with entrances and a gateway between them."""
    entry, n = PLAN[str(way)], max(1, round(length / 3.6))
    street_ = [s for s in entry["sides"] if isinstance(s, str)][k]
    rnd = random.Random(int(way) * 7 + k)
    shops = {}
    for u, name in entry["shops"][k] if "shops" in entry else ():
        i = next((i for i in sorted(range(n), key=lambda i: abs(i + 0.5 - u * n)) if i not in shops), None)
        if i is not None:
            shops[i] = name
    quiet = o["style"] in ("yard", "shed") or street_ not in RETAIL
    letters = ["d" if i in shops else "s" if any(abs(i - j) < 2 for j in shops) or not quiet and rnd.random() < 0.55 else "w" for i in range(n)]
    free = [i for i in range(n) if letters[i] == "w"] or [i for i in range(n) if letters[i] == "s"]
    rnd.shuffle(free)
    if free and length > 24 and o["style"] in ("tenement", "stalin", "yard"):
        letters[free.pop()] = "a"
    for i in free[:max(1, round(length / 24))] if n > 1 else ():
        letters[i] = "e"
    return "".join(letters), iter([shops.get(i) for i in range(n) if letters[i] in "sd"])


def ground_floor(p, f, y, o, letters, names, cols=()):
    """Shops and doors under the level y. Where the street falls by a storey, that storey gets windows above them."""
    L, n = f.length, len(letters)
    levels = []
    for i in range(n):
        y0 = max(ground(*f.plan(L * i / n, 0.4)), ground(*f.plan(L * (i + 1) / n, 0.4)))
        levels.append(max(0, int((y - y0 - o["low_height"]) / o["pitch"] + 0.25)) if o["floors"] > 1 else 0)
    first = 0
    for i in range(1, n + 1):
        if i == n or levels[i] != levels[first]:
            u0, u1, extra = L * first / n, L * i / n, levels[first]
            if extra:
                _, height, sill = o["window"]
                inside = [(a, b) for a, b in cols if a > u0 + 0.15 and b < u1 - 0.15]
                facade(p, f, u0, u1, storeys(y - extra * o["pitch"], o["pitch"], extra, inside, sill, min(height, o["pitch"] - sill - 0.35), None),
                       C[o["wall"]], C[o["trim"]], None)
            shopfronts(p, f, u0, u1, y - extra * o["pitch"], o, letters[first:i], names)
            first = i


def shopfronts(p, f, start, end, y, o, letters, names):
    low, n = C[o["low"] or o["wall"]], len(letters)
    bays = []
    for i, letter in enumerate(letters):
        u0, u1 = start + (end - start) * i / n, start + (end - start) * (i + 1) / n
        if letter in "sd":
            name = next(names, None)
            fascia, ink = (o["fascia"], o["ink"]) if o["fascia"] else BOARDS[(p.seed + round(u0) + len(name or "")) % len(BOARDS)]
            bays.append((u0, u1, "shop", dict(sign=name, size=min(0.45, 0.85 * (u1 - u0) / max(4, len(name or ""))), fascia=C[fascia] if name or i % 2 else None,
                                              ink=C[ink], door=letter == "d", awning=o["awning"] and C[o["awning"]])))
        elif letter == "e":
            bays.append((u0, u1, "door", dict(leaf=BROWN, frame=C[o["trim"]])))
        elif letter == "w":
            y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
            quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), y0 + 0.5, GRANITE)
            m = max(1, round((u1 - u0) / 3.0))
            w = min(o["window"][0], (u1 - u0) / m - 0.5)
            head = min(y - 0.6, y0 + 3.2)
            if head - y0 > 1.9:
                facade(p, f, u0, u1, [(y0 + 0.5, y, cells(u0, u1, m, w), y0 + 1.25, head, None)], low)
            else:
                quad(p, f, u0, u1, y0 + 0.5, y, low)
        elif letter == "a":
            y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.02
            quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), y0, GRANITE)
            c, half = (u0 + u1) / 2, min(1.7, (u1 - u0) / 2 - 0.3)
            p.arch(f, u0, u1, y0, y, c - half, c + half, max(y0 + 1.2, min(y0 + 2.6, y - half - 0.3)), low, 1.4, pane=BLACK)
            hood(p, f, c - half, c + half, max(y0 + 1.2, min(y0 + 2.6, y - half - 0.3)), half, C[o["trim"]], 0.3, 0.14)
        else:
            bays.append((u0, u1, "wall"))
    street(p, f, y, low, bays)


def decorate(p, f, o, y, top, parts, cols):
    trim, n, pitch, L = C[o["trim"]], o["floors"] - 1, o["pitch"], f.length
    words_ = o["decor"].split()
    marks = [0.3, *[q[0] for q in parts[1:]], L - 0.3]
    if "pilasters" in words_:
        pilasters(p, f, marks, 0.45, y + 0.15, top - 0.15, 0.16, trim)
    if "quoins" in words_:
        for a in (0.02, L - 0.57):
            quoins(p, f, a, a + 0.55, y, top - 0.2, trim, 0.6, 0.1)
    if "rusticated" in words_ and p.lod == 0:
        for k in range(1, 6):
            v = o["base"] + 0.5 + (y - o["base"] - 0.7) * k / 6
            p.box(f, 0, L, v, v + 0.05, 0, 0.03, trim, "b")
    if "aprons" in words_:
        for k in range(min(2, n)):
            aprons(p, f, cols, y + pitch * k + 0.1, y + pitch * k + min(0.6, o["window"][2] - 0.12), trim)
    if "keystones" in words_:
        for k in range(n):
            keystones(p, f, cols, y + pitch * k + o["window"][2] + o["window"][1] + 0.05, trim)
    if "courses" in words_:
        for k in range(min(n, 2)):
            ledge(p, f, 0, L, y + pitch * k - 0.15, 0.28, 0.22, trim)
        if n > 3:
            ledge(p, f, 0, L, y + pitch * (n - 1) - 0.12, 0.22, 0.16, trim)
    if "bands" in words_ and p.lod < 2:
        for k in range(n + 1):
            p.box(f, 0, L, y + pitch * k - 0.18, y + pitch * k + 0.18, 0, 0.16, trim, "blr")
    if "corbels" in words_:
        corbels(p, f, 0.15, L - 0.15, top - 0.5, 0.62, 0.2, 0.42, o["cornice"] * 0.55, trim)
    if "balusters" in words_:
        balusters(p, f, 0.05, L - 0.05, top + 0.45, 0.85, trim, 0.05, 0.5, 3.4)


def deck_out(p, f, o, y, cols):
    """Balconies and loggias of a spec."""
    skins = (C["pearl"], BROWN, C["stone"], C["sky"], C["white"], C["umber"])
    for axis, storeys_, kind, *rest in o["balconies"]:
        if not -len(cols) <= axis < len(cols):
            continue
        c = sum(cols[axis]) / 2
        width = min(rest[0] if rest else 2.6, 2 * c - 0.1, 2 * (f.length - c) - 0.1)
        for k in storeys_:
            if k >= o["floors"] - 1:
                continue
            v = y + o["pitch"] * k + 0.1
            if kind == "iron":
                balcony(p, f, c, width, v, BLACK, C[o["trim"]], 0.95)
            elif kind == "glazed":
                glazed(p, f, c, width, v, min(2.6, o["pitch"] - 0.25), skins[(axis * 3 + k * 5 + p.seed) % len(skins)], WHITE if (axis + k) % 3 else BROWN, 1.0)
            elif p.lod < 2:
                p.box(f, c - width / 2, c + width / 2, v - 0.15, v + 0.95, 0, 1.0, C[o["trim"]], "b")


def crown(p, f, o, top):
    for at_, half, kind in o["crests"]:
        c = min(max(f.length * at_, half + 0.05), f.length - half - 0.05)
        wall, trim = C[o["wall"]], C[o["trim"]]
        if half + 0.05 > f.length / 2:
            continue
        if kind == "arc":
            arc_crest(p, f, c, half, top + 0.35, 0.6, min(1.4, half * 0.6), wall, trim)
        elif kind == "gable":
            p.box(f, c - half, c + half, top + 0.3, top + 0.8, -0.5, 0.1, wall, "u", trim)
            if p.lod < 2:
                gable(p, f, top + 0.8, [(c - half, top + 0.8), (c, top + 0.8 + half * 0.55), (c + half, top + 0.8)], 0.5, wall, trim, 0.1)
        else:
            p.box(f, c - half, c + half, top + 0.3, top + 1.5, -0.6, 0.12, wall, "u", trim)
            ledge(p, f, c - half - 0.1, c + half + 0.1, top + 1.4, 0.25, 0.3, trim)


def front(p, way, e, o, k=0, names=iter(())):
    """One street wall: mouldings, windows, balconies and shops."""
    f = Frame(*e)
    L, style = f.length, o["style"]
    y, top, n = o["base"] + o["low_height"], o["eaves"], o["floors"] - 1
    wall, trim = C[o["wall"]], C[o["trim"]]
    if L < 2.6:
        quad(p, f, 0, L, lowest(*e), top, wall)
        ledge(p, f, 0, L, top - 0.1, 0.45, o["cornice"], trim)
        return
    if n == 0:
        y = top
    groups = per_front(o["groups"], k)
    if not groups:
        m = max(1, round((L - 0.8) / o["step"]))
        groups = [m] if m < 5 else [m // 3, m - 2 * (m // 3), m // 3]
    if style in ("glass", "tower"):
        sheer(p, f, o, y, top, n)
        cols = []
    else:
        parts = rhythm(L, groups)
        width, height, sill = o["window"]
        crowns = o["crowns"]
        crowns = [crowns[min(i, len(crowns) - 1)] for i in range(n)] if crowns else None
        every = []
        for u0, u1, mids in parts:
            gap = (u1 - u0) / len(mids)
            cols = at(mids, min(width * (1.35 if len(mids) == 1 and len(parts) > 1 else 1), gap - 0.35))
            every += cols
            if n:
                facade(p, f, u0, u1, storeys(y, o["pitch"], n, cols, sill, min(height, o["pitch"] - sill - 0.35), crowns), wall, trim,
                       trim if style in ("tenement", "stalin") else None)
        cols = every
        if n:
            decorate(p, f, o, y, top, parts, cols)
            deck_out(p, f, o, y, cols)
            if o["clutter"] and style != "office":
                rnd = random.Random(p.seed + round(L * 10))
                spots = [(cols[i][1] + 0.5, y + o["pitch"] * j + 0.5) for i in range(len(cols) - 1) for j in range(n) if rnd.random() < 0.09]
                conditioners(p, f, spots)
                pipes(p, f, (0.12, L - 0.12), y, top)
    letters = per_front(o["ground"], k)
    if not letters:
        letters, names = trades(way, k, L, o)
    ground_floor(p, f, y, o, letters, names, cols)
    if o["roof"] == "flat":
        p.box(f, 0, L, top, top + 0.75, -0.25, o["cornice"], trim if style != "soviet" else wall, "blr" if p.lod == 2 else "b")
    else:
        ledge(p, f, 0, L, top - 0.1, 0.55, o["cornice"], trim)
    crown(p, f, o, top)


def sheer(p, f, o, y, top, n):
    """Tall or glazed walls: the shader draws the bays, thin slabs and piers give relief."""
    L, wall, trim = f.length, C[o["wall"]], C[o["trim"]]
    bays, floors = max(1, round(L / o["step"])), max(1, n)
    kind = GLASS if o["style"] == "glass" else MASONRY
    quad(p, f, 0, L, y, top, wall, style=kind, floors=floors, uv=[(0, 0), (bays, 0), (bays, floors), (0, floors)])
    if p.lod == 2:
        return
    if o["style"] == "glass":
        for i in range(floors + 1 if p.lod == 0 else 1):
            v = y + (top - y) * i / floors
            p.box(f, 0, L, v - 0.12, v + 0.12, 0, 0.1, trim, "blr")
        for i in range(0, bays + 1, 2 if p.lod == 0 else max(2, bays)):
            u = min(max(L * i / bays, 0.06), L - 0.06)
            p.box(f, u - 0.06, u + 0.06, y, top, 0, 0.14, trim, "btu")
        return
    many = max(1, round(L / 9))
    for i in range(many):
        c, half = L * (i + 0.5) / many, min(1.9, L / many * 0.3)
        p.box(f, c - half, c + half, y, top - 0.3, 0, 1.0, trim, "bfu")
        g = Frame(f.plan(c - half, 1.0), f.plan(c + half, 1.0))
        quad(p, g, 0, g.length, y, top - 0.3, GLASS_PANE, style=GLASS, floors=floors, uv=[(0, 0), (3, 0), (3, floors), (0, floors)])
        if p.lod == 0:
            pitch = (top - 0.3 - y) / floors
            for j in range(floors):
                p.box(f, c - half - 0.05, c + half + 0.05, y + pitch * j, y + pitch * j + 1.0, 0.9, 1.08, (trim, C["pearl"], C["stone"])[(i + j * 3 + p.seed) % 7 % 3], "b")
    for u in (0.0, L - 0.5):
        p.box(f, u, u + 0.5, y, top, 0, 0.18, trim, "btu")


def yard_wall(p, e, party, o):
    f, wall = Frame(*e), C[o["back"] or o["wall"]]
    y0, top = lowest(*e), o["eaves"] + (0.75 if o["roof"] == "flat" else 0.3)
    n = max(1, o["floors"])
    first = max(ground(*f.plan(u, 0.3)) for u in (0, f.length / 2, f.length)) + 1.0
    rows = max(1, round((top - first - 0.3) / o["pitch"]))
    party = party is True and o["floors"] < 8
    if o["style"] == "glass" and not party:
        sheer(p, f, o, y0 + 0.5, top, n)
        return
    if party or f.length < 3 or o["style"] == "shed":
        p.wall(*e, y0, top, wall)
        if o["style"] == "shed" and not party and f.length > 5:
            c = f.length / 2
            pane(p, f, c - min(2.4, c - 1), c + min(2.4, c - 1), first + 0.2, min(top - 0.5, first + 1.8), 0.03, max(1, round(f.length / 4)))
    elif o["style"] == "tower":
        sheer(p, f, o, y0, top, n + 1)
    elif p.lod:
        p.wall(*e, y0, first - 0.6, wall)
        quad(p, f, 0, f.length, first - 0.6, top, wall, style=MASONRY, floors=rows,
             uv=[(0, 0), (max(1, round(f.length / 3.4)), 0), (max(1, round(f.length / 3.4)), rows), (0, rows)])
    else:
        elevation(p, *e, y0, top, wall, 3.4, 1.25, first, o["pitch"], min(1.8, o["pitch"] - 1.2), reveal=wall, depth=0.18)


def lid(p, way, o):
    """Roof with chimneys, dormers and the small things that collect on it."""
    ring, top = ring_of(way), o["eaves"]
    wing = narrow(ring)
    fronts = fronts_of(way) or [max(edges(ring), key=lambda e: dist(*e))]
    f = Frame(*max(fronts, key=lambda e: dist(*e)))
    rnd = random.Random(int(way))
    if o["roof"] == "flat":
        p.cap(ring, top + 0.15, ROOF)
        if o["clutter"] and p.lod < 2 and wing > 7:
            for _ in range(1 if f.length < 25 else 2):
                u, w = rnd.uniform(2, max(2.1, f.length - 6)), rnd.uniform(3, max(3.1, wing * 0.5))
                p.box(f, u, u + 4, top + 0.15, top + 2.9, -w - 3.2, -w, C["pearl"], "u", ROOF)
            if p.lod == 0:
                for _ in range(4):
                    u, w = rnd.uniform(1.5, max(1.6, f.length - 2)), rnd.uniform(1.5, max(1.6, wing * 0.7))
                    p.box(f, u, u + 1.1, top + 0.15, top + 1.0, -w - 0.8, -w, STEEL, "u")
        if o["floors"] >= 14:
            mast(p, *f.plan(f.length / 2, -min(6, wing / 2)), top, top + 9, 0.7)
        return
    mat = {"tin": METAL, "tile": TILE, "copper": C["copper"]}[o["roof"]]
    y = top + 0.45
    if o["mansard"]:
        steep = min(1.2, wing * 0.15)
        p.sweep(ring, y, [(0, 0), (-steep, o["mansard"])], mat)
        for e in fronts:
            g = Frame(*e)
            if p.lod < 2 and g.length > 6:
                for a, b in cells(1.2, g.length - 1.2, max(1, round(g.length / 3.6)), 1.3):
                    p.box(g, a, b, y + 0.3, y + o["mansard"] - 0.25, -steep - 0.4, 0.0, C[o["trim"]], "bu", mat)
                    pane(p, g, a + 0.18, b - 0.18, y + 0.5, y + o["mansard"] - 0.5, 0.03)
        ring, y = offset(ring, -steep), y + o["mansard"]
    slope_roof(p, ring, y, min(3.4, wing * 0.36), min(o["rise"], wing * 0.22), mat)
    if o["chimneys"] and wing > 6:
        n = max(1, round(f.length / 9))
        chimneys(p, f, [(f.length * (i + 0.5) / n, 2.6 + 1.2 * (i % 2)) for i in range(n)], y + 1.2, C[o["back"] or o["wall"]])
    if o["clutter"] and p.lod == 0 and f.length > 9:
        for _ in range(3):
            u = rnd.uniform(1, f.length - 1)
            p.beam(f(u, y + 0.4, -2.2), f(u, y + 3.2, -2.2), 0.05, STEEL)
            for h in (2.4, 2.9):
                p.beam(f(u - 0.6, y + h, -2.2), f(u + 0.6, y + h, -2.2), 0.04, STEEL)


def house(p, way, **spec):
    """A whole building from its spec."""
    o = resolve(way, spec)
    p.seed = int(way) % 251
    names, k = iter(o["signs"]), 0
    for e, side in zip(edges(ring_of(way)), sides_of(way)):
        if isinstance(side, str):
            front(p, way, e, o, k, names)
            k += 1
        else:
            yard_wall(p, e, side, o)
    for hole in PLAN[str(way)].get("holes", []):
        if len(hole) > 2:
            quadring = [tuple(q) for q in hole]
            p.prism(quadring, o["eaves"], o["eaves"] + 0.6, C[o["back"] or o["wall"]])
    lid(p, way, o)
    return o


def roofline(way, spec):
    """Collider height of a house."""
    o = resolve(way, spec)
    return o["eaves"] + (0.6 if o["roof"] == "flat" else 1.2 + o["mansard"])


# ------------------------------------------------------------------ facade dressing helpers


def dress(way, *parts, per=None, **spec):
    """A house with parts beyond the kit: (build, collider). `per` {number: keys} changes single street walls.

    Each part gets (p, frames of the street walls, resolved spec).
    """
    def build(p):
        p.seed, k = int(way) % 251, 0
        o = resolve(way, spec)
        names = iter(o["signs"])
        for e, side in zip(edges(ring_of(way)), sides_of(way)):
            if isinstance(side, str):
                front(p, way, e, {**o, **(per or {}).get(k, {})}, k, names)
                k += 1
            else:
                yard_wall(p, e, side, o)
        lid(p, way, o)
        frames = [Frame(*e) for e in fronts_of(way)]
        for part in parts:
            part(p, frames, o)

    return build, lambda p: hull(p, ring_of(way), roofline(way, spec))


def stacks(spots, skins, out=1.1, k=0):
    """Columns of glazed balconies: (position 0..1, width, first and last upper storey)."""
    def part(p, frames, o):
        if k >= len(frames):
            return
        f = frames[k]
        for i, (at_, width, first, last) in enumerate(spots):
            c = min(max(f.length * at_, width / 2 + 0.05), f.length - width / 2 - 0.05)
            if p.lod:
                y0, y1 = (o["base"] + o["low_height"] + o["pitch"] * j for j in (first, last + 1))
                g, m = Frame(f.plan(c - width / 2, out), f.plan(c + width / 2, out)), last + 1 - first
                p.box(f, c - width / 2, c + width / 2, y0, y1 - 0.3, 0, out, C[skins[i % len(skins)]], "bf")
                quad(p, g, 0, width, y0, y1 - 0.3, C[skins[i % len(skins)]], style=MASONRY, floors=m, uv=[(0, 0), (3, 0), (3, m), (0, m)])
                continue
            for j in range(first, last + 1):
                y = o["base"] + o["low_height"] + o["pitch"] * j + 0.1
                glazed(p, f, c, width, y, min(2.5, o["pitch"] - 0.2), C[skins[(i * 2 + j) % len(skins)]], WHITE if (i + j) % 3 else BROWN, out)

    return part


def railed(spots, k=0):
    """Long iron balconies: (position 0..1, width, upper storeys)."""
    def part(p, frames, o):
        if k >= len(frames):
            return
        f = frames[k]
        for at_, width, floors in spots:
            c = min(max(f.length * at_, width / 2 + 0.05), f.length - width / 2 - 0.05)
            for j in floors:
                balcony(p, f, c, width, o["base"] + o["low_height"] + o["pitch"] * j + 0.1, BLACK, C[o["trim"]], 1.0)

    return part


def arcade(n, half, spring=2.2, k=0):
    """Ground floor of glazed round arches."""
    def part(p, frames, o):
        if k >= len(frames):
            return
        f = frames[k]
        g, top = Frame(f.plan(0, 0.5), f.plan(f.length, 0.5)), o["base"] + o["low_height"]
        p.box(f, 0, f.length, o["base"] - 2, top, 0, 0.5, C[o["wall"]], "bfu", C[o["trim"]])
        for i in range(n):
            portal(p, g, f.length * i / n, f.length * (i + 1) / n, top, half, spring, C[o["wall"]], C[o["trim"]])

    return part


def oriels(spots, width, first, floors, k=0):
    """Canted bay windows hung on the upper storeys."""
    def part(p, frames, o):
        if k >= len(frames):
            return
        f = frames[k]
        for at_ in spots:
            erker(
                p,
                f,
                f.length * at_,
                width,
                0.9,
                0.7,
                o["base"] + o["low_height"] + o["pitch"] * first + 0.3,
                floors,
                o["pitch"] - 0.15,
                C[o["wall"]],
                C[o["trim"]],
                rail=False,
            )

    return part


def shop_strip(top, mat, value=None, ink="white", span=(0, 1), size=0.9, k=0):
    """One continuous fascia over the shops."""
    def part(p, frames, o):
        if k >= len(frames):
            return
        f = frames[k]
        y = o["base"] + top
        board(p, f, f.length * span[0], f.length * span[1], y, y + 0.9, C[mat], None, out=0.35)
        if value:
            c = f.length * sum(span) / 2
            board(p, f, c - 3.6, c + 3.6, y - 0.2, y + 2.0, C["wine"], value, size, C[ink], 0.35)

    return part


def creeper(way):
    """Climbing ivy along the walls of a building."""
    def part(p, frames, o):
        for e in edges(ring_of(way)):
            f = Frame(*e)
            ivy(p, f, [(0, min(f.length, 16), o["base"] + 2, o["eaves"] - 1, 150)], round(f.length))

    return part


def strips(way, step=6.0, width=0.8, mat="white"):
    """Light lesenes and a frieze around a brick yard building."""
    def part(p, frames, o):
        if p.lod == 2:
            return
        for e in edges(ring_of(way)):
            f = Frame(*e)
            if f.length < 3:
                continue
            n = max(1, round(f.length / step))
            low = max(ground(*f.plan(u, 0.3)) for u in (0, f.length)) + 0.2
            for i in range(n + 1):
                u = min(max(f.length * i / n, width / 2), f.length - width / 2)
                p.box(f, u - width / 2, u + width / 2, low, o["eaves"] + 0.2, 0, 0.14, C[mat], "bu")
            ledge(p, f, 0, f.length, o["eaves"] - 0.1, 0.4, 0.4, C[mat])

    return part


def fire_wall(way, x, z, mat):
    """Blank end wall over a windowed one."""
    def part(p, frames, o):
        f = min((Frame(*e) for e in edges(ring_of(way))), key=lambda f: math.dist(f.plan(f.length / 2), (x, z)))
        quad(p, f, 0, f.length, o["base"] + o["low_height"], o["eaves"], C[mat], 0.05)

    return part
