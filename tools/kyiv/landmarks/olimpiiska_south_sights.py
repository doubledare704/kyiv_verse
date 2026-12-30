"""Sights around Olimpiiska metro: operetta theatre, Constitutional Court, Olimpiiskyi mall, planetarium, hotels and towers."""

import math

from khreshchatyk_kit import BLACK, BROWN, GLASS_PANE, pilasters, solid
from khreshchatyk_south import at, aprons, bow, corbels, crest, facade, hood, hull, keystones, ledge, pane, quad, stack, street, words
from khreshchatyk_vasylkivska import board, gable, portal
from kit import GLASS, MASONRY, PALETTE, Frame, cells, circle, dist, edges, elevation, ground, offset, oriented
from maidan import GRANITE, ROOF, STEEL, lowest, slope_roof
from olimpiiska_kit import C, fronts_of, ground_floor, pavement, resolve, ring_of, trades
from olimpiiska_south import dress

SIGHTS = dict(theatre="c39794", plinth="6b5049", court="cfcbc0", coping="6e5c4c", teal="6fa3a6", bronze="4a3f38", tileblue="24407f", signblue="1f5fae", sun="f0c22e",
              orangebrick="c96f3c", brickdark="7a332c", tilewhite="dfe2e0", domewhite="e6e8ea", noc="d3cdbd", beigetower="cdbf9f", loggiagrey="8a8c8e")
PALETTE.update({f"landmark_paint_ol_{k}": v for k, v in SIGHTS.items()})
C.update({k: f"landmark_paint_ol_{k}" for k in SIGHTS})
WHITE = C["white"]


def upright(f, u, y, down=False, w=0.0):
    """Frame of lettering that climbs or descends a wall from (u, y)."""
    return (lambda s, t, v: f(u + t, y - s, v + w)) if down else (lambda s, t, v: f(u - t, y + s, v + w))


def glaze(p, f, u0, u1, y0, y1, w, bays, floors, mat=None):
    quad(p, f, u0, u1, y0, y1, mat or C["glass_dark"], w, style=GLASS, floors=floors, uv=[(0, 0), (bays, 0), (bays, floors), (0, floors)])


def windows(p, f, u0, u1, y0, y1, mat, floors, pitch=3.2, w=0.0):
    """Masonry whose windows are drawn by the shader."""
    n = max(1, round((u1 - u0) / pitch))
    quad(p, f, u0, u1, y0, y1, mat, w, style=MASONRY, floors=floors, uv=[(0, 0), (n, 0), (n, floors), (0, floors)])


def rect(f, u0, u1, w0, w1):
    return oriented([f.plan(u, w) for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))])


def barrel(p, f, c, half, y, rise, depth, mat, wall, w=0.25):
    """Round roof running back from the front, closed by a wall in the arch."""
    n = 10 if p.lod == 0 else 4
    arc = [(c - half * math.cos(math.pi * i / n), y + rise * math.sin(math.pi * i / n)) for i in range(n + 1)]
    for q, s in zip(arc, arc[1:]):
        p.face([f(*q, w), f(*s, w), f(*s, -depth), f(*q, -depth)], mat)
    p.face([f(*q, 0.0) for q in arc[::-1]], wall)
    p.face([f(*q, -depth) for q in arc], wall)


# ---------------------------------------------------- Operetta theatre, V. Vasylkivska 53/3

THEATRE = 45776512


def theatre_side(p, f, base, spans):
    """Side wall as (width, windows, kind): hall with two storeys, stair with arched lights, house with three storeys."""
    rose, u = C["theatre"], 0.0
    quad(p, f, 0, f.length, lowest(f.plan(0), f.plan(f.length)), base + 1.5, C["plinth"], 0.05)
    for width, n, kind in spans:
        a, b = u, u + width
        u = b
        cols = cells(a + 0.3, b - 0.3, n, 1.35)
        if kind == "stair":
            g = Frame(f.plan(a, 0.35), f.plan(b, 0.35))
            m = [(width / 2 - 0.7, width / 2 + 0.7)]
            facade(p, g, 0, width, [(base + 1.5, base + 8.4, m, base + 3.9, base + 7.0, "arch"), (base + 8.4, base + 13.2, m, base + 9.3, base + 11.4, "arch")], rose, WHITE)
            p.box(f, a, b, base, base + 13.2, 0, 0.35, rose, "bfu", ROOF)
            ledge(p, g, -0.1, width + 0.1, base + 12.4, 0.6, 0.5, WHITE)
            p.box(g, 0, width, base + 13.0, base + 14.1, -2.5, 0, rose, "u", WHITE)
            continue
        if kind == "house":
            rows = [(1.5, 5.2, 2.2, 4.4), (5.2, 8.6, 6.0, 8.0), (8.6, 12.2, 9.3, 11.3)]
        else:
            rows = [(1.5, 6.4, 2.4, 5.2), (6.4, 12.2, 7.5, 10.5)]
        facade(p, f, a, b, [(base + lo, base + hi, cols, base + c, base + d, "flat") for lo, hi, c, d in rows], rose, WHITE, WHITE)
        for lo, *_ in rows[1:]:
            ledge(p, f, a, b, base + lo - 0.25, 0.5, 0.3, WHITE)
        lo = rows[-1][0]
        pilasters(p, f, [a + 0.35, *((l[1] + r[0]) / 2 for l, r in zip(cols, cols[1:])), b - 0.35], 0.5, base + lo + 0.3, base + 11.8, 0.14, WHITE)
        keystones(p, f, cols, base + 5.25 if kind == "hall" else base + 4.4, WHITE)
        corbels(p, f, a + 0.2, b - 0.2, base + 11.3, 0.8, 0.22, 0.4, 0.4, WHITE)
        ledge(p, f, a, b, base + 11.7, 0.6, 0.65, WHITE)


