"""Khreshchatyk, southern stretch: Khmelnytskoho Street to Bessarabska Square."""

import math
import random

from khreshchatyk_kit import (AWNING, BLACK, BRICK, BROWN, CERAMIC, GLASS_PANE, LIT, OCHRE, PINK, RED, SAND,
                              WHITE, pilasters, plan, shopfront, surrounds)
from kit import (GLASS, MASONRY, PALETTE, WINDOW, Frame, Part, cells, clip, dentils, dist, edges, elevation, ground,
                 lerp, offset, oriented)
from maidan import (BLUE, GLAZE, GRANITE, METAL, ROOF, STEEL, TILE, balcony, cornice, flag, lowest,
                    slope_roof, square_ring)

# Stucco of the individual pre-revolutionary fronts, read from photographs and slightly greyed.
STUCCO = dict(buff="cdb07a", mint="b3bfa9", rose="d2aca0", pale="c3baa7", azure="8fb0c2", amber="c8963f",
              porphyry="8b6d63", basalt="6a6966", arena="bd964f")
PALETTE.update({f"landmark_paint_south_{k}": v for k, v in STUCCO.items()})
BUFF, MINT, ROSE, PALE, AZURE, AMBER, PORPHYRY, BASALT, ARENA = (f"landmark_paint_south_{k}" for k in STUCCO)


# ------------------------------------------------------------------ helpers


def tidy(ring, tol=0.2):
    """Drop survey points lying on a straight wall."""
    ring = list(ring)
    i = 0
    while i < len(ring):
        a, p, b = ring[i - 1], ring[i], ring[(i + 1) % len(ring)]
        off = abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / max(dist(a, b), 1e-6)
        inside = (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1]) > 0
        if off < tol and inside:
            ring.pop(i)
            i = max(0, i - 1)
        else:
            i += 1
    return ring


def seg(ring, x, z):
    """Wall whose midpoint line passes closest to a plan point."""
    def away(e):
        f = Frame(*e)
        u = min(max((x - f.p[0]) * f.u[0] + (z - f.p[1]) * f.u[1], 0), f.length)
        return dist(f.plan(u), (x, z))
    return min(edges(ring), key=away)


def quad(p, f, u0, u1, y0, y1, mat, w=0.0, **kw):
    p.face([f(u0, y0, w), f(u1, y0, w), f(u1, y1, w), f(u0, y1, w)], mat, **kw)


def pane(p, f, u0, u1, y0, y1, w=0.03, n=1, mat=GLASS_PANE):
    quad(p, f, u0, u1, y0, y1, mat, w, style=WINDOW, uv=[(0.01, 0.01), (n - 0.01, 0.01), (n - 0.01, 0.99), (0.01, 0.99)])


def at(centers, width):
    return [(c - width / 2, c + width / 2) for c in centers]


def pierced(p, a, b, y0, y1, mat, gap=None):
    """Plain wall, optionally with a passage mouth (from, to, ceiling)."""
    f = Frame(a, b)
    if not gap:
        p.wall(a, b, y0, y1, mat)
        return
    u0, u1, top = gap
    quad(p, f, 0, u0, y0, y1, mat)
    quad(p, f, u1, f.length, y0, y1, mat)
    quad(p, f, u0, u1, top, y1, mat)


def tunnel(p, gate, mat):
    """Side walls and ceiling between two mouths; gate = (wall, (u0, u1), wall, (v0, v1), ceiling)."""
    (a, b), (u0, u1), (c, d), (v0, v1), top = gate
    f, g = Frame(a, b), Frame(c, d)
    near, far = (f.plan(u0), f.plan(u1)), (g.plan(v1), g.plan(v0))
    low = lowest(*near, *far)
    p.wall(near[0], far[0], low, top, mat)
    p.wall(far[1], near[1], low, top, mat)
    p.cap(oriented([*near, far[1], far[0]]), top, mat, up=False)


def gap_of(edge, gate):
    if gate:
        for wall, span in ((gate[0], gate[1]), (gate[2], gate[3])):
            if wall == edge:
                return (*span, gate[4])


def hull(p, ring, top, gate=None, hole=None, mat="landmark_concrete"):
    """Collider: walls below the terrain to the roof, open where a passage runs through."""
    for a, b in edges(ring) + (edges(hole) if hole else []):
        pierced(p, a, b, lowest(a, b), top, mat, gap_of((a, b), gate))
    p.cap(bridged(ring, hole) if hole else ring, top, mat)
    if gate:
        tunnel(p, gate, mat)


def bridged(ring, hole):
    """One outline around a roof with a light well, joined by a slit."""
    i, j = min(((i, j) for i in range(len(ring)) for j in range(len(hole))),
               key=lambda k: dist(ring[k[0]], hole[k[1]]))
    return ring[:i + 1] + hole[j:] + hole[:j + 1] + ring[i:]


def backs(p, ring, fronts, y1, wall, first, pitch=4.0, blank=(), gate=None, height=2.0):
    """Courtyard and party walls: regular windows unless blank."""
    solid = [seg(ring, *q) for q in blank]
    for e in edges(ring):
        if e in fronts:
            continue
        gap = gap_of(e, gate)
        if gap or e in solid or dist(*e) < 3.2:
            pierced(p, *e, lowest(*e), y1, wall, gap)
        else:
            elevation(p, *e, lowest(*e), y1, wall, 3.6, 1.25, first, pitch, height, reveal=wall, depth=0.2)


def bow(p, f, u0, u1, y0, y1, a, b, base, spring, rise, wall, depth=0.35, glass=GLASS_PANE, flat=False, panes=1,
        reveal=None):
    """Wall bay with an opening under a round (or flat segmental) arch."""
    n = 10 if p.lod == 0 else 5
    ts = [2 * i / n - 1 if flat else -math.cos(math.pi * i / n) for i in range(n + 1)]
    c, r = (a + b) / 2, (b - a) / 2
    arc = [(c + r * t, spring + rise * (1 - t * t if flat else math.sqrt(max(0, 1 - t * t)))) for t in ts]
    quad(p, f, u0, a, y0, y1, wall)
    quad(p, f, b, u1, y0, y1, wall)
    if base > y0:
        quad(p, f, a, b, y0, base, wall)
    for (l, m), (q, s) in zip(arc, arc[1:]):
        p.face([f(l, m), f(q, s), f(q, y1), f(l, y1)], wall)
    w = -depth if p.lod == 0 else 0
    ring = [(a, base), *arc, (b, base)]
    if p.lod == 0:
        for q, s in zip(ring, ring[1:]):
            p.face([f(*s, 0), f(*q, 0), f(*q, w), f(*s, w)], reveal or wall)
        p.face([f(a, base, 0), f(b, base, 0), f(b, base, w), f(a, base, w)], reveal or wall)
    if glass:
        p.face([f(*q, w) for q in ring[::-1]], glass, WINDOW,
               [((q[0] - a) / (b - a) * (panes - 0.02) + 0.01, (q[1] - base) / (spring + rise - base) * 0.98 + 0.01)
                for q in ring[::-1]])


def hood(p, f, a, b, spring, rise, mat, width=0.2, out=0.12, flat=False, n=8):
    """Raised archivolt around an opening."""
    if p.lod:
        return
    ts = [2 * i / n - 1 if flat else -math.cos(math.pi * i / n) for i in range(n + 1)]
    c, r = (a + b) / 2, (b - a) / 2
    lift = lambda t: 1 - t * t if flat else math.sqrt(max(0, 1 - t * t))
    lo = [(c + r * t, spring + rise * lift(t)) for t in ts]
    hi = [(c + (r + width) * t, spring + (rise + width) * lift(t)) for t in ts]
    for i in range(n):
        p.face([f(*lo[i], out), f(*lo[i + 1], out), f(*hi[i + 1], out), f(*hi[i], out)], mat)
        p.face([f(*hi[i], out), f(*hi[i + 1], out), f(*hi[i + 1], 0), f(*hi[i], 0)], mat)
        p.face([f(*lo[i], 0), f(*lo[i + 1], 0), f(*lo[i + 1], out), f(*lo[i], out)], mat)


def crest(p, f, c, half, y, mat, rise=0.55, out=0.24):
    """Segmental window pediment."""
    if p.lod:
        return
    arc = [(c + half * t, y + 0.12 + rise * (1 - t * t)) for t in (-1, -0.6, -0.2, 0.2, 0.6, 1)]
    p.face([f(c - half, y, out), f(c + half, y, out), *(f(*q, out) for q in arc[::-1])], mat)
    for q, s in zip(arc, arc[1:]):
        p.face([f(*q, out), f(*s, out), f(*s, 0), f(*q, 0)], mat)
    quad_under = [f(c - half, y, 0), f(c + half, y, 0), f(c + half, y, out), f(c - half, y, out)]
    p.face(quad_under, mat)


def facade(p, f, u0, u1, floors, wall, trim=None, sill=None, depth=0.28, glass=GLASS_PANE):
    """Storeys of windows. floors: (bottom, top, columns, sill, head, crown).

    crown: None, "flat", "ledge", "pediment" (as in surrounds), "seg" for curved pediments, "arch" for round heads.
    """
    floors = [(lo, hi, [c for c in cols if c[0] >= u0 and c[1] <= u1], *rest) for lo, hi, cols, *rest in floors]
    if p.lod == 2:
        n, m = max(1, *(len(fl[2]) for fl in floors)), len(floors)
        quad(p, f, u0, u1, floors[0][0], floors[-1][1], wall, style=MASONRY, floors=m,
             uv=[(0, 0), (n, 0), (n, m), (0, m)])
        return
    for lo, hi, cols, c, d, crown in floors:
        if p.lod == 1 and trim:
            # Flat frames keep the pale trim of the closest level from vanishing at the swap.
            for l, r in cols:
                quad(p, f, l - 0.18, r + 0.18, d, d + (0.45 if crown else 0.2), trim, 0.03)
                quad(p, f, l - 0.18, l, c, d, trim, 0.03)
                quad(p, f, r, r + 0.18, c, d, trim, 0.03)
        if not cols:
            quad(p, f, u0, u1, lo, hi, wall)
        elif crown == "arch":
            cuts = [u0, *((l[1] + r[0]) / 2 for l, r in zip(cols, cols[1:])), u1]
            for (a, b), s, e in zip(cols, cuts, cuts[1:]):
                r = (b - a) / 2
                bow(p, f, s, e, lo, hi, a, b, c, d - r, r, wall, depth, glass)
                if trim:
                    hood(p, f, a, b, d - r, r, trim)
        else:
            p.openings(f, u0, u1, lo, hi, cols, [(c, d)], wall, depth, glass, wall, sill=sill)
            if trim and crown:
                surrounds(p, f, cols, [(c, d)], trim, "flat" if crown == "seg" else crown)
            if crown == "seg":
                for a, b in cols:
                    crest(p, f, (a + b) / 2, (b - a) / 2 + 0.36, d + 0.24, trim)


def ledge(p, f, u0, u1, y, height, out, mat):
    """Moulded string course or cornice with closed ends."""
    if p.lod == 0 and height > 0.35:
        p.box(f, u0, u1, y, y + height * 0.45, 0, out * 0.5, mat, "bt")
        p.box(f, u0, u1, y + height * 0.45, y + height, 0, out, mat, "b")
    else:
        p.box(f, u0, u1, y, y + height, 0, out, mat, "b" if p.lod < 2 else "blr")


def corbels(p, f, u0, u1, y, step, width, height, out, mat):
    if p.lod == 0:
        for a, b in cells(u0, u1, max(1, round((u1 - u0) / step)), width):
            p.box(f, a, b, y, y + height, 0, out, mat, "bt")


def quoins(p, f, u0, u1, y0, y1, mat, course=0.62, out=0.08):
    """Banded strip: one block per course."""
    if p.lod == 0:
        n = max(1, round((y1 - y0) / course))
        for i in range(n):
            y = y0 + (y1 - y0) * i / n
            p.box(f, u0, u1, y + 0.05, y + (y1 - y0) / n - 0.03, 0, out, mat, "bu")
    elif p.lod == 1:
        p.box(f, u0, u1, y0, y1, 0, out, mat, "btu")


def rocks(p, f, u0, u1, y0, y1, mat, course=0.7, length=1.25, out=(0.06, 0.24)):
    """Rock-faced ashlar over an existing wall, closest level only."""
    if p.lod:
        return
    rnd = random.Random(round(u0 * 31 + y0 * 7 + f.p[0]))
    n = max(1, round((y1 - y0) / course))
    h = (y1 - y0) / n
    for i in range(n):
        m = max(1, round((u1 - u0) / length))
        cuts = [u0] + [u0 + (u1 - u0) * (k + (0.25 if i % 2 else -0.05) + rnd.uniform(-0.1, 0.1)) / m
                       for k in range(1, m)] + [u1]
        for a, b in zip(cuts, cuts[1:]):
            y, w, k = y0 + h * i, rnd.uniform(*out), 0.09
            base = [(a + 0.02, y + 0.02), (b - 0.02, y + 0.02), (b - 0.02, y + h - 0.02), (a + 0.02, y + h - 0.02)]
            face = [(a + k, y + k), (b - k, y + k), (b - k, y + h - k), (a + k, y + h - k)]
            p.face([f(*q, w) for q in face], mat)
            for s in range(4):
                t = (s + 1) % 4
                p.face([f(*base[s], 0), f(*base[t], 0), f(*face[t], w), f(*face[s], w)], mat)


def balusters(p, f, u0, u1, y, height, mat, w=0.0, step=0.42, post=2.8):
    """Stone balustrade with pedestals; a solid low wall in the far levels."""
    if p.lod:
        p.box(f, u0, u1, y, y + height, w - 0.2, w, mat, "u")
        return
    p.box(f, u0, u1, y, y + 0.16, w - 0.22, w, mat, "u")
    p.box(f, u0, u1, y + height - 0.16, y + height, w - 0.24, w + 0.04, mat)
    n = max(1, round((u1 - u0) / post))
    for i in range(n + 1):
        c = min(max(u0 + (u1 - u0) * i / n, u0 + 0.2), u1 - 0.2)
        p.box(f, c - 0.2, c + 0.2, y, y + height + 0.05, w - 0.26, w + 0.06, mat, "u")
    m = max(1, round((u1 - u0) / step))
    for a, b in cells(u0, u1, m, 0.15):
        p.box(f, a, b, y + 0.16, y + height - 0.16, w - 0.18, w - 0.04, mat, "tu")


def words(p, value, f, u, y, size, mat=LIT, w=0.2):
    """Shop lettering, flat, closest level only."""
    if p.lod == 0:
        p.text(value, f, u, y, size, mat, 0.0, w)


def street(p, f, top, wall, bays, plinth=GRANITE):
    """Ground floor following the pavement: (u0, u1, kind, options) with kind shop, door, wall or gap."""
    for u0, u1, kind, *rest in bays:
        o = dict(rest[0]) if rest else {}
        if kind == "gap":
            quad(p, f, u0, u1, o["top"], top, o.get("mat", wall))
            continue
        y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
        quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), y0, plinth)
        skin = o.pop("mat", wall)
        if kind == "wall":
            quad(p, f, u0, u1, y0, top, skin)
        elif kind == "door":
            c, w = (u0 + u1) / 2, o.get("width", 1.7) / 2
            head = min(y0 + o.get("height", 3.1), top - 0.4)
            p.openings(f, u0, u1, y0, top, [(c - w, c + w)], [(y0 + 0.05, head)], skin, 0.4, o.get("leaf", BLACK), skin)
            if p.lod == 0:
                for l, r in ((c - w, c - 0.04), (c + 0.04, c + w)):
                    for lo, hi in ((0.25, 1.0), (1.15, head - y0 - 0.9)):
                        p.box(f, l + 0.14, r - 0.14, y0 + lo, y0 + hi, -0.4, -0.34, o.get("leaf", BLACK), "b")
                p.box(f, c - w, c + w, head - 0.75, head - 0.65, -0.4, -0.3, BLACK, "blr")
                pane(p, f, c - w + 0.1, c + w - 0.1, head - 0.62, head - 0.08, -0.37)
                for l, r, lo, hi in ((c - w - 0.22, c - w, y0, head), (c + w, c + w + 0.22, y0, head),
                                     (c - w - 0.22, c + w + 0.22, head, head + 0.25)):
                    p.box(f, l, r, lo, hi, 0, 0.1, o.get("frame", WHITE), "b")
                p.box(f, c - w - 0.3, c + w + 0.3, y0 - 0.1, y0 + 0.05, 0, 0.45, GRANITE, "bu")
        else:
            name, size, mat = o.pop("sign", None), o.pop("size", 0.42), o.pop("ink", LIT)
            shopfront(p, f, u0, u1, y0, top, skin, **o)
            if name:
                words(p, name, f, (u0 + u1) / 2, top - 0.72, size, mat)


def chimneys(p, f, spots, y, mat):
    """Brick stacks behind the front wall at (u, depth)."""
    if p.lod < 2:
        for u, w in spots:
            p.box(f, u - 0.7, u + 0.7, y - 1.0, y + 1.5, -w - 0.7, -w, mat, "u")
            if p.lod == 0:
                p.box(f, u - 0.8, u + 0.8, y + 1.3, y + 1.6, -w - 0.8, -w + 0.1, mat)


def aprons(p, f, cols, y0, y1, mat, out=0.07):
    """Raised panel with a rosette below each window."""
    if p.lod == 0:
        for a, b in cols:
            p.box(f, a, b, y0, y1, 0, out, mat, "b")
            c, r = (a + b) / 2, (y1 - y0) * 0.36
            p.box(f, c - r, c + r, (y0 + y1) / 2 - r, (y0 + y1) / 2 + r, out, out + 0.08, mat, "b")


def keystones(p, f, cols, y, mat):
    if p.lod == 0:
        for a, b in cols:
            c = (a + b) / 2
            p.face([f(c - 0.13, y, 0.2), f(c + 0.13, y, 0.2), f(c + 0.2, y + 0.42, 0.2), f(c - 0.2, y + 0.42, 0.2)], mat)
            p.box(f, c - 0.16, c + 0.16, y + 0.05, y + 0.42, 0, 0.19, mat, "bf")


