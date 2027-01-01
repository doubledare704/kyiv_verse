"""Church of the Nativity of Christ on Poshtova Square (Andriy Melensky, 1814; rebuilt 2000s).

Plan positions and heights follow the OpenStreetMap building parts of way 107086055; the facades follow
Wikimedia Commons photographs and Melensky's drawing (see docs/hrushevskoho-podil-references.md).

Local axes: u runs from the main dome towards the apse (south-east), v to the right of that (towards the
road), heights from the church floor.
"""

from __future__ import annotations

import math

from hrushevskoho_podil_kit import C
from khreshchatyk_central import archivolt
from kit import MASONRY, Frame, Part, edges, ground, oriented
from maidan import column

CENTER = (19.66, -1569.0)  # the main dome
AXIS = (0.675, 0.7378)

YELLOW, WHITE, SHADE = C["nativity_gold"], C["nativity_white"], C["nativity_shade"]
METAL, GOLD, GLASS = C["nativity_dome"], C["dome_gold"], C["nativity_glass"]
DOOR, BRONZE, GRANITE = C["nativity_door"], C["nativity_bronze"], C["granite"]

BODY, CORNICE = 6.0, 7.3  # top of the lower walls, top of the main entablature
ATTIC, ATTIC_TOP = 10.4, 11.0  # drum under the main dome and the tower's second tier
TOWER = -13.47  # u of the bell tower's axis
APSE, APSE_R = 8.8, 4.5
SIDE = 6.4  # |v| of the walls behind the porticos


def at(u, v):
    return (CENTER[0] + u * AXIS[0] - v * AXIS[1], CENTER[1] + u * AXIS[1] + v * AXIS[0])


def ring(points):
    return oriented([at(u, v) for u, v in points])


def polar(uc, radius, degrees, vc=0.0):
    a = math.radians(degrees)
    return uc + radius * math.cos(a), vc + radius * math.sin(a)


def octagon(uc, inradius):
    """Eight sides, four of them square to the church's axes."""
    r = inradius / math.cos(math.pi / 8)
    return [polar(uc, r, 22.5 - 45 * i) for i in range(8)]


def floor_level():
    return ground(*at(0, 10.2))


# The outline of the lower storey, with what stands on each stretch. Walking it, the outside is on the left.
ARC = [polar(APSE, APSE_R, 90 - 15 * i) for i in range(13)]
OUTLINE = [
    ((-16.3, 2.9), "porch"), ((-10.65, 2.9), "plain"), ((-10.65, 4.1), "vestibule"), ((-7.5, 4.1), "window"),
    ((-5.0, SIDE), "portico"), ((4.3, SIDE), "window"), ((7.0, APSE_R), "plain"),
    *[(point, "apse") for point in ARC[:-1]],
    (ARC[-1], "plain"), ((7.0, -APSE_R), "window"), ((4.3, -SIDE), "portico"), ((-5.0, -SIDE), "window"),
    ((-7.5, -4.1), "vestibule"), ((-10.65, -4.1), "plain"), ((-10.65, -2.9), "porch"), ((-16.3, -2.9), "porch"),
]


def walls():
    for (a, kind), (b, _) in zip(OUTLINE, OUTLINE[1:] + OUTLINE[:1]):
        yield Frame(at(*a), at(*b), floor_level()), kind


def quad(p, f, u0, u1, y0, y1, w, mat, **kw):
    p.face([f(u0, y0, w), f(u1, y0, w), f(u1, y1, w), f(u0, y1, w)], mat, **kw)


def disc(p, f, u, y, radius, w, mat, n):
    p.face([f(u + radius * math.cos(2 * math.pi * i / n), y + radius * math.sin(2 * math.pi * i / n), w) for i in range(n)], mat)


def hoop(p, f, u, y, inner, outer, w0, w1, mat, n):
    """A raised circular frame."""
    point = lambda r, i, w: f(u + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), w)
    for i in range(n):
        p.face([point(inner, i, w1), point(outer, i, w1), point(outer, i + 1, w1), point(inner, i + 1, w1)], mat)
        p.face([point(outer, i, w0), point(outer, i + 1, w0), point(outer, i + 1, w1), point(outer, i, w1)], mat)
        p.face([point(inner, i, w1), point(inner, i + 1, w1), point(inner, i + 1, w0), point(inner, i, w0)], mat)


def spokes(p, f, u, y, radius, w, degrees, mat):
    for degree in degrees:
        a = math.radians(degree)
        p.beam(f(u, y, w), f(u + radius * math.cos(a), y + radius * math.sin(a), w), 0.05, mat)


