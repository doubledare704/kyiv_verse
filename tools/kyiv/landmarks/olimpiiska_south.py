"""Houses between Saksahanskoho and Fizkultury: Velyka Vasylkivska 47-80, Zhylianska and Antonovycha, from photographs."""

import math

from khreshchatyk_baseina import glazed
from khreshchatyk_kit import BLACK, BROWN, GLASS_PANE, WHITE, pilasters
from khreshchatyk_south import corbels, erker, facade, hood, hull, ledge, pane, quad
from khreshchatyk_vasylkivska import board, ivy, portal, storeys
from kit import MASONRY, PALETTE, Frame, cells, edges, ground
from maidan import GRANITE, ROOF, balcony, lowest, slope_roof
from olimpiiska_kit import C, front, fronts_of, lid, narrow, pavement, resolve, ring_of, roofline, sides_of, yard_wall

SOUTH = dict(minted="7dbd9d", mintwhite="d3e2d6", bluehouse="8ea5ba", bluetrim="c2ccd6", lilac="a3a1b0", lilacdark="7f7e90", peach="d8a258",
             khaki="a5936f", chestnut="7d6a50", taupebrick="98836f", blush="c9adab", redbrick="a4513a", salmonyard="c9805f", slab="d9cfae",
             smoke="7f7d80", strawy="d8cb93", limewall="82ad6c",
             warmbrick="c99c66", darkcornice="5c422c", fascia_blue="2b5fa3", peach76="f0b98d",
             tralle_wood="522624", tralle_panel="c9b493", pub_tile="9b3d2b",
             schoolcream="d5cebc", schooltrim="e3ded0", schoolroof="73493d",
             slabcream="d8cda6", slabgrey="888b90", veneto_blue="2f5b93", privat_green="3c8f43", himalaya_red="b8402e")
PALETTE.update({f"landmark_paint_ol_{k}": v for k, v in SOUTH.items()})
C.update({k: f"landmark_paint_ol_{k}" for k in SOUTH})