def pipes(p, f, us, y0, y1):
    if p.lod == 0:
        for u in us:
            p.box(f, u - 0.07, u + 0.07, y0, y1, 0.02, 0.17, ROOF, "bu")


def stack(p, cx, cz, direction, rings, mat, cap=True):
    """Square rings (half width, y) listed bottom to top: roofs, domes, pinnacles."""
    for (h0, y0), (h1, y1) in zip(rings, rings[1:]):
        for (a, b), (c, d) in zip(edges(square_ring(cx, cz, h0, direction)), edges(square_ring(cx, cz, h1, direction))):
            p.face([(a[0], y0, a[1]), (b[0], y0, b[1]), (d[0], y1, d[1]), (c[0], y1, c[1])], mat)
    if cap:
        p.cap(square_ring(cx, cz, rings[-1][0], direction), rings[-1][1], mat)


# ------------------------------------------------------- 40 to 52, even side


def ring_40():
    return tidy(plan(71517792))


def house_40(p):
    """Former hotel Kane, three storeys, shown as before the 2017 fire and without its advertising shroud."""
    ring, D = ring_40(), 58.9
    east, north, cut = seg(ring, -307, 50), seg(ring, -324, 29.5), seg(ring, -303.8, 35)
    top = D + 11.6
    for e in (east, north, cut):
        f = Frame(*e)
        n = max(1, round(f.length / 2.45))
        cols = cells(0.3, f.length - 0.3, n, 1.15) if n > 1 else cells(0, f.length, 1, 1.0)
        facade(p, f, 0, f.length, [(D + 4.4, D + 7.9, cols, D + 5.1, D + 7.1, "ledge"),
                                   (D + 7.9, top, cols, D + 8.6, D + 10.5, "flat")], PALE, WHITE, WHITE)
        ledge(p, f, 0, f.length, D + 4.4, 0.4, 0.3, WHITE)
        ledge(p, f, 0, f.length, D + 8.0, 0.2, 0.12, WHITE)
        ledge(p, f, 0, f.length, top, 0.8, 0.6, WHITE)
        corbels(p, f, 0, f.length, top - 0.4, 0.62, 0.22, 0.45, 0.35, WHITE)
        if n > 1:
            pilasters(p, f, [0.35 + (f.length - 0.7) * i / (n // 3) for i in range(n // 3 + 1)], 0.5, D + 4.8, top, 0.16,
                      WHITE)
            for c, half in ((f.length * 0.35, 2.6), (f.length - 4.5, 4.0)):
                p.box(f, c - half, c + half, top + 0.8, top + 1.7, -0.5, 0, PALE, "u", ROOF)
                if p.lod < 2:
                    p.face([f(c - half, top + 1.7), f(c + half, top + 1.7), f(c, top + 2.5)], PALE)
                    p.face([f(c + half, top + 1.7, -0.5), f(c - half, top + 1.7, -0.5), f(c, top + 2.5, -0.5)], PALE)
                    p.face([f(c + half, top + 1.7), f(c + half, top + 1.7, -0.5), f(c, top + 2.5, -0.5), f(c, top + 2.5)], WHITE)
                    p.face([f(c - half, top + 1.7, -0.5), f(c - half, top + 1.7), f(c, top + 2.5), f(c, top + 2.5, -0.5)], WHITE)
    f = Frame(*east)
    street(p, f, D + 4.4, PALE, [
        (0, 4.3, "shop", dict(sign="ЗОЛОТИЙ ВІК", size=0.32)), (4.3, 9.0, "shop", dict(sign="AROMA KAVA", size=0.38, door=True)),
        (9.0, 13.4, "shop", dict(sign="АПТЕКА", ink=WHITE, awning=AWNING, door=True)), (13.4, 17.6, "shop"),
        (17.6, 21.6, "door", dict(width=2.9, height=3.4)), (21.6, 26.4, "shop", dict(sign="ФРАНЦУЗЬКА ПЕКАРНЯ", size=0.23, door=True)),
        (26.4, f.length, "shop", dict(sign="ЛАКОМКА", ink=WHITE))])
    f = Frame(*north)
    n = 8
    street(p, f, D + 4.4, PALE, [
        (f.length * i / n, f.length * (i + 1) / n, "door" if i == 4 else "shop",
         dict() if i == 4 else dict(door=i % 3 == 1, fascia=[BLACK, AWNING, WHITE][i % 3])) for i in range(n)])
    f = Frame(*cut)
    street(p, f, D + 4.4, PALE, [(0, f.length, "door", dict(width=1.3))])
    backs(p, ring, (east, north, cut), top + 0.8, PALE, D + 5.1, 3.5, [(-346, 31), (-317, 65)])
    slope_roof(p, ring, top + 0.8, 3.0, 1.6, ROOF)
    f = Frame(*east)
    chimneys(p, f, [(4, 4), (11, 5), (20, 4), (27, 5)], top + 2.2, PALE)


def ring_42():
    return tidy(plan(12772181)), [tuple(q) for q in reversed(oriented(tidy(HOLE_42)))]


HOLE_42 = [(-364.1, 91.32), (-363.31, 87.61), (-361.02, 88.1), (-356.81, 68.49), (-359.09, 68.0), (-358.45, 65.01),
           (-334.36, 69.26), (-335.76, 76.48), (-339.3, 94.68), (-341.17, 94.57), (-341.06, 92.67)]


def gate_42():
    ring, hole = ring_42()
    inner = seg(hole, -337, 82)
    g = Frame(*inner)
    v = (-335.8 - g.p[0]) * g.u[0] + (76.5 - g.p[1]) * g.u[1]
    return seg(ring, -315, 88), (20.2, 23.5), inner, (v - 1.6, v + 1.6), 62.9


def house_42(p):
    """Yellow brick block with paired bays around an arched central niche."""
    (ring, hole), gate, D = ring_42(), gate_42(), 59.0
    front = gate[0]
    f = Frame(*front)
    L, c = f.length, f.length / 2
    wing = [1.8, 4.7, 7.6, 10.5]
    wide, pair = at(wing, 1.35), at([13.35, 14.85], 1.0)
    cols = sorted(wide + pair + [(L - b, L - a) for a, b in wide + pair])
    y = [D + v for v in (4.4, 8.0, 12.1, 16.2, 17.6)]
    for u0, u1 in ((0, c - 2.1), (c + 2.1, L)):
        facade(p, f, u0, u1, [(y[0], y[1], cols, D + 5.2, D + 7.3, "flat"), (y[1], y[2], cols, D + 9.1, D + 11.3, "ledge"),
                              (y[2], y[3], cols, D + 13.0, D + 15.1, "flat")], BUFF, WHITE, WHITE)
        quad(p, f, u0, u1, y[3], y[4], BUFF)
    # The niche runs through two storeys and ends in a semicircle under a curved gable.
    facade(p, f, c - 2.1, c + 2.1, [(y[0], y[1], at([c], 1.3), D + 4.9, D + 7.3, "flat")], BUFF, WHITE)
    if p.lod == 2:
        quad(p, f, c - 2.1, c + 2.1, y[1], y[4], BUFF)
        for lo in (9.1, 13.0):
            pane(p, f, c - 0.7, c + 0.7, D + lo, D + lo + 2.2)
    else:
        bow(p, f, c - 2.1, c + 2.1, y[1], y[4], c - 1.3, c + 1.3, y[1] + 0.3, D + 15.5, 1.3, BUFF, 0.9, None)
        back = -0.9 if p.lod == 0 else -0.02
        quad(p, f, c - 1.3, c + 1.3, y[1] + 0.3, D + 16.8, BUFF, back)
        for lo in (8.8, 12.7):
            pane(p, f, c - 0.7, c + 0.7, D + lo, D + lo + 2.4, back + 0.04)
        p.lathe(*f.plan(c, back + 0.05), [(0.02, D + 15.4), (0.4, D + 15.8), (0.02, D + 16.2)], 6, WHITE)
        hood(p, f, c - 1.3, c + 1.3, D + 15.5, 1.3, WHITE, 0.4, 0.3, n=10)
    aprons(p, f, cols, D + 8.35, D + 8.8, WHITE)
    aprons(p, f, cols, D + 12.25, D + 12.7, WHITE)
    for u in (0.35, 12.1, 16.0, L - 16.0, L - 12.1, L - 0.35):
        quoins(p, f, u - 0.35, u + 0.35, y[0], y[3], BUFF, 0.55, 0.12)
        if p.lod < 2:
            p.box(f, u - 0.42, u + 0.42, y[3] - 0.1, y[4] - 0.2, 0, 0.35, WHITE, "b")
    ledge(p, f, 0, L, y[1] - 0.35, 0.35, 0.22, WHITE)
    ledge(p, f, 0, L, y[2] - 0.1, 0.2, 0.12, WHITE)
    corbels(p, f, 0.8, c - 2.2, y[3] + 0.1, 0.52, 0.26, 0.6, 0.3, WHITE)
    corbels(p, f, c + 2.2, L - 0.8, y[3] + 0.1, 0.52, 0.26, 0.6, 0.3, WHITE)
    for u0, u1 in ((0, c - 1.9), (c + 1.9, L)):
        ledge(p, f, u0, u1, y[4] - 0.65, 0.65, 0.65, WHITE)
    # Attic over the centre, arched pediment on top.
    p.box(f, c - 6.6, c + 6.6, y[4], y[4] + 1.0, -0.6, 0.1, BUFF, "u", WHITE)
    if p.lod < 2:
        n = 8 if p.lod == 0 else 4
        arc = [(c - 2.5 * math.cos(math.pi * i / n), y[4] - 0.6 + 2.7 * math.sin(math.pi * i / n)) for i in range(n + 1)]
        p.face([f(*q, 0.6) for q in arc[::-1]], WHITE)
        for q, s in zip(arc, arc[1:]):
            p.face([f(*q, 0.6), f(*s, 0.6), f(*s, -0.6), f(*q, -0.6)], WHITE)
        p.face([f(*q, -0.6) for q in arc], WHITE)
        for u in (0.4, 8.5, c - 6.2, c + 6.2, L - 8.5, L - 0.4):
            p.box(f, u - 0.4, u + 0.4, y[4], y[4] + 1.25, -0.5, 0.15, WHITE, "u")
    else:
        p.box(f, c - 2.2, c + 2.2, y[4], y[4] + 2.1, -0.6, 0.6, WHITE, "u")
    for s in (0, 1):
        for lo in (9.0, 12.9):
            balcony(p, f, L - 6.15 if s else 6.15, 5.2, D + lo, BLACK, WHITE, 1.1)
    for lo in (4.8, 8.7, 12.6):
        balcony(p, f, c, 2.6, D + lo, BLACK, WHITE, 0.95)
    street(p, f, y[0], BUFF, [
        (0, 4.2, "shop", dict(fascia=BUFF)), (4.2, 8.4, "shop", dict(fascia=BUFF, door=True)), (8.4, 12.4, "shop", dict(fascia=BUFF)),
        (12.4, 16.4, "shop", dict(fascia=BUFF)), (16.4, 20.2, "door", dict(leaf=PALE, height=3.3)),
        (20.2, 23.5, "gap", dict(top=gate[4])), (23.5, 27.8, "shop"), (27.8, 32.1, "shop", dict(sign="Desigual.", door=True, size=0.55)),
        (32.1, L, "shop")])
    words(p, "UNITED COLORS OF BENETTON", f, 7.6, y[0] - 0.72, 0.46, LIT)
    tunnel(p, gate, BUFF)
    top = y[4]
    backs(p, ring, (front,), top, BUFF, D + 5.2, 4.0, [(-317, 65), (-350, 100), (-368, 56)], gate)
    backs(p, hole, (), top, BUFF, D + 5.2, 4.0, (), gate)
    p.cap(bridged(ring, hole), top, ROOF)
    for a, b in edges(ring):
        if (a, b) != front and p.lod < 2:
            p.box(Frame(a, b), 0, dist(a, b), top, top + 0.5, -0.35, 0, BUFF, "u", ROOF)
    chimneys(p, f, [(3, 6), (10, 8), (25, 7), (33, 6), (8, 28), (22, 32), (30, 30)], top + 0.6, BUFF)
    pipes(p, f, (12.75, L - 12.75), y[0], y[4] - 0.6)


def gate_44():
    ring = tidy(plan(71517794))
    return seg(ring, -321, 114), (7.6, 10.8), seg(ring, -339, 119), (5.2, 8.5), 63.2


def house_44(p):
    """Pale green stucco with engaged columns, two iron-balcony bays under small gables."""
    gate, D = gate_44(), 59.2
    ring, front = tidy(plan(71517794)), gate[0]
    f = Frame(*front)
    L = f.length
    lo, hi = 9.2, L - 9.2
    side = [1.55, 4.0, 6.4]
    mid = [lo + 2.9 + (hi - lo - 5.8) * i / 4 for i in range(5)]
    axes = side + [lo] + mid + [hi] + [L - u for u in side[::-1]]
    cols = at(axes, 1.2)
    y = [D + v for v in (4.6, 8.1, 12.0, 16.4, 17.5)]
    # A two-storey shop window replaced the first three bays; arched windows elsewhere.
    low = [q for u, q in zip(axes, cols) if u > lo + 1]
    split = lo + 1.6
    facade(p, f, split, L, [(y[0], y[1], low, D + 5.1, D + 7.2, "arch")], MINT, WHITE)
    facade(p, f, 0, L, [(y[1], y[2], cols, D + 8.9, D + 11.1, "ledge"), (y[2], y[3], cols, D + 12.7, D + 14.9, "flat")],
           MINT, WHITE, WHITE)
    quad(p, f, 0, L, y[3], y[4], MINT)
    gaps = [(a + b) / 2 for a, b in zip(axes, axes[1:])]
    pilasters(p, f, [0.35, *gaps, L - 0.35], 0.42, y[1] + 0.5, y[2] - 0.2, 0.2, WHITE)
    pilasters(p, f, [0.35, *gaps, L - 0.35], 0.42, y[2] + 0.4, y[3], 0.26, WHITE)
    for a, b in cols:
        hood(p, f, a - 0.05, b + 0.05, D + 15.15, 0.7, WHITE, 0.2, 0.16, n=6)
    ledge(p, f, split, L, y[0], 0.25, 0.2, WHITE)
    ledge(p, f, 0, L, y[1], 0.4, 0.3, WHITE)
    ledge(p, f, 0, L, y[2], 0.35, 0.25, WHITE)
    ledge(p, f, 0, L, y[3] + 0.3, 0.8, 0.75, WHITE)
    corbels(p, f, 0.2, L - 0.2, y[3], 0.7, 0.24, 0.55, 0.45, WHITE)
    for u in (lo, hi):
        for v in (8.5, 12.35):
            balcony(p, f, u, 3.3, D + v, BLACK, WHITE, 1.15)
        p.box(f, u - 1.7, u + 1.7, y[4], y[4] + 1.1, -0.7, 0.3, WHITE, "u")
        if p.lod < 2:
            for s, w in ((1, 0.45), (-1, -0.7)):
                tri = [f(u - 2.0, y[4] + 1.1, w), f(u + 2.0, y[4] + 1.1, w), f(u, y[4] + 2.2, w)]
                p.face(tri if s > 0 else tri[::-1], WHITE)
            p.face([f(u + 2.0, y[4] + 1.1, 0.45), f(u + 2.0, y[4] + 1.1, -0.7), f(u, y[4] + 2.2, -0.7), f(u, y[4] + 2.2, 0.45)], WHITE)
            p.face([f(u - 2.0, y[4] + 1.1, -0.7), f(u - 2.0, y[4] + 1.1, 0.45), f(u, y[4] + 2.2, 0.45), f(u, y[4] + 2.2, -0.7)], WHITE)
            p.lathe(*f.plan(u, 0.32), [(0.02, y[4] + 0.25), (0.33, y[4] + 0.6), (0.02, y[4] + 0.95)], 8, BLACK)
    p.box(f, L / 2 - 4.6, L / 2 + 4.6, y[4], y[4] + 0.9, -0.5, 0.15, WHITE, "u")
    if p.lod < 2:
        for u in (0.6, 5.6, L / 2 - 4.3, L / 2, L / 2 + 4.3, L - 5.6, L - 0.6):
            p.box(f, u - 0.5, u + 0.5, y[4], y[4] + 1.3, -0.5, 0.25, WHITE, "u")
    y0 = max(ground(*f.plan(0.5)), ground(*f.plan(7))) + 0.05
    quad(p, f, 0, 7.6, lowest(f.plan(0), f.plan(7)), y0, GRANITE)
    shopfront(p, f, 0, 7.6, y0, y[1], PALE, fascia=None, pier=0.8, door=True)
    if p.lod < 2:
        p.box(f, 0.8, 6.8, D + 5.0, D + 7.6, -0.3, 0.05, AWNING, "b")
        words(p, "BRANDS", f, 3.8, D + 6.4, 0.85, WHITE, 0.08)
        words(p, "OUTLET", f, 3.8, D + 5.3, 0.85, WHITE, 0.08)
    street(p, f, y[0], MINT, [
        (7.6, split, "gap", dict(top=gate[4], mat=PALE)), (split, 13.4, "door", dict(leaf=WHITE)),
        (13.4, 17.6, "shop", dict(mat=PALE, fascia=PALE, sign="SAMSUNG", ink=WHITE, size=0.5)),
        (17.6, 22.2, "shop", dict(mat=PALE, fascia=PALE, door=True)),
        (22.2, 28.2, "shop", dict(mat=PALE, fascia=PALE, sign="АПТЕКА ДОБРОГО ДНЯ", ink=WHITE, size=0.36)),
        (28.2, L, "shop", dict(mat=PALE, fascia=PALE, door=True))])
    quad(p, f, 7.6, split, y[0], y[1], PALE)
    tunnel(p, gate, MINT)
    backs(p, ring, (front,), y[4], MINT, D + 5.2, 3.9, [(-335, 133.9), (-340, 100.4), (-353, 131.8), (-330, 101)], gate)
    slope_roof(p, ring, y[4], 1.4, 0.8, ROOF)
    chimneys(p, f, [(1.2, 2.5), (14, 6), (21, 6), (L - 1.5, 2.5)], y[4] + 1.0, MINT)
    pipes(p, f, (split - 0.1, L - split + 0.1), y[0], y[3])


# Photographs put the 46/48 party wall 2.5 m further north than the survey does.
PARTY = ((-331.05, 169.04), (-346.95, 165.94))


def ring_46():
    r = plan(301096963)
    return tidy([PARTY[1] if q == r[1] else PARTY[0] if q == r[2] else q for q in r if q != r[0]])


def ring_48():
    r = plan(147323143)
    return tidy([r[0], r[1], *PARTY])


def gate_46():
    ring = ring_46()
    rear = seg(ring, -347.5, 145)
    g = Frame(*rear)
    v = (-349.2 - g.p[0]) * g.u[0] + (154.1 - g.p[1]) * g.u[1]
    return seg(ring, -327, 150), (7.3, 10.6), rear, (v - 1.6, v + 1.6), 62.3


def house_46(p):
    """Pink three-storey front with white pilasters, a yellow end section and a curved central attic."""
    ring, gate, D = ring_46(), gate_46(), 58.5
    front = gate[0]
    f = Frame(*front)
    L = f.length
    axes = [1.5, 3.7, 5.9, 8.9, 12.4, 15.0, 18.1, 20.7, 23.3, 26.4, 29.0, 32.4]
    y = [D + v for v in (4.8, 8.7, 12.2, 13.2)]
    for u0, u1, wall in ((0, 7.1, BUFF), (7.1, L, ROSE)):
        crowns = [("flat", at(axes, 1.2))] if wall == BUFF else [("seg", at([axes[i] for i in (4, 7, 9)], 1.2)),
                                                                ("pediment", at([axes[i] for i in (3, 5, 6, 8, 10, 11)], 1.2))]
        facade(p, f, u0, u1, [(y[0], y[1], at(axes, 1.2), D + 5.3, D + 7.4, "flat"),
                              (y[1], y[2], at(axes, 1.2), D + 9.3, D + 11.2, "flat")], wall, WHITE, WHITE)
        if p.lod == 0 and wall == ROSE:
            surrounds(p, f, crowns[1][1], [(D + 5.3, D + 7.5)], WHITE, "pediment")
            for a, b in crowns[0][1]:
                crest(p, f, (a + b) / 2, 0.96, D + 7.8, WHITE)
        quad(p, f, u0, u1, y[2], y[3], wall)
        ledge(p, f, u0, u1, y[0], 0.3, 0.25, WHITE)
        ledge(p, f, u0, u1, y[2] + 0.4, 0.6, 0.65, WHITE)
        corbels(p, f, u0, u1, y[2], 0.48, 0.2, 0.42, 0.4, WHITE)
        # Shallow rustication lines.
        for v in (5.9, 6.6, 9.9, 10.6):
            for a, b in zip([u0, *(q + 0.8 for q in axes if u0 < q < u1)], [*(q - 0.8 for q in axes if u0 < q < u1), u1]):
                if p.lod == 0 and b - a > 0.3:
                    p.box(f, a, b, D + v, D + v + 0.5, 0, 0.04, wall, "blr")
    keystones(p, f, at(axes, 1.2), D + 11.15, WHITE)
    aprons(p, f, at(axes, 1.2), D + 8.75, D + 9.05, WHITE)
    pilasters(p, f, [10.7, 16.5, 25.0, 30.7, L - 0.3], 0.62, y[0] + 0.3, y[2] + 0.4, 0.2, WHITE)
    c = 20.7
    p.box(f, c - 4.6, c + 4.6, y[3], y[3] + 0.8, -0.5, 0.25, ROSE, "u", WHITE)
    p.box(f, c - 1.6, c + 1.6, y[3] + 0.8, y[3] + 2.0, -0.5, 0.25, ROSE, "u", WHITE)
    if p.lod < 2:
        arc = [(c - 1.75 * math.cos(math.pi * i / 6), y[3] + 1.9 + 0.85 * math.sin(math.pi * i / 6)) for i in range(7)]
        p.face([f(*q, 0.4) for q in arc[::-1]], WHITE)
        p.face([f(*q, -0.6) for q in arc], WHITE)
        for q, s in zip(arc, arc[1:]):
            p.face([f(*q, 0.4), f(*s, 0.4), f(*s, -0.6), f(*q, -0.6)], WHITE)
        for u in (c - 4.3, c - 1.9, c + 1.9, c + 4.3):
            p.box(f, u - 0.3, u + 0.3, y[3], y[3] + 1.15, -0.5, 0.35, WHITE, "u")
        bow(p, f, c - 0.9, c + 0.9, y[3] + 0.85, y[3] + 1.95, c - 0.45, c + 0.45, y[3] + 0.9, y[3] + 1.3, 0.4, WHITE, 0.2, WHITE) \
            if p.lod else hood(p, f, c - 0.5, c + 0.5, y[3] + 1.25, 0.45, WHITE, 0.16, 0.34)
    street(p, f, y[0], ROSE, [
        (0, 3.6, "shop", dict(mat=WHITE, fascia=WHITE, sign="ПриватБанк", ink=BLACK)), (3.6, 7.3, "shop", dict(mat=WHITE, fascia=WHITE, door=True, sign="24/7", ink=BLACK)),
        (7.3, 10.6, "gap", dict(top=gate[4], mat=BLACK)),
        (10.6, 16.6, "shop", dict(mat=WHITE, fascia=WHITE, sign="КНИГАРНЯ Є", ink=AWNING, size=0.55, door=True)),
        (16.6, 19.8, "door", dict(mat=ROSE, height=2.9)), (19.8, 25.2, "shop", dict(mat=PALE, fascia=PALE, sign="HUAWEI", ink=WHITE, size=0.55)),
        (25.2, 29.8, "shop", dict(mat=PALE, fascia=PALE, door=True)), (29.8, L, "shop", dict(mat=PALE, fascia=PALE))])
    words(p, "CENTRAL YARD", f, 8.95, y[0] - 0.6, 0.27, WHITE, 0.05)
    words(p, "PASSAGE", f, 18.2, y[0] - 0.75, 0.42, WHITE, 0.05)
    tunnel(p, gate, ROSE)
    backs(p, ring, (front,), y[3], ROSE, D + 5.3, 3.8, [(-335, 134), (-339, 167.5)], gate)
    slope_roof(p, ring, y[3], 5.0, 1.7, ROOF)
    chimneys(p, f, [(2, 5), (13, 6), (28, 6), (33, 5)], y[3] + 1.5, ROSE)
    pipes(p, f, (7.1, 16.1, 25.4), y[0], y[2])
    if p.lod == 0:
        for a, b in cells(10, 32, 2, 1.3):
            p.box(f, a, b, y[3], y[3] + 1.5, -2.6, -0.9, ROOF, "u")
            pane(p, f, a + 0.15, b - 0.15, y[3] + 0.5, y[3] + 1.35, -0.88)


def house_48(p):
    """Grey three-storey front, 4+3+4 narrow windows, balcony and arched lucarne in the middle."""
    ring, D = ring_48(), 57.4
    front = seg(ring, -333, 180)
    f = Frame(*front)
    L, c = f.length, f.length / 2
    side = [1.35, 3.1, 4.85, 6.6]
    axes = side + [c - 1.6, c, c + 1.6] + [L - u for u in side[::-1]]
    cols = at(axes, 0.95)
    y = [D + v for v in (4.4, 8.0, 11.3, 12.4)]
    facade(p, f, 0, L, [(y[0], y[1], cols, D + 5.0, D + 7.1, "ledge"), (y[1], y[2], cols, D + 8.6, D + 10.6, "ledge")],
           PALE, WHITE, WHITE)
    quad(p, f, 0, L, y[2], y[3], PALE)
    quoins(p, f, 0.05, 0.6, y[0], y[2], PALE)
    quoins(p, f, L - 0.6, L - 0.05, y[0], y[2], PALE)
    for u in (c - 2.65, c + 2.65):
        quoins(p, f, u - 0.28, u + 0.28, y[0], y[2], PALE, 0.62, 0.16)
    pilasters(p, f, [(a + b) / 2 for a, b in zip(axes, axes[1:]) if b - a < 1.8], 0.3, y[1] + 0.5, y[2], 0.12, WHITE)
    ledge(p, f, 0, L, y[0] + 0.1, 0.2, 0.16, WHITE)
    ledge(p, f, 0, L, y[1], 0.35, 0.28, WHITE)
    ledge(p, f, 0, L, y[2] + 0.45, 0.65, 0.6, WHITE)
    corbels(p, f, 0.1, L - 0.1, y[2] + 0.05, 0.875, 0.24, 0.5, 0.42, WHITE)
    keystones(p, f, cols, D + 7.05, WHITE)
    keystones(p, f, cols, D + 10.55, WHITE)
    aprons(p, f, cols, D + 8.38, D + 8.56, WHITE)
    for k in range(9):
        for u0, u1 in ((0.7, 0.8), (L - 0.8, L - 0.7)):
            p.box(f, u0, u1, y[0] + 0.7 * k, y[0] + 0.7 * k + 0.5, 0, 0.1, PALE, "b") if p.lod == 0 else None
    balcony(p, f, c, 5.0, D + 8.35, BLACK, WHITE, 1.0)
    p.box(f, c - 2.9, c + 2.9, y[3], y[3] + 0.6, -0.5, 0.2, PALE, "u", WHITE)
    p.box(f, c - 1.0, c + 1.0, y[3] + 0.6, y[3] + 1.8, -0.9, 0.2, PALE, "u", WHITE)
    if p.lod < 2:
        pane(p, f, c - 0.45, c + 0.45, y[3] + 0.65, y[3] + 1.5, 0.22)
        arc = [(c - 1.3 * math.cos(math.pi * i / 6), y[3] + 1.75 + 0.6 * math.sin(math.pi * i / 6)) for i in range(7)]
        p.face([f(*q, 0.4) for q in arc[::-1]], PALE)
        for q, s in zip(arc, arc[1:]):
            p.face([f(*q, 0.4), f(*s, 0.4), f(*s, -1.0), f(*q, -1.0)], ROOF)
    n = 5
    street(p, f, y[0], PALE, [(L * i / n, L * (i + 1) / n, "door" if i == 2 else "shop",
                               dict(mat=PALE) if i == 2 else dict(mat=PALE, fascia=PALE, door=i == 3)) for i in range(n)])
    words(p, "АУТЛЕТ", f, L * 0.2, y[0] - 0.72, 0.42, WHITE)
    backs(p, ring, (front,), y[3], PALE, D + 5.0, 3.6, [(-339, 167.5), (-343, 187)])
    slope_roof(p, ring, y[3], 5.5, 2.0, ROOF)
    chimneys(p, f, [(2.5, 3), (L - 5, 3), (L - 1.2, 2.5)], y[3] + 1.6, PALE)


def gate_50():
    ring = tidy(plan(147323159))
    return seg(ring, -337, 200), (0.35, 3.55), seg(ring, -353.6, 206), (0.5, 3.7), 60.4


def house_50(p):
    """Hryhorovych-Barskyi's blue tenement: six axes, tall slate mansard with two corner domes."""
    ring, gate, D = tidy(plan(147323159)), gate_50(), 56.7
    front = gate[0]
    f = Frame(*front)
    L = f.length
    ends = [1.95, L - 1.95]
    mid = [5.6 + (L - 11.2) * i / 3 for i in range(4)]
    y = [D + v for v in (4.9, 9.6, 14.9, 19.7, 21.2)]
    facade(p, f, 0, L, [(y[0], y[1], sorted(at(ends, 2.5) + at(mid, 1.5)), D + 5.7, D + 8.2, "flat")], AZURE, WHITE, WHITE)
    facade(p, f, 0, L, [(y[1], y[2], sorted(at(ends, 1.8) + at(mid, 1.5)), D + 10.8, D + 13.2, "pediment")], AZURE, WHITE, WHITE)
    twins = [u + s for u in ends for s in (-0.7, 0.7)]
    facade(p, f, 0, L, [(y[2], y[3], sorted(at(twins, 0.85) + at(mid, 1.4)), D + 15.9, D + 18.7, "arch")], AZURE, WHITE)
    quad(p, f, 0, L, y[3], y[4], AZURE)
    aprons(p, f, at(mid, 1.4), D + 15.2, D + 15.75, WHITE)
    aprons(p, f, at(mid, 1.5), D + 10.05, D + 10.65, AZURE)
    keystones(p, f, at(mid, 1.4), D + 18.65, WHITE)
    if p.lod == 0:
        # Atlas-like figures flank the corner balconies.
        for u in (0.75, 3.15, L - 3.15, L - 0.75):
            x, z = f.plan(u, 0.35)
            p.lathe(x, z, [(0.28, D + 10.5), (0.28, D + 10.75), (0.2, D + 10.8), (0.26, D + 11.4), (0.2, D + 11.8), (0.28, D + 12.2),
                           (0.08, D + 12.45), (0.14, D + 12.6), (0.13, D + 12.8), (0, D + 12.9)], 7, WHITE)
    for u in mid:
        crest(p, f, u, 1.1, D + 8.5, WHITE)
    for u in (0.3, 3.65, L - 3.65, L - 0.3):
        pilasters(p, f, [u], 0.5, y[0] + 0.4, y[2] - 0.3, 0.18, WHITE)
        pilasters(p, f, [u], 0.42, y[2] + 0.5, y[3], 0.18, WHITE)
    pilasters(p, f, [u + s for u in mid for s in (-1.2, 1.2)], 0.36, y[2] + 0.5, y[3], 0.14, WHITE)
    if p.lod == 0:
        for v in (5.6, 6.3, 7.0, 7.7, 10.8, 11.5, 12.2):
            for a, b in zip([3.9, *(q + 0.98 for q in mid)], [*(q - 0.98 for q in mid), L - 3.9]):
                p.box(f, a, b, D + v, D + v + 0.55, 0, 0.05, AZURE, "blr")
    for v, h, o in ((y[0], 0.4, 0.35), (y[1] + 0.35, 0.3, 0.25), (y[2] + 0.1, 0.3, 0.3)):
        ledge(p, f, 0, L, v, h, o, WHITE)
    ledge(p, f, 0, L, y[4] - 0.65, 0.65, 0.85, WHITE)
    corbels(p, f, 0.1, L - 0.1, y[3] + 0.15, 0.7, 0.26, 0.75, 0.6, WHITE)
    for u in ends:
        if p.lod < 2:
            p.box(f, u - 1.7, u + 1.7, y[1] + 0.65, y[1] + 0.9, 0, 0.75, WHITE, "b")
            balusters(p, f, u - 1.6, u + 1.6, y[1] + 0.9, 0.85, WHITE, 0.7, 0.32, 3)
    # Steep slate front, shallower back.
    roof = D + 27.2
    p.sweep(ring, y[4], [(-0.2, 0), (-1.0, 3.2), (-2.6, roof - y[4])], ROOF)
    p.cap(offset(ring, -2.6), roof, ROOF)
    if p.lod < 2:
        for i in range(5):
            u = 5.0 + (L - 10.0) * i / 4
            p.box(f, u - 0.85, u + 0.85, y[4], y[4] + 1.9, -2.2, -0.1, WHITE, "ub")
            pane(p, f, u - 0.55, u + 0.55, y[4] + 0.3, y[4] + 1.9, -0.07)
            arc = [(u - 0.95 * math.cos(math.pi * k / 6), y[4] + 1.9 + 0.75 * math.sin(math.pi * k / 6)) for k in range(7)]
            p.face([f(*q, -0.05) for q in arc[::-1]], WHITE)
            for q, s in zip(arc, arc[1:]):
                p.face([f(*q, -0.05), f(*s, -0.05), f(*s, -2.4), f(*q, -2.4)], ROOF)
            v = y[4] + 4.4
            arc = [(u - 0.95 * math.cos(math.pi * k / 6), v + 0.6 * math.sin(math.pi * k / 6)) for k in range(7)]
            p.face([f(*q, -1.0) for q in arc[::-1]], WHITE)
            p.face([f(u + (q[0] - u) * 0.75, v + 0.08 + (q[1] - v) * 0.7, -0.96) for q in arc[::-1]], GLASS_PANE)
            for q, s in zip(arc, arc[1:]):
                p.face([f(*q, -1.0), f(*s, -1.0), f(*s, -2.6), f(*q, -2.6)], ROOF)
        balusters(p, f, 3.8, L - 3.8, y[4], 0.6, BLACK, 0.25, 0.5, 6) if p.lod == 0 else None
    for u in ends:
        cx, cz = f.plan(u, -1.7)
        p.box(f, u - 1.8, u + 1.8, y[4], y[4] + 0.9, -3.5, 0.1, WHITE, "u")
        stack(p, cx, cz, f.u, [(1.65, y[4] + 0.9), (1.6, y[4] + 2.2), (1.25, y[4] + 3.4), (0.7, y[4] + 4.1), (0.7, y[4] + 4.5)], ROOF)
        if p.lod == 0:
            for r, m, w in ((0.85, WHITE, 0.0), (0.6, GLASS_PANE, 0.06)):
                p.face([f(u + r * 0.8 * math.cos(t), y[4] + 2.0 + r * math.sin(t), w) for t in (math.pi * k / 6 for k in range(12))], m)
            p.box(f, u - 0.68, u + 0.68, y[4] + 1.1, y[4] + 2.9, -0.6, -0.02, WHITE, "ub")
            balusters(p, Frame(f.plan(u - 0.8, -2.4), f.plan(u + 0.8, -2.4)), 0, 1.6, y[4] + 4.5, 0.5, BLACK, 1.4, 0.3, 2)
    street(p, f, y[0], AZURE, [
        (0, 0.35, "wall"), (0.35, 3.55, "gap", dict(top=gate[4])), (3.55, 4.0, "wall"),
        (4.0, 9.2, "shop", dict(awning=AWNING, fascia=BLACK, sign="LUSA CAFE")), (9.2, 11.2, "wall"),
        (11.2, 13.6, "shop", dict(fascia=BLACK)), (13.6, 18.6, "shop", dict(fascia=BLACK, door=True, sign="PIAZZA ITALIA", ink=WHITE)),
        (18.6, L, "door", dict(leaf=BLACK, height=3.4))])
    tunnel(p, gate, AZURE)
    backs(p, ring, (front,), y[4], AZURE, D + 5.7, 4.6, [(-343, 187), (-347, 210)], gate)


def house_52(p):
    """Amber theatre university, 1875: thirteen axes tied by white banded pilasters."""
    ring, D = tidy(plan(147323150)), 57.2
    front = seg(ring, -343.6, 228)
    f = Frame(*front)
    L = f.length
    # Narrow and wide bays alternate; a wide bay carries two windows above one shop-sized one.
    kinds, wide = "nwwnwwnw", 5.1
    small = (L - 0.8 - wide * kinds.count("w")) / kinds.count("n")
    u, bays = 0.4, []
    for k in kinds:
        w = wide if k == "w" else small
        bays.append((u, u + w, k))
        u += w
    upper, lower = [], []
    for a, b, k in bays:
        c = (a + b) / 2
        upper += at([c - 1.15, c + 1.15], 1.25) if k == "w" else at([c], 1.2)
        lower += at([c], 3.5 if k == "w" else 1.3)
    y = [D + v for v in (4.9, 9.1, 13.3, 17.2, 18.4)]
    facade(p, f, 0, L, [(y[0], y[1], lower, D + 5.6, D + 8.2, "flat")], AMBER, WHITE, WHITE)
    facade(p, f, 0, L, [(y[1], y[2], upper, D + 9.9, D + 12.3, "flat"), (y[2], y[3], upper, D + 14.0, D + 16.1, "flat")],
           AMBER, WHITE, WHITE)
    quad(p, f, 0, L, y[3], y[4], AMBER)
    for a, b, k in bays:
        for u in (a, b):
            u = min(max(u, 0.3), L - 0.3)
            quoins(p, f, u - 0.26, u + 0.26, y[0], y[3], WHITE, 0.8, 0.13)
    for i in (5, 7):
        crest(p, f, (bays[i][0] + bays[i][1]) / 2, 1.9, D + 12.55, WHITE, 0.75)
    ledge(p, f, 0, L, y[0], 0.25, 0.2, WHITE)
    ledge(p, f, 0, L, y[1], 0.4, 0.28, WHITE)
    ledge(p, f, 0, L, y[2], 0.35, 0.25, WHITE)
    ledge(p, f, 0, L, y[4] - 0.6, 0.6, 0.75, WHITE)
    corbels(p, f, 0.1, L - 0.1, y[3] + 0.1, 0.56, 0.22, 0.6, 0.5, WHITE)
    if p.lod < 2:
        for a, b in ((0.1, 2.6), (bays[3][0], bays[3][1]), (bays[5][0], bays[5][1]), (L - 5.4, L - 0.1)):
            p.box(f, a, b, y[4], y[4] + 0.95, -0.5, 0.1, AMBER, "u", WHITE)
            for u in (a + 0.3, b - 0.3):
                p.box(f, u - 0.3, u + 0.3, y[4], y[4] + 1.15, -0.55, 0.18, WHITE, "u")
    s = [a for a, _, _ in bays] + [L]
    street(p, f, y[0], AMBER, [
        (0, s[1], "shop", dict(mat=BLACK)), (s[1], s[2], "shop", dict(mat=BLACK, sign="ЦИТРУС", size=0.55, ink=AWNING, door=True)),
        (s[2], s[3], "shop", dict(mat=BLACK)), (s[3], s[4], "door", dict(leaf=AWNING, height=3.3)),
        (s[4], s[5], "shop", dict(fascia=AMBER, sign="КИЇВСТАР", ink=WHITE, size=0.6, door=True)), (s[5], s[6], "shop", dict(fascia=AMBER)),
        (s[6], s[7], "door", dict(leaf=PALE)), (s[7], L, "shop", dict(fascia=AMBER))])
    if p.lod == 0:
        g = Frame(f.plan(s[3], 0.02), f.plan(s[4], 0.02))
        p.box(g, 0.5, g.length - 0.5, D + 3.55, D + 4.35, 0, 0.06, PALE, "b")
        words(p, "УНІВЕРСИТЕТ ТЕАТРУ", g, g.length / 2, D + 4.0, 0.13, WHITE, 0.08)
        words(p, "КІНО І ТЕЛЕБАЧЕННЯ", g, g.length / 2, D + 3.72, 0.13, WHITE, 0.08)
    backs(p, ring, (front,), y[4], AMBER, D + 5.8, 4.2, [(-354, 243.6), (-347, 210)])
    slope_roof(p, ring, y[4], 3.0, 1.6, ROOF)
    chimneys(p, f, [(5, 4), (14, 4), (24, 4), (31, 4)], y[4] + 1.3, AMBER)
    pipes(p, f, (bays[3][0], bays[6][0]), y[0], y[3])


def shevchenko_2(p):
    """Nine-storey postwar corner: glazed two-storey base, grey bands, crenellated loggia storey."""
    ring, D = tidy(plan(32036692)), 58.6
    base, top, pitch = D + 6.8, D + 27.4, 2.95
    east, south = seg(ring, -349.5, 254), seg(ring, -390, 253.4)
    for e in (east, south):
        f = Frame(*e)
        L = f.length
        n = 5 if e == east else round(L / 3.4)
        cols = cells(0.4, L - 0.4, n, 1.7)
        # The boulevard climbs 11 m, so rows start above the local pavement.
        for u0, u1 in ([(0, L)] if e == east else [(L * i / 4, L * (i + 1) / 4) for i in range(4)]):
            g = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4)))
            here = [c for c in cols if c[0] >= u0 and c[1] <= u1]
            rows = [(base + 0.9 + 3.0 * (k > 0) + pitch * max(0, k - 1)) for k in range(7)]
            rows = [r for r in rows if r > g + 1.0]
            low = lowest(f.plan(u0), f.plan(u1))
            start = base if g < base - 3 else low
            floors = []
            for j, r in enumerate(rows):
                hi = (r + rows[j + 1]) / 2 + 0.75 if j < len(rows) - 1 else top
                floors.append((start if j == 0 else floors[-1][1], hi, here, r, r + (1.35 if r < base + 2 else 1.65), None))
            facade(p, f, u0, u1, floors, PALE, depth=0.22)
            if p.lod < 2:
                for r in rows:
                    if r > base + 2:
                        # Dark spandrels between the windows give the building its stripes.
                        for (_, a), (b, _) in zip([(0, u0)] + here, here + [(u1, 0)]):
                            if b - a > 0.2:
                                p.box(f, a, b, r, r + 1.65, 0, 0.05, ROOF, "blr")
            if start == base:
                street(p, f, D + 3.7, PALE, [(u0 + (u1 - u0) * i / 4, u0 + (u1 - u0) * (i + 1) / 4, "shop",
                                              dict(door=i == 1, fascia=PALE, sign=["UniCredit Bank", None][i % 2], ink=BLACK, size=0.36))
                                             for i in range(4)])
                p.openings(f, u0, u1, D + 3.7, base, cells(u0, u1, max(1, round((u1 - u0) / 2.2)), 2.0), [(D + 4.2, D + 6.2)], PALE, 0.25,
                           reveal=PALE)
        if e == east:
            for u in (2, 3, 1):
                for k in range(1, 7):
                    balcony(p, f, (cols[u][0] + cols[u][1]) / 2, 2.4, base + 3.75 + pitch * (k - 1), BLACK, PALE, 0.95)
        elif p.lod == 0:
            for i in range(1, n, 3):
                for k in range(3, 7):
                    balcony(p, f, (cols[i][0] + cols[i][1]) / 2, 2.4, base + 3.75 + pitch * (k - 1), BLACK, PALE, 0.95)
    f = Frame(*east)
    for e, u0 in ((east, 0), (south, dist(*south) - 30)):
        g = Frame(*e)
        p.box(g, u0, g.length, D + 3.55, D + 3.8, 0, 1.2, PALE, "b")
        p.box(g, u0, g.length, base - 0.25, base + 0.15, 0, 1.5, PALE, "b")
    backs(p, ring, (east, south), top, PALE, base + 0.9, pitch, [(-353, 243.7)], height=1.6)
    cornice(p, ring, top - 0.4, 0.8, 0.5, PALE)
    p.cap(ring, top, ROOF)
    for e in (south, east, edges(ring)[(edges(ring).index(east) + 1) % len(ring)]):
        g = Frame(*e)
        balusters(p, g, 0.1, g.length - 0.1, top, 1.4, PALE, 0.0, 0.7, 6)
    if p.lod < 2:
        p.box(f, 4, 11, top, top + 3, -9, -4, PALE, "u", ROOF)


