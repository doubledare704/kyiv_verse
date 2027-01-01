"""Hero landmark builders for the Hrushevskoho -> Sahaidachnoho corridor,
modeled from the Wikimedia Commons street-level photo analysis.
"""

from __future__ import annotations

import math

from hrushevskoho_podil_kit import C, PLAN, base_level, base_y, box_building, ring_of
from khreshchatyk_south import hull
from kit import Frame, Part, edges, elevation, ground


def _centroid(ring):
    return sum(x for x, _ in ring) / len(ring), sum(z for _, z in ring) / len(ring)


def _longest_front(ring):
    best = max(edges(ring), key=lambda ab: math.hypot(ab[1][0] - ab[0][0], ab[1][1] - ab[0][1]))
    return Frame(best[0], best[1], 0)


def hotel_kyiv(p: Part, way=32554567):
    """#26/1 Hotel Kyiv: 2-storey light grey stone podium + 20-storey precast concrete grid slab."""
    ring = ring_of(way)
    y0 = base_level(ring)
    pod_top = y0 + 7.2
    top = y0 + 66.0
    box_building(p, ring, top, C["hotel_concrete"], C["hotel_podium"], C["dark_mansard"], C["hotel_podium"], floors=20)
    if p.lod < 2:
        f = _longest_front(ring)
        p.box(f, 0, f.length, y0 - 1.5, pod_top, -0.2, 0.8, C["hotel_podium"], "")
        if p.lod == 0:
            p.text("ГОТЕЛЬ КИЇВ", f, f.length / 2, top - 2.6, 1.8, C["charcoal_plinth"], 0.15, 0.35)


def halperin_mansion(p: Part, way=32554516):
    """#22 Halperin Mansion: turquoise-teal stucco, cream trim, silver-grey scalloped mansard cupola."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 8.6
    box_building(p, ring, top, C["halperin_teal"], C["halperin_cream"], C["zinc_dome"], C["granite"], floors=2)
    cx, cz = _centroid(ring)
    p.lathe(cx, cz, [(3.6, top), (3.1, top + 2.2), (1.4, top + 4.1), (0.18, top + 6.2), (0.01, top + 7.0)], 10 if p.lod == 0 else 6, C["zinc_dome"])


def verkhovna_rada(p: Part, way=2530104):
    """#5 Verkhovna Rada: warm ivory neoclassical parliament with ribbed steel-glass dome."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 16.5
    box_building(p, ring, top, C["rada_ivory"], C["white"], C["steel"], C["granite"], floors=3)
    cx, cz = _centroid(ring)
    p.lathe(cx, cz, [(16.0, top), (15.0, top + 2.8), (11.5, top + 7.8), (5.5, top + 11.2), (0.6, top + 12.2), (0.3, top + 18.0), (0.01, top + 18.2)], 16 if p.lod == 0 else 8, C["steel"])


def mariinskyi_palace(p: Part, way=15053407):
    """Mariinskyi Palace: turquoise-aqua Elizabethan Baroque stucco with cream pilasters."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 11.2
    box_building(p, ring, top, C["mariinskyi_aqua"], C["mariinskyi_cream"], C["zinc_dome"], C["white"], floors=2)


def cabinet_of_ministers(p: Part, way=963009179):
    """#12/2 Cabinet of Ministers: monumental dark granite plinth + pale grey-white colonnade."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 36.5
    box_building(p, ring, top, C["cabmin_white"], C["cabmin_col"], C["roof"], C["charcoal_plinth"], floors=10)
    if p.lod < 2:
        f = _longest_front(ring)
        cnt = max(4, int(f.length / 5.2))
        for i in range(cnt):
            u = f.length * (i + 0.5) / cnt
            p.box(f, u - 0.55, u + 0.55, y0 + 7.0, top - 3.5, 0.0, 0.65, C["cabmin_col"], "")
            p.box(f, u - 0.68, u + 0.68, top - 3.5, top - 2.6, 0.0, 0.80, C["cabmin_cap"], "")


