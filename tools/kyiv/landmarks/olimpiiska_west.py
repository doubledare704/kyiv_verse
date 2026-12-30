"""Velyka Vasylkivska, Antonovycha, Saksahanskoho and Skoropadskoho houses north of the Olimpiiska quarter, from photographs."""

import math

from khreshchatyk_baseina import glazed, rhythm
from khreshchatyk_kit import BLACK
from khreshchatyk_south import at, balusters, bow, facade, hood, hull, ledge, pane, quad, stack
from khreshchatyk_vasylkivska import gable, storeys
from kit import PALETTE, Frame, cells, dist, edges, ground, oriented
from maidan import balcony, cornice, lowest
from olimpiiska_kit import C, front, fronts_of, lid, resolve, ring_of, roofline, sides_of, yard_wall

HOUSES, MODELED = {}, {}
WEST = dict(  # muted where the low sun hits the wall, stronger on the shaded side
    gold="dfb544", jade="8fc7a4", turquoise="7fc8b8", ice="c3d3dc", taupe="9c8468", ivory="e6d39e", straw="dfc073", mist="dcd9cf",
    salmon="c4654a", buff="a58d70", maize="cbae6c", vanilla="d0bb84", peach="ba8672", blush="d99a7e", amber="cf9a45", apricot2="c67d52",
    lilac="a8959a", pink="d9a2a4", celadon="b4c2a6", khaki="a3917a", aqua="8fcdbd", terra="b0604d", snow="e6e8ea", pale="c9cfbf",
    smoke="7d7a78", fawn="e0c48c", clay="a9704f", drab="b5966e", dune="b3a47a", dove="9b9ca2", shell="dd9c78", sulphur="cdb262",
    ciel="93b5ca", rosy="b58474",
)
PALETTE.update({f"landmark_paint_ol_{k}": v for k, v in WEST.items()})
C.update({k: f"landmark_paint_ol_{k}" for k in WEST})


def dress(way, *parts, per=None, **spec):
    """A house with parts beyond the kit, and other spec keys for some of its street walls in `per` {number: keys}.

    Each part gets (p, frames of the street walls, resolved spec).
    """
    def build(p):
        p.seed, k = way % 251, 0
        o = resolve(way, spec)
        names = iter(o["signs"])
        for e, side in zip(edges(ring_of(way)), sides_of(way)):
            if isinstance(side, str):
                front(p, way, e, {**o, **(per or {}).get(k, {})}, k, names)
                k += 1
            else:
                yard_wall(p, e, side, o)
        lid(p, way, o)
        for part in parts:
            part(p, [Frame(*e) for e in fronts_of(way)], o)
    MODELED[way] = build, lambda p: hull(p, ring_of(way), roofline(way, spec))


def decks(*spots, k=0):
    """Balconies between window axes: (position 0..1, width, upper storeys, kind)."""
    def part(p, frames, o):
        f = frames[k]
        for at_, width, floors, kind in spots if p.lod < 2 else ():
            for i in floors:
                v = o["base"] + o["low_height"] + o["pitch"] * i + 0.1
                if kind == "iron":
                    balcony(p, f, f.length * at_, width, v, BLACK, C[o["trim"]], 0.95)
                else:
                    glazed(p, f, f.length * at_, width, v, min(2.6, o["pitch"] - 0.25), C[kind], C["white"])
    return part


def spire(at_, half, rise, mat, needle=2.0, base=1.6, k=0):
    """Pyramid roof on a square drum over the eaves."""
    def part(p, frames, o):
        f = frames[k]
        x, z = f.plan(f.length * at_, -half - 0.1)
        y = o["eaves"] + 0.4
        stack(p, x, z, f.u, [(half, y), (half, y + base), (half + 0.25, y + base + 0.1), (half + 0.25, y + base + 0.35)], C[o["wall"]])
        y += base + 0.35
        stack(p, x, z, f.u, [(half + 0.2, y), (half * 0.45, y + rise * 0.55), (0.06, y + rise)], C[mat])
        if p.lod < 2:
            p.beam((x, y + rise - 0.2, z), (x, y + rise + needle, z), 0.12, C[mat])
    return part


def tint(mat, storeys, a=0.0, b=1.0, k=0, course=None):
    """Another wall color on some storeys between two positions, around the windows; as stripes with a course height."""
    def part(p, frames, o):
        if p.lod == 2:
            return
        f = frames[k]
        L, y, (width, height, sill) = f.length, o["base"] + o["low_height"], o["window"]
        groups = o["groups"][k % len(o["groups"])] if isinstance(o["groups"], list) else o["groups"]
        spans = rhythm(L, groups)
        cols = []
        for u0, u1, mids in spans:
            wide = min(width * (1.35 if len(mids) == 1 and len(spans) > 1 else 1), (u1 - u0) / len(mids) - 0.35)
            cols += [c for c in at(mids, wide) if c[0] > L * a and c[1] < L * b]
        cuts = [L * a, *(u for c in cols for u in c), L * b]
        for i in storeys:
            v = y + o["pitch"] * i
            head = v + sill + min(height, o["pitch"] - sill - 0.35)
            for u0, u1 in zip(cuts[::2], cuts[1::2]):
                for j in range(round(o["pitch"] / course / 2) if course else 1):
                    quad(p, f, u0, u1, v + j * 2 * (course or 0), v + j * 2 * course + course if course else v + o["pitch"], C[mat], 0.03)
            if course:
                continue
            for u0, u1 in cols:
                quad(p, f, u0, u1, v, v + sill, C[mat], 0.03)
                quad(p, f, u0, u1, head, v + o["pitch"], C[mat], 0.03)
    return part


