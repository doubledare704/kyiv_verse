"""Sportyvna Square, Hospitalna and Shovkovychna: Palace of Sports, Hotel Rus, the hospital church and the houses around them.

shortcut: storey heights are counted on photographs, not surveyed; the rear sides without a picture repeat the visible ones.
"""

import math

from khreshchatyk_kit import BLACK, BROWN, GLASS_PANE
from khreshchatyk_south import facade, hood, hull, ledge, quad
from kit import GLASS, WINDOW, Frame, cells, edges, ground, offset
from maidan import GRANITE, ROOF, STEEL, lowest, slope_roof
from olimpiiska_kit import C, pavement, ring_of
from sacred import GOLD

ASH, STONE, CREAM, BUFF, PANEL = C["ash"], C["stone"], C["cream"], C["sand"], C["panel"]
DARK_GLASS, NAVY = C["glass_dark"], C["navy"]


def rect(f, u0, u1, w0, w1):
    """Plan ring of a rectangle in frame metres."""
    return [f.plan(u0, w1), f.plan(u1, w1), f.plan(u1, w0), f.plan(u0, w0)]


def lattice(p, f, y0, y1, floors, bay, frame=ASH):
    """Glazed wall behind concrete spandrels and fins."""
    L, n, pitch = f.length, max(1, round(f.length / bay)), (y1 - y0) / floors
    quad(p, f, 0, L, y0, y1, DARK_GLASS, style=GLASS, floors=floors, uv=[(0, 0), (n, 0), (n, floors), (0, floors)])
    if p.lod == 2:
        return
    for i in range(floors):
        p.box(f, 0, L, y0 + pitch * (i + 1) - 1.25, y0 + pitch * (i + 1), 0, 0.12, frame, "blr")
    for i in range(n + 1):
        u = min(max(L * i / n, 0.16), L - 0.16)
        p.box(f, u - 0.16, u + 0.16, y0, y1, 0, 0.42, frame, "btu")


# --------------------------------------------------------- Palace of Sports


PALACE = 2221907
RISE = 9.5


def palace_frame():
    """Entrance front, depth, and the pavements of the street and of the higher square."""
    ring = ring_of(PALACE)
    f = Frame(ring[0], ring[5])
    return f, 138.6, pavement([(ring[0], ring[5])]), pavement([(f.plan(0, -126), f.plan(0, -26))])


