"""Gulliver and Parus. Heights are metres above each building's street datum."""

from kit import GLASS, PLAIN, Frame, Part, cells, clip, dist, edges, footprint, ground
from kit import lerp, mast, offset, oriented, railing, smooth_line

BLUE, GREEN, DARK = "landmark_glass_blue", "landmark_glass_green", "landmark_glass_dark"
STONE, METAL, STEEL = "landmark_concrete", "landmark_metal", "landmark_metal_dark"
ROOF, GOLD, LIGHT = "landmark_roof", "landmark_signage", "landmark_emissive"


def arc_text(part, value, line, y, height, mat, start, spacing, w=0.4):
    """Letters placed one by one along a curved, outward-facing line."""
    run = 0.0
    want = [start + spacing * i for i in range(len(value))]
    for a, b in edges(line, False):
        length = dist(a, b)
        while want and run + length >= want[0]:
            letter = value[len(value) - len(want)]
            if letter != " ":
                part.text(letter, Frame(a, b), want[0] - run, y, height, mat, 0.35, w)
            want.pop(0)
        run += length


def rounded(poly, index, radius, n):
    """Replace one ring corner with an arc through its tangent points."""
    p, a, b = poly[index], poly[index - 1], poly[(index + 1) % len(poly)]
    s, e = lerp(p, a, radius / dist(p, a)), lerp(p, b, radius / dist(p, b))
    curve = [
        tuple((1 - t) ** 2 * s[k] + 2 * t * (1 - t) * p[k] + t * t * e[k] for k in (0, 1))
        for t in (i / n for i in range(n + 1))
    ]
    return poly[:index] + curve + poly[index + 1 :]


def between(ring, a, b):
    """Consecutive ring points from the one nearest a to the one nearest b."""
    i = min(range(len(ring)), key=lambda k: dist(ring[k], a))
    j = min(range(len(ring)), key=lambda k: dist(ring[k], b))
    return ring[i : j + 1] if i <= j else ring[i:] + ring[: j + 1]


# ---------------------------------------------------------------- Gulliver

GY = 48.4


def gulliver_plans():
    shell = footprint("gulliver", 300356986)
    tower = footprint("gulliver", 153776632)
    drum = footprint("gulliver", 272607735)
    block = footprint("gulliver", 153776629)
    return shell, tower, drum, block


def gulliver_steps(block):
    """Terraces that step back from the south-west edge of the office block."""
    a, b = (-135.5, 715.9), (-114.0, 747.1)
    length = dist(a, b)
    normal = ((b[1] - a[1]) / length, -(b[0] - a[0]) / length)
    levels = [(25, 30.5, 0), (30.5, 35.5, 5), (35.5, 40.5, 10), (40.5, 46, 16)]
    for y0, y1, back in levels:
        edge = (a[0] + normal[0] * back, a[1] + normal[1] * back)
        yield y0, y1, oriented(clip(block, edge, normal))