def gable_at(at_, half, rise, k=0, flat=0.0):
    """Pediment on an attic that carries on the risalit below; `flat` is half the width of a level top."""
    def part(p, frames, o):
        f, top = frames[k], o["eaves"]
        c, wall, trim = f.length * at_, C[o["wall"]], C[o["trim"]]
        peak = lambda v: [(c - flat, top + v + rise), (c + flat, top + v + rise)] if flat else [(c, top + v + rise)]
        p.box(f, c - half, c + half, top + 0.3, top + 0.9, -0.5, 0.25, wall, "u", trim)
        if p.lod < 2:
            gable(p, f, top + 0.9, [(c - half - 0.2, top + 0.9), *peak(0.9), (c + half + 0.2, top + 0.9)], 0.6, trim, trim, 0.4)
            gable(p, f, top + 1.05, [(c - half + 0.3, top + 1.05), *peak(0.6), (c + half - 0.3, top + 1.05)], 0.1, wall, wall, 0.44)
    return part


def loggia(storey, n, k=0, out=0.5):
    """White arches on columns before one storey, with a balustrade."""
    def part(p, frames, o):
        f = frames[k]
        L, y = f.length, o["base"] + o["low_height"] + o["pitch"] * storey
        g = Frame(f.plan(0, out), f.plan(L, out))
        for i in range(n):
            u0, u1 = L * i / n, L * (i + 1) / n
            half = (u1 - u0) / 2 - 0.25
            bow(p, g, u0, u1, y, y + o["pitch"], u0 + 0.25, u1 - 0.25, y + 0.05, y + o["pitch"] - half - 0.3, half, C["white"], 0.45, C["glass_dark"])
        p.box(f, 0, L, y, y + o["pitch"], 0, out, C["white"], "bf")
        balusters(p, g, 0, L, y, 0.95, C["white"], 0.35)
        ledge(p, g, 0, L, y + o["pitch"] - 0.1, 0.35, 0.35, C["white"])
    return part


def corner(a, b, center, n=4, attic=2.0, dome=None, height=1.0, steeple=0.0, wall=None):
    """Rounded corner bay from plan point a to b, in ring order, with a raised parapet and maybe a dome of a material or a pointed roof `steeple` metres high."""
    def part(p, frames, o):
        (cx, cz), y, top = center, o["base"] + o["low_height"], o["eaves"]
        t0, t1 = (math.atan2(q[1] - cz, q[0] - cx) for q in (a, b))
        turn = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
        r0, r1 = dist(a, center), dist(b, center)
        m = n if p.lod == 0 else 3
        ring = [(cx + (r0 + (r1 - r0) * i / m) * math.cos(t0 + turn * i / m), cz + (r0 + (r1 - r0) * i / m) * math.sin(t0 + turn * i / m))
                for i in range(m + 1)]
        skin, trim, (width, high, sill) = C[wall or o["wall"]], C[o["trim"]], o["window"]
        for e in zip(ring, ring[1:]):
            f = Frame(*e)
            L = f.length
            half = min(width, L - 0.5) / 2
            quad(p, f, 0, L, lowest(*e), y, C[o["low"] or o["wall"]])
            if p.lod < 2:
                pane(p, f, L / 2 - half, L / 2 + half, ground(*f.plan(L / 2, 0.4)) + 0.7, y - 0.8, 0.04)
            facade(p, f, 0, L, storeys(y, o["pitch"], o["floors"] - 1, [(L / 2 - half, L / 2 + half)], sill, min(high, o["pitch"] - sill - 0.35), None),
                   skin, trim, trim)
            quad(p, f, 0, L, top, top + attic, skin)
            for v, out in ((y - 0.15, 0.25), (top - 0.1, o["cornice"] * 0.7), (top + attic - 0.3, 0.35)) if p.lod < 2 else ():
                ledge(p, f, 0, L, v, 0.35, out, trim)
        for e in ((b, center), (center, a)):
            p.wall(*e, top, top + attic, skin)
        p.cap([*ring, center], top + attic, C["tin"])
        if steeple:
            stack(p, cx, cz, frames[0].u, [(1.5, top + attic), (1.5, top + attic + 0.8), (0.06, top + attic + steeple)], C["steel"])
        if dome:
            r = min(r0, r1) * 0.8
            v = top + attic
            p.lathe(cx, cz, [(r, v), (r, v + 0.5), (r * 0.95, v + 0.55 + r * 0.45 * height), (r * 0.7, v + 0.55 + r * 0.9 * height),
                             (r * 0.3, v + 0.55 + r * 1.2 * height), (0.12, v + 0.55 + r * 1.45 * height), (0.04, v + r * 1.45 * height + 2.8)],
                    [14, 8, 6][p.lod], C[dome])
    return part