def theatre_front(p, f, base):
    """Risalit with three doors, giant pilasters and a low attic storey."""
    rose, a, b = C["theatre"], 11.2, f.length - 11.2
    for u0, u1 in ((0, a), (b, f.length)):
        wing = Frame(f.plan(u0), f.plan(u1))
        theatre_side(p, wing, base, [(wing.length, 3, "hall")])
    g = Frame(f.plan(a, 0.7), f.plan(b, 0.7))
    m, side = g.length, 4.3
    bay = (m - 2 * side) / 3
    mids = [side / 2, *(side + bay * (i + 0.5) for i in range(3)), m - side / 2]
    p.box(f, a, b, base - 1, base + 14.2, 0, 0.7, rose, "bfu", ROOF)
    quad(p, g, 0, m, lowest(g.plan(0), g.plan(m)), base + 1.5, C["plinth"], 0.0)
    for c, u0, u1 in ((mids[0], 0, side), (mids[4], m - side, m)):
        facade(p, g, u0, u1, [(base + 1.5, base + 6.4, at([c], 1.45), base + 2.4, base + 5.2, "flat")], rose, WHITE, WHITE)
    for c in mids[1:4]:
        portal(p, Frame(g.plan(0, 0.05), g.plan(m, 0.05)), c - bay / 2, c + bay / 2, base + 6.4, 1.0, 3.2, rose, WHITE, leaf=C["ochre"], width=0.35)
    tall = [(base + 6.4, base + 11.3, at(mids, 1.6), base + 7.5, base + 10.2, None)]
    facade(p, g, 0, m, tall + [(base + 11.3, base + 14.2, at(mids[1:4], 1.6), base + 11.9, base + 13.2, "flat")], rose, WHITE, WHITE)
    aprons(p, g, at(mids[1:4], 1.8), base + 10.45, base + 11.6, WHITE, 0.12)
    for c in (mids[0], mids[4]):
        crest(p, g, c, 1.25, base + 10.6, WHITE, 1.1, 0.3)
    pilasters(p, g, [0.35, side, side + bay, side + 2 * bay, m - side, m - 0.35], 0.6, base + 6.9, base + 13.7, 0.22, WHITE)
    ledge(p, g, 0, m, base + 6.1, 0.55, 0.45, WHITE)
    corbels(p, g, 0.2, m - 0.2, base + 13.3, 0.7, 0.22, 0.4, 0.45, WHITE)
    ledge(p, g, -0.1, m + 0.1, base + 13.7, 0.65, 0.8, WHITE)
    p.box(g, 0, m, base + 11.8, base + 14.3, -8, 0, rose, "fu", ROOF)
    for u in (0.8, side, m / 2, m - side, m - 0.8):
        p.box(g, u - 0.45, u + 0.45, base + 14.3, base + 14.9, -0.8, 0, WHITE, "u")


def theatre_stage(p, f, base):
    """Fly tower: a white and rose temple front over the roofs. f runs along the southern wall."""
    rose, a, b, near, far, eaves = C["theatre"], 21.0, 41.0, -7.0, -33.0, base + 21.5
    ring = rect(f, a, b, near, far)
    p.prism(ring, base + 11, eaves, rose)
    west, south = Frame(f.plan(a, far), f.plan(a, near)), Frame(f.plan(a, near), f.plan(b, near))
    east, north = Frame(f.plan(b, near), f.plan(b, far)), Frame(f.plan(b, far), f.plan(a, far))
    m, ridge = west.length, base + 25.0
    for g in (west, east):
        line = [(0, eaves), (m / 2 - 3.2, ridge - 0.8), (m / 2 - 3.2, ridge + 0.9), (m / 2 + 3.2, ridge + 0.9), (m / 2 + 3.2, ridge - 0.8), (m, eaves)]
        gable(p, g, eaves, line, 0.7, rose, WHITE)
    for g in (south, north):
        p.face([g(0, eaves, 0.3), g(g.length, eaves, 0.3), g(g.length, ridge, -m / 2), g(0, ridge, -m / 2)], ROOF)
    for g in (west, south, east, north):
        ledge(p, g, 0, g.length, eaves - 0.3, 0.6, 0.6, WHITE)
        ledge(p, g, 0, g.length, base + 17.0, 0.3, 0.25, WHITE)
        n = max(2, round(g.length / 4.2))
        pilasters(p, g, [0.4 + (g.length - 0.8) * i / n for i in range(n + 1)], 0.7, base + 13.2, eaves - 0.3, 0.2, WHITE)
        if p.lod == 0:
            for l, r in cells(0.4, g.length - 0.4, n, 1.6):
                p.box(g, l, r, base + 18.0, base + 20.0, 0, 0.12, WHITE, "b")


def theatre(p):
    ring = ring_of(THEATRE)
    west, south, east, north = (Frame(*e) for e in edges(ring))
    base = pavement(fronts_of(THEATRE)[:1])
    theatre_front(p, west, base)
    spans = [(9.7, 3, "hall"), (3.6, 1, "stair"), (22.2, 9, "hall"), (3.6, 1, "stair")]
    spans.append((south.length - sum(s[0] for s in spans), 5, "house"))
    theatre_side(p, south, base, spans)
    theatre_side(p, north, base, spans[::-1])
    elevation(p, ring[2], ring[3], lowest(*ring[2:4]), base + 12.2, C["butter"], 4.5, 1.2, base + 2.5, 4.5, 1.8, reveal=C["butter"])
    slope_roof(p, ring, base + 12.2, 5.0, 2.2, C["ash"], ROOF)
    theatre_stage(p, south, base)


def theatre_collider(p):
    ring, base = ring_of(THEATRE), pavement(fronts_of(THEATRE)[:1])
    south = Frame(*edges(ring)[1])
    solid(p, ring, base + 13.0)
    solid(p, rect(Frame(*edges(ring)[0]), 11.2, 29.2, -7.3, 0.7), base + 14.3)
    solid(p, rect(south, 21, 41, -7, -33), base + 22.5)


# ---------------------------------------------------- Constitutional Court, Zhylianska 14

COURT = 73385845
COURT_TALL = [(-784.3, 1148.0), (-773.2, 1148.5), (-773.3, 1153.4), (-749.2, 1154.3), (-742.2, 1154.5), (-733.9, 1157.8), (-729.0, 1164.1), (-729.2, 1172.3), (-729.7, 1198.6),
              (-736.0, 1198.4), (-736.0, 1193.4), (-742.0, 1193.1), (-741.3, 1174.6), (-750.6, 1165.3), (-779.4, 1163.6), (-779.4, 1158.7), (-784.4, 1158.3)]
COURT_PODIUM = [(-784.6, 1168.0), (-773.7, 1179.1), (-769.5, 1175.6), (-763.9, 1181.5), (-760.9, 1178.5), (-752.6, 1187.1), (-755.6, 1190.5), (-749.3, 1196.4), (-753.0, 1200.5),
                (-742.8, 1211.1), (-730.1, 1211.3), (-690.6, 1211.9), (-690.3, 1199.7), (-729.7, 1198.6), (-736.0, 1198.4), (-736.0, 1193.4), (-742.0, 1193.1), (-741.3, 1174.6),
                (-750.6, 1165.3), (-779.4, 1163.6), (-779.4, 1158.7), (-784.4, 1158.3)]
COURT_HALL = [(-773.7, 1179.1), (-753.0, 1200.5), (-749.3, 1196.4), (-755.6, 1190.5), (-752.6, 1187.1), (-760.9, 1178.5), (-763.9, 1181.5), (-769.5, 1175.6)]
COURT_CROWN = [(-742.2, 1154.5), (-733.9, 1157.8), (-729.0, 1164.1), (-729.2, 1172.3), (-735.4, 1172.3), (-749.0, 1158.7), (-749.2, 1154.3)]


def coping(p, f, y, out=0.25):
    p.box(f, 0, f.length, y, y + 0.55, -0.5, out, C["coping"], "u")