EVEN = (house_40, house_42, house_44, house_46, house_48, house_50, house_52, shevchenko_2)


def kh_lower_even(lod):
    p = Part(f"kh_lower_even_lod{lod}", lod, 23)
    for build in EVEN:
        build(p)
    return p


def kh_lower_even_collider():
    p = Part("kh_lower_even_collider", 2)
    hull(p, ring_40(), 71.3)
    hull(p, ring_42()[0], 76.6, gate_42(), ring_42()[1])
    hull(p, tidy(plan(71517794)), 76.7, gate_44())
    hull(p, ring_46(), 71.7, gate_46())
    hull(p, ring_48(), 69.8)
    hull(p, tidy(plan(147323159)), 77.9, gate_50())
    p.prism(offset(tidy(plan(147323159)), -1.8), 77.9, 83.9, "landmark_concrete", "landmark_concrete")
    hull(p, tidy(plan(147323150)), 75.6)
    hull(p, tidy(plan(32036692)), 86.0)
    return p


# --------------------------------------------------------- 27 to 29, odd side


def erker(p, f, c, width, out, bevel, y0, storeys, pitch, wall, trim, lights=(1, 1, 1), rail=True):
    """Carved bay window on a corbel; storeys counts its floors."""
    line = [f.plan(c - width / 2), f.plan(c - width / 2 + bevel, out), f.plan(c + width / 2 - bevel, out), f.plan(c + width / 2)]
    y1 = y0 + storeys * pitch
    for (a, b), n in zip(edges(line, False), lights):
        g = Frame(a, b)
        if not n:
            p.wall(a, b, y0, y1, wall)
            continue
        w = g.length / n
        cols = cells(0, g.length, n, min(w - 0.5, 1.5))
        facade(p, g, 0, g.length, [(y0 + pitch * k, y0 + pitch * (k + 1), cols, y0 + pitch * k + 0.95, y0 + pitch * k + 2.75, None)
                                   for k in range(storeys)], wall, depth=0.18)
        if p.lod == 0:
            for i in range(n + 1):
                u = min(max(w * i, 0.16), g.length - 0.16)
                for k in range(storeys * 4):
                    y = y0 + pitch * k / 4
                    p.box(g, u - 0.16, u + 0.16, y + 0.04, y + pitch / 4 - 0.04, 0, 0.07 + 0.05 * (k % 2), trim, "btu")
            for k in range(storeys + 1):
                ledge(p, g, 0, g.length, y0 + pitch * k - 0.1, 0.22, 0.2, trim)
                for l, r in cols if k < storeys else ():
                    p.box(g, l + 0.15, r - 0.15, y0 + pitch * k + 0.3, y0 + pitch * k + 0.75, 0, 0.07, trim, "b")
    p.cap(oriented(line), y1, trim)
    if p.lod < 2:
        inner = [f.plan(c - width * 0.35), f.plan(c - width * 0.3, 0.1), f.plan(c + width * 0.3, 0.1), f.plan(c + width * 0.35)]
        for (a, b), (d, e) in zip(edges(inner, False), edges(line, False)):
            p.face([(a[0], y0 - 0.9, a[1]), (b[0], y0 - 0.9, b[1]), (e[0], y0, e[1]), (d[0], y0, d[1])], trim)
        if rail:
            for a, b in edges(line, False):
                balusters(p, Frame(a, b), 0, dist(a, b), y1, 0.95, trim, 0.0, 0.3, 4)