def block(*points, height=3.4, wall=None):
    """Raised top storey over a part of the plan, points in any ring order."""
    ring = oriented(list(points))

    def part(p, frames, o):
        top, skin = o["eaves"] + 0.3, C[wall or o["wall"]]
        for e in edges(ring):
            f = Frame(*e)
            cols = cells(0, f.length, max(1, round(f.length / 3.0)), min(1.3, f.length * 0.4)) if height > 2.5 else []
            facade(p, f, 0, f.length, [(top, top + height, cols, top + 0.9, top + height - 0.9, None)], skin, C[o["trim"]])
        cornice(p, ring, top + height, 0.7, 0.6, C[o["trim"]])
        p.cap(ring, top + height + 0.6, C["tin"])
    return part


def battlements(k=0, step=1.5):
    """Merlons of the castle-like houses."""
    def part(p, frames, o):
        f, top = frames[k], o["eaves"]
        for a, b in cells(0.2, f.length - 0.2, round(f.length / step), 0.75) if p.lod < 2 else ():
            p.box(f, a, b, top + 0.4, top + 1.5, -0.3, 0.25, C[o["wall"]], "u", C[o["trim"]])
    return part


def arcade(*spans, out=0.4, mat=None, glass=None, k=0):
    """Ground floor openings under round arches: (from 0..1, to 0..1, half width, height of the springing, storeys)."""
    def part(p, frames, o):
        f = frames[k]
        g = Frame(f.plan(0, out), f.plan(f.length, out))
        for a, b, half, spring, upper in spans:
            u0, u1 = f.length * a, f.length * b
            c = (u0 + u1) / 2
            y0 = max(ground(*g.plan(u0, 0.3)), ground(*g.plan(u1, 0.3))) + 0.05
            top = o["base"] + o["low_height"] + o["pitch"] * upper
            wall = C[mat or o["low"] or o["wall"]]
            quad(p, g, u0, u1, lowest(f.plan(u0), f.plan(u1)), y0, C["granite"])
            bow(p, g, u0, u1, y0, top, c - half, c + half, y0, min(y0 + spring, top - half - 0.35), half, wall, min(0.38, out - 0.05),
                C[glass] if glass else BLACK, panes=3)
            hood(p, g, c - half, c + half, min(y0 + spring, top - half - 0.35), half, C[o["trim"]], 0.35, 0.14)
            p.box(f, u0, u1, y0, top, 0, out, wall, "bfu")
            ledge(p, g, u0, u1, top - 0.1, 0.3, 0.2, C[o["trim"]])
    return part


# ------------------------------------------------ Velyka Vasylkivska, even side

dress(45593448, tint("ivory", range(6), 2 / 7, 5 / 7),  # 26
    style="tenement", floors=7, wall="gold", trim="cream", low="ash", pitch=3.45, groups=(2, 3, 2), crowns=(None, "flat", None, "arch", "arch", None),
    decor="pilasters aprons keystones", cornice=0.6, crests=((0.5, 3.6, "arc"),), ground="sdsadd", signs=(None, "Yves Rocher", None, None),
    balconies=((1, (1, 2, 3, 4, 5), "iron", 2.7), (-2, (0, 1, 2, 3, 4), "iron", 2.7), (1, (0,), "glazed", 2.7)))
dress(45600764,  # 28
    arcade((0.385, 0.615, 1.75, 5.0, 1.0), out=0.5, mat="jade"), decks((0.19, 5.8, (0, 1, 2), "iron"), (0.81, 5.8, (0, 1, 2), "iron"), (0.5, 3.4, (1, 2), "iron")),
    style="tenement", floors=4, wall="jade", trim="cream", low="jade", pitch=4.0, groups=(3, 0, 3), crowns=("flat", "ledge", "arch"),
    decor="courses pilasters quoins corbels rusticated keystones", crests=((0.5, 2.6, "block"),), ground="sdxds", signs=(None, None, "Make Up Forever", None), cornice=0.8)
dress(45600765, gable_at(0.5, 1.7, 1.2),  # 30
    decks((0.11, 3.8, (0, 1, 2), "iron"), (0.89, 3.8, (0, 1, 2), "iron")),
    style="tenement", floors=4, wall="ice", trim="white", low="ice", pitch=3.8, groups=(2, 2, 1, 2, 2), crowns=("ledge", "pediment", "arch"),
    decor="courses pilasters quoins corbels rusticated keystones")
dress(45600724, gable_at(0.5, 1.7, 1.3), spire(0.5, 1.6, 3.6, "umber", 2.2, 1.2),  # 32-A
    decks((0.21, 3.2, (0, 1, 2), "iron"), (0.79, 3.2, (0,), "iron"), (0.79, 3.2, (1, 2), "white")),
    style="tenement", floors=4, wall="turquoise", trim="white", low="graphite", pitch=3.9, groups=(3, 0, 3), crowns=("pediment", "ledge", "arch"),
    decor="courses pilasters corbels keystones", mansard=1.9, roof="tile")
dress(45600751, gable_at(0.5, 1.9, 1.2), spire(0.5, 1.5, 2.4, "green", 1.8, 1.3),  # 34
    decks((0.143, 3.9, (0, 1, 2), "iron"), (0.857, 3.9, (0, 1, 2), "iron")),
    style="tenement", floors=4, wall="straw", trim="white", pitch=3.8, groups=(2, 1, 1, 1, 2), crowns=("flat", "ledge", "arch"),
    decor="courses pilasters corbels keystones", ground="asess", signs=(None, "Яш", None), awning="sage")
