"""Shared pieces for the Khreshchatyk frontages: palette, shopfronts, window trim, passages."""

from kit import PALETTE, WINDOW, Frame, footprint
from maidan import lowest

# The landmark_paint_ prefix needs no entry in materialBinder.ts; the GLB carries the color.
COLORS = dict(
    ceramic="cdb48f", cream="dccba8", sand="c4a67c", ochre="cc9c56", white="e2ddd2", grey="a7a49d",
    pink="c4917c", brick="9c543f", brown="5f4538", green="7d9683", blue="7f95aa", black="2b2c30",
    red="a5342d", awning="7c2f2b", awning_green="2e5747", brass="b48a3c",
)
PALETTE.update({f"landmark_paint_{name}": value for name, value in COLORS.items()})
CERAMIC, CREAM, SAND, OCHRE, WHITE, GREY, PINK, BRICK, BROWN, GREEN, SKY, BLACK, RED, AWNING, AWNING_GREEN, BRASS = (
    f"landmark_paint_{name}" for name in COLORS
)
GLASS_PANE = "landmark_window"
LIT = "landmark_emissive"


def plan(way):
    return footprint("khreshchatyk", way)


def facing(ring, point, least=4.0):
    """Edges, left to right from outside, that look towards a plan point."""
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        f = Frame(a, b)
        x, z = f.plan(f.length / 2)
        if f.length >= least and (point[0] - x) * f.w[0] + (point[1] - z) * f.w[1] > 0:
            out.append((a, b))
    return out


def solid(p, ring, top, mat="landmark_concrete"):
    """Collider volume from below the terrain to the roof."""
    p.prism(ring, lowest(*ring), top, mat, mat)


def shopfront(p, f, u0, u1, y0, y1, wall, sign=None, sign_mat=LIT, fascia=BLACK, awning=None, door=False,
              pier=0.35, depth=0.35):
    """One ground floor bay: display window between piers, optional fascia sign and awning.

    LOD1 keeps a flat pane, LOD2 is one wall quad (the pane still reads as a dark band).
    """
    head = y1 - (0.95 if sign or fascia else 0.4)
    foot = y0 + (0.05 if door else 0.45)
    a, b = u0 + pier, u1 - pier
    quad = lambda l, r, lo, hi, w, mat, **kw: p.face([f(l, lo, w), f(r, lo, w), f(r, hi, w), f(l, hi, w)], mat, **kw)
    if p.lod == 2:
        quad(u0, u1, y0, y1, 0, wall)
        quad(a, b, foot, head, 0.04, GLASS_PANE, style=WINDOW, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        return
    back = -depth if p.lod == 0 else 0
    quad(u0, a, y0, y1, 0, wall)
    quad(b, u1, y0, y1, 0, wall)
    quad(a, b, y0, foot, 0, wall)
    quad(a, b, head, y1, 0, wall)
    n = max(1, round((b - a) / 1.7))
    quad(a, b, foot, head, back, GLASS_PANE, style=WINDOW, uv=[(0.01, 0.01), (n - 0.01, 0.01), (n - 0.01, 0.99), (0.01, 0.99)])
    if p.lod == 0:
        p.face([f(a, foot, 0), f(b, foot, 0), f(b, foot, back), f(a, foot, back)], wall)
        p.face([f(a, head, back), f(b, head, back), f(b, head, 0), f(a, head, 0)], wall)
        p.face([f(a, foot, 0), f(a, foot, back), f(a, head, back), f(a, head, 0)], wall)
        p.face([f(b, foot, back), f(b, foot, 0), f(b, head, 0), f(b, head, back)], wall)
        for i in range(n + 1):
            u = a + (b - a) * i / n
            p.box(f, max(a, u - 0.04), min(b, u + 0.04), foot, head, back, back + 0.08, BLACK, "btu")
        p.box(f, a, b, head - 0.75, head - 0.68, back, back + 0.08, BLACK, "blr")
        if door:
            c = (a + b) / 2
            p.box(f, c - 0.95, c + 0.95, foot, foot + 0.04, back, 0.5, "landmark_granite", "bu")
            for u in (c - 0.12, c + 0.06):
                p.box(f, u, u + 0.06, foot + 0.9, foot + 1.5, back + 0.08, back + 0.14, "landmark_metal", "b")
    if fascia:
        p.box(f, a, b, head + 0.08, y1 - 0.1, 0, 0.14, fascia, "b")
    if sign:
        p.text(sign, f, (a + b) / 2, head + 0.26, 0.42, sign_mat, 0.06, 0.18)
    if awning and p.lod == 0:
        lo, hi = head - 0.35, head + 0.1
        p.face([f(a, lo, 1.3), f(b, lo, 1.3), f(b, hi, 0.1), f(a, hi, 0.1)], awning)
        p.face([f(b, lo - 0.02, 1.3), f(a, lo - 0.02, 1.3), f(a, hi - 0.02, 0.1), f(b, hi - 0.02, 0.1)], awning)
        p.face([f(a, lo - 0.22, 1.3), f(b, lo - 0.22, 1.3), f(b, lo, 1.3), f(a, lo, 1.3)], awning)


def surrounds(p, f, cols, rows, mat, head="flat", skip=()):
    """Raised frames around the windows of Part.openings, closest level only."""
    if p.lod:
        return
    for i, (a, b) in enumerate(cols):
        for j, (c, d) in enumerate(rows):
            if (i, j) in skip:
                continue
            for u in (a - 0.18, b):
                p.box(f, u, u + 0.18, c, d, 0, 0.09, mat, "btu")
            p.box(f, a - 0.18, b + 0.18, d, d + 0.2, 0, 0.12, mat, "b")
            if head == "ledge":
                p.box(f, a - 0.32, b + 0.32, d + 0.32, d + 0.46, 0, 0.3, mat, "b")
            elif head == "pediment":
                m = (a + b) / 2
                l, r, y = a - 0.36, b + 0.36, d + 0.24
                p.face([f(l, y, 0.24), f(r, y, 0.24), f(m, y + 0.62, 0.24)], mat)
                p.face([f(m, y + 0.62, 0.24), f(r, y, 0.24), f(r, y, 0), f(m, y + 0.62, 0)], mat)
                p.face([f(l, y, 0.24), f(m, y + 0.62, 0.24), f(m, y + 0.62, 0), f(l, y, 0)], mat)
                p.face([f(l, y, 0), f(r, y, 0), f(r, y, 0.24), f(l, y, 0.24)], mat)


def pilasters(p, f, centers, width, y0, y1, out, mat, cap=True):
    """Flat strips with a block capital; LOD1 keeps the strips."""
    if p.lod == 2:
        return
    for u in centers:
        p.box(f, u - width / 2, u + width / 2, y0, y1, 0, out, mat, "bu")
        if cap and p.lod == 0:
            p.box(f, u - width / 2 - 0.12, u + width / 2 + 0.12, y1 - 0.55, y1, 0, out + 0.12, mat, "b")
            p.box(f, u - width / 2 - 0.1, u + width / 2 + 0.1, y0, y0 + 0.4, 0, out + 0.1, mat, "bu")


def band(p, a, b, y, height, out, mat):
    """String course across one wall."""
    if p.lod < 2:
        f = Frame(a, b)
        p.box(f, 0, f.length, y, y + height, 0, out, mat, "b")