def dress(way, *parts, per=None, **spec):
    """A house with parts beyond the kit: (build, collider). `per` {number: keys} changes single street walls.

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
    return build, lambda p: hull(p, ring_of(way), roofline(way, spec))


def stacks(spots, skins, out=1.1, k=0):
    """Columns of glazed balconies: (position 0..1, width, first and last upper storey)."""
    def part(p, frames, o):
        f = frames[k]
        for i, (at_, width, first, last) in enumerate(spots):
            c = min(max(f.length * at_, width / 2 + 0.05), f.length - width / 2 - 0.05)
            if p.lod:
                # One glazed box per column is enough beyond the closest level.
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
        f = frames[k]
        for at_, width, floors in spots:
            c = min(max(f.length * at_, width / 2 + 0.05), f.length - width / 2 - 0.05)
            for j in floors:
                balcony(p, f, c, width, o["base"] + o["low_height"] + o["pitch"] * j + 0.1, BLACK, C[o["trim"]], 1.0)
    return part


def arcade(n, half, spring=2.2, k=0):
    """Ground floor of glazed round arches."""
    def part(p, frames, o):
        f = frames[k]
        g, top = Frame(f.plan(0, 0.5), f.plan(f.length, 0.5)), o["base"] + o["low_height"]
        p.box(f, 0, f.length, o["base"] - 2, top, 0, 0.5, C[o["wall"]], "bfu", C[o["trim"]])
        for i in range(n):
            portal(p, g, f.length * i / n, f.length * (i + 1) / n, top, half, spring, C[o["wall"]], C[o["trim"]])
    return part


def oriels(spots, width, first, floors, k=0):
    """Canted bay windows hung on the upper storeys."""
    def part(p, frames, o):
        f = frames[k]
        for at_ in spots:
            erker(p, f, f.length * at_, width, 0.9, 0.7, o["base"] + o["low_height"] + o["pitch"] * first + 0.3, floors, o["pitch"] - 0.15,
                  C[o["wall"]], C[o["trim"]], rail=False)
    return part


def strips(way, step=6.0, width=0.8, mat="white"):
    """White lesenes and a frieze around a brick yard building."""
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


def turret(p, frames, o):
    """Rounded corner bay with an arched lantern storey under a silver onion dome."""
    f, wall, trim, top = frames[0], C["bluehouse"], C["bluetrim"], o["eaves"]
    x, z = f.plan(f.length - 1.2, -1.2)
    n, r = [12, 8, 6][p.lod], 2.7
    if p.lod == 2:
        p.lathe(x, z, [(r, o["base"] + 4.2), (r, top + 5.1)], n, wall, False)
        p.lathe(x, z, [(r, top + 5.1), (r * 0.9, top + 7.2), (0, top + 10.5)], n, C["tin"])
        return
    p.lathe(x, z, [(r * 0.6, o["base"] + 4.2), (r, o["base"] + 5.0), (r, top + 0.2), (r + 0.5, top + 0.4), (r + 0.5, top + 0.8), (r, top + 0.9),
                   (r, top + 4.2), (r + 0.5, top + 4.5), (r + 0.5, top + 5.0), (r * 0.9, top + 5.1)], n, wall, False)
    p.lathe(x, z, [(r * 0.95, top + 5.1), (r * 1.05, top + 6.0), (r * 0.9, top + 7.2), (r * 0.5, top + 8.2), (r * 0.25, top + 8.7), (r * 0.25, top + 9.8),
                   (r * 0.4, top + 10.2), (r * 0.15, top + 10.8), (0, top + 12.2)], n, C["tin"])
    for i in range(8):
        a = math.pi / 4 * i
        q = lambda s: (x + r * math.cos(a) - s * math.sin(a), z + r * math.sin(a) + s * math.cos(a))
        g = Frame(q(0.7), q(-0.7))
        for y, h in [(top + 1.5, 2.2)] + [(o["base"] + o["low_height"] + o["pitch"] * j + 0.9, 1.9) for j in range(o["floors"] - 1)]:
            pane(p, g, 0.2, 1.2, y, y + h, 0.08)
            p.box(g, 0.05, 1.35, y + h, y + h + 0.25, 0, 0.22, trim, "b")


def shop_strip(top, mat, value=None, ink="white", span=(0, 1), size=0.9, k=0):
    """One continuous fascia over the shops."""
    def part(p, frames, o):
        f = frames[k]
        y = o["base"] + top
        board(p, f, f.length * span[0], f.length * span[1], y, y + 0.9, C[mat], None, out=0.35)
        if value:
            c = f.length * sum(span) / 2
            board(p, f, c - 3.6, c + 3.6, y - 0.2, y + 2.0, C["wine"], value, size, C[ink], 0.35)
    return part


def fire_wall(way, x, z, mat):
    """Blank end wall over a windowed one."""
    def part(p, frames, o):
        f = min((Frame(*e) for e in edges(ring_of(way))), key=lambda f: math.dist(f.plan(f.length / 2), (x, z)))
        quad(p, f, 0, f.length, o["base"] + o["low_height"], o["eaves"], C[mat], 0.05)
    return part


def creeper(way):
    def part(p, frames, o):
        for e in edges(ring_of(way)):
            f = Frame(*e)
            ivy(p, f, [(0, min(f.length, 16), o["base"] + 2, o["eaves"] - 1, 150)], round(f.length))
    return part


MINT = dict(style="tenement", floors=4, wall="minted", trim="mintwhite", window=(1.2, 2.1, 0.8), crowns=("flat", "ledge", "arch"),
            decor="courses quoins corbels", roof="copper", rise=1.2)
BLUE = dict(style="tenement", floors=4, wall="bluehouse", trim="bluetrim", crowns=("ledge", "pediment", "flat"),
            decor="courses pilasters aprons corbels", roof="tin")

# Low grey pavilions, stairs and vents on the square in front of the stadium.
PAVILIONS = (13240054, 13240055, 503265458, 503265461, 377517174, 377517175, 283970774, 503265450, 490725455, 166436081, 166479384, 166482073, 147542319, 166684617)

HOUSES = {
    # Velyka Vasylkivska, even side
    50725385: dict(style="tenement", floors=4, wall="mauve", trim="white", low="ash", groups=(2, 3, 2), crowns=("ledge", "flat", "arch"),
                   decor="courses pilasters corbels aprons", crests=[(0.5, 2.4, "block")], fascia="black"),
    45775295: dict(style="stalin", floors=7, wall="khaki", trim="khaki", low="khaki", low_height=3.8, pitch=3.0, decor="courses", cornice=0.6,
                   window=(1.5, 1.5, 0.9), roof="tin", rise=1.2,
                   balconies=[(0, range(1, 6), "glazed", 2.8), (2, (0, 2, 3), "iron", 2.8), (-1, range(0, 6), "glazed", 2.8), (-3, (1, 3, 4), "glazed", 2.8)]),
    161193824: dict(MINT, groups=(3, 3, 0, 3, 3, 0), crests=[(0.44, 3.2, "gable"), (0.94, 1.9, "gable")],
                    balconies=[(6, (1, 2), "glazed", 2.8), (-1, (0, 1), "iron", 3.0), (-1, (2,), "glazed", 3.0)]),
    73385859: dict(MINT, groups=(1, 2, 1, 1, 2, 3), crests=[(0.05, 1.3, "arc"), (0.45, 1.4, "gable")],
                   balconies=[(1, (0, 1, 2), "iron", 4.6), (5, (0, 1), "iron", 4.6), (5, (2,), "glazed", 4.6)], awning="cream"),
    # Velyka Vasylkivska, odd side
    162182197: dict(style="stalin", floors=5, wall="strawy", trim="cream", low="rose", decor="quoins courses", cornice=0.6, roof="tin",
                    balconies=[(1, (0, 1, 2), "iron"), (-2, (0, 1, 2), "iron")]),
    50574457: dict(style="yard", floors=4, wall="slab", trim="pearl"),
    # The mapped church is an abandoned building site; aerial photographs show low brick shells.
    113835542: dict(style="shed", floors=1, top=4.8, wall="buffbrick", trim="ash"),
    **{way: dict(style="shed", floors=1, wall="ash", trim="pearl") for way in PAVILIONS},
    166344318: dict(style="office", floors=2, wall="ash", trim="pearl"),
    45776516: dict(style="shed", floors=1, top=6.0, wall="pearl", trim="ash"),
    # Zhylianska
    161193820: dict(BLUE, groups=(3, 0, 3, 3), crests=[(0.33, 1.7, "arc")], balconies=[(1, (0, 1), "iron", 5.0), (5, (0, 1), "iron", 5.0)]),
    161193828: dict(style="tenement", floors=4, wall="peach", trim="cream", low="cream", groups=(1, 3, 1, 1, 3, 2), crowns=("flat", "ledge", "arch"),
                    decor="courses pilasters aprons corbels", crests=[(0.45, 2.6, "arc")],
                    balconies=[(2, (0, 1, 2), "iron", 3.6), (7, (0, 1, 2), "iron", 4.4)]),
    73385833: dict(style="tenement", floors=4, decor="courses pilasters", crowns=("flat", "ledge", "flat")),
    161193830: dict(style="stalin", floors=6, wall="smoke", trim="graphite", low="graphite", groups=(2, 4, 4, 2), crowns=(None, None, None, None, "arch"),
                    decor="courses pilasters", cornice=0.8, roof="tin"),
    # Antonovycha
    45775301: dict(style="office", floors=8, wall="white", trim="white", low="ash", window=(2.5, 1.5, 1.1)),
    161208074: dict(style="tower", floors=31, wall="cream", trim="white"),
    113849512: dict(style="office", floors=7, wall="taupebrick", trim="taupebrick", low="chestnut", window=(1.3, 1.9, 0.9), step=2.6, decor="pilasters",
                    crests=[(0.25, 4.0, "arc"), (0.75, 4.0, "arc")]),
    # Fizkultury
    45775296: dict(style="soviet", floors=14, wall="pearl", trim="white", window=(1.5, 1.6, 0.8)),
}

def _vasylkivska_74_signs(p, frames, o):
    """#74: split blue fascia on Velyka Vasylkivska + corner wrap onto Fizkultury."""
    f, y = frames[0], o["base"] + 3.45
    split = f.length * 0.62
    board(p, f, 0.05, split - 0.05, y, y + 0.95, C["fascia_blue"], "ПІЛЬМЕНІ ВАРЕНИКИ", 0.34, WHITE, out=0.35)
    board(p, f, split + 0.05, f.length - 0.05, y, y + 0.95, C["fascia_blue"], "ЛОМБАРД", 0.36, WHITE, out=0.35)
    ledge(p, f, 0, f.length, o["eaves"] - 0.08, 0.45, 0.85, C["darkcornice"])
    if len(frames) > 1:
        g = frames[1]
        board(p, g, 0.05, min(g.length, 6.2), y, y + 0.95, C["fascia_blue"], "КОМІСІЙНА ТЕХНІКА", 0.28, WHITE, out=0.35)
        ledge(p, g, 0, g.length, o["eaves"] - 0.08, 0.45, 0.85, C["darkcornice"])