dress(45600752, arcade((0.02, 0.32, 2.7, 1.6, 0), (0.35, 0.65, 2.7, 1.6, 0), (0.68, 0.98, 2.7, 1.6, 0), mat="umber", glass="glass_dark"),  # 36
    style="stalin", floors=5, wall="umber", trim="darkbrick", low="umber", pitch=3.35, low_height=5.0, groups=(7,), window=(1.35, 1.7, 0.95), decor="corbels", roof="tin",
    cornice=0.7, balconies=((1, (1, 2), "glazed", 3.2), (5, (1, 2, 3), "glazed", 3.2), (3, (1,), "iron", 2.4), (1, (3,), "iron", 3.2)), ground="xxx")
dress(45600753, gable_at(0.5, 2.6, 0.7),  # 38
    decks((0.1, 2.7, (0, 1), "iron"), (0.1, 2.7, (2,), "umber"), (0.9, 2.7, (0, 2), "iron"), (0.9, 2.7, (1,), "umber")),
    style="tenement", floors=4, wall="straw", trim="cream", pitch=3.75, groups=(2, 1, 1, 1, 2), crowns=("pediment", "ledge", "flat"),
    decor="courses pilasters corbels aprons keystones")
dress(45600743, tint("straw", (0, 1)), gable_at(0.5, 3.6, 2.4), tint("coral", (4,), 0, 0.3), tint("coral", (4,), 0.7, 1),  # 40
    decks((0.17, 3.6, (1, 4), "iron"), (0.17, 3.6, (2, 3), "umber"), (0.83, 3.6, (1, 2), "iron"), (0.83, 3.6, (3,), "umber"), (0.5, 6.0, (1,), "iron"),
          (0.5, 2.0, (2, 3), "white")),
    style="tenement", floors=6, wall="white", trim="white", low="wine", pitch=3.45, groups=(3, 3, 3), crowns=(None,), decor="courses pilasters",
    window=(1.3, 1.9, 0.85), mansard=2.6, roof="copper", fascia="red", cornice=0.6)
HOUSES[45600745] = dict(  # 42
    style="stalin", floors=7, wall="pearl", trim="white", low="ash", pitch=3.2, low_height=4.4, groups=(5,), decor="courses bands", roof="tin", rise=0.8,
    balconies=((0, (0, 1, 2, 3), "glazed", 2.8),))
dress(45600746, gable_at(0.5, 2.2, 1.5),  # 44
    decks((0.14, 3.8, (0, 1, 2), "iron"), (0.86, 3.8, (0, 1, 2), "iron"), (0.5, 2.8, (0,), "iron")),
    style="tenement", floors=4, wall="straw", trim="white", pitch=3.95, groups=(2, 1, 1, 1, 2), crowns=("ledge", "ledge", "arch"),
    decor="courses pilasters corbels keystones", awning="umber")
dress(45600737, gable_at(0.45, 4.6, 3.6, flat=2.3),  # 46
    decks((0.11, 3.6, (0, 1, 4), "iron"), (0.11, 3.6, (2,), "white"), (0.83, 4.2, (0, 1, 2, 3, 4), "iron")),
    style="tenement", floors=6, wall="ivory", trim="cream", low="ivory", pitch=3.6, groups=(2, 4, 3), crowns=(None, "arch", "arch", None, "arch"),
    decor="courses corbels rusticated", mansard=2.6, window=(1.2, 2.2, 0.7))
dress(45600738,  # 48
    arcade((0, 0.25, 1.35, 9, 1), (0.25, 0.5, 1.35, 9, 1), (0.5, 0.75, 1.35, 9, 1), (0.75, 1, 1.35, 9, 1), out=0.5, mat="umber", k=1), loggia(1, 5, 1),
    tint("brick", (4,), k=2), tint("brick", (4,), k=3), decks((0.5, 3.0, (3,), "umber"), (0.5, 8.0, (2,), "iron"), k=1), decks((0.5, 5.4, (0,), "iron"), k=4),
    arcade((0.1, 0.55, 2.0, 1.4, 0), out=0.3, k=4), gable_at(0.25, 1.4, 1.6, 3), gable_at(0.75, 1.4, 1.6, 3),
    per={1: dict(wall="white", low="umber", ground="xxxx", decor="corbels", balconies=()), 4: dict(wall="pearl", low="pearl", balconies=())},
    style="stalin", floors=6, wall="taupe", trim="pearl", low="umber", pitch=3.35, low_height=4.8, roof="tin", decor="courses corbels",
    groups=[(8,), (4,), (3,), (11,), (4,)], balconies=((1, (1, 3), "glazed", 3.0), (4, (1, 2, 3), "iron", 2.8), (-2, (1, 2), "glazed", 3.0)))


# ------------------------------------------------ Velyka Vasylkivska, odd side

dress(36959313,  # 27
    decks((0.26, 3.4, (0, 1, 2, 3, 4), "iron"), (0.74, 3.4, (0, 1, 2, 3, 4), "iron"), (0.5, 4.2, (1, 2, 3, 4), "maize")), gable_at(0.5, 2.6, 1.2, flat=1.4),
    style="tenement", floors=7, wall="maize", trim="cream", low="sand", pitch=3.35, groups=(1, 2, 2, 2, 1), crowns=(None,), decor="pilasters", cornice=0.5,
    window=(1.6, 2.0, 0.8))