def vault_line(L, n):
    """Low segmental arch over the hall, across the entrance front."""
    c, half = L / 2, L / 2 - 6
    return [(c - half + 2 * half * i / n, RISE * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]


def annex_ring():
    return ring_of(PALACE)[7:34]


def palace(p):
    f, D, y, square = palace_frame()
    L, top = f.length, y + 19.5
    corners = rect(f, 0, L, -D, 0)
    for a, b in edges(corners):
        g = Frame(a, b)
        quad(p, g, 0, g.length, lowest(a, b), y + 0.4, GRANITE)
        lattice(p, g, y + 0.4, top, 4, 3.0)
    p.prism(offset(corners, 1.0), top, top + 0.9, ASH, ROOF, ASH)
    # Vault from the entrance front to the back, with a cream wall at each end.
    n = [16, 8, 6][p.lod]
    line, start, end = vault_line(L, n), -13.0, -D + 12
    base = top + 0.9
    for (u0, h0), (u1, h1) in zip(line, line[1:]):
        p.face([f(u0, base + h0, start), f(u1, base + h1, start), f(u1, base + h1, end), f(u0, base + h0, end)], C["pearl"], smooth=True)
    p.face([f(u, base + h, start) for u, h in line[::-1]], CREAM)
    p.face([f(u, base + h, end) for u, h in line], CREAM)
    c = L / 2
    p.box(f, c - 5, c + 5, base + RISE - 0.6, base + RISE + 2.4, end - 1, start - 12, PANEL, "u", ROOF)
    if p.lod < 2:
        p.box(f, c - 5.3, c + 5.3, base + RISE + 0.5, base + RISE + 1.5, end - 1.3, start - 11.7, C["graphite"], "tu")
        for u0, u1, h, w in ((16, 27, 1.8, -8), (30, 34, 2.4, -10), (38, 40.5, 6, -11), (43, 45, 6, -11), (46, 58, 2.0, -9), (64, 67, 1.4, -6)):
            p.box(f, u0, u1, base, base + h, w - 2, w, STEEL, "u")
    # Entrance porch on the street side.
    if p.lod < 2:
        for u in (26.5, 44):
            p.box(f, u - 1, u + 1, lowest(f.plan(u, 11)), y + 5, 0, 10.5, STONE, "bu")
        quad(p, f, 27.5, 43, y, y + 5, BLACK, 4)
        if p.lod == 0:
            for a, b in cells(27.5, 43, 7, 1.9):
                quad(p, f, a, b, y + 0.2, y + 3.2, GLASS_PANE, 4.06, style=WINDOW, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
            for k in range(4):
                p.box(f, 22, 48.5, y - 1.2, y - 0.3 * k, 10.5, 14.5 - k, GRANITE, "bu")
    p.box(f, 24.5, 46, y + 5, y + 6.1, 0, 12.5, ASH, "b", PANEL)
    # Long canopy towards the fountain.
    g = Frame(f.plan(0, -D), f.plan(0, 0))
    p.box(g, 12, 113, square + 5.2, square + 6, 0, 15, ASH, "b", ROOF)
    if p.lod < 2:
        p.box(g, 30, 95, square, square + 5.2, 0, 1.5, STONE, "btu")
        for i in range(9):
            u = 16 + 93 * i / 8
            p.box(g, u - 0.35, u + 0.35, lowest(g.plan(u, 13)), square + 5.2, 12.6, 13.3, STONE, "tu")
        p.box(g, 50, 75, square + 6, square + 7.7, 14.2, 14.5, C["navy"])
        p.text("ПАЛАЦ СПОРТУ", g, 62.5, square + 6.35, 1.0, C["white"], 0.1, 14.6)
        for a, b in cells(32, 93, 14, 3.4) if p.lod == 0 else ():
            quad(p, g, a, b, square + 0.2, square + 3.4, GLASS_PANE, 1.56, style=WINDOW, uv=[(0, 0), (2, 0), (2, 1), (0, 1)])
    # Glass office wing of the 2000s on the slope behind.
    ring = annex_ring()
    for a, b in edges(ring):
        g = Frame(a, b)
        quad(p, g, 0, g.length, lowest(a, b), y + 0.5, ASH)
        n = max(1, round(g.length / 1.8))
        quad(p, g, 0, g.length, y + 0.5, y + 20, C["glass_blue"], style=GLASS, floors=5, uv=[(0, 0), (n, 0), (n, 5), (0, 5)])
        if p.lod < 2 and g.length > 2:
            for h in (4.3, 8.2, 12.1, 16.0, 19.8):
                p.box(g, 0, g.length, y + h - 0.45, y + h + 0.2, 0, 0.18, ASH, "blr")
    p.cap(ring, y + 20, ROOF)
    tower = rect(f, L + 3, L + 22, -72, -52)
    p.prism(tower, y + 20, y + 26, ASH, ROOF, width=2.5, floors=2, style=GLASS)
    if p.lod < 2:
        x, z = (-238.5, 787.3)
        h = max(ground(x + 20 * math.cos(t), z + 20 * math.sin(t)) for t in range(7))
        p.lathe(x, z, [(21.4, h - 1), (21.4, h + 0.5), (20.2, h + 0.5), (20.2, h - 1)], 32 if p.lod == 0 else 16, GRANITE, smooth=False)


def palace_solid(p):
    f, D, y, square = palace_frame()
    L, base = f.length, y + 20.4
    hull(p, rect(f, 0, L, -D, 0), base)
    line = vault_line(L, 6)
    for (u0, h0), (u1, h1) in zip(line, line[1:]):
        p.face([f(u0, base + h0, -13), f(u1, base + h1, -13), f(u1, base + h1, -D + 12), f(u0, base + h0, -D + 12)], ASH)
    p.face([f(u, base + h, -13) for u, h in line[::-1]], ASH)
    p.face([f(u, base + h, -D + 12) for u, h in line], ASH)
    p.box(f, L / 2 - 5, L / 2 + 5, base + RISE - 0.6, base + RISE + 2.4, -D + 11, -25, ASH, "u")
    p.box(f, 24.5, 46, y + 5, y + 6.1, 0, 12.5, ASH, "b")
    p.box(Frame(f.plan(0, -D), f.plan(0, 0)), 12, 113, square + 5.2, square + 6, 0, 15, ASH, "b")
    hull(p, annex_ring(), y + 20)
    p.prism(rect(f, L + 3, L + 22, -72, -52), y + 20, y + 26, ASH, ASH)


# --------------------------------------------------------------- Hotel Rus


RUS = 85643124
RUS_STOREYS, RUS_PITCH, SLAB = 19, 3.05, 15.5


def rus_frame():
    """North wall of the tower, left to right as seen from Sportyvna Square, and the levels of pavement and podium roof."""
    ring = ring_of(RUS)
    f = Frame((-41.5, 999.5), (-107.5, 999.5))
    y = pavement([((-38, 995), (-110, 995))])
    return ring, f, y, y + 9.2


def windows_of(p, f, u0, u1, y):
    """Field of hotel rooms: light window strips over dark panels between bronze ribs."""
    n = round((u1 - u0) / 1.65)
    top = y + RUS_STOREYS * RUS_PITCH
    if p.lod == 2:
        quad(p, f, u0, u1, y, top, NAVY, style=GLASS, floors=RUS_STOREYS, uv=[(0, 0), (n, 0), (n, RUS_STOREYS), (0, RUS_STOREYS)])
        return
    for k in range(RUS_STOREYS):
        v = y + RUS_PITCH * k
        quad(p, f, u0, u1, v, v + 1.15, NAVY)
        quad(p, f, u0, u1, v + 1.15, v + RUS_PITCH, GLASS_PANE, style=WINDOW, uv=[(0.01, 0.01), (n - 0.01, 0.01), (n - 0.01, 0.99), (0.01, 0.99)])
    for i in range(0, n + 1, 1 if p.lod == 0 else 2):
        u = u0 + (u1 - u0) * i / n
        p.box(f, u - 0.1, u + 0.1, y, top, 0, 0.3, STONE, "btu")


def hotel_rus(p):
    ring, f, y, deck = rus_frame()
    L, start = f.length, deck + 1.3
    top = start + RUS_STOREYS * RUS_PITCH
    slab = rect(f, 0, L, -SLAB, 0)
    p.prism(slab, deck, start, C["graphite"])
    for g, fields in ((f, ((1.2, 38), (47, L - 1.2))), (Frame(f.plan(L, -SLAB), f.plan(0, -SLAB)), ((1.2, L - 1.2),))):
        at = 0
        for a, b in (*fields, (L, L)):
            quad(p, g, at, a, start, top, PANEL)
            at = b
        for a, b in fields:
            windows_of(p, g, a, b, start)
        p.box(g, 0, L, top, top + 1.4, -0.4, 0.35, PANEL, "b")
    for a, b in (edges(slab)[1], edges(slab)[3]):
        g = Frame(a, b)
        quad(p, g, 0, g.length, start, top + 1.4, PANEL)
        if p.lod < 2:
            quad(p, g, g.length / 2 - 1, g.length / 2 + 1, start, top - 1, GLASS_PANE, 0.04, style=WINDOW,
                 uv=[(0, 0), (1, 0), (1, RUS_STOREYS), (0, RUS_STOREYS)])
    p.cap(slab, top + 0.6, ROOF)
    # Lift tower with the emblem, water tank beside it.
    p.box(f, 38, 47, top, top + 6, -11, 0.1, PANEL, "u", ROOF)
    p.lathe(*f.plan(24, -7), [(4.6, top + 0.6), (4.6, top + 4.2), (0, top + 4.6)], [16, 10, 6][p.lod], PANEL)
    if p.lod < 2:
        p.box(f, 39.2, 45.8, top + 6.3, top + 11.3, -1.2, -0.8, NAVY)
        p.text("РУСЬ", f, 42.5, top + 8.1, 1.7, C["white"], 0.1, -0.7)
        for u in (39.6, 45.4):
            p.beam(f(u, top + 5.8, -1), f(u, top + 6.5, -1), 0.3, STEEL)
            p.beam(f(u, top + 10.5, -1.2), f(u, top + 6, -5), 0.2, STEEL)
    # Podium: pale fascia with the name over a glazed restaurant.
    for a, b in edges(ring):
        g = Frame(a, b)
        n = max(1, round(g.length / 2.4))
        quad(p, g, 0, g.length, lowest(a, b), y + 0.6, GRANITE)
        quad(p, g, 0, g.length, y + 0.6, y + 6, DARK_GLASS, style=GLASS, floors=2, uv=[(0, 0), (n, 0), (n, 2), (0, 2)])
        p.box(g, 0, g.length, y + 6, deck + 0.6, -0.5, 0.35, PANEL, "" if p.lod < 2 else "blr")
        if p.lod == 0:
            for i in range(n + 1):
                u = min(max(g.length * i / n, 0.1), g.length - 0.1)
                p.box(g, u - 0.08, u + 0.08, y + 0.6, y + 6, 0, 0.2, C["umber"], "btu")
    p.cap(ring, deck, ROOF)
    g = Frame((-38, 995), (-110, 995))
    if p.lod < 2:
        p.text("HOTEL RUS", g, 25, y + 6.9, 1.9, BROWN, 0.2, 0.45)
        p.text("ГОТЕЛЬ РУСЬ", g, 48.5, y + 6.9, 1.7, BROWN, 0.2, 0.45)
        for u in (40, 57):
            p.box(g, u - 0.35, u + 0.35, lowest(g.plan(u, 8)), y + 4.8, 7.6, 8.3, CREAM, "tu")
    p.box(g, 36, 61, y + 4.8, y + 5.8, 0, 10, BROWN, "b", ROOF)


def hotel_rus_solid(p):
    ring, f, y, deck = rus_frame()
    top = deck + 1.3 + RUS_STOREYS * RUS_PITCH
    hull(p, ring, deck)
    p.prism(rect(f, 0, f.length, -SLAB, 0), deck, top + 0.6, ASH, ASH)
    p.box(f, 38, 47, top + 0.6, top + 6, -11, 0.1, ASH, "u")
    p.box(Frame((-38, 995), (-110, 995)), 36, 61, y + 4.8, y + 5.8, 0, 10, ASH, "b")


# ------------------------------------------------- St Michael at the hospital


CHURCH = 24699547
NAVE, LATERAL = (110.5, 613.0), (0.862, 0.507)


def church_spot(side, along):
    """Plan point from the crossing: towards the side apses and towards the altar."""
    return (NAVE[0] + LATERAL[0] * side + LATERAL[1] * along, NAVE[1] + LATERAL[1] * side - LATERAL[0] * along)


def lancet(p, f, c, half, y0, spring):
    """Dark round-headed opening with a pale archivolt on a plain wall."""
    k = 6 if p.lod == 0 else 3
    arc = [(c + half * math.cos(math.pi * j / k), spring + half * math.sin(math.pi * j / k)) for j in range(k + 1)]
    p.face([f(c - half, y0, 0.05), f(c + half, y0, 0.05), *(f(u, v, 0.05) for u, v in arc)], BLACK)
    hood(p, f, c - half, c + half, spring, half, CREAM, 0.16, 0.16, n=6)


def cupola(p, x, z, r, y0, y1, n, wide=0.42):
    """Drum with arched windows between columns, a hemispherical dome and a cross."""
    seg_ = [24, 14, 8][p.lod]
    p.lathe(x, z, [(r + 0.3, y0), (r + 0.3, y0 + 0.4), (r, y0 + 0.5), (r, y1 - 0.5), (r + 0.4, y1 - 0.2), (r + 0.4, y1)], seg_, BUFF, smooth=False)
    if p.lod < 2:
        for i in range(n):
            t = 2 * math.pi * i / n
            a, b = (x + (r + 0.03) * math.cos(t), z - (r + 0.03) * math.sin(t)), (-math.sin(t), -math.cos(t))
            f = Frame((a[0] - b[0], a[1] - b[1]), (a[0] + b[0], a[1] + b[1]))
            half, head = r * wide / 2 * 6 / n * 1.6, y1 - 0.9
            lancet(p, f, 1, half, y0 + 0.9, head - half)
    d = r + 0.35
    p.lathe(x, z, [(d * math.cos(t), y1 + d * 0.95 * math.sin(t)) for t in (math.pi / 2 * k / 5 for k in range(5))] + [(0, y1 + d * 0.95)], seg_, C["graphite"])
    tip = y1 + d * 0.95
    if p.lod < 2:
        s = 0.45 + r * 0.12
        p.lathe(x, z, [(0.05, tip - 0.1), (s * 0.35, tip + s * 0.3), (0.05, tip + s * 0.7)], 6, GOLD)
        p.beam((x, tip, z), (x, tip + s * 3, z), 0.12, GOLD)
        for v, half in ((2.2, 0.75), (2.6, 0.4)):
            a, b = LATERAL[0] * s * half, LATERAL[1] * s * half
            p.beam((x - a, tip + s * v, z - b), (x + a, tip + s * v, z + b), 0.1, GOLD)


def church(p):
    """Buff brick church in the Byzantine manner: five apses around a wide drum, bell tower over the porch."""
    ring = ring_of(CHURCH)
    y = ground(*NAVE) + 0.4
    walls = y + 6.6
    for a, b in edges(ring):
        g = Frame(a, b)
        quad(p, g, 0, g.length, lowest(a, b), y + 0.7, STONE)
        quad(p, g, 0, g.length, y + 0.7, walls, BUFF)
        ledge(p, g, 0, g.length, walls - 0.1, 0.4, 0.3, CREAM)
        if p.lod < 2 and g.length > 4.5:
            for a_, b_ in cells(0, g.length, max(1, round(g.length / 3.6)), 1.1):
                lancet(p, g, (a_ + b_) / 2, 0.55, y + 2.2, y + 4.6)
    p.cap(ring, walls + 0.2, C["graphite"])
    f = Frame(church_spot(-7, 0), church_spot(7, 0))
    p.box(f, 1, 13, walls, y + 10.6, -6, 6, BUFF, "u", C["graphite"])
    p.box(f, 3, 11, walls, y + 9.4, -10, 19, BUFF, "u", C["graphite"])
    n = [16, 10, 6][p.lod]
    for side, along, r, h in ((-11.6, 0, 4.7, 0), (11.6, 0, 4.7, 0), (0, 8.4, 4.3, 0), (-6.8, 6.6, 2.6, -1.2), (6.8, 6.6, 2.6, -1.2)):
        x, z = church_spot(side, along)
        p.lathe(x, z, [(r, y - 1), (r, walls + h - 0.4), (r + 0.4, walls + h), (r + 0.4, walls + h + 0.3)], n, BUFF)
        p.lathe(x, z, [(r + 0.4, walls + h + 0.3), (r * 0.9, walls + h + r * 0.42), (r * 0.5, walls + h + r * 0.75), (0, walls + h + r * 0.88)], n, C["graphite"])
        if p.lod < 2:
            for i in range(9):
                t = 2 * math.pi * (i + 0.5) / 9
                a = (x + r * math.cos(t), z - r * math.sin(t))
                g = Frame((a[0] + math.sin(t), a[1] + math.cos(t)), (a[0] - math.sin(t), a[1] - math.cos(t)))
                for v0, half in ((y + 1.6, 0.5),):
                    p.box(g, 1 - half, 1 + half, v0, v0 + 2.4, 0, 0.14, BLACK, "bu")
                    p.box(g, 1 - half - 0.2, 1 + half + 0.2, v0 + 2.4, v0 + 2.75, 0, 0.24, CREAM, "b")
    cupola(p, *church_spot(0, 0), 5.0, y + 10.4, y + 15.4, 12)
    x, z = church_spot(0, -14.6)
    g = Frame(church_spot(-3.4, -18.2), church_spot(3.4, -18.2))
    p.box(g, 0, 6.8, walls, y + 11.5, -7, 0, BUFF, "u", CREAM)
    if p.lod < 2:
        lancet(p, g, 3.4, 1.2, y + 0.2, y + 3.0)
        lancet(p, g, 3.4, 0.7, y + 7.4, y + 9.2)
    p.lathe(x, z, [(3.3, y + 11.5), (3.3, y + 13.6), (3.5, y + 13.8)], 8, BUFF, smooth=False)
    cupola(p, x, z, 2.6, y + 13.8, y + 18.6, 8, 0.5)


def church_solid(p):
    ring = ring_of(CHURCH)
    y = ground(*NAVE) + 0.4
    hull(p, ring, y + 6.8)
    f = Frame(church_spot(-7, 0), church_spot(7, 0))
    p.box(f, 1, 13, y + 6.8, y + 10.6, -6, 6, BUFF, "u")
    for (side, along), r, lo, hi in (((0, 0), 5.3, y + 10.6, y + 15.4), ((0, -14.6), 3.2, y + 6.8, y + 18.6)):
        x, z = church_spot(side, along)
        p.lathe(x, z, [(r, lo), (r, hi), (r * 0.7, hi + r * 0.65), (0, hi + r * 0.9)], 8, BUFF)


# ------------------------------------------------------------ Kosyi Kaponir


KAPONIR = 152206456


def kaponir(p):
    """Skewed caponier: thick buff brick walls with arched embrasures under a green tin roof."""
    ring = ring_of(KAPONIR)
    y = pavement(edges(ring))
    for a, b in edges(ring):
        g = Frame(a, b)
        quad(p, g, 0, g.length, lowest(a, b), y + 0.3, GRANITE)
        n = max(1, round(g.length / 5.5))
        facade(p, g, 0, g.length, [(y + 0.3, y + 5.2, cells(0, g.length, n, min(2.2, g.length / n - 1)), y + 1.6, y + 3.9, "arch")], BUFF, C["buffbrick"])
        ledge(p, g, 0, g.length, y + 5.0, 0.45, 0.35, C["buffbrick"])
    slope_roof(p, ring, y + 5.4, 10, 4.6, C["green"])


HOUSES = {
    401276185: dict(style="glass", floors=24, wall="glass_dark", trim="panel"),
    401276184: dict(style="office", floors=5, wall="stone", trim="white"),
    1169699220: dict(style="glass", floors=3, wall="glass_dark", trim="ash"),
    153775536: dict(style="office", floors=11, wall="white", trim="cream", back="white", window=(1.8, 1.7, 0.9)),
    # Oschadbank and its neighbours: one orange-red ensemble of about 2000 with cream pilasters.
    152204572: dict(style="tenement", floors=6, wall="orange", trim="butter", low="umber", back="coral", crowns=("flat", None, None, "arch"),
                    decor="courses pilasters rusticated", cornice=0.9, crests=((0.5, 3.2, "arc"),), ground="wwwdwww", roof="tin"),
    85643125: dict(style="tenement", floors=6, wall="honey", trim="cream", low="umber", back="honey", crowns=("flat", None, None, "arch"),
                   decor="courses pilasters rusticated", cornice=0.9, roof="tin"),
    152204583: dict(style="tenement", floors=6, wall="coral", trim="cream", low="umber", back="coral", crowns=("flat", None, None, "arch"),
                    decor="courses pilasters rusticated", cornice=0.9, roof="tin"),
    152204574: dict(style="tenement", floors=5, wall="ochre", trim="cream", low="umber", back="ochre"),
    # Military hospital in the fortress: long pale walls under a tin roof with many chimneys.
    23648471: dict(style="yard", floors=2, wall="butter", back="butter", trim="cream", window=(1.2, 2.0, 0.9), roof="tin", rise=2.6),
    24696726: dict(style="yard", floors=3, wall="cream", back="cream", trim="white", roof="tin"),
    # Shovkovychna slope, from the 18th floor of Gulliver.
    50807398: dict(style="soviet", floors=12, wall="buffbrick", back="buffbrick", trim="panel",
                   balconies=[(1, range(11), "glazed"), (4, range(11), "glazed"), (-5, range(11), "glazed"), (-2, range(11), "glazed")]),
    50807400: dict(style="soviet", floors=11, wall="buffbrick", back="buffbrick", trim="panel"),
    50807397: dict(style="yard", floors=3, wall="sage", back="rose", roof="copper"),
    153763756: dict(style="yard", floors=3, wall="buffbrick", back="buffbrick", roof="tile"),
    50807395: dict(style="yard", floors=2, wall="rose", back="rose", trim="white", roof="tin"),
    140396930: dict(style="yard", floors=2, wall="butter", trim="white", roof="tin"),
    153763748: dict(style="yard", floors=2, wall="stone", back="stone", trim="white", roof="tin"),
    153763758: dict(style="yard", floors=1, wall="azure", back="azure", trim="white", roof="tin"),
    4066839: dict(style="shed", floors=1, wall="sand", trim="coral", roof="tile"),
    # Brick five-storey blocks of the 1950s along Hospitalna, pale roofs with chimneys.
    24699618: dict(style="stalin", floors=5, wall="apricot", back="apricot", trim="cream", decor="courses", cornice=0.6, roof="tin",
                   balconies=[(3, range(1, 4), "glazed"), (9, range(1, 4), "slab"), (-10, range(1, 4), "slab"), (-4, range(1, 4), "glazed")]),
}
MODELED = {
    PALACE: (palace, palace_solid),
    RUS: (hotel_rus, hotel_rus_solid),
    CHURCH: (church, church_solid),
    KAPONIR: (kaponir, lambda p: hull(p, ring_of(KAPONIR), pavement(edges(ring_of(KAPONIR))) + 7)),
}