def _vasylkivska_76_detail(p, frames, o):
    """#76: black MAFIA restaurant fascia, central 4F arched window, mixed brown/white glazed balconies."""
    f, base, low, pitch = frames[0], o["base"], o["low_height"], o["pitch"]
    # Continuous dark black ground-floor MAFIA fascia across the street front.
    fy0, fy1 = base + 3.35, base + low + 0.1
    board(p, f, 0.0, f.length, fy0, fy1, BLACK, None, out=0.38)
    board(p, f, 0.05, f.length * 0.38, fy0 + 0.1, fy1 - 0.05, BLACK, "італійська кухня", 0.38, WHITE, out=0.40)
    board(p, f, f.length * 0.38, f.length * 0.62, fy0 + 0.05, fy1, BLACK, "MAFIA", 0.56, WHITE, out=0.42)
    board(p, f, f.length * 0.62, f.length - 0.05, fy0 + 0.1, fy1 - 0.05, BLACK, "японська кухня", 0.38, WHITE, out=0.40)
    # Central 4F arched window highlight between the main pilasters.
    c = f.length * 0.5
    top_y = base + low + pitch * 2
    hood(p, f, c - 0.95, c + 0.95, top_y + 2.05, 0.95, C["mintwhite"], 0.24, 0.18)
    # Left stack (2F solid peach balcony, 3F & 4F brown glazed balconies).
    left_c = f.length * 0.21
    p.box(f, left_c - 1.5, left_c + 1.5, base + low + 0.1, base + low + 1.15, 0, 1.0, C["peach76"], "bu", C["mintwhite"])
    for j in (1, 2):
        y = base + low + pitch * j + 0.1
        if p.lod:
            p.box(f, left_c - 1.5, left_c + 1.5, y, y + min(2.6, pitch - 0.2), 0, 1.05, BROWN, "b")
        else:
            glazed(p, f, left_c, 3.0, y, min(2.6, pitch - 0.2), C["peach76"], BROWN, 1.05)
    # Right stack (2F & 3F white glazed balconies, 4F iron-railed balcony).
    right_c = f.length * 0.79
    for j in (0, 1):
        y = base + low + pitch * j + 0.1
        if p.lod:
            p.box(f, right_c - 1.5, right_c + 1.5, y, y + min(2.6, pitch - 0.2), 0, 1.05, WHITE, "b")
        else:
            glazed(p, f, right_c, 3.0, y, min(2.6, pitch - 0.2), C["mintwhite"], WHITE, 1.05)
    balcony(p, f, right_c, 3.0, base + low + pitch * 2 + 0.1, BLACK, C["mintwhite"], 1.0)