def court_podium(p, base):
    stone = C["court"]
    for a, b in edges(oriented(COURT_PODIUM)):
        if a in COURT_TALL and b in COURT_TALL:
            continue
        f = Frame(a, b)
        L, entrance = f.length, dist(a, (-760.9, 1178.5)) < 1 and dist(b, (-752.6, 1187.1)) < 1
        y1 = base + (14.6 if entrance else 12.8)
        quad(p, f, 0, L, lowest(a, b), base + 0.9, GRANITE)
        quad(p, f, 0, L, base + 0.9, base + 4.6, C["ash"])
        quad(p, f, 0, L, base + 4.6, y1, stone, 0.5)
        p.box(f, 0, L, base + 4.6, y1, 0, 0.5, stone, "bft")
        coping(p, f, y1, 0.75)
        if L > 5 and p.lod < 2:
            n = max(1, round(L / 5.5))
            for l, r in cells(0.4, L - 0.4, n, (L - 0.8) / n - 1.2):
                pane(p, f, l, r, base + 1.9, base + 4.0, 0.03, 3)
            for i in range(n + 1):
                u = 0.5 + (L - 1.0) * i / n
                p.box(f, u - 0.45, u + 0.45, base - 0.5, base + 4.6, 0, 0.5, GRANITE, "bu")
            if not entrance:
                # Nested grooves cut into the slabs.
                for k in range(3 if p.lod == 0 else 1):
                    u0, u1, y = 0.9 + 0.8 * k, L - 0.9 - 0.8 * k, base + 5.5 + 0.8 * k
                    if u1 - u0 > 1.5:
                        p.box(f, u0, u1, y, y + 0.14, 0.5, 0.56, C["coping"], "b")
                        for u in (u0, u1 - 0.14):
                            p.box(f, u, u + 0.14, y + 0.14, y1 - 0.8, 0.5, 0.56, C["coping"], "bu")
        if entrance:
            for value, y in (("КОНСТИТУЦІЙНИЙ", 8.4), ("СУД", 7.3), ("УКРАЇНИ", 6.2)):
                words(p, value, f, L / 2, base + y, 0.68, "landmark_gold", 0.6)
            p.box(f, L / 2 - 0.7, L / 2 + 0.7, base + 10.2, base + 12.0, 0.5, 0.62, "landmark_gold", "b")
    p.cap(oriented(COURT_PODIUM), base + 12.8, ROOF)
    hall = oriented(COURT_HALL)
    p.cap(hall, base + 4.6, C["court"])
    f = Frame(*max(edges(hall), key=lambda e: dist(*e)))
    glaze(p, f, 0, f.length, lowest(f.plan(0), f.plan(f.length)), base + 4.0, 0, 8, 1)
    p.box(f, 0, f.length, base + 4.0, base + 4.6, -0.5, 0.6, stone, "b")
    for i in range(9 if p.lod < 2 else 0):
        u = 0.6 + (f.length - 1.2) * i / 8
        p.box(f, u - 0.35, u + 0.35, lowest(f.plan(u)), base + 4.0, 0, 0.6, GRANITE, "btu")


def court(p):
    base, stone, top = pavement(fronts_of(COURT)[:1]), C["court"], 34.0
    court_podium(p, base)
    tall = oriented(COURT_TALL)
    podium = set(COURT_PODIUM)
    for a, b in edges(tall):
        f = Frame(a, b)
        inner = a in podium and b in podium
        foot, rows = (base + 12.8, 5) if inner else (lowest(a, b), 9)
        first = base + (14.3 if inner else 1.5)
        spans = [(first + 3.2 * k, first + 3.2 * k + 1.75) for k in range(rows)]
        if f.length < 4:
            quad(p, f, 0, f.length, foot, base + top, stone)
        else:
            edge = 1.2 if f.length < 12 else 2.4
            cols = cells(edge, f.length - edge, max(1, round((f.length - 2 * edge) / 2.5)), 1.9)
            p.openings(f, 0, f.length, foot, base + top, cols, spans, stone, 0.35, reveal=C["ash"])
        coping(p, f, base + top)
    p.cap(tall, base + top + 0.2, ROOF)
    crown = oriented(COURT_CROWN)
    y = base + top
    for a, b in edges(crown):
        f = Frame(a, b)
        if f.length > 15:
            m = f.length / 2
            cols = cells(0.8, m - 3.2, 3, 1.3)
            for l, r in ((0, m - 3.2), (m + 3.2, f.length)):
                p.openings(f, l, r, y, y + 4.2, cells(l + 0.4, r - 0.4, len(cols), 1.5), [(y + 1.4, y + 2.9)], stone, 0.3, reveal=C["ash"])
            g = Frame(f.plan(m - 3.2, 0.9), f.plan(m + 3.2, 0.9))
            bow(p, g, 0, 6.4, y, y + 5.4, 0.9, 5.5, y + 1.0, y + 2.8, 1.1, stone, 0.4, flat=True, panes=4)
            p.box(f, m - 3.2, m + 3.2, y, y + 5.4, -2, 0.9, stone, "fu", ROOF)
        else:
            windows(p, f, 0, f.length, y, y + 4.2, stone, 1)
        coping(p, f, y + 4.2)
    p.cap(crown, y + 4.3, ROOF)
    diagonal = (math.sqrt(0.5), math.sqrt(0.5))
    for x, z, half in ((-752.4, 1176.8, 4.2), (-764.0, 1172.2, 2.3), (-746.8, 1188.6, 2.3)):
        stack(p, x, z, diagonal, [(half, base + 12.8), (half, base + 13.6), (half * 0.25, base + 13.6 + half)], C["glass_green"])


def court_collider(p):
    base = pavement(fronts_of(COURT)[:1])
    for ring, top in ((COURT_PODIUM, 13.0), (COURT_HALL, 4.6), (COURT_TALL, 34.4), (COURT_CROWN, 38.5)):
        solid(p, oriented(ring), base + top)


# ---------------------------------------------------- Mall "Олімпійський", V. Vasylkivska 72

MALL = 73385824