def oculus(p, f, u, y, radius, w=0.0, bars=True):
    n = 16 if p.lod == 0 else 8
    disc(p, f, u, y, radius, w + 0.03, GLASS, n)
    hoop(p, f, u, y, radius, radius + 0.16, w, w + 0.12, WHITE, n)
    if p.lod == 0 and bars:
        spokes(p, f, u, y, radius, w + 0.05, range(0, 360, 45), WHITE)
        hoop(p, f, u, y, radius * 0.4, radius * 0.4 + 0.05, w + 0.03, w + 0.07, WHITE, n)


def grooves(p, f, u0, u1, y0, y1, gaps=()):
    """Horizontal rustication: thin shadow lines, broken around the openings."""
    if p.lod:
        return
    y = y0 + 0.45
    while y < y1 - 0.1:
        start = u0
        for a, b, low, high in sorted(gaps):
            if low < y < high:
                if a - start > 0.08:
                    p.box(f, start, a, y, y + 0.05, -0.01, 0.015, SHADE, "blr")
                start = b
        if u1 - start > 0.08:
            p.box(f, start, u1, y, y + 0.05, -0.01, 0.015, SHADE, "blr")
        y += 0.45


def pilaster(p, f, u, width=0.6, y0=0.4, y1=BODY):
    p.box(f, u - width / 2, u + width / 2, y0, y1, 0.0, 0.16, WHITE, "bu")
    if p.lod == 0:
        for lo, hi in ((y0, y0 + 0.28), (y1 - 0.34, y1)):
            p.box(f, u - width / 2 - 0.07, u + width / 2 + 0.07, lo, hi, 0.0, 0.23, WHITE, "b")


def arched_window(p, f, u0, u1, center, half, sill, spring, y0, y1, wall=YELLOW, pane=GLASS, bars=True):
    """A wall bay with a round-headed window, its white archivolt, keystone and glazing bars."""
    a, b = center - half, center + half
    p.arch(f, u0, u1, y0, y1, a, b, spring, wall, 0.3 if p.lod == 0 else 0.08, WHITE, pane, 10, sill)
    if p.lod == 2:
        return
    archivolt(p, f, center, spring, half, 0.22, 0.1, WHITE, n=10)
    p.box(f, center - 0.14, center + 0.14, spring + half - 0.05, spring + half + 0.42, 0.0, 0.17, WHITE, "b")
    for u in (a - 0.22, b):
        p.box(f, u, u + 0.22, sill, spring, 0.0, 0.1, WHITE, "b")
        p.box(f, u - 0.06, u + 0.28, spring - 0.12, spring + 0.06, 0.0, 0.16, WHITE, "b")
    p.box(f, a - 0.34, b + 0.34, sill - 0.18, sill, 0.0, 0.2, WHITE, "b")
    if p.lod == 0 and bars:
        back = -0.27
        for u in (center - half / 2, center, center + half / 2):
            top = spring + math.sqrt(max(half**2 - (u - center) ** 2, 0)) - 0.03
            p.box(f, u - 0.025, u + 0.025, sill, top, back, back + 0.04, BRONZE, "b")
        y = sill + 0.55
        while y < spring + 0.05:
            p.box(f, a, b, y, y + 0.05, back, back + 0.04, BRONZE, "blr")
            y += 0.55


def porch(p, f):
    """One face of the tower's ground floor: a doorway between rusticated piers under a stepped keystone."""
    L, mid = f.length, f.length / 2
    half, head = 0.95, 4.1
    for a, b in ((0, mid - half), (mid + half, L)):
        quad(p, f, a, b, 0, BODY, 0, YELLOW, style=MASONRY)
        grooves(p, f, a, b, 0.2, head)
    quad(p, f, mid - half, mid + half, head, BODY, 0, YELLOW, style=MASONRY)
    back = -0.55 if p.lod == 0 else -0.06
    quad(p, f, mid - half, mid + half, 0, head, back, DOOR)
    if p.lod == 2:
        return
    for u, sign in ((mid - half, 1), (mid + half, -1)):
        p.face([f(u, 0, 0), f(u, 0, back), f(u, head, back), f(u, head, 0)][::sign], WHITE)
    p.face([f(mid - half, head, 0), f(mid - half, head, back), f(mid + half, head, back), f(mid + half, head, 0)], WHITE)
    for a, b in ((0, mid - half), (mid + half, L)):
        p.box(f, a - 0.05 if a == 0 else a, b if a == 0 else b + 0.05, head, head + 0.22, 0.0, 0.14, WHITE, "b")
    # The fan of stepped stones over the door.
    for i, width in enumerate((2.5, 2.05, 1.55, 1.0, 0.5)):
        p.box(f, mid - width / 2, mid + width / 2, head + 0.22 + i * 0.22, head + 0.44 + i * 0.22, 0.0, 0.12, WHITE, "bu")
    if p.lod == 0:
        for u in (mid - 0.03, mid + half / 2, mid - half / 2):
            p.box(f, u - 0.02, u + 0.02, 0.1, head - 0.5, back, back + 0.03, BRONZE, "b")
        p.box(f, mid - half, mid + half, head - 0.55, head - 0.45, back, back + 0.08, WHITE, "b")