def pylon(p, x, z, y0, y1, r, mat):
    """Round corner drum with rock-cut courses."""
    if p.lod:
        p.lathe(x, z, [(r, y0), (r, y1), (0, y1)], 10 if p.lod == 1 else 6, mat, False)
        return
    n = round((y1 - y0) / 0.72)
    rings = []
    for i in range(n):
        a, b = y0 + (y1 - y0) * i / n, y0 + (y1 - y0) * (i + 1) / n
        k = r + 0.05 * (i % 2)
        rings += [(k - 0.1, a), (k, a + 0.12), (k, b - 0.05)]
    p.lathe(x, z, [*rings, (r + 0.25, y1), (r + 0.25, y1 + 0.35), (r - 0.1, y1 + 0.45), (r - 0.1, y1 + 1.3), (r + 0.1, y1 + 1.4),
                   (0, y1 + 1.5)], 12, mat, False)


H27, T27 = 58.1, 75.0  # street and podium roof, which stands a storey above the lane behind the house
F27 = Frame((-238.1, 75.3), (-246.6, 119.0))


def tower_27(grow=0.0):
    corner = [(11.8, -3.4), (32.6, -3.4), (36.2, -7.0), (36.2, -17.8), (32.6, -21.4), (11.8, -21.4), (8.2, -17.8), (8.2, -7.0)]
    return offset(oriented([F27.plan(*q) for q in corner]), grow)