def _build_76a(p):
    """#76-A (633421221): 1F dark burgundy-brown wooden pub pavilion ТРАЛЛЕБУС with red-tile sloped roof."""
    ring = ring_of(633421221)
    base = pavement(fronts_of(633421221))
    top = base + 3.45
    wall, panel, tile = C["tralle_wood"], C["tralle_panel"], C["pub_tile"]
    for i, e in enumerate(edges(ring)):
        f = Frame(*e)
        y0 = lowest(*e)
        quad(p, f, 0, f.length, y0, base + 0.08, GRANITE)
        if i == 3:
            # Back end tucked against courtyard.
            quad(p, f, 0, f.length, base + 0.08, top, wall)
            continue
        quad(p, f, 0, f.length, base + 0.08, base + 1.05, panel)
        quad(p, f, 0, f.length, base + 1.05, top, wall)
        n_win = max(1, round((f.length - 0.4) / 1.55))
        for a, b in cells(0.25, f.length - 0.25, n_win, min(1.25, (f.length - 0.5) / n_win - 0.22)):
            pane(p, f, a, b, base + 1.15, base + 2.55, 0.06, mat=GLASS_PANE)
            p.box(f, a - 0.05, b + 0.05, base + 1.05, base + 1.15, 0, 0.1, wall, "b")
            p.box(f, a - 0.05, b + 0.05, base + 2.55, base + 2.68, 0, 0.1, wall, "b")
        if i == 1:
            # Street-facing fascia sign.
            board(p, f, 0.08, f.length - 0.08, base + 2.75, top - 0.05, WHITE, "ТРАЛЛЕБУС", 0.30, BLACK, out=0.22)
        elif f.length > 6:
            # Side-facing visible pub signage near the street corner.
            u_mid = f.length * (0.25 if i == 2 else 0.75)
            board(p, f, max(0.2, u_mid - 2.6), min(f.length - 0.2, u_mid + 2.6), base + 2.75, top - 0.05, WHITE, "ТРАЛЛЕБУС", 0.36, BLACK, out=0.20)
        ledge(p, f, 0, f.length, top - 0.05, 0.2, 0.22, wall)
    wing = narrow(ring)
    slope_roof(p, ring, top + 0.15, min(1.3, wing * 0.45), 1.6, tile)