def lower_storey(p):
    for f, kind in walls():
        L = f.length
        if kind == "porch":
            porch(p, f)
            continue
        if kind == "window":
            arched_window(p, f, 0, L, L / 2, 0.72, 1.5, 4.3, 0, BODY)
            grooves(p, f, 0, L, 0.2, BODY, [(L / 2 - 1.0, L / 2 + 1.0, 1.2, 5.4)])
            for u in (0.2, L - 0.2):
                pilaster(p, f, u, 0.4)
        elif kind == "portico":
            arched_window(p, f, 0, L, L / 2, 0.95, 0.12, 3.9, 0, BODY, pane=DOOR)
            grooves(p, f, 0, L, 0.2, BODY, [(L / 2 - 1.2, L / 2 + 1.2, 0.0, 5.3)])
            for u in (0.35, 2.6, L - 2.6, L - 0.35):
                pilaster(p, f, u, 0.55)
        else:
            quad(p, f, 0, L, 0, BODY, 0, YELLOW, style=MASONRY)
            if kind == "vestibule":
                quad(p, f, L / 2 - 0.42, L / 2 + 0.42, 1.5, 3.4, 0.02, GLASS)
                if p.lod < 2:
                    for u in (L / 2 - 0.54, L / 2 + 0.42):
                        p.box(f, u, u + 0.12, 1.5, 3.4, 0.0, 0.09, WHITE, "b")
                    for y in (1.36, 3.4):
                        p.box(f, L / 2 - 0.62, L / 2 + 0.62, y, y + 0.14, 0.0, 0.16, WHITE, "b")
                    oculus(p, f, L / 2, 4.65, 0.36)
                    pilaster(p, f, 0.3)
                    pilaster(p, f, L - 0.3)
                grooves(p, f, 0, L, 0.2, BODY, [(L / 2 - 0.65, L / 2 + 0.65, 1.3, 3.6), (L / 2 - 0.55, L / 2 + 0.55, 4.1, 5.2)])
            else:
                grooves(p, f, 0, L, 0.2, BODY)
    if p.lod == 2:
        return
    # Apse: engaged columns, with a round window over a white niche in each bay between them.
    for angle in (-67.5, -22.5, 22.5, 67.5):
        column(p, *at(*polar(APSE, APSE_R + 0.2, angle)), floor_level() + 0.4, floor_level() + BODY, 0.36, WHITE)
    for angle in (-45, 0, 45):
        bay = APSE_R + 0.07  # clear of the faceted wall behind
        f = Frame(at(*polar(APSE, bay, angle + 9)), at(*polar(APSE, bay, angle - 9)), floor_level())
        mid = f.length / 2
        oculus(p, f, mid, 4.75, 0.42)
        if angle == 0:  # the sacristy door
            quad(p, f, mid - 0.5, mid + 0.5, 0.0, 2.6, 0.05, DOOR)
            p.box(f, mid - 0.7, mid + 0.7, 2.6, 2.78, 0.0, 0.18, WHITE, "b")
            p.box(f, mid - 0.9, mid + 0.9, 3.75, 3.92, 0.0, 0.14, WHITE, "b")
            continue
        arc = [(mid - 0.52 * math.cos(math.pi * i / 8), 2.85 + 0.52 * math.sin(math.pi * i / 8)) for i in range(9)]
        p.face([f(u, y, 0.07) for u, y in [(mid - 0.52, 1.35), (mid + 0.52, 1.35), *arc[::-1]]], WHITE)
        archivolt(p, f, mid, 2.85, 0.52, 0.14, 0.13, WHITE, n=8)
        p.box(f, mid - 0.75, mid + 0.75, 1.18, 1.35, 0.0, 0.18, WHITE, "b")
        p.box(f, mid - 0.9, mid + 0.9, 3.75, 3.92, 0.0, 0.14, WHITE, "b")