def house_27(p):
    """Rose granite podium with rock-faced piers, ceramic tower with carved corner bays above."""
    ring, D, f = tidy(plan(114571981)), H27, F27
    L, T, M = f.length, T27, D + 8.5
    front, north, south = seg(ring, -242, 97), seg(ring, -226, 77.7), seg(ring, -236, 121)
    # Podium front: two shop bays and the entrance between rusticated piers.
    piers = [(0, 7.6), (15.6, 18.0), (26.4, 28.8), (36.8, L)]
    shops = [(7.6, 15.6), (18.0, 26.4), (28.8, 36.8)]
    for u0, u1 in piers:
        quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), M, PORPHYRY)
        a, b = max(u0, 2.6), min(u1, L - 2.6)
        y0 = min(ground(*f.plan(u0, 0.3)), ground(*f.plan(u1, 0.3)))
        if b - a < 3:
            rocks(p, f, a, b, y0, D + 8.0, PORPHYRY)
        else:
            c = (a + b) / 2
            for l, r, lo, hi in ((a, c - 1.2, y0, D + 8.0), (c + 1.2, b, y0, D + 8.0), (c - 1.2, c + 1.2, D + 4.5, D + 5.4), (c - 1.2, c + 1.2, D + 7.2, D + 8.0)):
                rocks(p, f, l, r, lo, hi, PORPHYRY, out=(0.12, 0.3))
            if p.lod == 0:
                pane(p, f, c - 0.8, c + 0.8, y0 + 1.0, y0 + 3.4, 0.04)
                p.box(f, c - 0.95, c + 0.95, y0 + 3.4, y0 + 4.1, 0, 0.12, BLACK, "b")
                hood(p, f, c - 1.0, c + 1.0, D + 5.7, 1.0, PORPHYRY, 0.2, 0.2)
    for i, (u0, u1) in enumerate(shops):
        y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
        low = lowest(f.plan(u0), f.plan(u1))
        a, b = u0 + 0.3, u1 - 0.3
        if p.lod == 2:
            quad(p, f, u0, u1, low, M, PORPHYRY)
            pane(p, f, a, b, y0 + 0.2, D + 4.6, 0.04, 3)
            pane(p, f, a, b, D + 5.6, D + 7.9, 0.04, 3)
            continue
        p.openings(f, u0, u1, low, M, [(a, b)], [(y0 + 0.1, D + 4.6), (D + 5.5, D + 8.0)], PORPHYRY, 0.7, reveal=PORPHYRY)
        cuts = [a, a + (b - a) * 0.27, a + (b - a) * 0.73, b]
        if p.lod == 0:
            for u in cuts:
                u = min(max(u, a + 0.22), b - 0.22)
                p.box(f, u - 0.22, u + 0.22, y0 + 0.1, D + 4.6, -0.7, -0.12, PORPHYRY, "btu")
                x, z = f.plan(u, -0.35)
                p.lathe(x, z, [(0.26, D + 5.5), (0.2, D + 5.7), (0.18, D + 7.5), (0.32, D + 7.75), (0.32, D + 8.0)], 8, PORPHYRY)
            for l, r in zip(cuts, cuts[1:]):
                n = max(1, round((r - l) / 1.2))
                for k in range(1, n):
                    u = l + (r - l) * k / n
                    p.box(f, u - 0.04, u + 0.04, y0 + 0.1, D + 8.0, -0.7, -0.6, BLACK, "btu")
            for v in (3.4, 7.1):
                p.box(f, a, b, D + v, D + v + 0.08, -0.7, -0.6, BLACK, "blr")
            if i == 1:
                quad(p, f, a, b, y0 + 0.1, D + 3.4, BLACK, -0.66)
                for l, r in zip(cuts, cuts[1:]):
                    for u in (l + 0.4, (l + r) / 2, r - 0.4):
                        p.box(f, u - 0.03, u + 0.03, y0 + 0.3, D + 3.3, -0.66, -0.6, SAND, "btu")
                    pane(p, f, l + 0.35, r - 0.35, y0 + 1.1, D + 3.2, -0.64)
        if i == 1:
            n = 8 if p.lod == 0 else 4
            cv = [(u0 + 0.5 + (u1 - u0 - 1.0) * k / n, 0.15 + 1.6 * (1 - abs(2 * k / n - 1) ** 3)) for k in range(n + 1)]
            for (l, m), (r, q) in zip(cv, cv[1:]):
                p.face([f(l, D + 3.9, m), f(r, D + 3.9, q), f(r, D + 5.0, q), f(l, D + 5.0, m)], BLACK)
                p.face([f(l, D + 5.0, m), f(r, D + 5.0, q), f(r, D + 5.5, 0), f(l, D + 5.5, 0)], BLACK)
                p.face([f(l, D + 3.9, 0), f(r, D + 3.9, 0), f(r, D + 3.9, q), f(l, D + 3.9, m)], BLACK)
            words(p, "GRAND GALLERY", f, (u0 + u1) / 2, D + 4.25, 0.42, WHITE, 1.8)
        else:
            p.box(f, a, b, D + 4.6, D + 5.4, 0, 0.1, BLACK, "b")
            words(p, "ГРАНД ГАЛЕРЕЯ", f, (u0 + u1) / 2, D + 4.82, 0.38, LIT, 0.14)
    upper = lambda cols: (M, T, cols, M + 1.5, M + 5.0, "arch")
    facade(p, f, 0, L, [upper(cells(2.8, L - 2.8, 11, 1.7))], PORPHYRY, PORPHYRY)
    rocks(p, f, 2.6, L - 2.6, T - 2.9, T - 1.4, PORPHYRY)
    for e in (north, south):
        g = Frame(*e)
        low = lowest(*e)
        cols = cells(3.0, g.length - 3.4, 6, 1.3) if e == north else cells(12.5, g.length - 1.5, 3, 1.3)
        facade(p, g, 0, g.length, [(low, D + 4.6, cols, D + 1.6, D + 3.8, "arch"), (D + 4.6, M, cols, D + 5.6, D + 7.6, None), upper(cols)], PORPHYRY, PORPHYRY)
        if e == north:
            rocks(p, g, 14, g.length - 2.6, D + 0.4, D + 1.5, PORPHYRY)
            rocks(p, g, 0.4, g.length - 2.6, T - 2.9, T - 1.4, PORPHYRY)
    # Plastered back to the lane, which falls along it: cellar windows, then the floor under the terrace.
    rear = edges(ring)[(edges(ring).index(south) + 1) % 4]
    g = Frame(*rear)
    cols = cells(1.5, g.length - 1.5, 13, 1.2)
    facade(p, g, 0, g.length, [(lowest(*rear), 70.6, cols, 68.1, 69.7, None), (70.6, T, cols, 71.9, 73.5, None)], PINK, WHITE, None, 0.2)
    if p.lod == 0:
        for u, y in ((4.2, 71.2), (7.4, 68.9), (14.3, 72.0), (21.0, 71.2), (24.2, 72.0), (30.8, 72.2)):
            p.box(g, u - 0.45, u + 0.45, y, y + 0.65, 0, 0.4, WHITE, "b")
        p.beam(g(3.0, 70.3, 0.1), g(33.0, 73.9, 0.1), 0.08, OCHRE)
    p.cap(ring, T, BASALT)
    for e in (front, north, south, rear):
        g = Frame(*e)
        if e != rear:
            ledge(p, g, 0, g.length, D + 8.0, 0.4, 0.3, PORPHYRY)
        corbels(p, g, 0.2, g.length - 0.2, T - 0.98, 0.85, 0.34, 0.45, 0.5, PORPHYRY)
        ledge(p, g, 0, g.length, T - 0.5, 0.5, 0.75, PORPHYRY)
        balusters(p, g, 0.3, g.length - 0.3, T, 1.05, PORPHYRY, -0.05, 0.52, 3.2)
    for u in (1.3, L - 1.3):
        pylon(p, *f.plan(u, -0.7), D - 2, T - 0.4, 1.6, PORPHYRY)
    # Tower: five storeys, belt course, three storeys with loggias, bracketed cornice.
    tower, pitch = tower_27(), 3.1
    mid, top = T + 5 * pitch + 0.3, T + 8 * pitch + 0.5
    for i, e in enumerate(edges(tower)):
        g = Frame(*e)
        n = 7 if g.length > 20 else 3 if g.length > 9 else 1
        cols = cells(0.4, g.length - 0.4, n, 1.35)
        rows = [(T + pitch * k, T + pitch * (k + 1), cols, T + pitch * k + 0.85, T + pitch * k + 2.55, "arch" if k == 4 else None)
                for k in range(5)]
        facade(p, g, 0, g.length, [*rows[:4], (*rows[4][:1], mid, *rows[4][2:])], CERAMIC, SAND, SAND if n > 1 else None, 0.22)
        facade(p, g, 0, g.length, [(mid + pitch * k if k else mid, mid + pitch * (k + 1), cols, mid + pitch * k + 0.8, mid + pitch * k + 2.5, "flat")
                                   for k in range(2)] + [(mid + 2 * pitch, top, cols, mid + 2 * pitch + 0.8, mid + 2 * pitch + 2.4, "flat")],
               CERAMIC, SAND, None, 0.22)
        ledge(p, g, 0, g.length, mid - 0.45, 0.45, 0.35, SAND)
        if n == 7:
            for k in range(1, 5):
                for c in (0, 2, 4, 6):
                    balcony(p, g, (cols[c][0] + cols[c][1]) / 2, 2.3, T + pitch * k + 0.1, BLACK, SAND, 1.05)
            for c in (1, 3, 5):
                u = (cols[c][0] + cols[c][1]) / 2
                if p.lod < 2:
                    # Loggias read as two-storey dark slots between paired pilasters.
                    quad(p, g, u - 1.0, u + 1.0, mid + pitch + 0.3, top - 0.7, BROWN, 0.03)
                    pilasters(p, g, [u - 1.2, u + 1.2], 0.3, mid + pitch + 0.1, top - 0.3, 0.3, SAND)
                for k in (1, 2):
                    balcony(p, g, u, 2.1, mid + pitch * k + 0.35, BLACK, SAND, 0.45)
        elif n == 3:
            if p.lod < 2:
                for lo, hi in ((T + 0.6, mid - 1.2), (mid + 0.6, top - 0.6)):
                    pane(p, g, g.length / 2 - 0.85, g.length / 2 + 0.85, lo, hi, 0.05, 2)
            for k in range(1, 5):
                for c in (0, 2):
                    balcony(p, g, (cols[c][0] + cols[c][1]) / 2, 2.2, T + pitch * k + 0.1, BLACK, SAND, 0.95)
        else:
            erker(p, g, g.length / 2, 4.3, 1.5, 1.1, T + 0.9, 4, pitch, SAND, SAND)
    cornice(p, tower, top - 0.1, 1.0, 1.0, SAND)
    dentils(p, tower, top - 0.75, 0.8, 0.42, 0.7, SAND)
    p.cap(tower, top + 0.9, BASALT)
    for a, b in edges(tower_27(0.4)):
        balusters(p, Frame(a, b), 0.05, dist(a, b) - 0.05, top + 0.9, 1.0, SAND, 0.0, 0.5, 3.4)
    slope_roof(p, tower_27(-3.4), top + 0.9, 5.0, 2.8, TILE)
    if p.lod == 0:
        for u in (14, 22, 30):
            p.beam(f(u, top + 3, -12), f(u, top + 7.5, -12), 0.1, METAL)


def rings_27a():
    """Three-storey northern house and the two-storey annex set 2.4 m further back."""
    r = plan(114572115)
    joint = (-240.7, 146.9)
    return tidy([r[0], r[1], joint, r[7], r[8], r[9], r[10], r[11], r[12]], 0.3), tidy([r[1], r[2], r[3], r[4], r[5], r[6], joint], 0.3)


def gate_27a():
    ring = rings_27a()[1]
    return seg(ring, -252, 151), (12.9, 16.3), seg(ring, -242.6, 157), (2.9, 6.2), 62.4


def house_27a(p):
    """Rose brick house with white banding, plus the low gabled annex with the yard passage."""
    ring, annex = rings_27a()
    gate, D = gate_27a(), 57.4
    front = seg(ring, -252, 129)
    f = Frame(*front)
    L, c = f.length, f.length * 0.49
    axes = [1.9, 4.5, 7.4, c, c + 4.1, c + 6.9, L - 1.8]
    cols, y = at(axes, 1.45), [D + v for v in (4.6, 8.7, 12.7, 13.6)]
    round_ = [cols[3]]
    square = cols[:3] + cols[4:]
    for u0, u1, group, crown in ((0, c - 1.9, square, "flat"), (c - 1.9, c + 1.9, round_, "arch"), (c + 1.9, L, square, "flat")):
        facade(p, f, u0, u1, [(y[0], y[1], group, D + 5.6, D + 8.0, crown), (y[1], y[2], group, D + 9.7, D + 12.0, crown)], PINK, WHITE, WHITE)
    quad(p, f, 0, L, y[2], y[3], PINK)
    if p.lod == 0:
        # White stripes beside the windows and up the central bay.
        for v in (5.7, 6.8, 9.8, 10.9):
            for a, b in cols:
                for u in (a - 0.62, b + 0.2):
                    p.box(f, u, u + 0.42, D + v, D + v + 0.5, 0, 0.07, WHITE, "b")
        for u in (c - 1.85, c + 1.4, 0.05, L - 0.5):
            for k in range(8):
                p.box(f, u, u + 0.45, D + 5.0 + k, D + 5.5 + k, 0, 0.14, WHITE, "b")
    ledge(p, f, 0, L, y[0], 0.45, 0.3, WHITE)
    ledge(p, f, 0, L, y[1] - 0.1, 0.3, 0.18, WHITE)
    ledge(p, f, 0, L, y[3] - 0.45, 0.45, 0.5, WHITE)
    corbels(p, f, 0.1, L - 0.1, y[2] + 0.1, 0.5, 0.2, 0.45, 0.3, WHITE)
    p.box(f, c - 2.0, c + 2.0, y[3], y[3] + 1.2, -0.6, 0.2, PINK, "u", WHITE)
    corbels(p, f, c - 1.8, c + 1.8, y[3] + 0.3, 0.55, 0.25, 0.45, 0.34, WHITE)
    ledge(p, f, c - 2.15, c + 2.15, y[3] + 0.95, 0.35, 0.5, WHITE)
    street(p, f, y[0], PINK, [
        (0, 2.6, "shop", dict(fascia=RED, door=True)), (2.6, 7.9, "shop", dict(fascia=RED, sign="АПТЕКА", ink=WHITE, size=0.5)),
        (7.9, 9.0, "wall"), (9.0, 13.4, "door", dict(leaf=BROWN, width=2.1, height=3.4)), (13.4, 14.2, "wall"),
        (14.2, 18.2, "shop", dict(fascia=PINK, pier=0.7, sign="СУВЕНІРИ", ink=WHITE, size=0.28)), (18.2, L, "shop", dict(fascia=PINK, pier=0.7))])
    backs(p, ring, (front,), y[3], PINK, D + 5.6, 4.0, [(-250, 118.4), (-247, 144), (-241, 119.7)])
    slope_roof(p, ring, y[3], 3.0, 1.5, BASALT)
    chimneys(p, f, [(5, 4), (16, 5), (20, 4)], y[3] + 1.2, PINK)
    front = gate[0]
    f = Frame(*front)
    L = f.length
    axes, top = [2.5, 6.0, 8.6, 11.3, 14.6, 17.8], D + 8.7
    facade(p, f, 0, L, [(D + 4.4, top, at(axes, 1.25), D + 5.4, D + 7.5, "flat")], PINK, WHITE, WHITE)
    ledge(p, f, 0, L, D + 4.4, 0.25, 0.2, WHITE)
    ledge(p, f, 0, L, top - 0.4, 0.4, 0.4, WHITE)
    corbels(p, f, 0.1, L - 0.1, top - 0.95, 0.5, 0.2, 0.55, 0.25, WHITE)
    for u in (2.5, 11.3):
        for s in (-1.55, 1.25):
            quoins(p, f, u + s, u + s + 0.3, D + 4.7, top, WHITE, 0.5, 0.14)
        p.box(f, u - 1.7, u + 1.7, top, top + 0.35, -0.5, 0.2, WHITE, "u")
        if p.lod < 2:
            tri = [(u - 1.8, top + 0.35), (u + 1.8, top + 0.35), (u, top + 1.9)]
            p.face([f(*q, 0.25) for q in tri], PINK)
            p.face([f(*q, -0.5) for q in tri[::-1]], PINK)
            for q, s in ((tri[1], tri[2]), (tri[2], tri[0])):
                p.face([f(*q, 0.45), f(*q, -0.6), f(*s, -0.6), f(*s, 0.45)], WHITE)
                p.beam(f(*q, 0.32), f(*s, 0.32), 0.26, WHITE)
    street(p, f, D + 4.4, PINK, [
        (0, 4.6, "shop", dict(mat=BLACK, sign="POLETTO", ink=WHITE, size=0.55, door=True)),
        (4.6, 9.8, "shop", dict(fascia=PINK, sign="ПРОДУКТИ", size=0.5)), (9.8, 12.9, "shop", dict(fascia=RED, sign="ЗЛАГОДА", ink=WHITE, size=0.32, door=True)),
        (12.9, 16.3, "gap", dict(top=gate[4], mat=BROWN)), (16.3, L, "shop", dict(mat=WHITE, fascia=BLACK, sign="ШОКОЛАД", size=0.25))])
    tunnel(p, gate, PINK)
    words(p, "REDLION", f, (gate[1][0] + gate[1][1]) / 2, D + 4.55, 0.5, RED, 0.25)
    backs(p, annex, (front,), top, PINK, D + 5.4, 3.6, [(-247, 144), (-249, 161.4)], gate)
    slope_roof(p, annex, top, 2.5, 1.2, AWNING)
    # Entrance of the club from the yard, beside the passage.
    g = Frame(*gate[2])
    y = ground(*g.plan(9.4, 0.5)) + 0.28
    ledge(p, g, 0, g.length, top - 0.4, 0.4, 0.4, WHITE)
    corbels(p, g, 0.1, g.length - 0.1, top - 0.9, 0.5, 0.2, 0.5, 0.25, WHITE)
    ledge(p, g, 0, g.length, D + 4.9, 0.3, 0.25, WHITE)
    quad(p, g, gate[3][1] + 0.4, g.length, y - 1, D + 4.9, BRICK, 0.04)
    quad(p, g, 8.4, 10.4, y, y + 2.5, BLACK, 0.07)
    for u in (7.9, 10.4):
        p.box(g, u, u + 0.5, y, y + 2.8, 0, 0.3, WHITE, "bu")
    p.box(g, 7.7, 11.1, y + 2.8, y + 3.2, 0, 0.45, WHITE, "b")
    words(p, "RED LION", g, 9.4, y + 3.35, 0.5, RED, 0.3)


F29 = Frame((-253.8, 160.6), (-267.2, 229.7))
T29 = 68.4


def block_29():
    ring = tidy(plan(32036760), 0.5)
    south = Frame(*seg(ring, -251, 233))
    ring = clip(ring, F29.plan(0, -3.2), (-F29.w[0], -F29.w[1]))
    return oriented(tidy(clip(ring, south.plan(0, -3.4), (-south.w[0], -south.w[1])), 0.05))