def _build_78(p):
    """#78 (45775303): 3F cream neoclassical school set back behind trees, arched ground openings, dark red-brown hipped roof."""
    ring = ring_of(45775303)
    base = pavement(edges(ring))
    low_h, pitch = 4.8, 4.2
    top = base + low_h + pitch * 2
    wall, trim, roof = C["schoolcream"], C["schooltrim"], C["schoolroof"]
    for i, e in enumerate(edges(ring)):
        f = Frame(*e)
        y0 = lowest(*e)
        L = f.length
        quad(p, f, 0, L, y0, base + 0.9, GRANITE)
        if L < 5.0:
            quad(p, f, 0, L, base + 0.9, top, wall)
            continue
        m = max(2, round((L - 1.2) / 3.4))
        cols = cells(0.9, L - 0.9, m, min(1.55, (L - 1.8) / m - 0.9))
        # Ground floor: arched openings on main exterior facades (south 0, east 1, north 2).
        if i in (0, 1, 2) and p.lod < 2:
            for a, b in cols:
                c = (a + b) / 2
                half = (b - a) / 2
                p.arch(f, a - 0.6, b + 0.6, base + 0.9, base + low_h, a, b, base + 3.0, wall, 0.35, pane=GLASS_PANE)
                hood(p, f, a, b, base + 3.0, half, trim, 0.18, 0.12)
            # Fill gaps between arched bays cleanly.
            quad(p, f, 0, cols[0][0] - 0.5, base + 0.9, base + low_h, wall)
            quad(p, f, cols[-1][1] + 0.5, L, base + 0.9, base + low_h, wall)
        else:
            facade(p, f, 0, L, [(base + 0.9, base + low_h, cols, base + 1.6, base + 3.9, "flat")], wall, trim, trim)
        # Upper 2 floors: crisp neoclassical rectangular windows with pilasters.
        facade(p, f, 0, L, storeys(base + low_h, pitch, 2, cols, 0.95, 2.35, ("ledge", "flat")), wall, trim, trim)
        if p.lod < 2:
            ledge(p, f, 0, L, base + low_h - 0.12, 0.32, 0.25, trim)
            ledge(p, f, 0, L, base + low_h + pitch - 0.1, 0.22, 0.16, trim)
            marks = [0.4, *[L * j / max(2, round(L / 10)) for j in range(1, max(2, round(L / 10)))], L - 0.4]
            pilasters(p, f, marks, 0.55, base + low_h + 0.1, top - 0.2, 0.18, trim)
            corbels(p, f, 0.2, L - 0.2, top - 0.45, 0.75, 0.22, 0.4, 0.35, trim)
        ledge(p, f, 0, L, top - 0.1, 0.55, 0.6, trim)
    wing = narrow(ring)
    slope_roof(p, ring, top + 0.35, min(4.2, wing * 0.42), 3.4, roof)