def entablature(p, points, dentils=True):
    """White architrave, yellow frieze and a projecting white cornice around an outline."""
    y0 = floor_level()
    loop = ring(points)
    if p.lod == 2:
        p.prism(loop, y0 + BODY, y0 + CORNICE, WHITE)
        return
    p.sweep(loop, y0 + BODY, [(0, 0), (0.12, 0), (0.12, 0.34), (0.02, 0.38)], WHITE)
    p.sweep(loop, y0 + BODY, [(0.02, 0.38), (0.02, 0.82)], YELLOW)
    p.sweep(loop, y0 + BODY, [(0.02, 0.82), (0.14, 0.9), (0.2, 1.06), (0.46, 1.12), (0.5, 1.28), (0, 1.32)], WHITE)
    if p.lod == 0 and dentils:
        for a, b in edges(loop):
            f = Frame(a, b, y0)
            n = int(f.length / 0.42)
            for i in range(n):
                u = (i + 0.5) * f.length / n
                p.box(f, u - 0.1, u + 0.1, BODY + 0.9, BODY + 1.1, 0.08, 0.36, WHITE, "bt")


def cornice(p, loop, y, out=0.34, height=0.6):
    if p.lod == 2:
        p.prism(loop, y, y + height, WHITE)
        return
    p.sweep(loop, y, [(0, 0), (out * 0.4, 0.08), (out * 0.5, height * 0.55), (out, height * 0.65), (out, height), (0, height)], WHITE)


def portico(p, side):
    """Four Tuscan columns under a pediment; side +1 faces the road, -1 the river."""
    y0 = floor_level()
    front = 10.1 * side
    points = [(-4.9, SIDE * side), (-4.9, front), (4.4, front), (4.4, SIDE * side)]
    p.prism(ring(points), ground(*at(0, front)) - 1.5, y0 + 0.35, GRANITE, GRANITE)
    for u in (-4.25, -1.6, 1.1, 3.75):
        x, z = at(u, 9.55 * side)
        if p.lod == 2:
            p.beam((x, y0, z), (x, y0 + BODY, z), 0.8, WHITE)
            continue
        f = Frame(at(u - 0.55 * side, 9.55 * side), at(u + 0.55 * side, 9.55 * side), y0)
        p.box(f, 0, f.length, 0.35, 0.6, -0.55, 0.55, WHITE, "u")
        column(p, x, z, y0 + 0.6, y0 + BODY - 0.16, 0.42, WHITE, n=12)
        p.box(f, 0, f.length, BODY - 0.16, BODY, -0.55, 0.55, WHITE, "")
    # Beam and cornice over the columns.
    entablature(p, points if side > 0 else points[::-1])
    p.cap(ring(points), y0 + BODY, WHITE, up=False)
    # Pediment and the metal roof running back to the drum.
    face = front + 0.08 * side
    left, right, apex = (-5.35, CORNICE), (4.85, CORNICE), (-0.25, 9.5)
    def corner(u, y, v):
        x, z = at(u, v)
        return (x, y0 + y, z)

    tri = [corner(u, y, face) for u, y in (left, right, apex)]
    p.face(tri if side > 0 else tri[::-1], YELLOW, style=MASONRY)
    back = [corner(u, y, 5.4 * side) for u, y in (left, apex, right)]
    p.face(back if side > 0 else back[::-1], YELLOW)
    for (ua, ya), (ub, yb) in ((left, apex), (apex, right)):
        eaves = [corner(ua, ya, front + 0.45 * side), corner(ub, yb, front + 0.45 * side),
                 corner(ub, yb, 5.4 * side), corner(ua, ya, 5.4 * side)]
        p.face(eaves if side > 0 else eaves[::-1], METAL)
        if p.lod < 2:
            rake = [corner(ua, ya - 0.34, front + 0.4 * side), corner(ub, yb - 0.34, front + 0.4 * side),
                    corner(ub, yb, front + 0.4 * side), corner(ua, ya, front + 0.4 * side)]
            p.face(rake if side > 0 else rake[::-1], WHITE)
            under = [corner(ua, ya - 0.34, face), corner(ub, yb - 0.34, face),
                     corner(ub, yb - 0.34, front + 0.4 * side), corner(ua, ya - 0.34, front + 0.4 * side)]
            p.face(under if side > 0 else under[::-1], WHITE)
    if p.lod == 0:
        for i in range(21):
            u = -4.6 + i * 0.435
            y = CORNICE + (9.5 - CORNICE) * (1 - abs(u + 0.25) / 5.1) - 0.55
            if y > CORNICE + 0.15:
                a, b = (u - 0.09 * side, face), (u + 0.09 * side, face)
                f = Frame(at(*a), at(*b), y0)
                p.box(f, 0, f.length, y, y + 0.18, 0.0, 0.24, WHITE, "b")