def house_29(p):
    """Basalt podium with tall shop arches and a rounded corner, ceramic block with carved bays."""
    ring, f, T = tidy(plan(32036760), 0.5), F29, T29
    front, south = seg(ring, -260, 195), seg(ring, -251, 233)
    L = f.length
    fronts = [(front, [(2.4, 7.2, "door", "MARKS & SPENCER")] + [(7.2 + 5.25 * i, 12.45 + 5.25 * i, "arch", None) for i in range(8)]
               + [(49.2, 53.4, "door", "Arber"), (53.4, 58.2, "big", None), (58.2, 62.2, "main", None), (62.2, 67.0, "big", None)], 0, L),
              (south, [(3.6 + 5.4 * i, 9.0 + 5.4 * i, "arch", None) for i in range(5)], 0, dist(*south))]
    for e, bays, _, length in fronts:
        g = Frame(*e)
        ends = [(0, bays[0][0]), (bays[-1][1], length)]
        for u0, u1 in ends:
            quad(p, g, u0, u1, lowest(g.plan(u0), g.plan(u1)), T, BASALT)
            rocks(p, g, u0, u1, min(ground(*g.plan(u0)), ground(*g.plan(u1))), T - 1.6, BASALT, 0.85, 1.9, (0.04, 0.12))
        for u0, u1, kind, name in bays:
            y0 = max(ground(*g.plan(u0, 0.4)), ground(*g.plan(u1, 0.4))) + 0.05
            low, c = lowest(g.plan(u0), g.plan(u1)), (u0 + u1) / 2
            half = dict(door=1.35, arch=1.85, big=2.15, main=1.7)[kind]
            head = min(y0 + (3.6 if kind == "door" else 6.4), T - 1.7)
            if p.lod == 2:
                quad(p, g, u0, u1, low, T, BASALT)
                pane(p, g, c - half, c + half, y0 + 0.5, head, 0.04, 2)
                continue
            if kind == "arch":
                bow(p, g, u0, u1, low, T, c - half, c + half, y0 + 0.7, head - 0.45, 0.45, BASALT, 0.5, flat=True, panes=3)
                hood(p, g, c - half, c + half, head - 0.45, 0.45, BASALT, 0.35, 0.14, True)
            else:
                p.openings(g, u0, u1, low, T, [(c - half, c + half)], [(y0 + (0.1 if kind != "big" else 0.6), head)], BASALT, 0.5, reveal=BASALT)
            if p.lod == 0:
                if kind != "arch":
                    for l, r in ((u0, c - half - 0.35), (c + half + 0.35, u1)):
                        rocks(p, g, l, r, y0, head, BASALT, 0.95, 1.9, (0.04, 0.12))
                rocks(p, g, u0, u1, head + 0.45, T - 1.4, BASALT, 0.95, 2.6, (0.04, 0.12))
                n = 2 if kind == "door" else 3
                for k in range(1, n):
                    u = c - half + 2 * half * k / n
                    p.box(g, u - 0.05, u + 0.05, y0 + 0.1, head - 0.05, -0.5, -0.4, BLACK, "btu")
                for v in ((2.6,) if kind == "door" else (2.7, 3.4)):
                    p.box(g, c - half, c + half, y0 + v, y0 + v + 0.12, -0.5, -0.38, BLACK, "blr")
                for s in (-1, 1):
                    l, r = sorted((c + s * half, c + s * (half + 0.3)))
                    p.box(g, l, r, y0, head - (0.45 if kind == "arch" else 0), 0, 0.16, BASALT, "bu")
                if kind != "arch":
                    p.box(g, c - half - 0.3, c + half + 0.3, head, head + 0.35, 0, 0.2, BASALT, "b")
                if name:
                    p.box(g, c - 1.7, c + 1.7, head + 0.5, head + 1.35, 0.1, 0.22, BLACK, "b")
                    words(p, name, g, c, head + 0.8, 0.25, WHITE, 0.24)
                if kind in ("door", "main"):
                    p.box(g, c - half - 0.4, c + half + 0.4, y0 - 0.35, y0 + 0.08, 0, 0.7, GRANITE, "bu")
        ledge(p, g, 0, length, T - 1.5, 0.35, 0.22, BASALT)
        ledge(p, g, 0, length, T - 0.55, 0.55, 0.55, BASALT)
        balusters(p, g, 0.6, length - 0.6, T, 1.05, BASALT, -0.05, 0.6, 3.0)
    if p.lod < 2:
        y = ground(*f.plan(60, 0.5))
        p.box(f, 56.6, 63.8, y + 3.35, y + 3.6, 0, 1.7, BLACK, "b")
        if p.lod == 0:
            p.text("ROSHEN", f, 60.2, y + 3.75, 0.95, LIT, 0.12, 1.55)
    x, z = f.plan(L - 1.5, -1.5)
    pylon(p, x, z, 57, T - 0.55, 2.0, BASALT)
    # The yard side is plain: white ground floor, ceramic above. Number 27-A hides half of the north end.
    party = seg(ring, -249, 161.6)
    for e in edges(ring):
        if e in (front, south):
            continue
        g = Frame(*e)
        cols = [c for c in cells(0.3, g.length - 0.3, max(1, round(g.length / 3.1)), 1.25) if e != party or c[1] < 12.2]
        facade(p, g, 0, g.length, [(lowest(*e), 63.6, cols, 61.1, 62.9, None), (63.6, T, cols, 65.0, 67.0, None)], CERAMIC, CERAMIC, None, 0.2)
        if p.lod < 2:
            for a, b in zip([0, *(c[1] for c in cols)], [*(c[0] for c in cols), g.length]):
                quad(p, g, a, b, lowest(*e), 63.3, WHITE, 0.03)
        ledge(p, g, 0, g.length, 63.4, 0.35, 0.2, CERAMIC)
    p.cap(ring, T, BASALT)
    # Residential block set back behind the terrace.
    block, pitch = block_29(), 3.15
    top = T + 6 * pitch + 0.4
    main = max((e for e in edges(block)), key=lambda e: dist(*e))
    side = seg(block, -251, 229.5)
    for e in edges(block):
        g = Frame(*e)
        n = max(1, round(g.length / 3.3))
        cols = cells(0.5, g.length - 0.5, n, 1.4)
        shown = e in (main, side)
        rows = [(T + pitch * k, T + pitch * (k + 1) + (0.4 if k == 5 else 0), cols, T + pitch * k + 0.85, T + pitch * k + 2.6,
                 "flat" if shown else None) for k in range(6)]
        facade(p, g, 0, g.length, rows, CERAMIC, SAND, None, 0.22)
        if not shown:
            continue
        ledge(p, g, 0, g.length, T + 5 * pitch - 0.1, 0.4, 0.3, SAND)
        corbels(p, g, 0.1, g.length - 0.1, T + 5 * pitch - 0.45, 0.85, 0.3, 0.35, 0.24, SAND)
        bay = (g.length - 1) / n
        centers = [0.5 + bay * (i + 0.5) for i in range(n)]
        carved = [2, 6, 10, 14, 18] if e == main else [2]
        for i in carved:
            if i < n:
                erker(p, g, centers[i], 4.9, 0.95, 0.12, T + pitch - 0.15, 4, pitch, SAND, SAND, (0, 3, 0), True)
        for i in range(n):
            if i not in carved and all(abs(i - j) == 2 for j in carved if abs(i - j) < 3):
                for k in range(1, 6):
                    balcony(p, g, centers[i], 2.7, T + pitch * k + 0.1, SAND, SAND, 1.05)
    cornice(p, block, top - 0.2, 1.1, 0.9, SAND)
    dentils(p, block, top - 0.75, 0.8, 0.42, 0.75, SAND)
    slope_roof(p, offset(block, 0.9), top + 0.7, 5.6, 2.7, TILE)
    chimneys(p, Frame(*main), [(9, 7), (22, 8), (36, 7), (50, 8), (62, 7)], top + 3.2, CERAMIC)


def kh_lower_odd(lod):
    p = Part(f"kh_lower_odd_lod{lod}", lod, 31)
    house_27(p)
    house_27a(p)
    house_29(p)
    return p


def kh_lower_odd_collider():
    p = Part("kh_lower_odd_collider", 2)
    m = "landmark_concrete"
    hull(p, tidy(plan(114571981)), T27)
    p.prism(tower_27(), T27, T27 + 26.2, m, m)
    ring, annex = rings_27a()
    hull(p, ring, 71.0)
    hull(p, annex, 66.1, gate_27a())
    hull(p, tidy(plan(32036760), 0.5), T29)
    p.prism(block_29(), T29, T29 + 20, m, m)
    return p


# -------------------------------------------------------------- Bessarabska

MARKET = 61.8
WING, HALL_EAVE, RIDGE = MARKET + 11.7, MARKET + 16.2, MARKET + 24.4
WEST = ((-270.7, 250.8), (-284.1, 309.8))
NORTH = ((-225.1, 261.2), (-270.7, 250.8))
SOUTH = ((-284.1, 309.8), (-238.5, 320.2))
# Mapped outline of the raised hall: straight front, round end.
HALL = [(-264.5, 267.0), (-271.5, 297.8), (-236.3, 305.8), (-233.6, 306.0), (-230.9, 305.8), (-228.4, 305.1), (-226.0, 304.0),
        (-223.8, 302.6), (-221.9, 300.7), (-220.3, 298.6), (-219.1, 296.3), (-218.3, 293.8), (-217.9, 291.2), (-218.0, 288.5),
        (-218.5, 285.9), (-219.4, 283.4), (-220.8, 281.2), (-222.4, 279.1), (-224.5, 277.4), (-226.7, 276.1), (-229.3, 275.1)]


def market_curve(n):
    """The round rear of the market, south to north, in n equal chords."""
    pts = plan(152028455)
    k = min(range(len(pts)), key=lambda i: dist(pts[i], SOUTH[1]))
    m = min(range(len(pts)), key=lambda i: dist(pts[i], NORTH[0]))
    arc = [SOUTH[1], *pts[k + 1:m], NORTH[0]]
    run = [0]
    for a, b in zip(arc, arc[1:]):
        run.append(run[-1] + dist(a, b))
    out = []
    for i in range(n + 1):
        s, j = run[-1] * i / n, 0
        while j < len(arc) - 2 and run[j + 1] < s:
            j += 1
        out.append(lerp(arc[j], arc[j + 1], (s - run[j]) / max(1e-6, run[j + 1] - run[j])))
    return out


def lights(p, f, u0, u1, y0, y1, n, wall):
    """Row of upright windows between short white-capped piers."""
    cols = [(a, b) for a, b in cells(u0, u1, n, (u1 - u0) / n - 0.34)]
    p.openings(f, u0, u1, y0 - 0.45, y1 + 0.75, cols, [(y0, y1)], wall, 0.4, reveal=wall)
    if p.lod == 0:
        for u in [u0 + 0.08, *((a[1] + b[0]) / 2 for a, b in zip(cols, cols[1:])), u1 - 0.08]:
            p.box(f, u - 0.17, u + 0.17, y1 - 0.42, y1 + 0.02, -0.1, 0.1, WHITE, "b")
            p.box(f, u - 0.13, u + 0.13, y0, y1 - 0.42, 0, 0.05, wall, "btu")
        p.box(f, u0 - 0.1, u1 + 0.1, y0 - 0.2, y0, 0, 0.16, WHITE, "b")
        p.box(f, u0 - 0.1, u1 + 0.1, y1 + 0.02, y1 + 0.3, 0, 0.14, BLACK, "b")


def market_bay(p, f, u0, u1, kind, sign=None):
    """One bay of the market ring, ground to parapet. kind: pavilion, slim, shop or rear."""
    M, wall = MARKET, OCHRE
    y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
    low, c = lowest(f.plan(u0), f.plan(u1)), (u0 + u1) / 2
    if p.lod == 2:
        quad(p, f, u0, u1, low, WING, wall)
        if kind != "slim":
            w = (u1 - u0) / 2 - (1.3 if kind == "pavilion" else 0.5)
            pane(p, f, c - w, c + w, y0 + 0.4, M + 4.6, 0.04, 2)
            pane(p, f, c - w, c + w, M + 6.6, M + 9.3, 0.04, 3)
        return
    quad(p, f, u0, u1, low, y0, GRANITE)
    split = M + 5.6
    if kind == "pavilion":
        a, b = u0 + 1.35, u1 - 1.35
        bow(p, f, u0, u1, y0, split, a, b, y0 + 0.35, M + 3.7, 1.0, wall, 0.45, flat=True, panes=4)
        hood(p, f, a, b, M + 3.7, 1.0, wall, 0.45, 0.14, True)
        if p.lod == 0:
            for u in (a - 0.55, b - 0.1):
                p.box(f, u, u + 0.65, M + 3.2, M + 3.95, 0, 0.18, WHITE, "b")
            for k in range(1, 4):
                u = a + (b - a) * k / 4
                p.box(f, u - 0.06, u + 0.06, y0 + 0.35, M + 4.35, -0.45, -0.33, BLACK, "btu")
            p.box(f, a, b, M + 2.9, M + 3.75, -0.45, -0.28, BLACK, "b")
        if sign:
            words(p, sign, f, c, M + 3.1, 0.5, WHITE, -0.24)
        lights(p, f, a + 0.1, b - 0.1, M + 6.6, M + 9.2, 4, wall)
        for l, r in ((u0, a + 0.1), (b - 0.1, u1)):
            quad(p, f, l, r, split, WING, wall)
        quad(p, f, a + 0.1, b - 0.1, split, M + 6.15, wall)
        quad(p, f, a + 0.1, b - 0.1, M + 9.95, WING, wall)
    elif kind == "slim":
        quad(p, f, u0, u1, y0, split, wall)
        p.openings(f, u0, u1, split, WING, [(c - 0.65, c + 0.65)], [(M + 6.6, M + 9.2)], wall, 0.35, reveal=wall)
        if p.lod == 0:
            for r, m, w in ((0.85, WHITE, 0.05), (0.62, GLASS_PANE, 0.09)):
                p.face([f(c + r * math.cos(t), M + 3.4 + r * math.sin(t), w) for t in (math.pi * k / 8 for k in range(16))], m)
            for v in (6.4, 8.9):
                for u in (c - 0.95, c + 0.6):
                    p.box(f, u, u + 0.35, M + v, M + v + 0.45, 0, 0.1, WHITE, "b")
    else:
        a, b = u0 + 0.42, u1 - 0.42
        shopfront(p, f, u0, u1, y0, M + 4.6, wall, fascia=None, pier=0.42, depth=0.6, door=round(u0) % 3 == 0)
        quad(p, f, u0, u1, M + 4.6, split, wall)
        if p.lod == 0:
            p.box(f, a, b, M + 3.35, M + 4.2, -0.6, -0.1, BLACK, "b")
            for u in (u0 + 0.21, u1 - 0.21):
                p.box(f, u - 0.21, u + 0.21, M + 3.3, M + 3.85, 0, 0.14, WHITE, "b")
        if sign:
            words(p, sign, f, c, M + 3.58, 0.42, WHITE, -0.05)
        if kind == "shop":
            lights(p, f, u0 + 0.2, u1 - 0.2, M + 6.6, M + 9.2, 3, wall)
            for l, r in ((u0, u0 + 0.2), (u1 - 0.2, u1)):
                quad(p, f, l, r, split, WING, wall)
            quad(p, f, u0 + 0.2, u1 - 0.2, split, M + 6.15, wall)
            quad(p, f, u0 + 0.2, u1 - 0.2, M + 9.95, WING, wall)
        else:
            cols = cells(u0, u1, 2, 1.15)
            p.openings(f, u0, u1, split, WING, cols, [(M + 6.7, M + 9.0)], wall, 0.35, reveal=wall, sill=WHITE)
            if p.lod == 0:
                for l, r in cols:
                    for u in (l - 0.3, r):
                        p.box(f, u, u + 0.3, M + 8.55, M + 9.0, 0, 0.09, WHITE, "b")


def market_crown(p, f, u0, u1, posts=2.0):
    """Corbel table, cornice and the notched parapet with white caps."""
    ledge(p, f, u0, u1, MARKET + 5.3, 0.25, 0.16, WHITE)
    corbels(p, f, u0 + 0.1, u1 - 0.1, MARKET + 10.15, 0.62, 0.3, 0.75, 0.24, OCHRE)
    p.box(f, u0, u1, MARKET + 10.9, WING, 0, 0.28, OCHRE, "b" if p.lod < 2 else "blr")
    p.box(f, u0, u1, WING, WING + 0.22, -0.4, 0.42, WHITE, "" if p.lod < 2 else "blr")
    if p.lod == 0:
        for u, _ in cells(u0, u1, max(1, round((u1 - u0) / posts)), 0.5):
            p.box(f, u, u + 0.5, WING + 0.22, WING + 0.85, -0.35, 0.3, OCHRE, "u", WHITE)


def market_portal(p, f, u0, u1, tent, name=None):
    """Tall entrance bay: round arch, bull's head keystone, three windows, lantern between white reliefs."""
    M = MARKET
    y0 = max(ground(*f.plan(u0, 0.4)), ground(*f.plan(u1, 0.4))) + 0.05
    low, top, w = lowest(f.plan(u0), f.plan(u1)), M + (14.0 if tent else 13.2), 0.45
    g = Frame(f.plan(u0, w), f.plan(u1, w))
    L, m = g.length, g.length / 2
    for u, s in ((0, -1), (L, 1)):
        p.box(g, min(u, u - s * 0.02), max(u, u - s * 0.02), low, top, -w - (6 if tent else 0.6), 0, OCHRE, "bftu" + ("r" if s < 0 else "l"))
    r, spring = 2.6, M + 2.5
    if p.lod == 2:
        quad(p, g, 0, L, low, top, OCHRE)
        pane(p, g, m - r, m + r, y0, spring + 1.8, 0.04, 2, BLACK)
        pane(p, g, m - 2.4, m + 2.4, M + 7.0, M + 9.5, 0.04, 3)
    else:
        bow(p, g, 0, L, low, M + 6.4, m - r, m + r, y0, spring, r, OCHRE, 1.1, BLACK, panes=2)
        hood(p, g, m - r, m + r, spring, r, OCHRE, 0.5, 0.16, n=12)
        p.openings(g, 0, L, M + 6.4, top, [(m - 2.4, m - 1.0), (m - 0.7, m + 0.7), (m + 1.0, m + 2.4)], [(M + 6.9, M + 9.5)], OCHRE, 0.4, reveal=OCHRE)
        for s in (-1, 1):
            l, q = sorted((m + s * 0.75, m + s * 2.9))
            p.box(g, l, q, M + 10.9, M + 12.6, 0, 0.16, WHITE, "b")
        x, z = g.plan(m, 0.35)
        p.lathe(x, z, [(0.05, M + 10.3), (0.5, M + 10.9), (0.6, M + 11.1), (0.55, M + 12.1), (0.75, M + 12.2), (0.3, M + 12.7), (0, M + 13.0)], 8 if p.lod == 0 else 4, BLACK)
        p.box(g, m - 1.15, m + 1.15, M + 6.35, M + 6.6, 0, 1.0, WHITE, "b")
    if p.lod == 0:
        balcony(p, g, m, 2.1, M + 6.75, BLACK, WHITE, 0.95)
        # Reliefs: a few raised scrolls; keystone with horns.
        for s in (-1, 1):
            for k, (u, v, q) in enumerate(((1.1, 11.5, 0.3), (1.6, 12.0, 0.26), (2.1, 11.4, 0.36), (2.6, 12.0, 0.24))):
                p.lathe(*g.plan(m + s * u, 0.16), [(0.0, M + v - q), (q * 0.8, M + v - q * 0.5), (q, M + v), (q * 0.8, M + v + q * 0.5), (0, M + v + q)], 6, WHITE)
            p.beam(g(m + s * 0.2, M + 5.55, 0.5), g(m + s * 0.8, M + 5.95, 0.45), 0.16, WHITE)
        p.lathe(*g.plan(m, 0.3), [(0.12, M + 4.75), (0.26, M + 5.1), (0.42, M + 5.5), (0.3, M + 5.8), (0, M + 5.95)], 8, WHITE)
        for s in (-1, 1):
            l, q = sorted((m + s * r, m + s * (r + 0.75)))
            p.box(g, l, q, spring - 0.75, spring, 0, 0.18, WHITE, "b")
        for v in (6.75, 9.05):
            for u in (m - 2.75, m + 2.4):
                p.box(g, u, u + 0.35, M + v, M + v + 0.45, 0, 0.12, WHITE, "b")
        for k in range(7):
            u = m - r + 2 * r * (k + 0.5) / 7
            h = spring + math.sqrt(max(0.1, r * r - (u - m) ** 2)) - 0.1
            p.box(g, u - 0.05, u + 0.05, y0, h, -1.05, -0.95, STEEL, "btu")
        for v in (0.9, 2.6, 3.3):
            p.box(g, m - r, m + r, y0 + v, y0 + v + 0.14, -1.05, -0.93, STEEL, "blr")
        if name:
            p.box(g, m - 2.3, m + 2.3, spring + 0.35, spring + 0.5, -0.8, -0.7, BLACK, "b")
            words(p, "БЕССАРАБСЬКИЙ", g, m, spring + 0.6, 0.5, BLUE, -0.65)
            words(p, "РИНОК", g, m, spring - 0.15, 0.5, BLUE, -0.65)
    ledge(p, g, 0, L, top - 0.3, 0.3, 0.3, WHITE)
    if tent:
        ring = oriented([g.plan(-0.5, 0.5), g.plan(L + 0.5, 0.5), g.plan(L + 0.5, -6.6), g.plan(-0.5, -6.6)])
        apex = g(m, top + 3.0, -3.0)
        p.wall(g.plan(L, -6), g.plan(0, -6), WING, top, OCHRE)
        for a, b in edges(ring):
            p.face([(a[0], top, a[1]), (b[0], top, b[1]), apex], METAL)
        p.cap(ring, top, METAL, up=False)
    else:
        p.box(g, 0, L, top, top + 0.25, -1.1, 0.1, WHITE, "u")
        p.wall(g.plan(L, -1.05), g.plan(0, -1.05), WING, top, OCHRE)