def mall_front(p, f, base, o, letters, names, sections):
    """Bronze glazing between fins below, white storeys above; sections list (width share, kind) of the attic."""
    L, y1, y2, y3 = f.length, base + 4.6, base + 13.6, base + 20.6
    ground_floor(p, f, y1, o, letters, names)
    n = max(1, round(L / 6.2))
    glaze(p, f, 0, L, y1, y2, 0.0, n * 3, 3, C["glass_dark"])
    if p.lod < 2:
        for v in (y1, y1 + 3.0, y1 + 6.0):
            p.box(f, 0, L, v, v + (0.9 if v == y1 else 0.35), 0, 0.2, C["bronze"], "blr")
    for i in range(n + 1):
        u = min(max(L * i / n, 0.6), L - 0.6)
        if p.lod < 2:
            p.box(f, u - 0.6, u + 0.6, y1 if p.lod else y1 - 0.4, y2, 0, 0.4, C["stone"], "bu")
        if p.lod < 2 and (L < 60 or i % 2 == 0):
            p.box(f, u - 0.42, u + 0.42, y1 + 1.6, y2 - 0.2, 0.4, 1.0, C["navy"], "b")
            if p.lod == 0 and L < 60:
                p.text("ОЛІМПІЙСЬКИЙ", upright(f, u + 0.2, y1 + 2.0), 0, 0, 0.42, WHITE, 0.0, 1.03, "LEFT")
    ledge(p, f, 0, L, y2 - 0.1, 0.7, 0.8, C["stone"])
    pitch = 3.4
    cols = cells(0.6, L - 0.6, max(2, round(L / (2.7 if L < 60 else 3.6))), 1.6)
    facade(p, f, 0, L, [(y2 + 0.4 + pitch * k, y2 + 0.4 + pitch * (k + 1), cols, y2 + 1.2 + pitch * k, y2 + 3.1 + pitch * k, None) for k in range(2)], WHITE, C["ash"])
    ledge(p, f, 0, L, y3 - 0.1, 0.4, 0.4, WHITE)
    u = 0.0
    for share, kind in sections:
        a, b = u, u + L * share
        u, c, half = b, (a + b) / 2, (b - a) / 2
        if kind == "mansard":
            p.box(f, a, b, y3, y3 + 6.4, -10, -2.2, C["teal"], "fu", ROOF)
            p.face([f(a, y3 + 0.3, -0.1), f(b, y3 + 0.3, -0.1), f(b, y3 + 6.4, -2.2), f(a, y3 + 6.4, -2.2)], C["teal"])
            for l, r in cells(a + 0.3, b - 0.3, max(1, round((b - a) / 3.4)), 2.0) if p.lod < 2 else ():
                p.box(f, l, r, y3 + 0.3, y3 + 6.0, -2.4, 0, WHITE, "bu")
                for v in (y3 + 0.9, y3 + 3.8):
                    pane(p, f, l + 0.3, r - 0.3, v, v + 1.7, 0.04)
        elif kind == "tower":
            p.box(f, a, b, y2 + 0.4, y3 + 8.4, -6, 0.5, WHITE, "u", ROOF)
            for l, r in cells(a + 0.3, b - 0.3, 3, (b - a) / 3 - 0.9):
                glaze(p, f, l, r, y2 + 1.0, y3 + 7.6, 0.54, 1, 5)
            barrel(p, f, c, half, y3 + 8.4, half * 0.42, 14, C["teal"], WHITE, 0.6)
        else:
            quad(p, f, a, b, y3, y3 + 3.6, WHITE)
            p.box(f, a, b, y3, y3 + 3.6, -12, 0, WHITE, "ftu")
            for l, r in cells(a + 0.8, b - 0.8, max(2, round(half / 1.7)), 1.8):
                pane(p, f, l, r, y3 + 0.8, y3 + 2.8, 0.04)
            barrel(p, f, c, half, y3 + 3.6, half * 0.55, 12, C["teal"], WHITE)
            if p.lod < 2:
                r, v = half * 0.5, y3 + 3.8
                arc = [(c - r * math.cos(math.pi * i / 8), v + r * 0.75 * math.sin(math.pi * i / 8)) for i in range(9)]
                p.face([f(*q, 0.05) for q in arc[::-1]], GLASS_PANE)
                hood(p, f, c - r, c + r, v, r * 0.75, C["ash"], 0.3, 0.12)


def mall(p):
    ring = ring_of(MALL)
    south, east, *rest = edges(ring)
    base = pavement([east])
    o = {**resolve(MALL, dict(style="office", floors=6, wall="stone", low="ash", fascia="navy")), "base": base}
    for k, (e, sections) in enumerate(((south, [(0.24, "mansard"), (0.14, "arch"), (0.22, "mansard"), (0.14, "arch"), (0.26, "mansard")]),
                                       (east, [(0.46, "mansard"), (0.16, "tower"), (0.38, "arch")]))):
        f = Frame(*e)
        mall_front(p, f, base, o, *trades(MALL, k, f.length, o), sections)
    for a, b in rest:
        windows(p, Frame(a, b), 0, dist(a, b), lowest(a, b), base + 20.6, WHITE, 6, 3.8)
    p.cap(ring, base + 20.6, ROOF)
    x, z = ring[1]
    p.lathe(x, z, [(0.9, base + 13.0), (0.9, base + 28.0), (0, base + 28.0)], [10, 6, 4][p.lod], BLACK)
    f = Frame(*east)
    board(p, f, 5.5, 16.5, base + 4.9, base + 6.2, C["tileblue"], "ОЛІМПІЙСЬКИЙ", 0.75, WHITE, 1.0)


def mall_collider(p):
    ring = ring_of(MALL)
    base = pavement(edges(ring)[1:2])
    solid(p, ring, base + 20.7)
    for e, spans in ((edges(ring)[0], ((0, 0.24, 6.4), (0.24, 0.38, 6.0), (0.38, 0.6, 6.4), (0.6, 0.74, 6.0), (0.74, 1, 6.4))), (edges(ring)[1], ((0, 0.46, 6.4), (0.46, 0.62, 9.5), (0.62, 1, 6.0)))):
        f = Frame(*e)
        for a, b, h in spans:
            solid(p, rect(f, f.length * a, f.length * b, -10, 0 if h != 6.4 else -1.5), base + 20.6 + h)


# ---------------------------------------------------- Planetarium, V. Vasylkivska 57/3

PLANETARIUM = 45776508
SKY_CENTER = (-585.0, 1488.0)


def ribbon(p, f, y, skin):
    """Upper storey hanging over the pavement: fascia, a strip of sashes and a parapet."""
    L = f.length
    p.box(f, 0, L, y, y + 1.3, -2, 1.0, skin, "b")
    pane(p, f, 0, L, y + 1.3, y + 3.5, 0.75, round(L / 1.6))
    p.box(f, 0, L, y + 3.5, y + 5.2, -0.5, 1.0, skin, "b")
    if p.lod == 0:
        for i in range(round(L / 1.6) + 1):
            u = min(max(1.6 * i, 0.06), L - 0.06)
            p.box(f, u - 0.06, u + 0.06, y + 1.3, y + 3.5, 0.75, 0.9, WHITE, "btu")


def sky_portal(p, f, base):
    """Stone frame around five glazed bays, with the lettering seen in photographs."""
    a, b, top, stone = 9.0, 34.0, base + 12.6, C["court"]
    p.box(f, a, a + 2.4, base - 1, top, -3, 1.4, stone, "u")
    p.box(f, b - 2.4, b, base - 1, top, -3, 1.4, stone, "u")
    p.box(f, a + 2.4, b - 2.4, base + 6.4, top, -3, 1.4, stone, "")
    quad(p, f, a + 2.4, b - 2.4, base - 0.5, base + 6.4, C["glass_dark"], 0.06)
    if p.lod == 0:
        for l, r in cells(a + 2.4, b - 2.4, 5, 3.8):
            quad(p, f, l, r, base + 0.2, base + 5.2, C["tileblue"], 0.1)
        for k in range(7):
            p.box(f, a, b, base + 6.4 + 0.9 * k, base + 6.44 + 0.9 * k, 1.4, 1.42, C["ash"], "blr")
    c = (a + b) / 2
    p.text("Планетарій", f, c, base + 7.6, 1.9, C["signblue"], 0.3, 1.6)
    if p.lod < 2:
        arc = [(c - 2 + 8.5 * t, base + 10.3 + 1.3 * (1 - (t * 1.6 - 0.6) ** 2)) for t in [i / 8 for i in range(9)]]
        for q, s in zip(arc, arc[1:]):
            p.beam(f(*q, 1.6), f(*s, 1.6), 0.3, C["signblue"])
        for i in range(7):
            t = math.pi * i / 6
            p.beam(f(c + 3.6, base + 11.2, 1.5), f(c + 3.6 + 1.7 * math.cos(t), base + 11.2 + 1.5 * math.sin(t), 1.5), 0.35, C["sun"])