def revolve(p, uc, profile, sides, mat, smooth=True, phase=22.5, arc=360, vc=0.0):
    """Turn (radius, height) points, listed bottom to top, around a vertical axis of the church."""
    y0 = floor_level()
    step = arc / sides
    def point(r, y, i):
        x, z = at(*polar(uc, r, phase - step * i, vc))
        return (x, y0 + y, z)
    for (r0, h0), (r1, h1) in zip(profile, profile[1:]):
        for i in range(sides):
            corners = [point(r0, h0, i), point(r0, h0, i + 1), point(r1, h1, i + 1), point(r1, h1, i)]
            if r0 < 1e-3:
                corners = [corners[0], corners[2], corners[3]]
            elif r1 < 1e-3:
                corners = corners[:3]
            p.face(corners, mat, smooth=smooth)


def cross(p, uc, y, height):
    """Gilded ball and cross."""
    y0 = floor_level()
    x, z = at(uc, 0)
    revolve(p, uc, [(0.01, y), (0.24, y + 0.1), (0.34, y + 0.34), (0.24, y + 0.58), (0.01, y + 0.68)], 10 if p.lod == 0 else 6, GOLD)
    top = y + 0.65 + height
    p.beam((x, y0 + y + 0.6, z), (x, y0 + top, z), 0.1, GOLD)
    for at_height, half in ((top - height * 0.3, height * 0.28), (top - height * 0.08, height * 0.1)):
        a, b = at(uc, -half), at(uc, half)
        p.beam((a[0], y0 + at_height, a[1]), (b[0], y0 + at_height, b[1]), 0.09, GOLD)


def main_dome(p):
    """Drum and dome with eight round windows, none of them on the church's axes."""
    y0 = floor_level()
    drum = ring([polar(0, 5.75 / math.cos(math.pi / 8), 45 * i) for i in range(8)])
    for a, b in edges(drum):
        f = Frame(a, b, y0)
        quad(p, f, 0, f.length, CORNICE - 0.1, ATTIC, 0, YELLOW, style=MASONRY)
    cornice(p, drum, y0 + ATTIC)
    p.cap(drum, y0 + ATTIC_TOP, METAL)
    revolve(p, 0, [(6.0, 11.0), (5.85, 11.8), (5.35, 12.8), (4.45, 13.7), (3.25, 14.35), (2.0, 14.65)],
            [24, 16, 8][p.lod], METAL, smooth=p.lod == 0, phase=0)
    if p.lod < 2:
        for angle in range(0, 360, 45):
            left, right = polar(0, 5.85, angle + 22.5 + 10), polar(0, 5.85, angle + 22.5 - 10)
            f = Frame(at(*left), at(*right), y0)
            mid = f.length / 2
            hoop(p, f, mid, 12.15, 0.72, 0.98, -1.7, 0.0, METAL, 16 if p.lod == 0 else 8)
            oculus(p, f, mid, 12.15, 0.74, -0.05)
    lantern(p)


def lantern(p):
    y0 = floor_level()
    base = ring(octagon(0, 1.85))
    p.prism(ring(octagon(0, 2.15)), y0 + 14.4, y0 + 15.0, WHITE, WHITE)
    for i, (a, b) in enumerate(edges(base)):
        f = Frame(a, b, y0)
        L = f.length
        outward = (f.w[0] * AXIS[0] + f.w[1] * AXIS[1], -f.w[0] * AXIS[1] + f.w[1] * AXIS[0])
        if p.lod < 2 and min(abs(outward[0]), abs(outward[1])) < 0.2:
            arched_window(p, f, 0, L, L / 2, 0.38, 15.45, 16.85, 15.0, 17.6)
        else:
            quad(p, f, 0, L, 15.0, 17.6, 0, YELLOW, style=MASONRY)
        if p.lod < 2:
            p.box(f, -0.1, 0.14, 15.0, 17.6, -0.05, 0.12, WHITE, "b")
    cornice(p, base, y0 + 17.6, 0.32, 0.5)
    revolve(p, 0, [(2.2, 18.1), (1.95, 18.65), (1.3, 19.15), (0.55, 19.45)], 8, GOLD)
    revolve(p, 0, [(0.52, 19.4), (0.48, 20.25)], 8, YELLOW, smooth=False)
    revolve(p, 0, [(0.68, 20.25), (0.4, 20.55), (0.12, 20.75)], 8, GOLD)
    cross(p, 0, 20.7, 1.35)