def market_tower(p, f, c, half=2.25, depth=4.2):
    """Square brick turret with three slits, corbels and corner merlons."""
    top = MARKET + 16.6
    ring = oriented([f.plan(c - half, 0.15), f.plan(c + half, 0.15), f.plan(c + half, 0.15 - depth), f.plan(c - half, 0.15 - depth)])
    for a, b in edges(ring):
        g = Frame(a, b)
        p.openings(g, 0, g.length, WING - 1, top, cells(0.6, g.length - 0.6, 3, 0.62), [(MARKET + 13.0, MARKET + 14.7)], OCHRE, 0.25, reveal=OCHRE)
        corbels(p, g, 0.1, g.length - 0.1, top - 1.2, 0.5, 0.24, 0.65, 0.2, OCHRE)
        ledge(p, g, -0.15, g.length + 0.15, top - 0.5, 0.5, 0.25, OCHRE)
        if p.lod < 2:
            p.box(g, 0, 0.9, top, top + 0.8, -0.9, 0.05, OCHRE, "u", WHITE)
            p.box(g, g.length / 2 - 0.4, g.length / 2 + 0.4, top, top + 0.55, -0.5, 0.05, OCHRE, "u", WHITE)
    p.cap(ring, top, METAL)
    if p.lod == 0:
        x, z = f.plan(c, -2)
        p.beam((x, top, z), (x, top + 5.5, z), 0.09, METAL)


GABLE = [(-15.8, 3.2), (-13.6, 3.4), (-13.6, 4.3), (-5.6, 10.6), (-4.7, 10.7), (-4.7, 11.7), (-2.7, 12.6), (-2.3, 13.6), (0, 14.3)]


def market_gable(p):
    """Free-standing hall front: great arched window under a stepped gable with the 1912 lettering."""
    f = Frame(HALL[0], HALL[1])
    c, base = f.length / 2, MARKET + 11.2
    line = GABLE + [(-u, v) for u, v in GABLE[-2::-1]]
    def crown(u, side):
        for (a, h), (b, k) in zip(line, line[1:]):
            if (a <= u < b) if side > 0 else (a < u <= b):
                return h + (k - h) * (u - a) / (b - a)
        return line[-1][1]
    r, spring, back = 6.3, 3.2, -0.9
    n = [28, 14, 8][p.lod]
    arc = lambda u: spring + math.sqrt(max(0.0, r * r - u * u)) if abs(u) < r - 1e-6 else spring
    cuts = sorted({u for u, _ in line} | {-r * math.cos(math.pi * i / n) for i in range(n + 1)})
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 1e-4:
            continue
        inside = a > -r - 1e-6 and b < r + 1e-6
        lo_a, lo_b = (arc(a), arc(b)) if inside else (0, 0)
        ha, hb = crown(a, 1), crown(b, -1)
        for w, flip in ((0, 0), (back, 1)):
            face = [f(c + a, base + lo_a, w), f(c + b, base + lo_b, w), f(c + b, base + hb, w), f(c + a, base + ha, w)]
            p.face(face[::-1] if flip else face, OCHRE)
        if inside:
            p.face([f(c + b, base + lo_b, 0), f(c + a, base + lo_a, 0), f(c + a, base + lo_a, back), f(c + b, base + lo_b, back)], WHITE)
            p.wall(f.plan(c + a, 0), f.plan(c + b, 0), base, base + spring, OCHRE)
            p.wall(f.plan(c + b, back), f.plan(c + a, back), base, base + spring, OCHRE)
    p.face([f(c - r, base + spring, 0), f(c + r, base + spring, 0), f(c + r, base + spring, back), f(c - r, base + spring, back)], WHITE)
    k = 16 if p.lod == 0 else 8
    p.face([f(c + r * math.cos(math.pi * i / k), base + spring + r * math.sin(math.pi * i / k), -0.5) for i in range(k + 1)], GLASS_PANE, GLASS,
           [(5 + 5 * math.cos(math.pi * i / k), 4 * math.sin(math.pi * i / k)) for i in range(k + 1)], 4)
    p.face([f(c - r * math.cos(math.pi * i / k), base + spring + r * math.sin(math.pi * i / k), back + 0.1) for i in range(k + 1)], GLASS_PANE)
    # White coping along the gable line.
    for (a, h), (b, q) in zip(line, line[1:]):
        p.face([f(c + a, base + h, 0.25), f(c + b, base + q, 0.25), f(c + b, base + q, back - 0.1), f(c + a, base + h, back - 0.1)], WHITE)
        if p.lod < 2 and b - a > 0.05:
            p.face([f(c + a, base + h - 0.35, 0.25), f(c + b, base + q - 0.35, 0.25), f(c + b, base + q, 0.25), f(c + a, base + h, 0.25)], WHITE)
            p.face([f(c + a, base + h - 0.35, 0), f(c + b, base + q - 0.35, 0), f(c + b, base + q - 0.35, 0.25), f(c + a, base + h - 0.35, 0.25)], WHITE)
    hood(p, f, c - r, c + r, base + spring, r, WHITE, 0.42, 0.2, n=24)
    hood(p, f, c - r - 1.85, c + r + 1.85, base + spring, r + 1.85, OCHRE, 0.3, 0.22, n=24)
    if p.lod == 1:
        for v in (r + 0.2,):
            for i in range(12):
                t0, t1 = math.pi * i / 12, math.pi * (i + 1) / 12
                p.face([f(c + q * math.cos(t), base + spring + q * math.sin(t), 0.12) for q, t in ((v, t1), (v, t0), (v + 0.4, t0), (v + 0.4, t1))][::-1], WHITE)
    if p.lod < 2:
        for i in range(1, 12):
            u = -r + 2 * r * i / 12
            p.box(f, c + u - 0.05, c + u + 0.05, base + spring, base + arc(u), -0.5, -0.4, BLACK, "btu")
        for v in (1.5, 3.1):
            q = math.sqrt(r * r - v * v)
            p.box(f, c - q, c + q, base + spring + v, base + spring + v + 0.12, -0.5, -0.38, BLACK, "blr")
        for u in (15.0, 4.4, 2.4):
            for s in (-1, 1):
                h = crown(s * u, 1)
                p.box(f, c + s * u - 0.4, c + s * u + 0.4, base + h - 0.3, base + h + 1.0, -0.8, 0.35, WHITE, "u")
        title = "БЕССАРАБСКІЙ РЫНОКЪ"
        for i, ch in enumerate(title):
            t = math.radians(62 - 124 * i / (len(title) - 1))
            if ch == " " or p.lod:
                continue
            def on_arc(u, y, w, t=t):
                q = r + 0.62 + y
                return f(c - q * math.sin(t) + u * math.cos(t), base + spring + q * math.cos(t) + u * math.sin(t), w)
            p.text(ch, on_arc, 0, 0, 0.98, WHITE, 0.12, 0.12)
    else:
        for i in range(8):
            t0, t1 = math.radians(25 + 130 * i / 8), math.radians(25 + 130 * (i + 1) / 8)
            p.face([f(c + q * math.cos(t), base + spring + q * math.sin(t), 0.1) for q, t in ((r + 0.7, t0), (r + 1.5, t0), (r + 1.5, t1), (r + 0.7, t1))], WHITE)
    if p.lod == 0:
        # Blind brick arcade climbing the slopes.
        for i in range(8):
            for s in (-1, 1):
                u = 6.4 + 0.92 * i
                h = crown(s * u, 1) - 0.6
                if u > r + 2.4 or h > spring + 5.6:
                    p.box(f, c + s * u - 0.16, c + s * u + 0.16, base + h - 1.7, base + h, 0, 0.16, OCHRE, "b")
        for s in (-1, 1):
            for k in range(3):
                t = math.radians(18 - 7 * k)
                q = r + 1.0 + 0.25 * k
                p.lathe(*f.plan(c + s * q * math.cos(t), 0.1), [(0, base + spring + q * math.sin(t) - 0.4), (0.38, base + spring + q * math.sin(t)),
                                                                (0, base + spring + q * math.sin(t) + 0.5)], 6, WHITE)
    x, z = f.plan(c, -0.45)
    p.beam((x, base + 14.2, z), (x, base + 19.0, z), 0.1, METAL)
    flag(p, x, z, base + 17.2, 1.5, f)


def market_hall(p):
    """Raised hall behind the gable: dark clerestory, zinc skirt, glazed ridge ending in a cone."""
    f = Frame(HALL[0], HALL[1])
    c = f.length / 2
    ring = HALL if p.lod < 2 else HALL[:3] + HALL[4:-1:3] + HALL[-1:]
    ends = edges(ring)[1:]
    depth = 26.0
    def rise(q, t, y):
        # Towards the ridge, which stops above the centre of the round end.
        dx, dz = q[0] - f.p[0], q[1] - f.p[1]
        d = min(max(-(dx * f.w[0] + dz * f.w[1]), 0.5), depth)
        x, z = lerp(q, f.plan(c, -d), t)
        return (x, y, z)
    levels = [(0.0, WING - 0.6, OCHRE), (0.0, MARKET + 13.2, STEEL), (0.0, HALL_EAVE, METAL), (0.42, MARKET + 19.2, METAL),
              (0.42, MARKET + 20.4, GLASS_PANE), (1.0, RIDGE, None)]
    for (t0, y0, mat), (t1, y1, _) in zip(levels, levels[1:]):
        for i, (a, b) in enumerate(ends):
            style = dict(style=GLASS, floors=2, uv=[(i * 3, 0), (i * 3 + 3, 0), (i * 3 + 3, 2), (i * 3, 2)]) if mat in (STEEL, GLASS_PANE) else {}
            pts = [rise(a, t0, y0), rise(b, t0, y0), rise(b, t1, y1), rise(a, t1, y1)]
            if dist((pts[2][0], pts[2][2]), (pts[3][0], pts[3][2])) < 1e-3:
                pts, style = pts[:3], {}
            p.face(pts, mat, **style)
    if p.lod < 2:
        for a, b in ends:
            g = Frame(a, b)
            p.box(g, 0, g.length, HALL_EAVE - 0.1, HALL_EAVE + 0.15, -0.3, 0.5, METAL)


def besarabsky_market(p):
    f, n, s = Frame(*WEST), Frame(*NORTH), Frame(*SOUTH)
    L = f.length
    half = [(0, 9.4, "pavilion"), (9.4, 13.2, "slim"), (13.2, 17.3, "shop"), (17.3, 21.4, "shop"), (21.4, 25.5, "shop")]
    names = {0: "ЄВРАЗІЯ", 2: "NOVUS", 4: "NOVUS", 10: "НЕГОРЧИТЬ", 7: "JAMÓN", 6: "NOVUS"}
    bays = half + [(L - b, L - a, k) for a, b, k in half[::-1]]
    for i, (a, b, k) in enumerate(bays):
        market_bay(p, f, a, b, k, names.get(i if i < 5 else i + 1))
    market_crown(p, f, 0, 25.5)
    market_crown(p, f, L - 25.5, L)
    market_portal(p, f, 25.5, L - 25.5, False)
    for g, layout in ((n, [(8.4 + 4.03 * i, 12.43 + 4.03 * i, "rear") for i in range(6)] + [(32.58, 37.1, "slim"), (37.1, 46.8, "pavilion")]),
                      (s, [(0, 9.7, "pavilion"), (9.7, 14.2, "slim")] + [(14.2 + 4.2 * i, 18.4 + 4.2 * i, "rear") for i in range(5)])):
        G = g.length
        layout = [(a, G if abs(b - 46.8) < 0.2 else b, k) for a, b, k in layout]
        for i, (a, b, k) in enumerate(layout):
            market_bay(p, g, a, b, k, [None, "М'ЯСО", None, "КВІТИ", None, "КАВА", None, "ЄВРАЗІЯ"][i])
        market_crown(p, g, layout[0][0], layout[-1][1])
        market_portal(p, g, *((0, 8.4) if g is n else (35.2, G - 3.2)), True, True)
    market_bay(p, s, s.length - 3.2, s.length, "slim")
    market_crown(p, s, s.length - 3.2, s.length)
    market_tower(p, n, 34.85)
    market_tower(p, s, 11.95)
    curve = market_curve(18 if p.lod < 2 else 9)
    for i, (a, b) in enumerate(edges(curve, False)):
        g = Frame(a, b)
        market_bay(p, g, 0, g.length, "rear", [None, "СИР", None, "РИБА", "ФРУКТИ", None][i % 6])
        market_crown(p, g, 0, g.length)
    ring = [WEST[0], WEST[1], *curve]
    p.cap(ring, WING, METAL)
    if p.lod < 2:
        for g, u in ((f, 4.7), (f, L - 4.7)):
            p.box(g, u - 1.9, u + 1.9, WING, WING + 1.5, -0.6, 0.3, OCHRE, "u", WHITE)
            p.box(g, u - 1.3, u + 1.3, WING - 0.2, WING + 1.1, 0.3, 0.42, WHITE, "b")
            for q in (0.45, 2 * u - 0.45 if u < 10 else 2 * u - L + 0.45 - 0.0, L - 0.45):
                if abs(q - u) < 5:
                    p.box(g, q - 0.45, q + 0.45, WING, WING + 1.3, -0.6, 0.4, WHITE, "u")
    market_hall(p)
    market_gable(p)


# Arena City: rebuilt brick hotels round the outside, glass and stone within.
ARENA_Y = 62.0
ARENA_LINE = [(-205.2, 391.8), (-210.6, 358.0), (-267.9, 342.4), (-326.6, 328.1), (-341.5, 398.8)]


def on_wall(q, a, b, tol=0.8):
    f = Frame(a, b)
    u, w = ((q[0] - a[0]) * n[0] + (q[1] - a[1]) * n[1] for n in (f.u, f.w))
    return abs(w) < tol and -tol < u < f.length + tol


def arena_ring():
    a, b = plan(9462952), plan(9462953)
    return tidy(a[:19] + b[:19] + a[22:], 0.7)


def gate_arena():
    ring = arena_ring()
    rear = seg(ring, -280.3, 375)
    v = Frame(*rear)
    v = (-280.3 - v.p[0]) * v.u[0] + (375 - v.p[1]) * v.u[1]
    return seg(ring, -297, 335.3), (0.9, 5.5), rear, (v - 2.3, v + 2.3), 66.6


def slate_dome(p, x, z, direction, h, y):
    stack(p, x, z, direction, [(h, y + 0.2), (h * 0.95, y + 2.2), (h * 0.75, y + 3.6), (h * 0.42, y + 4.5), (h * 0.42, y + 5.0),
                               (h * 0.5, y + 5.1), (h * 0.5, y + 5.3)] if p.lod < 2 else
          [(h, y), (h * 0.7, y + 3.6), (h * 0.4, y + 5.2)], STEEL)
    if p.lod < 2:
        p.lathe(x, z, [(0.5, y + 5.3), (0.12, y + 6.0), (0.3, y + 6.5), (0.06, y + 7.0), (0.03, y + 9.0), (0, y + 9.1)],
                6 if p.lod == 0 else 4, STEEL)


def pavilion(p, f, c, half, door=None, spire=True):
    """Projecting bay: paired windows, balconies, arched attic storey, slate dome."""
    D, w = ARENA_Y, 0.55
    g = Frame(f.plan(c - half, w), f.plan(c + half, w))
    L, m = g.length, half
    y0 = max(ground(*g.plan(0, 0.3)), ground(*g.plan(L, 0.3))) + 0.05
    y = [D + v for v in (5.0, 9.2, 13.4, 17.6)]
    low = lowest(g.plan(0), g.plan(L))
    for u, side in ((0, "bftur"), (L, "bftul")):
        p.box(g, u, u, low if not door else D + 4.6, y[3], -w - 3.2, 0, ARENA, side)
    cols = at([m - 1.0, m + 1.0], 1.35)
    if door:
        quad(p, g, 0, L, door, y[0], ARENA)
        for a, b in ((0, m - 2.3), (m + 2.3, L)):
            quad(p, g, a, b, low, door, ARENA)
        for a, b, side in ((0, m - 2.3, "bftul"), (m + 2.3, L, "bftur")):
            p.box(g, a, b, low, door, -w, 0, ARENA, "bftu")
        p.face([g(m - 2.3, door, -w), g(m + 2.3, door, -w), g(m + 2.3, door, 0), g(m - 2.3, door, 0)], ARENA)
    elif p.lod == 2:
        quad(p, g, 0, L, low, y[0], ARENA)
        pane(p, g, m - 1.7, m + 1.7, y0 + 0.2, D + 4.2)
    else:
        bow(p, g, 0, L, low, y[0], m - 1.7, m + 1.7, y0, D + 2.9, 1.3, ARENA, 0.5, panes=3)
        hood(p, g, m - 1.7, m + 1.7, D + 2.9, 1.3, WHITE, 0.3, 0.16)
    facade(p, g, 0, L, [(y[0], y[1], cols, D + 5.7, D + 8.4, "ledge"), (y[1], y[2], cols, D + 9.9, D + 12.5, "arch"),
                        (y[2], y[3], cols, D + 14.3, D + 16.7, "arch")], ARENA, WHITE)
    for v in y[:3]:
        ledge(p, g, 0, L, v - 0.2, 0.45, 0.32, WHITE)
    ledge(p, g, 0, L, y[3] - 0.3, 0.6, 0.6, WHITE)
    for u in (0.32, L - 0.32):
        quoins(p, g, u - 0.3, u + 0.3, y0 if not door else D + 5, y[2], ARENA, 0.6, 0.14)
        if p.lod < 2:
            p.box(g, u - 0.36, u + 0.36, y[2] - 0.9, y[2], 0, 0.42, WHITE, "b")
    balcony(p, g, m, L - 1.4, y[0] + 0.5, BLACK, WHITE, 1.0)
    balcony(p, g, m, L - 1.4, y[1] + 0.5, BLACK, WHITE, 0.9)
    # Small gabled lucarne, then the four-sided dome and its finial.
    p.box(g, m - 1.5, m + 1.5, y[3], y[3] + 1.6, -1.2, 0.1, ARENA, "u")
    if p.lod < 2:
        tri = [(m - 1.8, y[3] + 1.6), (m + 1.8, y[3] + 1.6), (m, y[3] + 2.7)]
        p.face([g(*q, 0.3) for q in tri], WHITE)
        for q, s in ((tri[1], tri[2]), (tri[2], tri[0])):
            p.face([g(*q, 0.3), g(*q, -2), g(*s, -2), g(*s, 0.3)], STEEL)
    x, z = g.plan(m, -2.3)
    h = min(half, 2.9)
    if spire:
        slate_dome(p, x, z, g.u, h, y[3])