def namu_museum(p: Part, way=62805191):
    """#6 National Art Museum of Ukraine: grey-taupe Doric temple portico, grand steps, seated lions."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 13.8
    box_building(p, ring, top, C["namu_taupe"], C["namu_lion"], C["roof"], C["charcoal_plinth"], floors=2)
    if p.lod < 2:
        f = _longest_front(ring)
        mid = f.length / 2
        # 6 Doric columns framing portico
        for i in range(6):
            u = mid - 7.5 + i * 3.0
            p.box(f, u - 0.42, u + 0.42, y0 + 2.8, top - 2.2, 0.0, 1.8, C["namu_lion"], "")
        # Pediment entablature
        p.box(f, mid - 9.0, mid + 9.0, top - 2.2, top + 0.4, 0.0, 2.2, C["namu_taupe"], "")
        # Grand stone stair plinth + twin lion pedestals
        p.box(f, mid - 8.0, mid + 8.0, y0 - 0.5, y0 + 2.8, 0.0, 6.5, C["namu_lion"], "")
        for side in (-8.4, 8.4):
            p.box(f, mid + side - 0.9, mid + side + 0.9, y0 - 0.5, y0 + 2.2, 5.2, 7.6, C["namu_lion"], "")
            if p.lod == 0:
                p.box(f, mid + side - 0.6, mid + side + 0.6, y0 + 2.2, y0 + 3.4, 5.5, 7.2, C["namu_lion"], "")


def dynamo_colonnade(p: Part, way=171607051):
    """#3 Dynamo Stadium Entrance: white Doric colonnade with royal blue entablature."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 10.6
    box_building(p, ring, top, C["dynamo_white"], C["dynamo_blue"], C["steel"], C["granite"], floors=2)
    if p.lod < 2:
        f = _longest_front(ring)
        # Signature royal blue entablature frieze band
        p.box(f, -0.1, f.length + 0.1, top - 2.1, top - 0.4, -0.1, 0.35, C["dynamo_blue"], "")
        cnt = max(4, int(f.length / 2.8))
        for i in range(cnt):
            u = f.length * (i + 0.5) / cnt
            p.box(f, u - 0.28, u + 0.28, y0, top - 2.1, 0.0, 0.55, C["dynamo_white"], "")


def parliamentary_library(p: Part, way=46974595):
    """#1 National Parliamentary Library: golden-ochre stucco, cream pilasters & balustraded parapet."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 12.2
    box_building(p, ring, top, C["library_ochre"], C["library_cream"], C["library_roof"], C["granite"], floors=2)


def nativity_church(p: Part, way=107086055):
    """Church of the Nativity of Christ (Poshtova Square): yellow-ochre stucco, white portico, gold spire."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 11.4
    box_building(p, ring, top, C["nativity_gold"], C["nativity_white"], C["steel"], C["granite"], floors=2)
    cx, cz = _centroid(ring)
    # Central bell tower & gilded spire
    p.lathe(cx, cz, [(3.4, top), (3.4, top + 6.5), (2.8, top + 7.2), (2.4, top + 11.5), (0.01, top + 12.0)], 12 if p.lod == 0 else 6, C["nativity_white"])
    p.lathe(cx, cz, [(1.6, top + 11.5), (0.35, top + 18.5), (0.01, top + 21.0)], 8 if p.lod == 0 else 5, C["dome_gold"])


def sahaidachnoho_4(p: Part, way=160328994):
    """#4 Petra Sahaidachnoho (end landmark): terracotta/coral-red stucco, maroon plinth, cream surrounds."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 11.8
    box_building(p, ring, top, C["sahaid_coral"], C["sahaid_cream"], C["sahaid_roof"], C["sahaid_maroon"], floors=3)


YARD_CENTER = (240.0, -1000.0)


def _yard_front(ring, min_len=6.0):
    """Pick the facade edge whose outward normal points most directly toward YARD_CENTER."""
    best, best_score = None, -1e9
    for a, b in edges(ring):
        f = Frame(a, b, 0)
        if f.length < min_len:
            continue
        mid = f.plan(f.length / 2, 0)
        to_yard = (YARD_CENTER[0] - mid[0], YARD_CENTER[1] - mid[1])
        dist = math.hypot(*to_yard) or 1.0
        dot = (f.w[0] * to_yard[0] + f.w[1] * to_yard[1]) / dist
        score = dot * min(f.length, 40.0)
        if score > best_score:
            best, best_score = f, score
    return best or _longest_front(ring)


def _balustrade(p: Part, f: Frame, u0: float, u1: float, y: float, w: float, mat: str, h=0.95):
    p.box(f, u0, u1, y, y + 0.14, w - 0.14, w + 0.14, mat, "")
    p.box(f, u0, u1, y + h - 0.14, y + h, w - 0.16, w + 0.16, mat, "")
    if p.lod == 0:
        n = max(2, int((u1 - u0) / 0.42))
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            p.box(f, u - 0.055, u + 0.055, y + 0.14, y + h - 0.14, w - 0.06, w + 0.06, mat, "tu")
        posts = max(1, int((u1 - u0) / 3.8))
        for i in range(posts + 1):
            u = u0 + (u1 - u0) * i / posts
            p.box(f, u - 0.18, u + 0.18, y, y + h + 0.08, w - 0.2, w + 0.2, mat, "")


def philharmonic_annex(p: Part, way=156946973):
    """Grey 2-storey connector between Philharmonic & Small Hall with dark garage bays & white balustrade."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 8.0
    box_building(p, ring, top, C["annex_grey"], C["white"], C["euam_roof"], C["annex_garage"], floors=2)
    f = _yard_front(ring, min_len=5.0)
    if p.lod < 2:
        # 4 dark recessed garage bays on the charcoal-grey ground level
        bays = max(2, min(4, int(f.length / 3.6)))
        step = f.length / bays
        for i in range(bays):
            u0, u1 = i * step + 0.45, (i + 1) * step - 0.45
            p.box(f, u0, u1, y0 - 0.4, y0 + 2.9, -0.25, 0.08, C["black"], "")
            p.box(f, i * step, i * step + 0.42, y0 - 0.4, y0 + 3.4, 0.0, 0.28, C["annex_garage"], "")
        # Crisp white belt course & roof balustrade parapet
        p.box(f, -0.1, f.length + 0.1, y0 + 3.3, y0 + 3.6, -0.05, 0.22, C["white"], "")
        _balustrade(p, f, 0.1, f.length - 0.1, top + 0.08, 0.08, C["white"], h=1.0)