def planetarium(p):
    ring = ring_of(PLANETARIUM)
    fronts = fronts_of(PLANETARIUM)
    long, _, west = fronts
    base, stone = pavement([west]), C["court"]
    o = resolve(PLANETARIUM, dict(style="office", floors=2, wall="pearl", low="ash"))
    o["base"] = base
    low = base + 4.6
    for k, e in enumerate(fronts):
        f = Frame(*e)
        ground_floor(p, f, low, o, *trades(PLANETARIUM, k, f.length, o))
        ribbon(p, f, low, stone if e != long else C["pearl"])
        n = round(f.length / 6)
        for i in range(n + 1 if p.lod < 2 else 0):
            u = min(max(f.length * i / n, 0.3), f.length - 0.3)
            p.box(f, u - 0.25, u + 0.25, lowest(f.plan(u, 0.7)), low, 0.45, 0.95, GRANITE, "tu")
    for e in edges(ring):
        if e not in fronts:
            elevation(p, *e, lowest(*e), base + 9.8, C["pearl"], 4.0, 1.8, base + 1.5, 4.4, 1.8, reveal=C["pearl"])
    p.cap(ring, base + 9.6, ROOF)
    sky_portal(p, Frame(*west), base)
    x, z = SKY_CENTER
    n, r, y = [28, 14, 8][p.lod], 12.8, base + 9.6
    p.lathe(x, z, [(r + 0.6, y), (r + 0.6, y + 1.3), (r, y + 1.4)], n, stone, False)
    p.lathe(x, z, [(r * math.cos(t), y + 1.4 + 9.8 * math.sin(t)) for t in [math.pi / 2 * i / (7 if p.lod == 0 else 4) for i in range(8 if p.lod == 0 else 5)]], n, C["domewhite"])
    if p.lod == 0:
        for i in range(14):
            a = 2 * math.pi * i / 14
            pts = [(x + (r + 0.05) * math.cos(t) * math.cos(a), y + 1.4 + 9.85 * math.sin(t), z + (r + 0.05) * math.cos(t) * math.sin(a)) for t in [math.pi / 2 * j / 7 * 0.97 for j in range(8)]]
            for q, s in zip(pts, pts[1:]):
                p.beam(q, s, 0.14, C["ash"], 3)


def planetarium_collider(p):
    ring = ring_of(PLANETARIUM)
    base = pavement(fronts_of(PLANETARIUM)[2:])
    hull(p, ring, base + 9.8)
    y = base + 9.6
    p.lathe(*SKY_CENTER, [(13.2, y), (12.0, y + 5), (8.6, y + 9), (4.0, y + 11), (0, y + 11.4)], 12, "landmark_concrete", False)
    solid(p, rect(Frame(*fronts_of(PLANETARIUM)[2]), 9, 34, -3, 1.4), base + 12.6)


# ---------------------------------------------------- Hotels

SHERATON, TROITSKA = 452669319, 181908477


def sheraton(p):
    """Concave glass front to the square, bowed one to the stadium, white tiled ends."""
    ring = ring_of(SHERATON)
    base, tile, foot, top = pavement(edges(ring)[2:4]), C["tilewhite"], 13.0, 48.0
    for a, b in edges(ring):
        f = Frame(a, b)
        L = f.length
        quad(p, f, 0, L, lowest(a, b), base + 1.0, GRANITE)
        end = L > 20
        if end or L < 1.0:
            quad(p, f, 0, L, base + 1.0, base + foot, C["ash"])
            quad(p, f, 0, L, base + foot, base + top, tile)
            if end:
                for c in (L * 0.38, L * 0.55):
                    glaze(p, f, c - 0.65, c + 0.65, base + 4, base + top - 5, 0.06, 1, 12)
                if p.lod == 0:
                    for k in range(1, 9):
                        p.box(f, 0, L, base + 1.4 * k, base + 1.4 * k + 0.12, 0, 0.04, C["graphite"], "blr")
        else:
            glaze(p, f, 0, L, base + 1.0, base + foot, 0, max(1, round(L / 1.6)), 3)
            glaze(p, f, 0, L, base + foot, base + top, 0, max(1, round(L / 1.6)), 10)
            n = max(1, round(L / 4.8))
            if p.lod < 2:
                for k in range(11):
                    v = base + foot + (top - foot) * k / 10
                    p.box(f, 0, L, v - 0.35, v + 0.35, 0, 0.35, tile, "blr")
                for i in range(n + 1):
                    p.box(f, max(0, L * i / n - 0.35), min(L, L * i / n + 0.35), base + 1.0, base + top, 0, 0.4, tile, "btu")
                    if p.lod == 0 and i < n:
                        for t in (1 / 3, 2 / 3):
                            u = L * (i + t) / n
                            p.box(f, u - 0.09, u + 0.09, base + 1.0, base + foot, 0, 0.3, tile, "btu")
    p.cap(ring, base + top - 0.6, ROOF)
    p.prism(ring, base + top, base + top + 1.0, tile)
    p.prism(offset(ring, -0.5)[::-1], base + top - 0.6, base + top + 1.0, tile)
    north = Frame(*edges(ring)[-1])
    for d in (7, 40):
        p.box(north, 4, 21, base + top - 0.6, base + top + 3.0, -d - 4, -d, C["loggiagrey"], "u", ROOF)
    x, z = north.plan(12, -23.5)
    stack(p, x, z, (1, 0), [(4.0, base + top - 0.6), (4.0, base + top + 0.4), (0.4, base + top + 4.4)], C["glass_green"])


def troitska_base():
    """The square climbs along the hotel: the lobby starts halfway up the slope."""
    levels = [ground(*q) for q in ring_of(TROITSKA)]
    return (min(levels) + max(levels)) / 2