def arena_wing(p, f, u0, u1, shops):
    """Three-storey stretch between pavilions with a balustrade and round-headed dormers."""
    D = ARENA_Y
    n = max(2, round((u1 - u0) / 3.1))
    y = [D + v for v in (5.0, 9.2, 13.4, 13.9)]
    bay = (u1 - u0) / n
    cols = cells(u0, u1, n, 1.5)
    facade(p, f, u0, u1, [(y[0], y[1], cols, D + 5.8, D + 8.3, "ledge"), (y[1], y[2], cols, D + 9.9, D + 12.3, "ledge")], ARENA, WHITE, WHITE)
    m = max(1, round(n / 2))
    for i in range(m):
        a, b = u0 + (u1 - u0) * i / m, u0 + (u1 - u0) * (i + 1) / m
        c, half = (a + b) / 2, (b - a) / 2 - 0.75
        y0 = max(ground(*f.plan(a, 0.4)), ground(*f.plan(b, 0.4))) + 0.05
        low = lowest(f.plan(a), f.plan(b))
        if p.lod == 2:
            quad(p, f, a, b, low, y[0], ARENA)
            pane(p, f, c - half, c + half, y0 + 0.4, D + 4.0, 0.04, 2)
            continue
        quad(p, f, a, b, low, y0, GRANITE)
        bow(p, f, a, b, y0, y[0], c - half, c + half, y0 + 0.1, D + 2.8, 1.25, ARENA, 0.45, panes=max(2, round(half)))
        hood(p, f, c - half, c + half, D + 2.8, 1.25, WHITE, 0.22, 0.12)
        if p.lod == 0:
            for q in range(1, max(2, round(half * 1.2))):
                u = c - half + 2 * half * q / max(2, round(half * 1.2))
                p.box(f, u - 0.05, u + 0.05, y0 + 0.1, D + 3.6, -0.45, -0.36, BLACK, "btu")
            p.box(f, c - half, c + half, D + 2.6, D + 2.85, -0.45, -0.3, BLACK, "blr")
            name = shops.pop(0) if shops else None
            if name:
                p.box(f, c - half + 0.1, c + half - 0.1, D + 4.15, D + 4.85, 0.1, 0.24, RED if name in ("BROCARD",) else BLACK, "b")
                words(p, name, f, c, D + 4.35, 0.36, WHITE, 0.26)
    ledge(p, f, u0, u1, y[0] - 0.15, 0.35, 0.28, WHITE)
    ledge(p, f, u0, u1, y[1] - 0.1, 0.35, 0.24, WHITE)
    ledge(p, f, u0, u1, y[2] - 0.35, 0.85, 0.65, WHITE)
    corbels(p, f, u0, u1, y[2] - 0.85, 0.85, 0.3, 0.5, 0.42, WHITE)
    balusters(p, f, u0, u1, y[3], 0.95, WHITE, 0.35, 0.66, bay)
    for i in range(1, n):
        quoins(p, f, u0 + bay * i - 0.22, u0 + bay * i + 0.22, y[0] + 0.3, y[2] - 0.9, ARENA, 0.75, 0.07)
    for a, b in cols:
        c = (a + b) / 2
        if p.lod == 2:
            pane(p, f, a, b, y[3] + 0.7, y[3] + 2.9, -1.2)
            continue
        p.box(f, c - 1.05, c + 1.05, y[3], y[3] + 2.9, -3.0, -0.75, WHITE, "ub")
        pane(p, f, a + 0.1, b - 0.1, y[3] + 0.8, y[3] + 2.8, -0.72)
        arc = [(c - 1.2 * math.cos(math.pi * k / 6), y[3] + 2.9 + 0.75 * math.sin(math.pi * k / 6)) for k in range(7)]
        p.face([f(*q, -0.6) for q in arc[::-1]], WHITE)
        for q, s in zip(arc, arc[1:]):
            p.face([f(*q, -0.6), f(*s, -0.6), f(*s, -3.4), f(*q, -3.4)], STEEL)


def arena_tower(p):
    """Office tower with stone corner piers, sign box and lattice mast."""
    x, z = -246.0, 389.0
    f = Frame((-210.6, 358.0), (-267.9, 342.4))
    D = ARENA_Y
    sq = lambda h: square_ring(x, z, h, f.u)
    p.prism(sq(8.0), D + 14, D + 27, SAND)
    for a, b in edges(sq(8.02)):
        quad(p, Frame(a, b), 1.4, 14.6, D + 19, D + 25.5, GLAZE, style=GLASS, floors=2, uv=[(0, 0), (8, 0), (8, 2), (0, 2)])
    p.prism(sq(8.9), D + 27, D + 27.6, STEEL, STEEL, STEEL)
    p.prism(sq(5.5), D + 27.6, D + 40, GLAZE, style=GLASS, width=1.6, floors=4)
    for a, b in edges(sq(5.8)):
        g = Frame(a, b)
        for u0, u1 in ((0, 2.2), (g.length - 2.2, g.length)):
            p.box(g, u0, u1, D + 27.6, D + 40, -0.4, 0, SAND, "btu")
    p.prism(sq(6.6), D + 40, D + 41, STEEL, STEEL, STEEL)
    p.prism(sq(4.8), D + 41, D + 46.5, BLACK)
    for a, b in edges(sq(5.1)):
        g = Frame(a, b)
        p.box(g, 0.6, g.length - 0.6, D + 41.4, D + 46.0, -0.2, 0.1, RED, "b")
        if p.lod < 2:
            words(p, "ARENA", g, g.length / 2, D + 42.6, 1.5, WHITE, 0.14)
    p.prism(sq(6.0), D + 46.5, D + 47.3, STEEL, STEEL, STEEL)
    top = (x, D + 60, z)
    legs = [(a[0], D + 47.3, a[1]) for a in sq(2.6)]
    for q in legs:
        p.beam(q, top, 0.22 if p.lod < 2 else 0.5, METAL, 4 if p.lod == 0 else 3)
    if p.lod == 0:
        for t in (0.25, 0.5, 0.75):
            ring = [lerp(q, top, t) for q in legs]
            for a, b in zip(ring, ring[1:] + ring[:1]):
                p.beam(a, b, 0.12, METAL, 3)
    p.beam((x, D + 59, z), (x, D + 65, z), 0.12, METAL, 3)


def arena_city(p):
    ring, gate, D = arena_ring(), gate_arena(), ARENA_Y
    line = ARENA_LINE
    shops = ["ЛІНЛАЙН", "МУЗ", None, "TELEGRAPHE", "BROCARD", None, "ARENA CITY", None, "BROCARD", "TELEGRAPHE", None, "MAX MARA", None, "BROCARD"]
    # Pavilion centres along each front; the first and last sit on the corners.
    spots = [[4.4, 29.8], [3.4, 20.5, 40.0, 56.0], [3.2, 22.0, 40.6, 57.0], [3.4, 22.5, 41.5, 60.0]]
    for i, ((a, b), row) in enumerate(zip(zip(line, line[1:]), spots)):
        f = Frame(a, b)
        half = [3.4, 3.4, 3.2, 3.4][i]
        for c in row:
            corner = (i, c) in ((0, 29.8), (1, 3.4), (2, 57.0), (3, 3.4))
            pavilion(p, f, c, half, gate[4] if i == 2 and c == 3.2 else None, not corner)
        stops = [0.0] + [v for c in row for v in (c - half, c + half)] + [f.length]
        for u0, u1 in zip(stops[::2], stops[1::2]):
            if u1 - u0 > 2.5:
                arena_wing(p, f, u0, u1, shops)
            elif u1 - u0 > 0.02:
                quad(p, f, u0, u1, lowest(f.plan(u0), f.plan(u1)), D + 14, ARENA)
    # One larger dome crowns each street corner.
    for k in (1, 3):
        f = Frame(line[k], line[k + 1])
        x, z = f.plan(3.0, -2.7)
        p.cap(square_ring(x, z, 3.5, f.u), D + 17.9, STEEL)
        slate_dome(p, x, z, f.u, 3.3, D + 18.4)
    # Mansard, green glass gallery above it, flat roof towards the round court.
    p.sweep(line, D + 13.9, [(-0.1, 0), (-1.2, 0.05), (-3.6, 5.2)], STEEL, False)
    inner = offset(line, -3.6, False)
    for i, (a, b) in enumerate(edges(inner, False)):
        q = offset(line, -6.6, False)
        n = round(dist(a, b) / 1.5)
        p.face([(a[0], D + 19.1, a[1]), (b[0], D + 19.1, b[1]), (q[i + 1][0], D + 21, q[i + 1][1]), (q[i][0], D + 21, q[i][1])], GLAZE, GLASS,
               [(0, 0), (n, 0), (n, 1), (0, 1)])
    roof = offset(line, -6.6, False)
    keep = [q for q in ring if min(dist(q, r) for r in line) > 3]
    k = next(i for i, q in enumerate(ring) if dist(q, line[-1]) < 0.3)
    order = ring[k + 1:] + ring[:k]
    p.cap(oriented([q for q in order if q in keep] + roof), D + 21, METAL)
    for e in edges(ring):
        if all(any(on_wall(q, a, b) for a, b in edges(line, False)) for q in e):
            continue
        gap = gap_of(e, gate)
        if gap or dist(*e) < 3:
            pierced(p, *e, lowest(*e), D + 21, SAND, gap)
        else:
            g = Frame(*e)
            low = lowest(*e)
            quad(p, g, 0, g.length, low, D + 21, GLAZE, style=GLASS, floors=6, uv=[(0, 0), (round(g.length / 1.6), 0), (round(g.length / 1.6), 6), (0, 6)])
    tunnel(p, gate, SAND)
    if p.lod < 2:
        a, b = line[2], line[3]
        f = Frame(a, b)
        s = Frame(f.plan(0, -6.2), f.plan(f.length, -6.2))
        p.text("АРЕНА СІТІ", s, 31, D + 21.2, 2.0, LIT, 0.2, 0)
        g = Frame(line[3], line[4])
        s = Frame(g.plan(0, -6.2), g.plan(g.length, -6.2))
        p.text("АРЕНА СІТІ", s, 13, D + 21.2, 2.0, LIT, 0.2, 0)
    arena_tower(p)


def gate_south():
    ring = tidy(plan(9932884), 0.3)
    a, b = seg(ring, -284.6, 450.5), seg(ring, -284.9, 430.1)
    u, v = -284.6 - a[0][0], b[0][0] + 284.9
    return a, (abs(u) - 2.4, abs(u) + 2.4), b, (abs(v) - 2.4, abs(v) + 2.4), 63.0


def arena_south(p):
    """Modern stone half on Velyka Vasylkivska: glazed base, arched top windows, domed corner drum."""
    ring, gate, G = tidy(plan(9932884), 0.3), gate_south(), 60.0
    top = G + 22.5
    seen = [seg(ring, *q) for q in ((-344, 409), (-345.7, 422), (-341, 432), (-331, 443), (-300, 450.5), (-236, 430))]
    for e in edges(ring):
        f = Frame(*e)
        gap = gap_of(e, gate)
        low, L = lowest(*e), f.length
        if gap:
            pierced(p, *e, low, G + 4.2, SAND, gap)
        elif e in seen and L > 5:
            quad(p, f, 0, L, low, G + 4.2, SAND)
            for a, b in cells(0.4, L - 0.4, max(1, round(L / 5)), 3.9):
                pane(p, f, a, b, max(ground(*f.plan(a)), ground(*f.plan(b))) + 0.4, G + 3.6, 0.05, 3)
        else:
            quad(p, f, 0, L, low, G + 4.2, SAND)
        if L < 3:
            quad(p, f, 0, L, G + 4.2, top, SAND)
            continue
        cols = cells(0.3, L - 0.3, max(1, round(L / 3.8)), 1.9)
        facade(p, f, 0, L, [(G + 4.2 + 4.4 * k, G + 8.6 + 4.4 * k, cols, G + 5.2 + 4.4 * k, G + 7.8 + 4.4 * k, None) for k in range(3)]
               + [(G + 17.4, top, cols, G + 18.4, G + 21.2, "arch" if e in seen else None)], SAND)
        if e in seen:
            ledge(p, f, 0, L, G + 4.0, 0.4, 0.4, SAND)
            ledge(p, f, 0, L, G + 17.0, 0.4, 0.35, SAND)
    cornice(p, ring, top - 0.4, 0.8, 0.7, SAND)
    p.cap(ring, top + 0.3, METAL)
    tunnel(p, gate, SAND)
    n = [16, 10, 6][p.lod]
    for x, z, r, h in ((-343.2, 420.5, 3.6, 28.5), (-338.0, 402.5, 2.6, 25.5)):
        y = G + h
        p.lathe(x, z, [(r, G - 4), (r, y - 4), (r + 0.4, y - 3.8), (r + 0.4, y - 3.2), (r - 0.2, y - 3.1), (r - 0.2, y)], n, SAND, False)
        p.lathe(x, z, [(r + 0.5, y), (r + 0.5, y + 0.4), (r, y + 0.5), (r * 0.92, y + r * 0.5), (r * 0.6, y + r * 0.95), (0.5, y + r * 1.2), (0.45, y + r * 1.5)], n, STEEL)
        p.lathe(x, z, [(0.6, y + r * 1.5), (0.1, y + r * 1.5 + 1.2), (0, y + r * 1.5 + 4)], 6, STEEL)
        if p.lod < 2:
            for k in range(n):
                t = 2 * math.pi * (k + 0.5) / n
                a, b = ((x + (r - 0.1) * math.cos(t + s), z + (r - 0.1) * math.sin(t + s)) for s in (-0.12, 0.12))
                p.wall(b, a, y - 2.7, y - 0.5, GLASS_PANE)
                p.wall(a, b, y - 2.7, y - 0.5, GLASS_PANE)


def kh_bessarabka(lod):
    p = Part(f"kh_bessarabka_lod{lod}", lod, 47)
    besarabsky_market(p)
    arena_city(p)
    arena_south(p)
    return p


def kh_bessarabka_collider():
    p = Part("kh_bessarabka_collider", 2)
    m = "landmark_concrete"
    outline = [WEST[0], WEST[1], *market_curve(8)]
    p.prism(outline, lowest(*outline), WING + 0.2, m, m)
    hall = HALL[:3] + HALL[5:-1:4] + HALL[-1:]
    p.prism(hall, WING, HALL_EAVE, m)
    f = Frame(HALL[0], HALL[1])
    c = f.length / 2
    ridge = [f(c, RIDGE, -0.5), f(c, RIDGE, -26)]
    p.face([(hall[0][0], HALL_EAVE, hall[0][1]), (hall[1][0], HALL_EAVE, hall[1][1]), ridge[0]], m)
    back = hall[2:]
    p.face([(hall[1][0], HALL_EAVE, hall[1][1]), (back[0][0], HALL_EAVE, back[0][1]), ridge[1], ridge[0]], m)
    for a, b in zip(back, back[1:]):
        p.face([(a[0], HALL_EAVE, a[1]), (b[0], HALL_EAVE, b[1]), ridge[1]], m)
    p.face([(back[-1][0], HALL_EAVE, back[-1][1]), (hall[0][0], HALL_EAVE, hall[0][1]), ridge[0], ridge[1]], m)
    for frame, u in ((Frame(*NORTH), 34.85), (Frame(*SOUTH), 11.95)):
        p.box(frame, u - 2.25, u + 2.25, WING, MARKET + 16.6, -4, 0.15, m, "u")
    hull(p, arena_ring(), ARENA_Y + 14.5, gate_arena())
    top = offset(ARENA_LINE, -4.5, False)
    ring = arena_ring()
    k = next(i for i, q in enumerate(ring) if dist(q, ARENA_LINE[-1]) < 0.3)
    inner = [q for q in ring[k + 1:] + ring[:k] if min(dist(q, r) for r in ARENA_LINE) > 3]
    p.prism(oriented(inner + top), ARENA_Y + 14.5, ARENA_Y + 20.5, m, m)
    n = Frame((-210.6, 358.0), (-267.9, 342.4))
    for half, y0, y1 in ((8.0, 20.5, 27.6), (6.0, 27.6, 47.3)):
        p.prism(square_ring(-246, 389, half, n.u), ARENA_Y + y0, ARENA_Y + y1, m, m)
    hull(p, tidy(plan(9932884), 0.3), 82.8, gate_south())
    p.prism(square_ring(-343.2, 420.5, 2.9, (1, 0)), 82.8, 91, m, m)
    return p


MODELS = {
    "kh_lower_even": (kh_lower_even, kh_lower_even_collider),
    "kh_lower_odd": (kh_lower_odd, kh_lower_odd_collider),
    "kh_bessarabka": (kh_bessarabka, kh_bessarabka_collider),
}