def balustrade_ring(p, radius, y, n):
    y0 = floor_level()
    revolve(p, TOWER, [(radius - 0.12, y + 0.62), (radius + 0.1, y + 0.66), (radius + 0.1, y + 0.8), (radius - 0.12, y + 0.82)], n, WHITE, smooth=False)
    for i in range(n * (2 if p.lod == 0 else 1)):
        x, z = at(*polar(TOWER, radius, i * 360 / (n * (2 if p.lod == 0 else 1))))
        p.beam((x, y0 + y, z), (x, y0 + y + 0.66, z), 0.12, WHITE)


def bell_tower(p):
    y0 = floor_level()
    # Second tier: a square block with a half-round window and two medallions on each face.
    block = [(-16.1, 2.7), (-10.85, 2.7), (-10.85, -2.7), (-16.1, -2.7)]
    for a, b in edges(ring(block)):
        f = Frame(a, b, y0)
        L, mid = f.length, f.length / 2
        arched_window(p, f, 0, L, mid, 1.2, 8.05, 8.15, CORNICE - 0.05, ATTIC, bars=False)
        if p.lod == 0:
            spokes(p, f, mid, 8.15, 1.18, -0.26, (0, 30, 60, 90, 120, 150, 180), WHITE)
        if p.lod < 2:
            for u in (mid - 1.9, mid + 1.9):
                hoop(p, f, u, 9.45, 0.12, 0.3, 0.0, 0.09, WHITE, 12 if p.lod == 0 else 8)
                disc(p, f, u, 9.45, 0.12, 0.05, WHITE, 8)
    cornice(p, ring(block), y0 + ATTIC, 0.38, 0.75)
    p.cap(ring(block), y0 + ATTIC + 0.75, METAL)

    # Belfry: eight columns around four piers that leave arched openings to the bells.
    floor, top = 11.15, 16.1
    if p.lod == 2:
        p.prism(ring([polar(TOWER, 1.9, 22.5 - 45 * i) for i in range(8)]), y0 + floor, y0 + top, YELLOW)
    else:
        for angle in (45, 135, 225, 315):
            u, v = polar(TOWER, 1.45, angle)
            p.prism(ring([(u - 0.42, v - 0.42), (u - 0.42, v + 0.42), (u + 0.42, v + 0.42), (u + 0.42, v - 0.42)]),
                    y0 + floor, y0 + top, YELLOW)
        for angle in (0, 90, 180, 270):
            f = Frame(at(*polar(TOWER, 1.5, angle + 24)), at(*polar(TOWER, 1.5, angle - 24)), y0)
            mid, half = f.length / 2, f.length / 2
            arc = [(mid - half * math.cos(math.pi * i / 8), 14.85 + half * math.sin(math.pi * i / 8)) for i in range(9)]
            for (ua, ya), (ub, yb) in zip(arc, arc[1:]):
                p.face([f(ua, ya), f(ub, yb), f(ub, top), f(ua, top)], YELLOW)
                p.face([f(ub, top, -0.02), f(ub, yb, -0.02), f(ua, ya, -0.02), f(ua, top, -0.02)], YELLOW)
        revolve(p, TOWER, [(0.62, 13.35), (0.48, 13.5), (0.36, 14.05), (0.14, 14.3)], 10, BRONZE)
        x, z = at(TOWER, 0)
        p.beam((x, y0 + 14.25, z), (x, y0 + 15.4, z), 0.14, BRONZE)
        for i in range(8):
            x, z = at(*polar(TOWER, 2.25, 22.5 + 45 * i))
            column(p, x, z, y0 + floor, y0 + top, 0.24, WHITE)
        # Low balustrades in the openings that face the four sides.
        for angle in (0, 90, 180, 270):
            f = Frame(at(*polar(TOWER, 2.25, angle + 17)), at(*polar(TOWER, 2.25, angle - 17)), y0)
            p.box(f, 0, f.length, floor + 0.78, floor + 0.94, -0.1, 0.1, WHITE, "")
            for i in range(1, 5):
                u = f.length * i / 5
                p.box(f, u - 0.06, u + 0.06, floor, floor + 0.78, -0.06, 0.06, WHITE, "tu")

    n = [24, 12, 8][p.lod]
    revolve(p, TOWER, [(2.5, 16.1), (2.52, 16.45), (2.7, 16.6), (2.9, 16.95), (2.9, 17.2), (2.3, 17.32)], n, WHITE, smooth=False)
    revolve(p, TOWER, [(2.56, 16.44), (2.56, 16.62)], n, YELLOW, smooth=False)
    revolve(p, TOWER, [(2.3, 17.32), (0.01, 17.36)], n, METAL, smooth=False)
    if p.lod < 2:
        balustrade_ring(p, 2.4, 17.3, n)
    # Upper drum with round windows and white pilasters.
    revolve(p, TOWER, [(1.72, 17.3), (1.72, 20.65)], n, YELLOW)
    if p.lod < 2:
        for angle in (0, 90, 180, 270):
            f = Frame(at(*polar(TOWER, 1.76, angle + 13)), at(*polar(TOWER, 1.76, angle - 13)), y0)
            oculus(p, f, f.length / 2, 19.45, 0.42, 0.0, bars=False)
        for angle in (45, 135, 225, 315):
            f = Frame(at(*polar(TOWER, 1.72, angle + 10)), at(*polar(TOWER, 1.72, angle - 10)), y0)
            p.box(f, 0.02, f.length - 0.02, 17.35, 20.65, -0.1, 0.1, WHITE, "b")
    revolve(p, TOWER, [(1.74, 20.65), (1.9, 20.8), (2.2, 21.05), (2.2, 21.3), (1.6, 21.45)], n, WHITE, smooth=False)
    revolve(p, TOWER, [(1.62, 21.42), (1.25, 21.9), (0.55, 22.25), (0.4, 22.45)], n, METAL)
    # Gilded spire.
    revolve(p, TOWER, [(0.4, 22.4), (0.46, 22.75), (0.27, 23.05), (0.08, 27.9)], 8, GOLD, smooth=False)
    cross(p, TOWER, 27.85, 1.3)