def philharmonic_small_hall(p: Part, way=46974597):
    """Small Hall of the National Philharmonic: pale powder-blue stucco, dark granite plinth,
    white pilasters, reddish-brown window frames, and semicircular colonnade rotunda portico."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 11.2
    box_building(p, ring, top, C["small_hall_blue"], C["white"], C["euam_roof"], C["small_hall_plinth"], floors=2)
    f = _yard_front(ring, min_len=12.0)
    if p.lod == 2:
        return
    # White belt course & cornice accent
    p.box(f, -0.1, f.length + 0.1, y0 + 4.9, y0 + 5.25, -0.06, 0.22, C["white"], "")
    p.box(f, -0.1, f.length + 0.1, top - 0.35, top + 0.15, -0.08, 0.34, C["white"], "")
    # Crisp white upper pilasters flanking tall windows
    pil_n = max(4, int(f.length / 3.4))
    for i in range(pil_n + 1):
        u = f.length * i / pil_n
        p.box(f, u - 0.18, u + 0.18, y0 + 5.25, top - 0.35, 0.0, 0.18, C["white"], "")
    # Ground-floor reddish-brown window frames
    if p.lod == 0:
        for i in range(pil_n):
            u0 = i * (f.length / pil_n) + 0.65
            u1 = (i + 1) * (f.length / pil_n) - 0.65
            if u1 > u0:
                p.box(f, u0, u1, y0 + 1.5, y0 + 3.9, 0.0, 0.10, C["small_hall_frame"], "")
                p.box(f, u0 + 0.12, u1 - 0.12, y0 + 1.65, y0 + 3.75, 0.08, 0.12, C["glass_dark"], "")
    # Central semicircular portico rotunda facing the yard
    mid = f.length / 2
    cx, cz = f.plan(mid, 0.8)
    r = 4.6
    seg = 12 if p.lod == 0 else 8
    # Ground-floor curved vestibule with turquoise-blue doors
    p.lathe(cx, cz, [(r, y0 - 0.8), (r, y0 + 4.85)], seg, C["small_hall_blue"])
    p.lathe(cx, cz, [(r + 0.14, y0 - 0.8), (r + 0.14, y0 + 0.85)], seg, C["small_hall_plinth"])
    p.box(f, mid - 1.5, mid + 1.5, y0, y0 + 3.0, r - 0.1, r + 0.88, C["small_hall_door"], "")
    # Balcony slab, curved canopy, & lettering
    p.lathe(cx, cz, [(r + 0.45, y0 + 4.85), (r + 0.45, y0 + 5.28)], seg, C["white"])
    p.lathe(cx, cz, [(r + 0.35, y0 + 9.8), (r + 0.35, y0 + 10.65)], seg, C["white"])
    p.lathe(cx, cz, [(r + 0.05, y0 + 10.65), (0.01, y0 + 11.4)], seg, C["euam_roof"])
    if p.lod == 0:
        p.text("МАЛИЙ ЗАЛ НАЦІОНАЛЬНОЇ ФІЛАРМОНІЇ", f, mid, y0 + 4.25, 0.36, C["white"], 0.06, r + 1.25)
    # 5 slender white columns around the front arc of the 2nd-floor semicircular portico
    for k in range(5):
        ang = math.radians(-68 + k * 34)
        ux = mid + (r - 0.35) * math.sin(ang)
        wx = 0.8 + (r - 0.35) * math.cos(ang)
        p.box(f, ux - 0.22, ux + 0.22, y0 + 5.28, y0 + 9.8, wx - 0.22, wx + 0.22, C["white"], "")
    # Upper curved white balustrade
    _balustrade(p, f, mid - 4.2, mid + 4.2, y0 + 5.28, 0.8 + r - 0.15, C["white"], h=0.9)


def euam_pavilion(p: Part, way=46974598):
    """Volodymyrskyi Descent 4в: crisp off-white neoclassical villa with semicircular colonnaded
    terrace, dark tinted-glass upper gallery, dark-brown metal security fence, and guard booth."""
    ring = ring_of(way)
    y0 = base_level(ring)
    top = y0 + 9.2
    box_building(p, ring, top, C["euam_white"], C["white"], C["euam_roof"], C["granite"], floors=2)
    f = _yard_front(ring, min_len=8.0)
    if p.lod == 2:
        return
    # Projecting semicircular colonnaded upper terrace & dark-glass gallery
    mid = f.length / 2
    cx, cz = f.plan(mid, 1.2)
    r = 5.4
    seg = 12 if p.lod == 0 else 8
    p.lathe(cx, cz, [(r, y0 - 0.8), (r, y0 + 4.7)], seg, C["euam_white"])
    p.lathe(cx, cz, [(r + 0.35, y0 + 4.7), (r + 0.35, y0 + 5.15)], seg, C["white"])
    # Recessed dark tinted-glass upper gallery cylinder
    p.lathe(cx, cz, [(r - 0.9, y0 + 5.15), (r - 0.9, y0 + 8.85)], seg, C["glass_dark"])
    # Curved white roof entablature & hipped cap
    p.lathe(cx, cz, [(r + 0.45, y0 + 8.85), (r + 0.45, y0 + 9.55)], seg, C["white"])
    p.lathe(cx, cz, [(r + 0.1, y0 + 9.55), (0.01, y0 + 10.6)], seg, C["euam_roof"])
    # 6 slender white columns framing the curved terrace
    for k in range(6):
        ang = math.radians(-75 + k * 30)
        ux = mid + (r - 0.28) * math.sin(ang)
        wx = 1.2 + (r - 0.28) * math.cos(ang)
        p.box(f, ux - 0.20, ux + 0.20, y0 + 5.15, y0 + 8.85, wx - 0.20, wx + 0.20, C["white"], "")
    _balustrade(p, f, mid - 4.8, mid + 4.8, y0 + 5.15, 1.2 + r - 0.12, C["white"], h=0.95)
    # Tall dark-brown vertical-bar security fence along the yard-facing front + small white guard booth
    fw = 7.8
    p.box(f, -2.0, f.length + 2.0, y0 - 0.4, y0 + 0.55, fw - 0.22, fw + 0.22, C["granite"], "")
    p.box(f, -2.0, f.length + 2.0, y0 + 2.85, y0 + 2.95, fw - 0.05, fw + 0.05, C["fence_brown"], "")
    p.box(f, -2.0, f.length + 2.0, y0 + 0.65, y0 + 0.74, fw - 0.05, fw + 0.05, C["fence_brown"], "")
    if p.lod == 0:
        bars = max(4, int((f.length + 4.0) / 0.38))
        for i in range(bars + 1):
            u = -2.0 + (f.length + 4.0) * i / bars
            p.box(f, u - 0.025, u + 0.025, y0 + 0.55, y0 + 2.95, fw - 0.025, fw + 0.025, C["fence_brown"], "tu")
    # Small white guard booth at the right gate edge
    p.box(f, f.length - 1.6, f.length + 0.6, y0 - 0.2, y0 + 2.65, fw - 1.9, fw - 0.1, C["euam_white"], "")
    p.box(f, f.length - 1.4, f.length + 0.4, y0 + 1.05, y0 + 2.15, fw - 0.15, fw - 0.06, C["glass_dark"], "")


def euam_gatehouse(p: Part, way=691410537):
    """Low off-white yard annex wall on the north edge of 4в."""
    ring = ring_of(way)
    y0 = base_level(ring)
    box_building(p, ring, y0 + 3.4, C["euam_white"], C["white"], C["euam_roof"], C["granite"], floors=1)


MODELED: dict[int, tuple] = {}
for wid, fn, roof_h in (
    (32554567, hotel_kyiv, 66.0),
    (32554516, halperin_mansion, 8.6),
    (2530104, verkhovna_rada, 18.0),
    (15053407, mariinskyi_palace, 11.2),
    (963009179, cabinet_of_ministers, 36.5),
    (62805191, namu_museum, 13.8),
    (171607051, dynamo_colonnade, 10.6),
    (46974595, parliamentary_library, 12.2),
    (107086055, nativity_church, 14.0),
    (160328994, sahaidachnoho_4, 11.8),
    (156946973, philharmonic_annex, 8.0),
    (46974597, philharmonic_small_hall, 11.2),
    (46974598, euam_pavilion, 10.2),
    (691410537, euam_gatehouse, 3.4),
):
    if str(wid) in PLAN:
        MODELED[wid] = (lambda p, f=fn, w=wid: f(p, w), lambda p, w=wid, h=roof_h: hull(p, ring_of(w), base_level(ring_of(w)) + h))