def troitska(p):
    """Four white slabs pinwheeling around dark glass, a stair tower and a crown of steel arches."""
    ring = ring_of(TROITSKA)
    base, tile, foot, top = troitska_base(), C["tilewhite"], 7.5, 60.0
    for a, b in edges(ring):
        f = Frame(a, b)
        L, c = f.length, 16.5
        quad(p, f, 0, L, lowest(a, b), base + 0.8, C["ash"])
        glaze(p, f, 0, c, base + 0.8, base + foot, -2.0, 6, 2)
        p.box(f, 0, 1.0, base + 0.8, base + top - 2, -2, -0.4, tile, "bu")
        glaze(p, f, 1.0, c, base + foot, base + top - 2, -1.2, 9, 15, C["glass_blue"])
        p.box(f, 1.0, c, base + foot - 0.7, base + foot, -2.0, -1.0, tile, "blr")
        p.box(f, c, L, base + 0.8, base + top, -4, 0, tile, "bu")
        p.box(f, 1.0, c, base + top - 2.6, base + top - 2, -3, -0.9, C["graphite"], "b")
        for i in range(6 if p.lod < 2 else 0):
            u = 1.4 + (c - 1.8) * i / 5
            p.box(f, u - 0.3, u + 0.3, base + 0.8, base + foot, -1.7, -1.1, tile, "tu")
            if p.lod == 0:
                p.box(f, u - 0.12, u + 0.12, base + foot + 4, base + top - 8, -1.2, -0.95, C["navy"], "btu")
        if p.lod == 0:
            for k in range(1, 15):
                v = base + foot + (top - 2 - foot) * k / 15
                p.box(f, 1.0, c, v - 0.06, v + 0.06, -1.2, -1.1, STEEL, "blr")
            for i in range(9):
                p.beam(f(1 + 1.8 * i, base + top - 2, -1.0), f(1 + 1.8 * i, base + top + 0.6, -1.0), 0.12, BROWN)
            p.beam(f(1, base + top + 0.6, -1.0), f(c, base + top + 0.6, -1.0), 0.15, BROWN)
            p.text("park inn", upright(f, c + 4.5, base + top - 3, True), 0, 0, 2.6, C["signblue"], 0.2, 0.2, "LEFT")
    p.cap(offset(ring, -1.0), base + top - 2, ROOF)
    f = Frame(ring[0], ring[1])
    cx, cz = f.plan(f.length / 2, -14.2)
    core, y = circle(cx, cz, 6.6, 8, math.pi / 8), base + top + 10
    for i, (a, b) in enumerate(edges(core)):
        p.wall(a, b, base + top - 2, y, tile if i % 2 else C["graphite"])
        p.wall(a, b, y, y + 1.4, C["graphite"])
    p.cap(core, y, ROOF)
    steps = 8 if p.lod == 0 else 4
    for i in range(4 if p.lod < 2 else 2):
        a = math.pi / 2 * i + math.pi / 4
        pts = [(cx + (3.2 + 3.0 * math.cos(t)) * math.cos(a), y + 1 + 5.0 * math.sin(t), cz + (3.2 + 3.0 * math.cos(t)) * math.sin(a)) for t in [math.pi * j / steps for j in range(steps + 1)]]
        for q, s in zip(pts, pts[1:]):
            p.beam(q, s, 0.55, C["tin"], 6 if p.lod == 0 else 3)
    p.beam((cx, y, cz), (cx, y + 10, cz), 0.4, C["tin"])


def troitska_collider(p):
    ring = ring_of(TROITSKA)
    base = troitska_base()
    f = Frame(ring[0], ring[1])
    hull(p, ring, base + 58.5)
    solid(p, circle(*f.plan(f.length / 2, -14.2), 6.6, 8, math.pi / 8), base + 70)


# ---------------------------------------------------- Orange block at Rustaveli 44

ORANGE, ORANGE_WING = 33645899, 113835541


def orange_wall(p, f, u0, u1, base, floors):
    """White base of three storeys, orange brick with ochre stripes above, white eaves."""
    n = max(1, round((u1 - u0) / 3.1))
    cols = cells(u0 + 0.3, u1 - 0.3, n, 1.7)
    top = base + 10.4 + 3.0 * (floors - 3)
    if p.lod:
        windows(p, f, u0, u1, base + 4.4, base + 10.4, WHITE, 2)
        windows(p, f, u0, u1, base + 10.4, top, C["orangebrick"], floors - 3)
    else:
        facade(p, f, u0, u1, [(base + 4.4 + 3.0 * k, base + 7.4 + 3.0 * k, cols, base + 5.2 + 3.0 * k, base + 6.8 + 3.0 * k, None) for k in range(2)], WHITE)
        facade(p, f, u0, u1, [(base + 10.4 + 3.0 * k, base + 13.4 + 3.0 * k, cols, base + 11.2 + 3.0 * k, base + 12.8 + 3.0 * k, None) for k in range(floors - 3)], C["orangebrick"])
    ledge(p, f, u0, u1, base + 10.0, 0.7, 0.6, WHITE)
    ledge(p, f, u0, u1, top - 0.4, 0.9, 0.7, WHITE)
    for i in range(1, n, 3):
        a = (cols[i - 1][1] + cols[i][0]) / 2
        p.box(f, a - 0.35, a + 0.35, base + 10.7, top - 1.5, 0, 0.25, C["ochre"], "btu")
    return top


def orange_base(p, f, base, k=None):
    """Shops under the white storeys, which continue down where the ground falls."""
    o = {**resolve(ORANGE, dict(style="office", floors=6, wall="white", low="white", window=(1.7, 1.6, 0.8))), "base": base, "pitch": 3.0, "low_height": 4.4}
    n = max(1, round(f.length / 6))
    letters, names = trades(ORANGE, k, f.length, o) if k is not None else ("s" * n, iter(()))
    ground_floor(p, f, base + 4.4, o, letters, names, cells(0.3, f.length - 0.3, max(1, round(f.length / 3.1)), 1.7))


def orange_wing(p):
    ring, base = ring_of(ORANGE_WING), pavement(fronts_of(ORANGE))
    for a, b in edges(ring):
        f = Frame(a, b)
        orange_base(p, f, base)
        top = orange_wall(p, f, 0, f.length, base, 10)
    p.cap(ring, top + 0.3, ROOF)
    f = Frame(*max(edges(ring), key=lambda e: dist(*e)))
    for u in (10, 34):
        p.box(f, u, u + 7, top + 0.3, top + 4.2, -13, -6, C["brickdark"], "u", ROOF)


def orange_tower(p):
    ring, base = ring_of(ORANGE), pavement(fronts_of(ORANGE))
    for e in edges(ring):
        f = Frame(*e)
        orange_base(p, f, base, 0 if e in fronts_of(ORANGE) else None)
        top = orange_wall(p, f, 0, f.length, base, 10)
    p.cap(ring, top + 0.3, ROOF)
    n, x, z, r, y = [20, 12, 8][p.lod], -490.0, 1093.6, 8.2, base + 62.0
    drum = lambda k: circle(x, z, k, n)
    p.prism(drum(r), base + 10.4, y, C["orangebrick"], width=2.5, floors=17, style=MASONRY)
    f = Frame((-497.7, 1086.0), (-497.7, 1101.0))
    p.box(f, 1.0, 4.0, base + 10.4, y - 4, -4, 0.4, WHITE, "bu")
    glaze(p, f, 1.4, 3.6, base + 11, y - 5, 0.45, 2, 16)
    p.lathe(x, z, [(r, y - 0.2), (r + 0.9, y + 0.2), (r + 0.9, y + 0.9), (r - 0.4, y + 1.0)], n, C["brickdark"], False)
    p.prism(drum(r - 0.6), y + 0.9, y + 5.0, C["rose"], width=2.5, floors=1, style=MASONRY)
    p.lathe(x, z, [(r - 0.6, y + 5.0), (r + 0.2, y + 5.2), (r + 0.2, y + 5.8), (r * 0.9, y + 8.2), (r * 0.66, y + 11.0), (r * 0.3, y + 13.2), (r * 0.16, y + 13.4)], n, C["brickdark"])
    p.lathe(x, z, [(1.4, y + 13.2), (1.4, y + 15.4), (0, y + 16.0)], 8, WHITE)