def _build_80(p):
    """#80 (45776495): 9F Soviet slab with alternating vertical cream ceramic columns & grey horizontal ribbon bands, no protruding street balconies."""
    ring = ring_of(45776495)
    base = pavement(fronts_of(45776495))
    low_h, pitch, floors = 4.2, 2.95, 9
    top = base + low_h + pitch * (floors - 1)
    cream, grey = C["slabcream"], C["slabgrey"]
    for i, e in enumerate(edges(ring)):
        f = Frame(*e)
        y0, L = lowest(*e), f.length
        if i == 1:
            # Main street front (south -> north): ground-floor shops + 9 alternating cream/grey vertical zones.
            quad(p, f, 0, L, y0, base + 0.15, GRANITE)
            quad(p, f, 0, L, base + 0.15, base + low_h, BLACK)
            # Glazed ground-floor shop windows along the whole length.
            for a, b in cells(0.4, L - 0.4, 12, 3.0):
                pane(p, f, a, b, base + 0.35, base + 3.05, 0.08, mat=GLASS_PANE)
            # Accurate ground-floor fascias matching photo left-to-right (south -> north).
            fy0, fy1 = base + 3.1, base + low_h - 0.08
            board(p, f, 0.1, L * 0.21, fy0, fy1, BLACK, "КРАСА", 0.34, WHITE, out=0.22)
            board(p, f, L * 0.21, L * 0.34, fy0, fy1, C["himalaya_red"], "ГІМАЛАЇ", 0.36, WHITE, out=0.24)
            board(p, f, L * 0.34, L * 0.61, fy0, fy1, WHITE, "ВЕНЕТО", 0.42, C["veneto_blue"], out=0.24)
            board(p, f, L * 0.61, L * 0.77, fy0, fy1, C["himalaya_red"], "ПРОДУКТИ", 0.32, WHITE, out=0.22)
            board(p, f, L * 0.77, L - 0.1, fy0, fy1, WHITE, "PrivatBank", 0.38, C["privat_green"], out=0.24)
            # Upper floors: alternating vertical cream ceramic-tile columns and grey horizontal ribbon bands.
            n_zones = 9  # 5 grey ribbon bays alternating with 4 cream ceramic columns (+ narrow corner strips)
            margin = 0.75
            zone_w = (L - 2 * margin) / n_zones
            quad(p, f, 0, margin, base + low_h, top, cream)
            quad(p, f, L - margin, L, base + low_h, top, cream)
            for z in range(n_zones):
                u0 = margin + z * zone_w
                u1 = u0 + zone_w
                mat = grey if z % 2 == 0 else cream
                quad(p, f, u0, u1, base + low_h, top, mat)
                if p.lod == 2:
                    continue
                for j in range(floors - 1):
                    y_sill = base + low_h + j * pitch + 0.85
                    y_head = base + low_h + j * pitch + 2.35
                    if p.lod == 0:
                        pane(p, f, u0 + 0.18, u1 - 0.18, y_sill, y_head, 0.06, max(2, round(zone_w / 1.15)), mat=GLASS_PANE)
                    else:
                        pane(p, f, u0 + 0.2, u1 - 0.2, y_sill, y_head, 0.05, 1, mat=GLASS_PANE)
            p.box(f, 0, L, top, top + 0.75, -0.25, 0.22, cream, "blr" if p.lod == 2 else "b")
        elif i == 2:
            # North gable wall facing #78: blank cream ceramic tile + narrow rear corner glazed stack.
            quad(p, f, 0, L, y0, top + 0.75, cream)
            if p.lod < 2:
                board(p, f, 0.2, min(5.5, L * 0.4), base + 3.1, base + low_h - 0.08, WHITE, "PrivatBank", 0.30, C["privat_green"], out=0.20)
                stack_u0, stack_u1 = L * 0.78, L - 0.45
                for j in range(floors - 1):
                    vy = base + low_h + j * pitch
                    pane(p, f, stack_u0, stack_u1, vy + 0.35, vy + pitch - 0.35, 0.06, 2, mat=GLASS_PANE)
                    p.box(f, stack_u0 - 0.06, stack_u1 + 0.06, vy, vy + 0.35, 0, 0.12, grey, "b")
        elif i == 0:
            # South party wall.
            quad(p, f, 0, L, y0, top + 0.75, cream)
        else:
            # West courtyard facade.
            if p.lod:
                quad(p, f, 0, L, y0, top + 0.75, cream, style=MASONRY, floors=floors,
                     uv=[(0, 0), (max(1, round(L / 3.4)), 0), (max(1, round(L / 3.4)), floors), (0, floors)])
            else:
                cols = cells(0.9, L - 0.9, max(2, round((L - 1.8) / 3.2)), 1.55)
                quad(p, f, 0, L, y0, base + low_h, cream)
                facade(p, f, 0, L, storeys(base + low_h, pitch, floors - 1, cols, 0.85, 1.55, None), cream, grey, None)
                p.box(f, 0, L, top, top + 0.75, -0.25, 0.15, cream, "b")
    p.cap(ring, top + 0.15, ROOF)