dress(45590732, arcade(*((i / 7 + 0.01, (i + 1) / 7 - 0.01, 1.8, 2.0, 0) for i in (0, 2, 4, 6)), out=0.3, mat="darkbrick"),  # 29
    decks(*((x, 3.0, (1,), "iron") for x in (0.12, 0.37, 0.63, 0.88)), *((x, 3.0, (5,), "umber") for x in (0.24, 0.5, 0.76))),
    style="stalin", floors=7, wall="buff", trim="rose", low="darkbrick", pitch=3.3, low_height=5.6, groups=(15,), window=(1.4, 1.75, 0.9),
    decor="courses corbels rusticated", roof="tin", ground="xsxsxsx", signs=("Tashinomi", "Yolo Bubble Tea", "Kims"))
dress(45591628, gable_at(0.12, 1.6, 1.4), gable_at(0.88, 1.6, 1.4),  # 33
    decks((0.12, 3.2, (0, 1, 2), "iron"), (0.88, 3.2, (0, 2), "iron"), (0.88, 3.2, (1,), "white")),
    style="tenement", floors=4, wall="salmon", trim="ivory", low="graphite", pitch=3.85, groups=(2, 5, 2), crowns=("pediment", "seg", "flat"),
    decor="courses pilasters corbels aprons keystones", cornice=0.8)
dress(45591625, gable_at(0.5, 1.6, 1.1),  # 41, the northern house of this number has no usable photograph
    decks((0.28, 3.8, (0, 1, 2), "white"), (0.72, 3.8, (0, 1, 2), "white")),
    style="tenement", floors=4, wall="honey", trim="cream", low="stone", pitch=3.8, groups=(1, 2, 1, 2, 1), crowns=("ledge", "ledge", "arch"),
    decor="courses pilasters corbels keystones aprons", crests=((0.1, 1.8, "block"), (0.9, 1.8, "block")), ground="sdesa", signs=("Persona", None, "Konteyner"))
dress(45591626, corner((-614.1, 985.5), (-607.0, 992.3), (-608.6, 986.6), attic=2.6),  # 43/16
    style="tenement", floors=6, wall="vanilla", trim="cream", low="vanilla", pitch=3.4, groups=[(4, 5, 5), (1,), (1,), (3, 3, 3)], crowns=(None, "flat", None),
    per={3: dict(crests=())}, decor="courses aprons", window=(1.35, 1.95, 0.85), crests=((0.62, 3.4, "arc"),),
    balconies=((2, (0, 1, 2, 3), "iron", 2.6), (6, (0, 1, 2, 3), "iron", 2.6), (-3, (1, 2, 3), "iron", 2.6), (-6, (1, 2), "glazed", 2.8)))


# ------------------------------------------------ Antonovycha, odd side

HOUSES[45600759] = dict(  # 3
    style="tenement", floors=6, wall="drab", trim="cream", low="graphite", pitch=3.4, groups=(1, 2, 1, 2, 1), crowns=(None,), decor="pilasters aprons",
    mansard=2.0, window=(1.4, 1.9, 0.85), balconies=((1, (2, 3, 4), "iron", 2.8), (1, (0, 1), "glazed", 2.8), (-3, (0, 1, 2), "glazed", 2.8), (-3, (3, 4), "iron", 2.8)))
HOUSES[877417073] = dict(  # 3-A
    style="tenement", floors=6, wall="rosy", trim="cream", low="smoke", pitch=3.45, groups=(1, 2, 2, 1), crowns=(None,), decor="courses pilasters",
    window=(1.35, 1.95, 0.85), crests=((0.3, 1.9, "arc"), (0.85, 1.9, "arc")), balconies=((1, (0, 3), "glazed", 2.8), (1, (1, 2), "iron", 2.8), (4, (1, 2, 3), "iron", 2.4)))
HOUSES[877417427] = dict(  # 5
    style="tenement", floors=3, wall="peach", trim="cream", low="peach", pitch=3.8, low_height=4.2, groups=(1, 1, 4, 1, 1), crowns=("ledge", "flat"),
    decor="courses pilasters aprons corbels", crests=((0.13, 1.5, "block"), (0.72, 1.5, "block")), ground="eewwwwa")
HOUSES[45600761] = dict(  # 7, a single storey
    style="tenement", floors=1, wall="dune", trim="white", low="dune", low_height=5.3, roof="tile", rise=2.4, chimneys=False, ground="wwwewwww", clutter=False)
HOUSES[45600726] = dict(  # 9
    style="tenement", floors=6, wall="dune", trim="mist", low="dune", back="rose", pitch=3.4, groups=(2, 1, 3, 1, 1), crowns=("arch", None),
    decor="courses rusticated", window=(1.3, 1.9, 0.85), crests=((0.5, 4.2, "arc"),),
    balconies=((2, (0, 1, 2, 3, 4), "iron", 2.6), (-2, (0, 1, 2, 3, 4), "iron", 2.6)))
dress(45600732, decks((0.13, 4.6, (0, 1, 2), "iron"), (0.86, 3.6, (0, 1, 2), "iron"), (0.5, 3.0, (0,), "iron")),  # 15
    style="tenement", floors=4, wall="amber", trim="cream", low="amber", pitch=3.9, groups=(2, 4, 2), crowns=("ledge", "flat", "arch"),
    decor="courses pilasters quoins corbels aprons rusticated", ground="awwewww", cornice=0.8)