def orange_tower_collider(p):
    base = pavement(fronts_of(ORANGE))
    solid(p, ring_of(ORANGE), base + 31.8)
    solid(p, circle(-490.0, 1093.6, 8.2, 10), base + 68)


# ---------------------------------------------------- Towers and glass

CORNER_51, TOWER_72A, CHICAGO, NOC = 85643123, 453443340, 161194402, 166686854


def corner_51(p):
    """Sixteen storeys with blank sides, loggias to the avenue and a grey shop podium under a round canopy."""
    ring = ring_of(CORNER_51)
    base, wall, top = pavement(fronts_of(CORNER_51)), C["beigetower"], 51.5
    for i, (a, b) in enumerate(edges(ring)):
        f = Frame(a, b)
        L, floors = f.length, 16
        quad(p, f, 0, L, base + 4, base + top, wall)
        spans = ((1.0, L - 1.0),) if i % 2 == 0 else ((L * 0.36, L * 0.62),)
        for l, r in spans:
            g = Frame(f.plan(l, 0.9), f.plan(r, 0.9))
            n = max(1, round(g.length / 3))
            p.box(f, l, r, base + 5, base + top - 1.2, 0, 0.9, C["loggiagrey"], "bf")
            glaze(p, g, 0, g.length, base + 5, base + top - 1.2, 0, n * 2, floors - 1, GLASS_PANE)
            for k in range(floors - 1 if p.lod < 2 else 0):
                v = base + 5 + (top - 6.2) * k / (floors - 1)
                p.box(g, 0, g.length, v, v + 1.1, 0, 0.08, (C["loggiagrey"], C["pearl"], C["stone"])[k * 5 % 7 % 3], "blr")
    p.cap(ring, base + top, ROOF)
    p.prism(ring, base + top, base + top + 1.0, wall)
    f = Frame(*edges(ring)[1])
    p.box(f, 6, 14, base + top, base + top + 4, -13, -6, C["navy"], "u", ROOF)
    podium = offset(ring, 3.0)
    for i, e in enumerate(edges(podium)):
        g = Frame(*e)
        n = 5
        street(p, g, base + 4.6, C["ash"], [(g.length * k / n, g.length * (k + 1) / n, "shop", dict(fascia=C["graphite"], door=k == 2, sign="Namelaka" if i == 0 and k == 2 else None)) for k in range(n)])
        p.box(g, -0.8, g.length + 0.8, base + 4.5, base + 5.1, -3, 0.9, C["pearl"], "b", ROOF)
    p.cap(podium, base + 5.0, ROOF)
    x, z = podium[1]
    p.lathe(x, z, [(1.2, base + 4.2), (2.6, base + 4.7), (2.6, base + 5.3), (1.7, base + 5.4), (1.7, base + 6.2), (3.3, base + 6.6), (3.3, base + 7.7), (0, base + 7.7)], [18, 10, 6][p.lod], C["pearl"], False)


def corner_51_collider(p):
    ring, base = ring_of(CORNER_51), pavement(fronts_of(CORNER_51))
    solid(p, offset(ring, 3.0), base + 5.0)
    solid(p, ring, base + 52.5)


def step_ring(a, b, c, d):
    return oriented([(a, c), (b, c), (b, d), (a, d)])


TOWER_STEPS = ((-744.0, -706.0, 1363.5, 1390.5, 0.0, 78.0, 23), (-741.0, -709.0, 1365.5, 1388.5, 78.0, 85.0, 2), (-737.0, -713.0, 1368.0, 1386.0, 85.0, 93.0, 2))


def tower_72a(p):
    """Beige stone tower with dark glass bands, stepping back at the top."""
    ring = ring_of(TOWER_72A)
    base, stone = pavement(edges(ring)[1:2]), C["beigetower"]
    for a, b in edges(ring):
        f = Frame(a, b)
        quad(p, f, 0, f.length, lowest(a, b), base + 1, GRANITE)
        windows(p, f, 0, f.length, base + 1, base + 8, stone, 2)
        ledge(p, f, 0, f.length, base + 7.6, 0.6, 0.4, C["pearl"])
    p.cap(ring, base + 8, ROOF)
    for x0, x1, z0, z1, y0, y1, floors in TOWER_STEPS:
        box = step_ring(x0, x1, z0, z1)
        for a, b in edges(box):
            f = Frame(a, b)
            L, lo, hi = f.length, base + max(8.0, y0), base + y1
            windows(p, f, 0, L, lo, hi, stone, floors, 2.6)
            for l, r in ((0.2, 0.43), (0.56, 0.72)):
                p.box(f, L * l, L * r, lo, hi - 1.5, 0, 0.45, C["glass_dark"], "bfu")
                glaze(p, f, L * l, L * r, lo, hi - 1.5, 0.46, round(L * (r - l) / 1.6), floors)
            if p.lod < 2:
                for u in (0.2, 0.43, 0.56, 0.72):
                    p.box(f, L * u - 0.3, L * u + 0.3, lo, hi, 0, 0.7, C["pearl"], "btu")
                p.box(f, -0.3, L + 0.3, hi - 0.8, hi + 0.8, -0.5, 0.8, C["pearl"], "b")
        p.cap(box, base + y1, ROOF)


def tower_72a_collider(p):
    ring = ring_of(TOWER_72A)
    base = pavement(edges(ring)[1:2])
    solid(p, ring, base + 8)
    for x0, x1, z0, z1, _, y1, _ in TOWER_STEPS:
        solid(p, step_ring(x0, x1, z0, z1), base + y1)


# Mapped building parts: storeys and outline.
CHICAGO_PARTS = (
    (3, [(-839.3, 1248.8), (-848.7, 1248.6), (-848.6, 1242.3), (-832.0, 1242.6), (-832.3, 1258.6), (-839.5, 1258.5)]),
    (16, [(-863.9, 1242.1), (-863.9, 1239.0), (-848.6, 1239.2), (-848.6, 1242.3)]),
    (24, [(-864.0, 1244.7), (-863.9, 1242.1), (-848.6, 1242.3), (-848.7, 1244.9)]),
    (9, [(-832.5, 1277.5), (-828.3, 1277.6), (-828.6, 1299.6), (-848.4, 1299.3), (-848.2, 1288.0), (-836.5, 1288.1), (-836.4, 1282.8), (-832.6, 1282.8)]),
    (14, [(-832.3, 1258.6), (-829.5, 1258.6), (-829.7, 1277.6), (-832.5, 1277.5)]),
    (20, [(-832.4, 1266.0), (-835.7, 1265.9), (-835.6, 1258.5), (-832.3, 1258.6)]),
    (24, [(-836.4, 1282.8), (-836.5, 1288.1), (-848.2, 1288.0), (-848.1, 1282.6)]),
    (24, [(-836.4, 1282.8), (-836.2, 1269.0), (-839.6, 1268.9), (-839.5, 1258.5), (-835.6, 1258.5), (-835.7, 1265.9), (-832.4, 1266.0), (-832.5, 1277.5), (-832.6, 1282.8)]),
    (26, [(-848.1, 1282.6), (-848.0, 1276.0), (-854.6, 1275.9), (-854.7, 1277.8), (-866.5, 1277.6), (-866.2, 1259.3), (-864.2, 1259.3), (-864.0, 1244.7), (-848.7, 1244.9),
          (-848.7, 1248.6), (-839.3, 1248.8), (-839.5, 1258.5), (-839.6, 1268.9), (-836.2, 1269.0), (-836.4, 1282.8)]),
)