MODELED = {
    220891260: dress(220891260, _vasylkivska_74_signs, style="stalin", floors=5, wall="warmbrick", trim="ash", low="warmbrick",
                     groups=[(6,), (5,)], decor="courses", window=(1.4, 1.75, 0.85), roof="tin", cornice=0.85,
                     ground=["sssssd", "ssssd"]),
    45776488: dress(45776488, _vasylkivska_76_detail, style="tenement", floors=4, wall="peach76", trim="mintwhite", low="black",
                    groups=[(3, 0, 3)], crowns=("flat", "ledge", "arch"), window=(1.5, 2.2, 0.75),
                    decor="courses pilasters aprons corbels", roof="tin", cornice=0.75, ground=["ssssss"]),
    633421221: (_build_76a, lambda p: hull(p, ring_of(633421221), pavement(fronts_of(633421221)) + 4.8)),
    45775303: (_build_78, lambda p: hull(p, ring_of(45775303), pavement(edges(ring_of(45775303))) + 15.0)),
    45776495: (_build_80, lambda p: hull(p, ring_of(45776495), pavement(fronts_of(45776495)) + 28.4)),
    50725373: dress(50725373, stacks([(0.06, 6.2, 0, 7), (0.34, 6.2, 0, 7), (0.64, 6.2, 0, 7), (0.94, 6.2, 0, 7)], ("umber", "black", "chestnut")),
                    shop_strip(3.6, "steel", "КАЗКА НОВА", "butter", size=0.8), style="soviet", floors=9, wall="slab", trim="pearl", low="ash", low_height=4.6,
                    step=2.9, ground="ssssssdsssssss"),
    50725378: dress(50725378, stacks([(0.5, 12.0, 3, 3)], ("pearl",), 0.9), arcade(4, 1.6), railed([(0.25, 2.8, (1, 2)), (0.75, 2.8, (1,))]),
                    style="stalin", floors=6, wall="chestnut", trim="khaki", pitch=3.1, decor="courses corbels", roof="flat", ground="xxxx"),
    50725375: dress(50725375, oriels((0.17, 0.5, 0.83), 3.6, 2, 2), arcade(6, 2.0), railed([(0.17, 3.4, (0, 1)), (0.83, 3.4, (0, 1))]),
                    style="stalin", floors=5, wall="chestnut", trim="khaki", decor="courses corbels", roof="flat", cornice=0.6, ground="xxxxxx"),
    113835539: dress(113835539, stacks([(0.13, 3.2, 3, 5), (0.68, 3.4, 2, 5), (0.91, 3.6, 2, 5)], ("pearl", "white", "ash")),
                     railed([(0.13, 3.2, (0, 1, 2)), (0.33, 3.0, (0, 1, 2, 3, 4)), (0.68, 3.4, (0, 1)), (0.91, 3.6, (0, 1))]),
                     style="stalin", floors=7, wall="strawy", trim="pearl", low="stone", pitch=3.05, window=(1.3, 1.6, 0.9), decor="", cornice=0.3, roof="flat",
                     crests=[(0.5, 2.2, "arc")]),
    73385829: dress(73385829, turret, **BLUE, groups=[(2, 3, 0, 2), (2, 2)], crests=[(0.62, 1.7, "arc")],
                    balconies=[(1, (0, 1), "iron", 4.6), (3, (0, 1, 2), "iron", 3.0)]),
    113835565: dress(113835565, stacks([(0.27, 4.4, 1, 2), (0.71, 4.8, 0, 2)], ("black", "graphite"), 1.0, k=1), railed([(0.27, 4.4, (0,))], k=1),
                     per={0: dict(crests=())}, style="tenement", floors=4, wall="blush", trim="white", low="lemon", groups=[(1,), (1, 0, 2, 0, 1)],
                     crowns=("pediment", "ledge", "arch"), decor="courses pilasters quoins corbels", back="strawy",
                     crests=[(0.07, 1.2, "gable"), (0.49, 2.0, "arc"), (0.92, 1.4, "arc")], ground=["x", "sdeass"], signs=(None, None, "Gold.ua")),
    148092676: dress(148092676, stacks([(0.16, 6.2, 0, 0), (0.84, 6.2, 0, 0)], ("white", "chestnut")), railed([(0.5, 8.0, (1,))]),
                     style="tenement", floors=3, wall="pearl", trim="white", low="pearl", back="limewall", groups=(2, 3, 2), crowns=("arch", "flat"),
                     window=(1.5, 2.6, 0.5), decor="courses pilasters corbels balusters", crests=[(0.16, 3.4, "block"), (0.84, 3.4, "block")], ground="ssxasd"),
    73385834: dress(73385834, railed([(0.15, 5.6, (1, 2)), (0.41, 5.6, (0, 1, 2)), (0.69, 5.6, (0, 1)), (0.94, 3.0, (0, 1))]),
                    stacks([(0.69, 5.6, 2, 2)], ("green",)), style="tenement", floors=4, wall="lilac", trim="white", low="lilacdark",
                    groups=(1, 4, 0, 4, 3, 4, 0, 2), crowns=("flat", "ledge", "pediment"), decor="courses pilasters aprons corbels keystones",
                    crests=[(0.04, 1.4, "arc"), (0.3, 1.5, "arc"), (0.58, 2.2, "arc"), (0.86, 1.5, "arc")]),
    147541990: dress(147541990, strips(147541990), style="yard", floors=3, wall="redbrick", trim="white"),
    877421026: dress(877421026, strips(877421026, 5.0, 0.6), style="yard", floors=5, wall="salmonyard", trim="white"),
    877422619: dress(877422619, strips(877422619, 5.0, 0.5, "strawy"), style="yard", floors=4, wall="butter"),
    161190196: dress(161190196, creeper(161190196), fire_wall(161190196, -667, 1472, "ash"), style="soviet", floors=6, wall="ash", trim="ash", low="ash", ground="wwwwwwewwwdsww"),
    52305821: dress(52305821, shop_strip(4.4, "white", span=(0.08, 0.92)), style="office", floors=2, wall="pearl", trim="ash", low="pearl",
                    low_height=6.0, top=11.0, window=(2.6, 1.2, 1.6), decor="", ground="xxxxxsdsxxxxxxx", signs=("Comfy",)),
}