dress(45600733, tint("vanilla", (0, 1, 2, 3, 4), 0.42, 0.64), gable_at(0.88, 2.4, 2.2, flat=1.2),  # 17-A
    decks((0.17, 3.8, (0, 1, 2, 3, 4), "iron"), (0.64, 4.0, (0, 1, 2, 3, 4), "iron")),
    style="tenement", floors=6, wall="lilac", trim="vanilla", low="pearl", pitch=3.35, groups=(2, 2, 2, 1), crowns=(None,), decor="courses rusticated",
    window=(1.4, 1.9, 0.85), ground="sddssa", signs=("Staff", "TTSWTRS", "Serebro", "Park lane", None))
HOUSES[45600731] = dict(  # 13, seen from the side only
    style="stalin", floors=5, wall="taupe", trim="stone", low="ash", pitch=3.4, decor="", roof="tin", balconies=((1, (0, 1, 2, 3), "iron"), (-2, (0, 1, 2, 3), "iron")))
HOUSES[45600734] = dict(  # 19/21, seen from the side only
    style="stalin", floors=5, wall="buff", trim="stone", low="smoke", pitch=3.4, decor="corbels rusticated", roof="tin",
    balconies=tuple((i, (0, 1, 2, 3), "iron") for i in (1, 6, 12, -2)))
dress(45600735, gable_at(0.5, 2.2, 1.0),  # 23
    decks((0.27, 4.4, (0, 1, 2), "iron"), (0.73, 4.4, (0, 1, 2), "iron")),
    style="tenement", floors=4, wall="apricot2", trim="white", low="apricot2", pitch=4.0, groups=(1, 2, 3, 2, 1), crowns=("pediment", "seg", "arch"),
    decor="courses pilasters corbels aprons keystones balusters", cornice=0.9, ground="wwwewww")
dress(45600736, arcade((0.04, 0.2, 1.7, 1.9, 0), out=0.4, mat="ash"),  # 25
    style="stalin", floors=6, wall="buff", trim="stone", low="umber", pitch=3.2, groups=(11,), balconies=((2, (1, 3, 4), "iron", 2.6), (5, (1, 2, 3), "iron", 2.6),
    (8, (1, 2, 3), "glazed", 2.8)), ground="xwwewwwwwe")

# ------------------------------------------------ Antonovycha, even side

dress(45600758, decks(*((0.5 + d, 2.4, (1, 3), "iron") for d in (-0.13, -0.045, 0.045, 0.13))),  # 4/6
    style="stalin", floors=6, wall="pink", trim="snow", low="rose", pitch=3.35, groups=[(6, 8, 6), (1,)], decor="courses pilasters", clutter=False,
    balconies=((2, (1, 3), "slab", 2.4), (-3, (1, 3), "slab", 2.4)))
HOUSES[161202326] = dict(  # 8
    style="tenement", floors=6, wall="celadon", trim="white", low="ash", pitch=3.4, crowns=(None,), decor="courses pilasters", groups=(2, 2, 2, 2),
    window=(1.4, 1.95, 0.85), balconies=((1, (0, 1, 2, 3), "iron", 3.0), (-2, (0, 1, 2, 3), "iron", 3.0)))
HOUSES[50988894] = dict(  # 14
    style="tenement", floors=4, wall="celadon", trim="cream", low="celadon", pitch=3.9, crowns=("ledge", "flat", "arch"), decor="courses", clutter=False)
dress(50988904, decks((0.2, 3.0, (0, 1), "iron"), (0.2, 3.0, (2,), "wine"), (0.55, 3.4, (0, 1, 2), "iron")),  # 16
    style="tenement", floors=4, wall="straw", trim="white", low="straw", pitch=3.9, groups=(1, 2, 2, 2, 1), crowns=("ledge", "ledge", "flat"),
    decor="courses pilasters corbels rusticated", cornice=0.9, ground="ssddsa", signs=("Журавлина та Бруква", "Gorgany", "Еліо", None))
dress(50988895, tint("gold", range(4), 0.18, 0.79), block((-819, 847), (-819, 843), (-823, 843), (-823, 847), height=3.2),  # 18
    decks((0.2, 3.6, (0, 1), "iron"), (0.2, 3.6, (2, 3), "umber"), (0.7, 3.6, (0, 1, 2, 3), "iron")),
    style="tenement", floors=5, wall="khaki", trim="straw", low="pearl", pitch=3.6, groups=(1, 2, 2, 2, 1), crowns=(None,), decor="", window=(1.4, 1.95, 0.85),
    crests=((0.08, 2.0, "arc"),), cornice=0.45, ground="adesdd", signs=("Benya and Zubrik", None, None, "Кіка-Стиль"))
HOUSES[156262610] = dict(  # 20
    style="tenement", floors=5, wall="snow", trim="white", low="snow", pitch=3.7, groups=(1, 2, 2, 2, 1), crowns=("arch", "flat", "arch", None),
    decor="courses pilasters", crests=((0.08, 1.9, "arc"), (0.36, 1.9, "arc"), (0.92, 1.9, "arc")),
    balconies=((2, (1, 2, 3), "iron", 3.0), (-2, (0, 1, 2, 3), "iron", 3.2), (-3, (0, 1, 2, 3), "iron", 2.6)))
HOUSES[56020135] = dict(  # 22, seen from the side only
    style="tenement", floors=6, wall="clay", trim="stone", low="graphite", pitch=3.35, groups=(1, 6, 1), crowns=(None,), decor="courses", window=(1.35, 1.9, 0.85),
    balconies=((2, (0, 1, 2, 3), "iron"), (-3, (0, 1, 2, 3), "iron")))