def grounds(p):
    """Granite plinth, entrance steps, the Shevchenko plaque and the fence around the apse."""
    y0 = floor_level()
    loop = ring([point for point, _ in OUTLINE])
    low = min(ground(x, z) for x, z in loop) - 1.5
    p.prism([*loop], low, y0, GRANITE)
    p.sweep(loop, y0, [(0, -0.3), (0.16, -0.26), (0.16, 0.36), (0, 0.42)], GRANITE)
    for start, across in ((-16.3, (-2.9, 2.9)), (-10.1, (-3.4, 3.4))):
        # Flights down to the ground: in front of the tower door, and off the river portico.
        tower = start == -16.3
        foot = at(start - 2.5, 0) if tower else at(0, start - 2.5)
        drop = y0 - ground(*foot)
        steps = max(1, round(drop / 0.17))
        for i in range(steps):
            reach, top = (i + 1) * 0.33, y0 - i * drop / steps
            points = [(start - reach, across[0]), (start - reach, across[1]), (start - reach + 0.33, across[1]), (start - reach + 0.33, across[0])] \
                if tower else [(across[0], start - reach), (across[1], start - reach), (across[1], start - reach + 0.33), (across[0], start - reach + 0.33)]
            p.prism(ring(points), low, top, GRANITE, GRANITE)
    if p.lod == 2:
        return
    # Bronze bas-relief of Shevchenko, whose coffin rested here in 1861, left of the tower door.
    f = Frame(at(-16.3, -2.9), at(-16.3, 2.9), y0)
    p.box(f, 0.5, 1.45, 1.85, 3.25, 0.0, 0.09, BRONZE, "b")
    disc(p, f, 0.98, 2.72, 0.24, 0.12, BRONZE, 12)
    hoop(p, f, 0.98, 2.72, 0.24, 0.3, 0.09, 0.14, BRONZE, 12)
    # Iron fence on square pillars around the apse.
    posts = [polar(APSE, 7.4, angle) for angle in range(-100, 101, 20)]
    for i, (u, v) in enumerate(posts):
        x, z = at(u, v)
        base = ground(x, z)
        square = ring([(u - 0.28, v - 0.28), (u - 0.28, v + 0.28), (u + 0.28, v + 0.28), (u + 0.28, v - 0.28)])
        p.prism(square, base - 0.4, base + 1.7, WHITE)
        p.prism(ring([(u - 0.3, v - 0.3), (u - 0.3, v + 0.3), (u + 0.3, v + 0.3), (u + 0.3, v - 0.3)]),
                base + 0.55, base + 1.05, YELLOW)
        for (a, b), (c, d) in edges(square):
            p.face([(a, base + 1.7, b), (c, base + 1.7, d), (x, base + 2.05, z)], BRONZE)
        if i:
            f = Frame(at(*posts[i - 1]), at(u, v))
            y_a, y_b = ground(*f.p), base
            for height in (0.3, 1.35):
                a, b = at(*posts[i - 1]), (x, z)
                p.beam((a[0], y_a + height, a[1]), (b[0], y_b + height, b[1]), 0.06, BRONZE)
            if p.lod == 0:
                n = int(f.length / 0.22)
                for k in range(1, n):
                    px, pz = f.plan(f.length * k / n)
                    y = y_a + (y_b - y_a) * k / n
                    p.beam((px, y + 0.1, pz), (px, y + 1.55, pz), 0.035, BRONZE)