def chicago(p):
    """Stepped massing from the mapped parts. shortcut: wall colors are neutral, repaint when a photograph turns up."""
    base = pavement(fronts_of(CHICAGO))
    o = {**resolve(CHICAGO, dict(style="office", floors=2, wall="stone", low="ash")), "base": base}
    for k, e in enumerate(fronts_of(CHICAGO)):
        f = Frame(*e)
        if f.length > 5:
            ground_floor(p, f, base + 4.6, o, *trades(CHICAGO, k, f.length, o))
    for floors, ring in CHICAGO_PARTS:
        ring, top = oriented(ring), base + 4.6 + 3.3 * (floors - 1)
        for a, b in edges(ring):
            f = Frame(a, b)
            if (a, b) not in fronts_of(CHICAGO):
                quad(p, f, 0, f.length, lowest(a, b), base + 4.6, C["ash"], -0.05)
            windows(p, f, 0, f.length, base + 4.6, top, C["stone"], floors - 1, 2.8)
            p.box(f, 0, f.length, top - 0.3, top + 0.9, -0.4, 0.2, C["pearl"], "b")
            if p.lod == 0 and f.length > 7:
                n = round(f.length / 5.6)
                for i in range(n + 1):
                    u = min(max(f.length * i / n, 0.25), f.length - 0.25)
                    p.box(f, u - 0.25, u + 0.25, base + 4.6, top, 0, 0.25, C["pearl"], "btu")
        p.cap(ring, top, ROOF)


def chicago_collider(p):
    base = pavement(fronts_of(CHICAGO))
    for floors, ring in CHICAGO_PARTS:
        solid(p, oriented(ring), base + 5.2 + 3.3 * (floors - 1))


def olympic_committee(p):
    """Pale nine-storey slab: a grid of small windows on the long sides, blank ends with a dark slot."""
    ring = ring_of(NOC)
    base, wall, top = pavement([max(edges(ring), key=lambda e: dist(*e))]), C["noc"], 31.5
    for a, b in edges(ring):
        f = Frame(a, b)
        L = f.length
        if L > 30:
            cols, rows = cells(1.6, L - 1.6, 15, 1.35), [(base + 1.3 + 3.2 * k, base + 3.0 + 3.2 * k) for k in range(9)]
            p.openings(f, 0, L, lowest(a, b), base + top, cols, rows, wall, 0.35, reveal=C["ash"])
            c = L / 2
            p.box(f, c - 3, c + 3, base + 3.2, base + 3.6, 0, 2.4, C["pearl"], "b")
        else:
            quad(p, f, 0, L, lowest(a, b), base + top, wall)
            glaze(p, f, L / 2 - 0.9, L / 2 + 0.9, base + 1, base + top - 1.5, 0.04, 1, 9)
        p.box(f, 0, L, base + top, base + top + 0.9, -0.4, 0.3, C["pearl"], "b")
    p.cap(ring, base + top + 0.1, ROOF)
    f = Frame(*max(edges(ring), key=lambda e: dist(*e)))
    p.box(f, 6, 24, base + top, base + top + 3.2, -13, -6, wall, "u", ROOF)


DRUM_64 = 73385818


def drum_place():
    f = Frame(*fronts_of(DRUM_64)[0])
    return f.plan(f.length - 1.0, -3.6)


def drum(p, frames, o):
    """Mirror-glass cylinder at the joint of numbers 62 and 64, with two glazed storeys set back beside it."""
    x, z = drum_place()
    n, y0, y1 = [20, 12, 8][p.lod], o["base"] + 5.0, o["eaves"] + 9.5
    p.prism(circle(x, z, 6.4, n), y0, y1, C["glass_blue"], ROOF, ROOF, width=1.6, floors=9, style=GLASS, smooth=True)
    p.lathe(x, z, [(6.4, y1 - 0.2), (6.7, y1), (6.7, y1 + 0.6), (6.0, y1 + 0.6)], n, C["steel"], False)
    f = frames[0]
    loft(p, f, 0.8, f.length - 7, o["eaves"], 6.6, 2)


def loft(p, f, u0, u1, y, height, floors):
    g = Frame(f.plan(u0, -1.6), f.plan(u1, -1.6))
    p.box(g, 0, g.length, y, y + height, -9, 0, C["glass_dark"], "fu", ROOF)
    glaze(p, g, 0, g.length, y, y + height, 0, round(g.length / 1.6), floors, C["glass_blue"])
    for k in range(floors + 1 if p.lod == 0 else 0):
        p.box(g, 0, g.length, y + height * k / floors - 0.12, y + height * k / floors + 0.12, 0, 0.12, C["steel"], "b")


BANDED = dict(style="office", wall="buffbrick", trim="bronze", low="bronze", window=(1.9, 1.7, 0.95), step=2.6, decor="bands")
block_64, hull_64 = dress(DRUM_64, drum, **BANDED, floors=6)
block_62 = dress(161193822, lambda p, frames, o: loft(p, frames[0], 5.5, frames[0].length - 0.6, o["eaves"], 3.4, 1), **BANDED, floors=6)


def drum_collider(p):
    hull_64(p)
    base = resolve(DRUM_64, dict(BANDED, floors=6))["eaves"]
    solid(p, circle(*drum_place(), 6.4, 10), base + 9.8)


MODELED = {
    THEATRE: (theatre, theatre_collider),
    COURT: (court, court_collider),
    MALL: (mall, mall_collider),
    PLANETARIUM: (planetarium, planetarium_collider),
    SHERATON: (sheraton, lambda p: hull(p, ring_of(SHERATON), pavement(edges(ring_of(SHERATON))[2:4]) + 48.5)),
    TROITSKA: (troitska, troitska_collider),
    ORANGE: (orange_tower, orange_tower_collider),
    ORANGE_WING: (orange_wing, lambda p: hull(p, ring_of(ORANGE_WING), pavement(fronts_of(ORANGE)) + 31.8)),
    CORNER_51: (corner_51, corner_51_collider),
    TOWER_72A: (tower_72a, tower_72a_collider),
    CHICAGO: (chicago, chicago_collider),
    NOC: (olympic_committee, lambda p: hull(p, ring_of(NOC), pavement([max(edges(ring_of(NOC)), key=lambda e: dist(*e))]) + 32)),
    DRUM_64: (block_64, drum_collider),
    161193822: block_62,
}