def gulliver(lod):
    p = Part(f"gulliver_lod{lod}", lod, 31)
    shell, tower, drum, block = gulliver_plans()
    fine = lod == 0
    tips = [(-89.72, 639.52), (-47.94, 696.91), (-66.75, 711.63), (-107.48, 652.88)]
    ne = smooth_line(between(tower, tips[1], tips[0]), [2.6, 5, 14][lod])
    sw = smooth_line(between(tower, tips[3], tips[2]), [2.6, 5, 14][lod])
    # Two bowed glass blades with rounded glass ends set between their tips.
    for line in (ne, sw):
        p.prism(line, GY + 6, GY + 141.8, BLUE, closed=False, smooth=True, width=1.5,
                floors=34, base=0, style=GLASS)
        p.prism(line, 45, GY + 6, DARK, closed=False, smooth=True, width=1.5, floors=2, style=GLASS)
    if lod < 2:
        # Street canopies along both glass lobbies.
        for line in (ne, sw):
            p.sweep(line, GY + 5.4, [(0, 0), (2.2, 0.1), (2.2, 0.6), (0, 0.9)], METAL, closed=False)
    for ends in ((tips[0], tips[3]), (tips[2], tips[1])):
        line = between(tower, *ends)
        # Blade returns are light metal, the round end between them is darker glass.
        p.prism(line[:2], 45, GY + 141.8, METAL, closed=False)
        p.prism(line[-2:], 45, GY + 141.8, METAL, closed=False)
        middle = smooth_line(line[1:-1], [1.5, 3, 8][lod])
        p.prism(middle, 45, GY + 139, DARK, closed=False, smooth=True, width=1.5, floors=35, style=GLASS)
        if lod < 2:
            for i in range(1, 35, 1 if fine else 3):
                rim = offset(middle, 0.3, False)
                y = GY + 6 + i * 3.88
                p.prism(rim, y, y + 0.45, STONE, closed=False)
                p.face([(x, y + 0.45, z) for x, z in rim + middle[::-1]], STONE)
                p.face([(x, y, z) for x, z in (rim + middle[::-1])[::-1]], STONE)
        for tip in ends:
            x, z = tip
            if lod < 2:
                p.lathe(x, z, [(0.35, GY + 6), (0.35, GY + 141.8), (0, GY + 142)], 6, "landmark_emissive_blue")
    p.cap(tower, GY + 141.8, ROOF)
    inner = offset(tower, -0.5)
    p.prism(inner, GY + 141.8, GY + 143.0, METAL)
    p.prism(inner[::-1], GY + 141.8, GY + 143.0, METAL)
    if lod < 2:
        # Crown of vertical blades around the roof edge.
        for a, b in edges(offset(tower, -0.25)):
            for i in range(max(1, round(dist(a, b) / (1.7 if fine else 5)))):
                f = Frame(a, b)
                p.box(f, i * 1.7 * (1 if fine else 3), i * 1.7 * (1 if fine else 3) + 0.16,
                      GY + 141.8, GY + 145.2, -0.5, 0.1, METAL, "u")
    plant = footprint("gulliver", 300347479)
    p.prism(plant, GY + 141.8, GY + 148.1, METAL, ROOF, width=2.4, floors=2, style=PLAIN)
    core = Frame((-94, 658), (-72, 689))
    p.box(core, 4, 24, GY + 148.1, GY + 151.5, 2, 10, STONE, "u", ROOF)
    if fine:
        for i in range(6):
            p.box(core, 5 + 3 * i, 7 + 3 * i, GY + 151.5, GY + 152.6, 3, 9, METAL, "u")
        for i in range(9):
            p.box(core, 1 + 3.6 * i, 1.35 + 3.6 * i, GY + 142, GY + 147.6, 11.6, 12.1, STEEL, "u")
        railing(p, inner, GY + 143.0, 1.0, 3, closed=True)
    mast(p, -72, 680, GY + 148.1, GY + 160.1, 1.4)

    # Oval office drum and its crown sign.
    oval = oriented(smooth_line(drum + drum[:1], [2.2, 4, 10][lod])[:-1])
    p.prism(oval, GY + 25, GY + 57.5, BLUE, smooth=True, width=1.6, floors=8, style=GLASS)
    p.prism(offset(oval, 0.45), GY + 57.5, GY + 59, METAL, smooth=True)
    p.prism(offset(oval, 0.1), GY + 59, GY + 62, STEEL, smooth=True)
    p.cap(offset(oval, 0.45), GY + 57.5, METAL, up=False)
    p.cap(offset(oval, 0.1), GY + 62, ROOF)
    if lod < 2:
        rim = offset(oval, 0.35)
        p.prism(rim, GY + 62, GY + 62.35, "landmark_emissive_green")
        for y in (33, 41, 49):
            ring = offset(oval, 0.25)
            p.prism(ring, GY + y, GY + y + 0.35, METAL, smooth=True)
    length = sum(dist(a, b) for a, b in edges(oval + oval[:1], False))
    for k in range(3 if lod < 2 else 0):
        arc_text(p, "GULLIVER", offset(oval, 0.2) * 2, GY + 58.9, 3.0, GOLD, length * k / 3 + 6, 3.3, 0.3)
    if fine:
        hub = Frame((-172, 690), (-150, 690))
        for i in range(5):
            p.box(hub, 2 + 4 * i, 5 + 4 * i, GY + 62, GY + 63.6, -10, -4, METAL, "u")
        railing(p, offset(oval, -0.8), GY + 62, 1.1, 4, closed=True)

    # Dark display slab between the drum and the office block.
    slab = Frame((-146, 718), (-134, 707))
    p.box(slab, 0, 14, GY + 25, GY + 55, -5, 0, STEEL, "u", ROOF)
    if lod < 2:
        p.box(slab, 0.8, 13.2, GY + 27, GY + 54, 0, 0.25, DARK, "bu")

    # Stepped office block: white bands, ribbon glazing, roof terraces.
    for i, (y0, y1, ring) in enumerate(gulliver_steps(block)):
        p.prism(ring, GY + y0, GY + y0 + 1.5, STONE)
        glazed = offset(ring, -0.55) if lod < 2 else ring
        p.prism(glazed, GY + y0 + 1.5, GY + y1 - 1.0, DARK, width=1.5, floors=1, style=GLASS)
        p.prism(ring, GY + y1 - 1.0, GY + y1, STONE, ROOF)
        if lod < 2:
            p.cap(ring, GY + y1 - 1.0, STONE, up=False)
            p.face([(x, GY + y0 + 1.5, z) for x, z in ring], STONE)
            railing(p, offset(ring, -0.3), GY + y1, 1.0, 3, closed=True)
    if fine:
        units = Frame((-128, 712), (-108, 740))
        for i in range(7):
            for j in range(2):
                y = GY + (35.5 if j == 0 else 40.5)
                w = -8 if j == 0 else -13
                p.lathe(*units.plan(3 + 4 * i, w), [(1.3, y), (1.3, y + 1.3), (0.9, y + 1.5), (0, y + 1.4)], 10, METAL, False)
        top = Frame((-108, 676), (-86, 706))
        for i in range(5):
            p.box(top, 2 + 6 * i, 6 + 6 * i, GY + 46, GY + 48.2, 4, 10, METAL, "u")

    # Retail podium. The prow facing Sportyvna Square is rounded.
    prow = min(range(len(shell)), key=lambda i: dist(shell[i], (-219.2, 712.9)))
    ring = rounded(shell, prow, 9, [10, 5, 3][lod])
    base = edges(ring)
    for a, b in base:
        low = min(ground(*a), ground(*b)) - 1
        p.wall(a, b, low, GY + 9, DARK, GLASS, (0, max(1, round(dist(a, b) / 2.4))), (0, 2), 2)
        p.wall(a, b, GY + 22.5, GY + 25.0, STONE)
        mid = lerp(a, b, 0.5)
        # Black media wall wraps the western prow, metal panels continue east.
        west = mid[0] + 0.55 * (mid[1] - 700) < -150
        if west:
            p.wall(a, b, GY + 9, GY + 22.5, "landmark_screen")
        else:
            n = max(1, round(dist(a, b) / 2.4))
            p.wall(a, b, GY + 9, GY + 14, METAL)
            p.wall(a, b, GY + 14, GY + 16.4, DARK, GLASS, (0, n), (0, 1), 1)
            p.wall(a, b, GY + 16.4, GY + 22.5, METAL)
    p.cap(ring, GY + 25.0, ROOF)
    if lod < 2:
        p.sweep(ring, GY + 22.3, [(0, 0), (0.7, 0.2), (0.7, 1.0), (0, 1.1)], METAL)
        p.sweep(ring, GY + 8.4, [(0, 0), (1.3, 0.1), (1.3, 0.7), (0, 0.8)], METAL)
        railing(p, offset(ring, -0.5), GY + 25, 1.1, 4, closed=True)
        # Yellow wordmarks across the media wall and above the entrance.
        nw = Frame((-219.2, 712.9), (-121.4, 646.6))
        for u in (22, 52):
            p.text("GULLIVER", nw, u, GY + 14, 3.4, GOLD, 0.2, 0.25)
        p.text("GULLIVER", Frame((-198, 721.7), (-183.6, 731.6)), 8, GY + 14, 2.6, GOLD, 0.2, 0.25)
        p.text("GULLIVER", Frame((-219.2, 712.9), (-204.4, 719.1)), 11, GY + 9.4, 1.3, GOLD, 0.2, 1.4)
    if fine:
        # Colonnade, revolving doors and canopy of the square-side entrance.
        for a, b in base:
            for i in range(int(dist(a, b) // 7.2)):
                x, z = Frame(a, b).plan(3.6 + 7.2 * i, 0.55)
                p.lathe(x, z, [(0.32, ground(x, z) - 0.5), (0.32, GY + 8.5)], 10, METAL)
        door = Frame((-219.2, 712.9), (-204.4, 719.1))
        for u in (8, 13):
            x, z = door.plan(u, 1.6)
            y = ground(x, z)
            p.lathe(x, z, [(1.5, y - 0.5), (1.5, y + 2.7), (1.6, y + 2.7), (1.6, y + 3.0), (0, y + 3.0)], 14, DARK)
        # Panel joints on the metal shopping facade.
        side = Frame((-168, 678.2), (-121.4, 646.6))
        for i in range(12):
            p.box(side, 2 + 4.6 * i, 2.12 + 4.6 * i, GY + 9.2, GY + 22.2, 0, 0.12, STEEL, "bu")
        south = Frame((-134.1, 762.3), (-66.8, 711.6))
        for i in range(18):
            p.box(south, 2 + 4.6 * i, 2.12 + 4.6 * i, GY + 9.2, GY + 22.2, 0, 0.12, STEEL, "bu")
        for i in range(8):
            p.box(Frame((-150, 744), (-120, 722)), 1 + 4 * i, 4 + 4 * i, GY + 25, GY + 27, -2, 3, METAL, "u")
    stair = footprint("gulliver", 300356987)
    p.prism(stair, 50, GY + 40, METAL, ROOF, width=2.2, floors=9, style=GLASS)
    return p


def gulliver_collider():
    p = Part("gulliver_collider", 2)
    shell, tower, drum, block = gulliver_plans()
    m = STONE
    p.prism(shell, 45, GY + 25, m, m)
    p.prism(tower, 45, GY + 141.8, m, m)
    p.prism(footprint("gulliver", 300347479), GY + 141.8, GY + 148.1, m, m)
    p.box(Frame((-94, 658), (-72, 689)), 4, 24, GY + 148.1, GY + 151.5, 2, 10, m, "u")
    p.prism(drum, GY + 25, GY + 62, m, m)
    p.box(Frame((-146, 718), (-134, 707)), 0, 14, GY + 25, GY + 55, -5, 0, m, "u")
    for y0, y1, ring in gulliver_steps(block):
        p.prism(ring, GY + y0, GY + y1, m, m)
    p.prism(footprint("gulliver", 300356987), 50, GY + 40, m, m)
    return p


# ------------------------------------------------------------------- Parus

PY = 58.4
WEST, EAST = (128.36, 800.86), (193.19, 835.44)


def parus(lod):
    p = Part(f"parus_lod{lod}", lod, 77)
    fine = lod == 0
    lens = footprint("parus", 300328722)
    step = [2.4, 5, 12][lod]
    south = smooth_line(between(lens, WEST, EAST), step)
    north = smooth_line(between(lens, EAST, WEST), step)
    top = PY + 133.1
    # The sail: two bowed curtain walls meeting in sharp vertical edges.
    slot = 3 if fine else 2 if lod == 1 else 1
    p.prism(north, PY + 22, top, GREEN, closed=False, smooth=True, width=1.5, floors=27, style=GLASS)
    p.prism(south[:-slot], PY + 22, top, GREEN, closed=False, smooth=True, width=1.5, floors=27, style=GLASS)
    a, b = south[-slot - 1], south[-1]
    recess = Frame(a, b)
    if lod == 2:
        p.wall(a, b, PY + 22, top, DARK, GLASS, (0, 4), (0, 27), 27)
    else:
        # Loggias cut into the eastern edge, with pale slabs at every floor.
        f = recess
        p.face([f(0, PY + 22, -1.6), f(f.length - 0.4, PY + 22, -1.6), f(f.length - 0.4, top, -1.6), f(0, top, -1.6)],
               DARK, GLASS, [(0, 0), (4, 0), (4, 27), (0, 27)], 27)
        p.face([f(0, PY + 22, 0), f(0, PY + 22, -1.6), f(0, top, -1.6), f(0, top, 0)], METAL)
        for i in range(27 if fine else 14):
            y = PY + 22 + i * 4.11 * (1 if fine else 2)
            p.box(f, 0, f.length - 0.3, y, y + 0.4, -1.6, 0.25, STONE, "b")
    for x, z in (WEST, EAST):
        p.lathe(x, z, [(0.45, PY + 22), (0.45, top + 1.4), (0, top + 1.8)], 8 if fine else 5, METAL)
    p.cap(lens, top, ROOF)
    ring = offset(oriented(south[:-1] + north[:-1]), 0.12)
    p.prism(ring, top - 0.4, top + 1.3, METAL)
    p.prism(offset(ring, -0.5)[::-1], top, top + 1.3, METAL)
    if lod < 2:
        p.sweep(offset(ring, 0.02), top + 0.5, [(0, 0), (0.25, 0), (0.25, 0.3), (0, 0.3)], LIGHT)
    # Plant floor and the curved advertising screen over the western half.
    plant = footprint("parus", 300328721)
    p.prism(plant, top, PY + 137.6, METAL, ROOF, width=2.4, floors=1, style=PLAIN)
    screen = [q for q in offset(ring, -1.2) if q[0] < 163]
    k = max(range(len(screen)), key=lambda i: dist(screen[i], screen[i - 1]))
    screen = screen[k:] + screen[:k]
    for line in (screen, offset(screen, -0.7, False)[::-1]):
        p.prism(line, PY + 135.2, PY + 140.6, STEEL if line is screen else METAL, closed=False, smooth=True)
    p.face([(x, PY + 140.6, z) for x, z in screen + offset(screen, -0.7, False)[::-1]], METAL)
    if lod < 2:
        p.sweep(screen, PY + 140.2, [(0, 0), (0.25, 0), (0.25, 0.4), (0, 0.4)], LIGHT, closed=False)
        for a, b in edges(screen, False)[:: 2 if fine else 3]:
            p.beam((a[0], top, a[1]), (a[0], PY + 135.4, a[1]), 0.25, METAL)
    if fine:
        deck = Frame((146, 806), (178, 824))
        for i in range(8):
            p.box(deck, 2 + 4 * i, 4.6 + 4 * i, PY + 137.6, PY + 139.2, 3, 7, METAL, "u")
        railing(p, offset(ring, -0.8), top + 1.3, 0.8, 3, closed=True)
    mast(p, 149.5, 811, PY + 137.6, PY + 156, 1.7)

    # Pale stair pylon on the south side, tied to the sail by open landings.
    pylon = footprint("parus", 300328720)
    p.prism(pylon, PY + 18, PY + 137, METAL, METAL, smooth=False)
    if lod < 2:
        back = Frame((158.45, 838.65), (167.15, 848.15))
        for i in range(27 if fine else 13):
            y = PY + 23 + i * 4.11 * (1 if fine else 2)
            p.box(back, 7.6, 14.4, y, y + 0.45, -9.6, -1.5, STONE)
        for i in range(0, 28, 2 if fine else 4):
            p.box(back, 0.2, 12.6, PY + 22.4 + i * 4.11, PY + 22.6 + i * 4.11, -0.06, 0, STEEL, "b")

    # Seven storey podium with a glass nose.
    shell = footprint("parus", 23648473)
    bow = between(shell, (138.21, 786.3), (122.6, 803.47))
    nose = smooth_line(bow, [1.8, 3.5, 7][lod])
    for a, b in edges(nose, False):
        low = min(ground(*a), ground(*b)) - 1
        n = dist(a, b) / 1.5
        p.wall(a, b, low, PY + 6.5, "landmark_granite")
        p.wall(a, b, PY + 6.5, PY + 21, BLUE, GLASS, (0, n), (0, 4), 4, True)
        p.wall(a, b, PY + 21, PY + 22, METAL)
        if fine and b[1] < 803:
            p.wall(lerp(a, b, 0.12), lerp(a, b, 0.88), PY + 1.4, PY + 5, DARK)
    for a, b in edges(shell):
        if a in bow and b in bow:
            continue
        low = min(ground(*a), ground(*b)) - 1
        f = Frame(a, b)
        n = max(1, round(f.length / 5.2))
        n2 = max(1, round(f.length / 1.5))
        p.wall(a, b, low, PY + 1, "landmark_granite")
        p.wall(a, b, PY + 1, PY + 5.2, DARK, GLASS, (0, n), (0, 1), 1)
        if f.length > 8:
            wide = f.length / n * 0.68
            p.openings(f, 0, f.length, PY + 5.2, PY + 17, cells(0, f.length, n, wide),
                       [(PY + 6.2 + 3.8 * i, PY + 8.6 + 3.8 * i) for i in range(3)], STONE, 0.4, reveal=METAL)
        else:
            p.wall(a, b, PY + 5.2, PY + 17, STONE)
        p.wall(a, b, PY + 17, PY + 21, BLUE, GLASS, (0, n2), (0, 1), 1)
        p.wall(a, b, PY + 21, PY + 22, METAL)
    p.cap(shell, PY + 22, ROOF)
    if lod < 2:
        full = oriented(nose[:-1] + between(shell, (122.6, 803.47), (138.21, 786.3))[:-1])
        p.sweep(full, PY + 21, [(0, 0), (0.9, 0.15), (0.9, 0.8), (0, 1.0)], METAL)
        p.sweep(full, PY + 5, [(0, 0), (0.6, 0.05), (0.6, 0.5), (0, 0.6)], STEEL)
        railing(p, offset(full, -0.6), PY + 22, 1.1, 4, closed=True)
        front = Frame((125.04, 808.46), (184.91, 871.87))
        # Glazed entrance hall with the wordmark on polished bars.
        p.box(front, 24, 38, PY + 1.2, PY + 11.5, 0, 0.35, DARK, "bu")
        p.text("ПАРУС", front, 31, PY + 7.2, 1.9, "landmark_signage_blue", 0.3, 0.75)
        p.box(front, 23, 39, PY + 11.5, PY + 12.1, 0, 3.4, METAL)
    if fine:
        for y in (7.0, 9.1):
            p.box(front, 25, 37, PY + y, PY + y + 0.12, 0.4, 0.6, "landmark_gold")
        for u in (24.0, 28.6, 33.4, 38.0):
            p.box(front, u - 0.35, u + 0.35, PY - 1, PY + 11.5, 0, 0.8, "landmark_granite", "bu")
        for u in (28, 31, 34):
            x, z = front.plan(u, 1.0)
            y = ground(x, z)
            p.lathe(x, z, [(1.3, y - 0.4), (1.3, y + 2.6), (1.4, y + 2.6), (1.4, y + 2.9), (0, y + 2.9)], 12, DARK)
        for i in range(6):
            p.box(front, 62 + 0, 66, PY + 22, PY + 24, -8 - 5 * i, -5 - 5 * i, METAL, "u")
    return p


def parus_collider():
    p = Part("parus_collider", 2)
    m = STONE
    p.prism(footprint("parus", 23648473), 55, PY + 22, m, m)
    lens = footprint("parus", 300328722)
    p.prism(lens, PY + 22, PY + 133.1, m, m)
    p.prism(footprint("parus", 300328721), PY + 133.1, PY + 137.6, m, m)
    p.prism(footprint("parus", 300328720), PY + 18, PY + 137, m, m)
    p.box(Frame((158.45, 838.65), (167.15, 848.15)), 7.6, 14.4, PY + 22, PY + 130, -9.6, -1.5, m, "u")
    return p


MODELS = {"gulliver": (gulliver, gulliver_collider), "parus": (parus, parus_collider)}