dress(156262614, tint("snow", (3, 4), 0.29, 0.62, k=1), gable_at(0.21, 2.4, 2.4, 1, 1.0), gable_at(0.7, 2.6, 3.0, 1, 1.0),  # 24
    decks((0.21, 3.6, (0, 1, 2, 3), "gold"), (0.7, 4.2, (0, 1, 2), "gold"), (0.7, 4.4, (3, 4), "umber"), k=1),
    style="tenement", floors=6, wall="gold", trim="snow", low="ice", pitch=3.6, groups=[(3,), (3, 1, 6, 1, 4), (3,)], crowns=(None,), decor="courses", clutter=False,
    window=(1.45, 1.95, 0.85), cornice=0.45)
dress(50988899, corner((-821.4, 995.3), (-818.7, 992.6), (-820.7, 993.3), attic=4.6, wall="snow"),  # 26/26
    decks((0.13, 2.6, (0, 1, 2, 3, 4, 5), "iron"), (0.31, 2.4, (1, 2, 3, 4), "snow"), (0.64, 2.8, (0, 1, 2, 3, 4, 5), "iron")),
    decks((0.28, 2.6, (1, 2, 3, 4, 5), "iron"), (0.68, 2.6, (0, 1, 2, 3, 4), "iron"), (0.48, 2.0, (1, 2, 3), "snow"), k=1), gable_at(0.45, 6.0, 2.6, flat=4.0),
    gable_at(0.14, 2.2, 2.0, 1, 1.2),
    style="tenement", floors=7, wall="aqua", trim="snow", low="ash", pitch=3.3, groups=[(8,), (6,)], crowns=(None,), decor="courses", window=(1.35, 1.95, 0.8), cornice=0.5)
# No photographs: automatic colors with fewer mouldings, the chunk is at its triangle budget.
HOUSES.update({way: dict(style="tenement", crowns=(None,), decor="courses", clutter=False) for way in (161202313, 161202314, 50988897)})

# ------------------------------------------------ Saksahanskoho

HOUSES[45591623] = dict(style="office", floors=4, wall="ash", trim="pearl", low="graphite", pitch=3.8)  # 14
HOUSES[50725381] = dict(  # 45/17
    style="soviet", floors=8, wall="vanilla", trim="panel", low="terra", pitch=3.0, low_height=4.6, fascia="orange", window=(1.6, 1.55, 0.85),
    balconies=tuple((i, tuple(range(7)), "slab" if i % 2 else "glazed", 3.0) for i in (1, 4, 7, 10, 13, 16, 19)))
dress(50725383, gable_at(0.48, 1.6, 0.9),  # 15
    decks((0.13, 4.0, (0, 2), "iron"), (0.13, 4.0, (1,), "snow"), (0.13, 4.0, (3,), "wine"), (0.88, 4.0, (0, 2, 3), "snow"), (0.88, 4.0, (1,), "umber")),
    style="tenement", floors=5, wall="vanilla", trim="snow", low="vanilla", pitch=3.6, groups=(2, 1, 1, 1, 2), crowns=("flat", "ledge", "flat", "arch"),
    decor="courses pilasters corbels quoins", ground="saeds", signs=("Downtown", None, "Spelaya Kanareyka"))
dress(45600729, block((-786.1, 980.5), (-786.1, 986.2), (-784, 989.2), (-779, 991.3), (-772, 991.4), (-772, 980.5), height=3.4),  # 24/27
    decks((0.1, 3.0, (2, 3, 4), "terra"), (0.3, 3.0, (2, 3, 4), "terra"), k=3),
    style="stalin", floors=6, wall="terra", trim="rose", low="terra", pitch=3.35, groups=[(1,), (1,), (1,), (11,), (2,)], decor="courses quoins corbels", roof="tin",
    balconies=((7, (1, 2, 3), "iron", 2.6),))
dress(45600741, decks((0.24, 4.4, (1,), "iron"), (0.24, 4.4, (2,), "umber"), (0.24, 4.4, (3,), "snow"), (0.79, 4.2, (1, 2), "umber"), (0.79, 4.2, (3,), "iron")),  # 20
    style="tenement", floors=5, wall="fawn", trim="cream", low="stone", pitch=3.75, groups=(1, 2, 3, 2, 1), crowns=("flat", "flat", "ledge", "arch"),
    decor="courses pilasters corbels quoins keystones", cornice=0.8)
dress(45600742, gable_at(0.08, 2.9, 2.9), gable_at(0.92, 2.9, 2.9),  # 22
    decks((0.32, 5.4, (1,), "iron"), (0.32, 5.4, (0, 2), "white"), (0.66, 5.4, (0,), "iron"), (0.66, 5.4, (1, 2), "white")),
    style="tenement", floors=4, wall="blush", trim="cream", low="blush", pitch=4.2, groups=(2, 1, 2, 2, 2, 1, 2), crowns=("flat", "flat", "arch"),
    decor="courses pilasters corbels aprons keystones", cornice=0.8, ground="ssdsesdsda", signs=("Індустрія краси", None, "Еко-лавка", None, None, "Coosh", None))