def nativity_church(p: Part):
    grounds(p)
    lower_storey(p)
    entablature(p, [point for point, _ in OUTLINE])
    y0 = floor_level()
    p.cap(ring([point for point, _ in OUTLINE]), y0 + CORNICE, METAL)
    for side in (1, -1):
        portico(p, side)
    # Half dome of the apse, and a low hipped roof between the tower and the drum.
    half_dome = [(4.65, CORNICE), (4.2, 8.15), (3.0, 9.0), (1.4, 9.5), (0.01, 9.65)]
    revolve(p, APSE, half_dome, [12, 8, 5][p.lod], METAL, phase=90, arc=180)
    back = Frame(at(APSE, -5.0), at(APSE, 5.0), y0)
    p.face([back(5 + side * r, h) for side, points in ((-1, half_dome), (1, half_dome[::-1])) for r, h in points][::-1], METAL)
    eave, ridge = y0 + CORNICE, y0 + 8.4
    corners = [at(-10.85, 4.1), at(-4.0, 4.1), at(-4.0, -4.1), at(-10.85, -4.1)]  # ends inside the drum
    a, b = at(-10.85, 0), at(-4.0, 0)
    for first, second, high in ((corners[0], corners[1], (b, a)), (corners[2], corners[3], (a, b))):
        p.face([(first[0], eave, first[1]), (second[0], eave, second[1]), (high[0][0], ridge, high[0][1]), (high[1][0], ridge, high[1][1])], METAL)
    main_dome(p)
    bell_tower(p)
    if p.lod == 0:
        # Dark drainpipes at the corners of the drum and tower.
        for u, v in ((-7.55, 4.3), (7.1, 4.75), (7.1, -4.75), (-7.55, -4.3), (-10.8, 4.3), (-10.8, -4.3)):
            x, z = at(u, v)
            p.beam((x, y0 + 0.4, z), (x, y0 + CORNICE - 0.2, z), 0.12, BRONZE)


def nativity_collider(p: Part):
    """Solid massing the swinger can stand on and hook: storey, porticos, domes, tower and spire."""
    y0 = floor_level()
    concrete = "landmark_concrete"
    loop = ring([point for point, _ in OUTLINE])
    low = min(ground(x, z) for x, z in loop) - 1.5
    p.prism(loop, low, y0 + CORNICE, concrete, concrete)
    for side in (1, -1):
        p.prism(ring([(-4.9, SIDE * side), (-4.9, 10.1 * side), (4.4, 10.1 * side), (4.4, SIDE * side)]),
                low, y0 + 8.4, concrete, concrete)
    p.prism(ring(octagon(0, 5.75)), y0 + CORNICE, y0 + 12.4, concrete, concrete)
    p.prism(ring(octagon(0, 3.6)), y0 + 12.4, y0 + 14.6, concrete, concrete)
    p.prism(ring(octagon(0, 1.85)), y0 + 14.6, y0 + 19.2, concrete, concrete)
    block = ring([(-16.1, 2.7), (-10.85, 2.7), (-10.85, -2.7), (-16.1, -2.7)])
    p.prism(block, y0 + CORNICE, y0 + ATTIC_TOP, concrete, concrete)
    p.prism(ring([polar(TOWER, 2.4, 22.5 - 45 * i) for i in range(8)]), y0 + ATTIC_TOP, y0 + 17.3, concrete, concrete)
    p.prism(ring([polar(TOWER, 1.75, 22.5 - 45 * i) for i in range(8)]), y0 + 17.3, y0 + 22.0, concrete, concrete)
    x, z = at(TOWER, 0)
    p.beam((x, y0 + 22.0, z), (x, y0 + 28.4, z), 0.5, concrete)
    # Ramps stand in for the two flights of steps so the walking controller never snags.
    for tower in (True, False):
        drop = y0 - ground(*(at(-18.8, 0) if tower else at(0, -12.6)))
        run = max(1, round(drop / 0.17)) * 0.33
        width = 2.9 if tower else 3.4
        corners = [(at(-16.3, -width), y0), (at(-16.3, width), y0), (at(-16.3 - run, width), y0 - drop), (at(-16.3 - run, -width), y0 - drop)] \
            if tower else [(at(width, -10.1), y0), (at(-width, -10.1), y0), (at(-width, -10.1 - run), y0 - drop), (at(width, -10.1 - run), y0 - drop)]
        face = [(x, y, z) for (x, z), y in corners]
        a, b, c = face[0], face[1], face[2]
        up = (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])
        p.face(face if up > 0 else face[::-1], concrete)