dress(50988898, gable_at(0.92, 2.4, 1.4, flat=1.2), gable_at(0.45, 2.0, 1.4, flat=1.0), gable_at(0.05, 1.6, 1.2, flat=0.8),  # 28
    decks((0.13, 3.0, (0, 1, 2, 3), "iron"), (0.74, 3.4, (0, 2, 3), "iron"), (0.74, 3.4, (1,), "umber")),
    style="tenement", floors=5, wall="straw", trim="cream", low="straw", pitch=3.6, groups=(1, 2, 3, 1, 3, 2, 1), crowns=("flat", "ledge", "ledge", "flat"),
    decor="courses pilasters", clutter=False, ground="wwdwesswwa", signs=(None, "Wow name", None))
HOUSES[50725386] = dict(  # 25
    style="tenement", floors=5, wall="dove", trim="stone", low="dove", pitch=3.55, groups=(1, 2, 1, 2, 1), crowns=(None,), decor="corbels",
    window=(1.25, 1.95, 0.85), cornice=0.8, balconies=tuple((i, (1, 2, 3), "iron", 1.9) for i in (1, 2, 4, 5)), ground="asesd", signs=(None, None, "Neff"))
dress(50725382, gable_at(0.5, 1.5, 2.0, flat=0.8),  # 27
    decks((0.1, 2.9, (0, 1), "umber"), (0.1, 2.9, (2, 3), "snow"), (0.85, 3.6, (1, 2, 3), "iron"), (0.85, 3.6, (0,), "umber")),
    style="tenement", floors=5, wall="shell", trim="cream", low="shell", pitch=3.7, groups=(1, 1, 2, 1, 2), crowns=("ledge", "flat", "flat", "arch"),
    decor="courses pilasters corbels aprons keystones", crests=((0.85, 2.0, "block"),))
HOUSES[50725379] = dict(  # 29
    style="stalin", floors=5, wall="smoke", trim="ash", low="graphite", pitch=3.6, groups=(1, 2, 2, 1), decor="", window=(1.4, 1.8, 0.9), cornice=0.6, roof="tin",
    balconies=((1, (0, 1, 2, 3), "iron", 2.6), (-2, (1, 2, 3), "iron", 2.6)))
dress(50725380, block((-787.1, 1023.9), (-780, 1023.9), (-780, 1031), (-787.1, 1031), height=2.0),  # 31/27
    decks((0.86, 3.0, (0, 1, 2), "iron")), decks((0.75, 3.0, (0, 1, 2), "iron"), k=1),
    style="tenement", floors=4, wall="sulphur", trim="cream", low="sulphur", pitch=3.7, crowns=("ledge", "flat", "arch"), decor="courses pilasters corbels quoins rusticated")
CASTLE = dict(style="tenement", floors=6, wall="pale", trim="snow", low="graphite", pitch=3.45, crowns=(None, "flat", "flat", None), decor="courses aprons",
              window=(1.4, 1.95, 0.85), cornice=0.4)
dress(73385852, battlements(0), battlements(2), corner((-825.8, 1027.0), (-831.0, 1021.8), (-829.6, 1025.8), attic=3.4, steeple=8.5),  # 33
    decks((0.3, 3.0, (0, 1, 2, 3), "umber"), (0.75, 2.6, (1, 2, 3), "iron")), decks((0.55, 3.0, (1, 2, 3), "umber"), k=2), gable_at(0.88, 1.7, 2.0, 2, 1.0),
    gable_at(0.12, 1.7, 2.0, flat=1.0), **CASTLE)
dress(161279302, battlements(), gable_at(0.12, 1.7, 2.0, flat=1.0), decks((0.3, 2.8, (0, 1, 2, 3), "iron"), (0.75, 2.8, (1, 2, 3), "umber")), **CASTLE)  # 35

# ------------------------------------------------ Hetmana Pavla Skoropadskoho

dress(33633279, corner((-822.7, 587.2), (-830.4, 575.8), (-829.3, 583.2), n=6, attic=1.2, dome="steel", height=0.95),  # 7, mansion of O. Tereshchenko
    *(tint("ice", (0,), k=k, course=0.55) for k in (0, 2, 4)),
    style="tenement", floors=2, wall="ciel", trim="snow", low="ciel", pitch=5.4, low_height=4.4, groups=[(4,), (1,), (4,), (1,), (9,)], crowns=("arch",),
    decor="courses corbels rusticated keystones", window=(1.6, 3.2, 0.9), ground=["wew", "w", "www", "w", "wwwwwwww"], chimneys=False)
dress(45593434, gable_at(0.07, 1.8, 1.3),  # 5
    style="tenement", floors=4, wall="dune", trim="cream", low="dune", pitch=3.7, groups=(2, 5, 5, 2), crowns=("seg", "ledge", "flat"),
    decor="courses pilasters corbels keystones", balconies=tuple((i, (0, 1, 2), "iron", 1.9) for i in (3, 5, 7, 10, 12)))
HOUSES[120228875] = dict(  # 5-A, seen from the side only
    style="tenement", floors=6, wall="ash", trim="stone", low="graphite", pitch=3.5, crowns=("arch", None), decor="courses corbels", window=(1.35, 1.95, 0.85),
    balconies=((1, (0, 1, 2, 3), "glazed", 2.6), (-2, (1, 2, 3), "iron", 2.6)))
HOUSES[320993872] = dict(  # 3, seen from the side only
    style="tenement", floors=4, wall="rosy", trim="snow", low="rosy", pitch=3.8, crowns=("arch", "flat", "flat"), decor="courses corbels pilasters")
