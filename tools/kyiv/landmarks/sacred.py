"""Kyiv historic & sacred skyline landmarks.

Exports MODELS = {lavra, st_sophia, st_michaels, st_andrews, golden_gate}, each a
(build_visual(lod), build_collider()) pair matching towers.py / maidan.py.

Authoring uses game metres: x east, y up, z south (kit.Part converts to Blender
Z-up on finish() and the glTF exporter converts back to Y-up).

Can also be executed directly inside Blender to export all 5 GLB sets and emit
tools/kyiv/landmarks/sacred_chunks.json without touching manifest.json:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \\
        -P tools/kyiv/landmarks/sacred.py -- [--export]
"""

import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from kit import (
    MASONRY,
    PALETTE,
    PLAIN,
    WINDOW,
    WORLD,
    Frame,
    Part,
    circle,
    dist,
    edges,
    lerp,
    offset,
    oriented,
)

# Register custom historic colors under landmark_paint_* so src/render/materialBinder.ts
# binds them automatically with WeaveKind.Paint without modifying src/.
SACRED_PALETTE = dict(
    landmark_paint_sacred_white="f0ece4",
    landmark_paint_sacred_cream="e5d7b8",
    landmark_paint_sacred_ochre="cfb073",
    landmark_paint_sacred_sky="4f9ad0",
    landmark_paint_sacred_turquoise="44a89e",
    landmark_paint_sacred_dome_green="2d6e52",
    landmark_paint_sacred_roof_green="387a5b",
    landmark_paint_sacred_brick="8d4c3b",
    landmark_paint_sacred_timber="6d4c31",
    landmark_paint_sacred_stone_old="b4a792",
)
PALETTE.update(SACRED_PALETTE)

WHITE = "landmark_paint_sacred_white"
CREAM = "landmark_paint_sacred_cream"
OCHRE = "landmark_paint_sacred_ochre"
SKY = "landmark_paint_sacred_sky"
TURQ = "landmark_paint_sacred_turquoise"
DOME_GREEN = "landmark_paint_sacred_dome_green"
ROOF_GREEN = "landmark_paint_sacred_roof_green"
BRICK = "landmark_paint_sacred_brick"
TIMBER = "landmark_paint_sacred_timber"
STONE_OLD = "landmark_paint_sacred_stone_old"

GOLD = "landmark_gold"
STONE = "landmark_stone_light"
SHADE = "landmark_stone_shade"
GRANITE = "landmark_granite"
PAVING = "landmark_paving"
ROOF_DARK = "landmark_roof"
DARK = "landmark_window"
METAL = "landmark_metal"
STEEL = "landmark_metal_dark"
CLOCK = "landmark_emissive"

# Exact spherical transverse Mercator matching tools/kyiv/extract.py.
_R = 6378137.0
_LAT0 = math.radians(50.44499969482422)
_LON0 = math.radians(30.524999618530273)


def world(lat, lon):
    phi = math.radians(lat)
    lam = math.radians(lon) - _LON0
    x = _R * math.atanh(math.cos(phi) * math.sin(lam))
    north = _R * (math.atan(math.tan(phi) / math.cos(lam)) - _LAT0)
    return x, -north


# Exact terrain elevations sampled from public/world/kyiv_center_visual.glb and
# surrounding kyiv_grid_*_visual.glb chunks at each landmark center.
SITES = dict(
    lavra=(*world(50.4346, 30.5574), 105.43),
    st_sophia=(*world(50.4529, 30.5144), 105.56),
    st_michaels=(*world(50.4557, 30.5229), 98.26),
    st_andrews=(*world(50.4590, 30.5179), 86.26),
    golden_gate=(*world(50.4488, 30.5133), 106.56),
)

# ------------------------------------------------------------------ Helpers


def rot_plan(cx, cz, u, w, angle=0.0):
    c, s = math.cos(angle), math.sin(angle)
    return (cx + u * c - w * s, cz + u * s + w * c)


def rect_ring(cx, cz, hw, hd, angle=0.0):
    """Oriented rectangle centered at (cx, cz) with half-sizes (hw, hd)."""
    return oriented([
        rot_plan(cx, cz, -hw, -hd, angle),
        rot_plan(cx, cz, hw, -hd, angle),
        rot_plan(cx, cz, hw, hd, angle),
        rot_plan(cx, cz, -hw, hd, angle),
    ])


def local_frame(cx, cz, angle=0.0, y=0.0):
    p = rot_plan(cx, cz, -1.0, 0.0, angle)
    q = rot_plan(cx, cz, 1.0, 0.0, angle)
    return Frame(p, q, y)


def cross_ring(cx, cz, arm_l, arm_w, angle=0.0):
    """Symmetric Greek-cross plan centered at (cx, cz)."""
    L, W = arm_l, arm_w
    pts = [
        (-W, -L), (W, -L), (W, -W), (L, -W),
        (L, W), (W, W), (W, L), (-W, L),
        (-W, W), (-L, W), (-L, -W), (-W, -W),
    ]
    return oriented([rot_plan(cx, cz, u, w, angle) for u, w in pts])


def foundation(part, ring, y_ground, y_top, mat, skirt=8.0):
    """Solid masonry base extending well below y_ground so hillside slopes never gap."""
    part.prism(ring, y_ground - skirt, y_top, mat, top=mat)


def cornice_ring(part, ring, y, out=0.45, h=0.65, mat=WHITE):
    prof = [(0, 0), (out * 0.5, h * 0.4), (out, h * 0.65), (out, h), (0, h)]
    if part.lod == 2:
        prof = [(0, 0), (out, h * 0.7), (0, h)]
    part.sweep(ring, y, prof, mat)


def hip_roof(part, ring, y, inset, rise, mat, top=None):
    part.sweep(ring, y, [(0, 0), (-inset, rise)], mat)
    part.cap(offset(ring, -inset), y + rise, top or mat)


def gable_fronton(part, frame, u_c, half_w, y0, h, mat, trim=WHITE, depth=0.65):
    """Ukrainian Baroque curved pediment rising above a facade bay."""
    lod = part.lod
    n = [10, 6, 3][lod]
    pts = []
    for i in range(n + 1):
        t = i / n
        u = u_c - half_w + 2 * half_w * t
        s = math.sin(math.pi * t)
        # Double-curved Baroque volute profile
        y = y0 + h * (0.28 * s + 0.72 * (s ** 3))
        pts.append((u, y))
    front = [frame(u, y, depth) for u, y in pts] + [frame(u_c + half_w, y0, depth), frame(u_c - half_w, y0, depth)]
    back = [frame(u, y, -depth * 0.4) for u, y in reversed(pts)]
    part.face(front, mat)
    if lod < 2:
        for (u0, y_a), (u1, y_b) in zip(pts, pts[1:]):
            part.face([
                frame(u0, y_a, depth), frame(u1, y_b, depth),
                frame(u1, y_b, -depth * 0.4), frame(u0, y_a, -depth * 0.4),
            ], trim)
        part.face(
            [frame(u_c - half_w, y0, -depth * 0.4), frame(u_c + half_w, y0, -depth * 0.4)] + back,
            mat,
        )


def facade_bays(part, a, b, y0, y1, wall_mat, count=3, win_w=1.4, win_h=3.4, win_y=None,
                pilaster_mat=WHITE, trim_mat=WHITE, arch_top=True):
    """Classical/Baroque elevation with pilasters and arched windows."""
    f = Frame(a, b)
    lod = part.lod
    if lod == 2:
        part.wall(a, b, y0, y1, wall_mat, MASONRY, (0, count), (0, 2), 2)
        return
    part.wall(a, b, y0, y1, wall_mat)
    bay = f.length / count
    wy0 = y0 + (y1 - y0) * 0.34 if win_y is None else win_y
    wy1 = min(y1 - 1.2, wy0 + win_h)
    for i in range(count):
        uc = bay * (i + 0.5)
        hw = min(win_w * 0.5, bay * 0.28)
        if wy1 > wy0 + 0.8:
            # Recessed dark window pane
            part.box(f, uc - hw, uc + hw, wy0, wy1, 0.02, 0.08, DARK, "b")
            if lod == 0:
                part.box(f, uc - hw - 0.16, uc + hw + 0.16, wy0 - 0.2, wy0, 0.0, 0.26, trim_mat, "bu")
                part.box(f, uc - hw - 0.18, uc - hw, wy0, wy1, 0.0, 0.18, trim_mat, "b")
                part.box(f, uc + hw, uc + hw + 0.18, wy0, wy1, 0.0, 0.18, trim_mat, "b")
                if arch_top:
                    r = hw + 0.14
                    k = 6
                    for j in range(k):
                        t0 = math.pi * j / k
                        t1 = math.pi * (j + 1) / k
                        part.beam(
                            f(uc - r * math.cos(t0), wy1 + r * 0.7 * math.sin(t0), 0.12),
                            f(uc - r * math.cos(t1), wy1 + r * 0.7 * math.sin(t1), 0.12),
                            0.18, trim_mat, 4,
                        )
    # Pilasters between bays
    if lod == 0:
        for i in range(count + 1):
            u = min(max(bay * i, 0.3), f.length - 0.3)
            part.box(f, u - 0.28, u + 0.28, y0, y1 - 0.35, 0.0, 0.28, pilaster_mat, "bu")
            part.box(f, u - 0.4, u + 0.4, y1 - 0.9, y1 - 0.3, 0.0, 0.4, trim_mat, "bu")


def pear_dome(part, cx, cz, y_base, radius, height, mat=GOLD,
              drum_r=None, drum_h=0.0, drum_mat=WHITE, drum_windows=6,
              lantern=True, lantern_mat=None, cross_h=None, n=None, collar_mat=None):
    """Ukrainian Baroque pear-shaped dome with optional windowed drum, lantern & cross."""
    lod = part.lod
    segs = n or [16, 10, 6][lod]
    y_dome = y_base
    if drum_h > 0.0:
        dr = drum_r or radius * 0.92
        part.lathe(cx, cz, [(dr * 1.06, y_base - 0.2), (dr * 1.02, y_base + 0.5),
                            (dr, y_base + 0.7), (dr, y_base + drum_h - 0.6),
                            (dr * 1.12, y_base + drum_h - 0.2), (dr * 1.12, y_base + drum_h)],
                   segs, drum_mat, smooth=True)
        # Drum windows & pilasters
        if lod < 2 and drum_windows > 0:
            w_count = drum_windows if lod == 0 else max(4, drum_windows // 2)
            for i in range(w_count):
                a = 2 * math.pi * i / w_count
                dx, dz = math.cos(a), -math.sin(a)
                f = Frame((cx + dx * dr, cz + dz * dr), (cx + dx * dr - dz, cz + dz * dr + dx))
                wh = min(drum_h * 0.52, max(1.0, drum_h - 1.6))
                wy = y_base + (drum_h - wh) * 0.48
                ww = max(0.32, dr * 0.22)
                part.box(f, -ww, ww, wy, wy + wh, -0.02, 0.14, DARK, "b")
                if lod == 0:
                    pa = a + math.pi / w_count
                    px, pz = cx + math.cos(pa) * (dr + 0.05), cz - math.sin(pa) * (dr + 0.05)
                    part.beam((px, y_base + 0.5, pz), (px, y_base + drum_h - 0.4, pz),
                              max(0.22, dr * 0.1), collar_mat or drum_mat, 4)
        y_dome = y_base + drum_h

    # Pear cupola profile: wide lower belly tapering gracefully into a baroque finial neck.
    prof = [
        (radius * 0.96, y_dome),
        (radius * 1.16, y_dome + height * 0.18),
        (radius * 1.12, y_dome + height * 0.34),
        (radius * 0.90, y_dome + height * 0.52),
        (radius * 0.58, y_dome + height * 0.68),
        (radius * 0.30, y_dome + height * 0.80),
        (radius * 0.19, y_dome + height * 0.88),
        (radius * 0.22, y_dome + height * 0.93),
        (0.0, y_dome + height),
    ]
    if lod == 2:
        prof = prof[::2] + [prof[-1]]
    part.lathe(cx, cz, prof, segs, mat, smooth=True, flute=0.03 if (lod == 0 and radius > 2.2) else 0.0)

    top_y = y_dome + height
    if lantern and height >= 3.0 and lod < 2:
        lh = height * 0.26
        lr = radius * 0.24
        lmat = lantern_mat or GOLD
        part.lathe(cx, cz, [(lr * 1.15, top_y - 0.25), (lr, top_y + lh * 0.48),
                            (lr * 1.25, top_y + lh * 0.62), (lr * 0.8, top_y + lh * 0.82),
                            (0.0, top_y + lh)], max(6, segs // 2), lmat, smooth=True)
        top_y += lh

    ch = cross_h if cross_h is not None else max(1.6, height * 0.28)
    if ch > 0.2:
        # Gilded orb
        if lod < 2:
            r_orb = max(0.18, ch * 0.11)
            part.lathe(cx, cz, [(0, top_y), (r_orb, top_y + r_orb), (0, top_y + r_orb * 2)],
                       6, GOLD, smooth=True)
            top_y += r_orb * 1.6
        thick = max(0.11, ch * 0.055)
        part.beam((cx, top_y, cz), (cx, top_y + ch, cz), thick, GOLD, 4)
        if lod < 2:
            cw = ch * 0.48
            cy = top_y + ch * 0.68
            part.beam((cx - cw, cy, cz), (cx + cw, cy, cz), thick * 0.82, GOLD, 4)
            if lod == 0:
                # Slanted lower bar of Orthodox cross
                fw = ch * 0.22
                fy = top_y + ch * 0.30
                part.beam((cx - fw, fy - fw * 0.28, cz), (cx + fw, fy + fw * 0.28, cz),
                          thick * 0.72, GOLD, 4)


def classical_tier(part, cx, cz, y0, height, radius, wall_mat, trim_mat=WHITE,
                   n_cols=12, col_mat=WHITE, core_dark=True, lod_ring_n=None, cornice_out=0.65):
    """Cylindrical/octagonal classical belltower tier with perimeter columns & recessed arches."""
    lod = part.lod
    segs = lod_ring_n or [24, 12, 8][lod]
    # Recessed dark inner core behind open arches
    inner_r = radius * 0.82
    part.lathe(cx, cz, [(inner_r, y0), (inner_r, y0 + height)], segs,
               DARK if core_dark else wall_mat, smooth=True)
    # Lower dado & upper entablature drum bands
    part.lathe(cx, cz, [(radius, y0), (radius, y0 + height * 0.20)], segs, wall_mat, smooth=True)
    part.lathe(cx, cz, [(radius, y0 + height * 0.78), (radius, y0 + height - 0.8),
                        (radius + cornice_out, y0 + height - 0.5),
                        (radius + cornice_out, y0 + height), (inner_r, y0 + height)],
               segs, trim_mat, smooth=True)
    # Perimeter columns framing the belfry arches
    cols = n_cols if lod == 0 else max(6, n_cols // 2) if lod == 1 else 0
    if cols > 0:
        col_r = max(0.32, (2 * math.pi * radius / cols) * 0.14)
        for i in range(cols):
            a = 2 * math.pi * i / cols
            px = cx + math.cos(a) * (radius - col_r * 0.4)
            pz = cz - math.sin(a) * (radius - col_r * 0.4)
            part.lathe(px, pz, [(col_r * 1.25, y0 + height * 0.18),
                                (col_r, y0 + height * 0.24),
                                (col_r * 0.88, y0 + height * 0.75),
                                (col_r * 1.32, y0 + height * 0.80)],
                       6 if lod == 0 else 4, col_mat, smooth=True)
    elif lod == 2:
        # Solid outer wall silhouette far away
        part.lathe(cx, cz, [(radius * 0.98, y0 + height * 0.20), (radius * 0.98, y0 + height * 0.78)],
                   segs, wall_mat, smooth=True)


# --------------------------------------------------------- 1. Kyiv-Pechersk Lavra

def lavra(lod):
    p = Part(f"lavra_lod{lod}", lod, 101)
    cx, cz, y = SITES["lavra"]
    angle = -0.18

    # === Great Lavra Belltower (96.5 m tall iconic 4-tier classical tower) ===
    bx, bz = rot_plan(cx, cz, -28.0, 4.0, angle)
    plaza = rect_ring(bx, bz, 19.0, 19.0, angle)
    foundation(p, plaza, y, y + 0.6, PAVING, skirt=12.0)

    # Tier 1: monumental rusticated octagonal base (0 .. 18 m)
    t1 = circle(bx, bz, 14.5, 8, math.pi / 8 + angle)
    p.prism(t1, y, y + 18.0, CREAM, top=WHITE)
    cornice_ring(p, t1, y + 17.2, 0.85, 1.0, WHITE)
    if lod < 2:
        for a, b in edges(t1):
            f = Frame(a, b)
            p.arch(f, 0, f.length, y + 0.6, y + 16.6,
                   f.length * 0.30, f.length * 0.70, y + 10.5, CREAM,
                   depth=1.4, reveal=STONE, pane=DARK, n=8)
    # Tier 2: 32-column-inspired classical Doric ring (18 .. 42 m)
    classical_tier(p, bx, bz, y + 18.2, 23.8, 12.2, CREAM, WHITE,
                   n_cols=16, col_mat=WHITE, cornice_out=0.85)
    # Tier 3: Ionic belfry colonnade (42 .. 62 m)
    classical_tier(p, bx, bz, y + 42.0, 20.0, 9.6, CREAM, WHITE,
                   n_cols=12, col_mat=WHITE, cornice_out=0.75)
    # Tier 4: Corinthian upper ring (62 .. 76 m) with clock accents
    classical_tier(p, bx, bz, y + 62.0, 14.0, 7.2, CREAM, WHITE,
                   n_cols=8, col_mat=WHITE, cornice_out=0.65)
    # Gilded dome (76 .. 91 m) + lantern + cross reaching ~96.5 m
    pear_dome(p, bx, bz, y + 76.0, 6.2, 12.5, mat=GOLD,
              drum_r=5.4, drum_h=2.0, drum_mat=WHITE, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=5.2, n=[20, 12, 8][lod])

    # === Dormition Cathedral (Uspenskyi Sobor) cluster east of the belltower ===
    ux, uz = rot_plan(cx, cz, 42.0, -6.0, angle)
    cat_base = rect_ring(ux, uz, 26.0, 20.0, angle)
    foundation(p, cat_base, y, y + 0.8, GRANITE, skirt=12.0)

    nave = cross_ring(ux, uz, 23.5, 13.5, angle)
    p.prism(nave, y + 0.8, y + 20.0, WHITE, top=ROOF_GREEN)
    cornice_ring(p, nave, y + 19.3, 0.55, 0.8, WHITE)
    if lod < 2:
        for a, b in edges(nave):
            if dist(a, b) > 10.0:
                facade_bays(p, a, b, y + 0.8, y + 19.3, WHITE, count=3,
                            win_w=1.8, win_h=6.0, pilaster_mat=WHITE, trim_mat=CREAM)
    # Corner chapels filling out the cathedral rectangle
    for du, dw in ((-16, -13), (16, -13), (16, 13), (-16, 13)):
        px, pz = rot_plan(ux, uz, du, dw, angle)
        cr = rect_ring(px, pz, 5.2, 5.0, angle)
        p.prism(cr, y + 0.8, y + 15.8, WHITE, top=ROOF_GREEN)
        pear_dome(p, px, pz, y + 15.8, 3.3, 7.2, mat=GOLD,
                  drum_r=2.8, drum_h=6.2, drum_mat=WHITE, drum_windows=6,
                  cross_h=2.4)
    # Grand central Dormition gold dome (~56 m)
    pear_dome(p, ux, uz, y + 20.0, 6.2, 14.5, mat=GOLD,
              drum_r=5.4, drum_h=12.5, drum_mat=WHITE, drum_windows=8,
              cross_h=4.2)
    # Two flanking chapel gold domes along main east-west axis
    for du in (-14.5, 14.5):
        px, pz = rot_plan(ux, uz, du, 0.0, angle)
        pear_dome(p, px, pz, y + 20.0, 3.6, 8.2, mat=GOLD,
                  drum_r=3.1, drum_h=6.8, drum_mat=WHITE, drum_windows=6,
                  cross_h=2.6)
    # Subtle Baroque frontons facing all 4 sides
    if lod < 2:
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            f = Frame(
                rot_plan(ux, uz, *rot_plan(0, 0, -13.0, 23.5, side_ang), angle),
                rot_plan(ux, uz, *rot_plan(0, 0, 13.0, 23.5, side_ang), angle),
            )
            gable_fronton(p, f, 13.0, 9.5, y + 19.8, 7.5, WHITE, GOLD, 0.8)

    # Low monastery connecting wall segment between belltower and cathedral
    w_a = rot_plan(cx, cz, -10.0, 12.0, angle)
    w_b = rot_plan(cx, cz, 18.0, 12.0, angle)
    wf = Frame(w_a, w_b)
    p.box(wf, 0, wf.length, y - 3.0, y + 4.8, -0.7, 0.7, WHITE, top=ROOF_GREEN)
    return p


def lavra_collider():
    p = Part("lavra_collider", 2)
    cx, cz, y = SITES["lavra"]
    angle = -0.18
    bx, bz = rot_plan(cx, cz, -28.0, 4.0, angle)
    p.prism(rect_ring(bx, bz, 19.0, 19.0, angle), y - 12.0, y + 0.6, STONE, top=STONE)
    p.prism(circle(bx, bz, 14.5, 8, math.pi / 8 + angle), y, y + 18.2, STONE, top=STONE)
    p.prism(circle(bx, bz, 12.2, 8, angle), y + 18.2, y + 42.0, STONE, top=STONE)
    p.prism(circle(bx, bz, 9.6, 8, angle), y + 42.0, y + 62.0, STONE, top=STONE)
    p.prism(circle(bx, bz, 7.2, 8, angle), y + 62.0, y + 90.0, STONE, top=STONE)

    ux, uz = rot_plan(cx, cz, 42.0, -6.0, angle)
    p.prism(rect_ring(ux, uz, 26.0, 20.0, angle), y - 12.0, y + 20.0, STONE, top=STONE)
    p.prism(circle(ux, uz, 6.2, 8), y + 20.0, y + 47.0, STONE, top=STONE)
    return p


# ------------------------------------------------------ 2. St. Sophia's Cathedral

def st_sophia(lod):
    p = Part(f"st_sophia_lod{lod}", lod, 102)
    cx, cz, y = SITES["st_sophia"]
    angle = 0.22

    # === Cathedral with 13 Ukrainian Baroque green & gold pear domes ===
    # Outer low gallery terrace
    outer = rect_ring(cx, cz, 26.0, 21.0, angle)
    foundation(p, outer, y, y + 0.6, PAVING, skirt=10.0)
    p.prism(outer, y + 0.6, y + 11.2, WHITE, top=ROOF_GREEN)
    cornice_ring(p, outer, y + 10.6, 0.45, 0.65, WHITE)
    if lod < 2:
        for a, b in edges(outer):
            facade_bays(p, a, b, y + 0.6, y + 10.6, WHITE,
                        count=max(3, round(dist(a, b) / 7.5)),
                        win_w=1.5, win_h=4.2, pilaster_mat=WHITE, trim_mat=OCHRE)

    # Inner elevated cruciform body
    inner = rect_ring(cx, cz, 19.0, 15.5, angle)
    p.prism(inner, y + 11.2, y + 18.8, WHITE, top=ROOF_GREEN)
    cornice_ring(p, inner, y + 18.1, 0.5, 0.75, WHITE)
    if lod < 2:
        for a, b in edges(inner):
            facade_bays(p, a, b, y + 11.2, y + 18.1, WHITE,
                        count=max(2, round(dist(a, b) / 7.0)),
                        win_w=1.35, win_h=3.6, pilaster_mat=WHITE, trim_mat=OCHRE)
        # Baroque frontons on cardinal facades
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            span = 15.5 if abs(math.cos(side_ang)) < 0.5 else 19.0
            off = 19.0 if abs(math.cos(side_ang)) < 0.5 else 15.5
            f = Frame(
                rot_plan(cx, cz, *rot_plan(0, 0, -span, off, side_ang), angle),
                rot_plan(cx, cz, *rot_plan(0, 0, span, off, side_ang), angle),
            )
            gable_fronton(p, f, span, 7.5, y + 18.6, 5.2, WHITE, OCHRE, 0.65)

    # 13 domes total:
    # 1 central gold dome
    pear_dome(p, cx, cz, y + 18.8, 5.6, 12.2, mat=GOLD,
              drum_r=4.9, drum_h=11.0, drum_mat=WHITE, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=3.8)
    # 4 mid-tier green & gold domes around center
    for du, dw in ((-9.8, -8.2), (9.8, -8.2), (9.8, 8.2), (-9.8, 8.2)):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        pear_dome(p, dx, dz, y + 18.8, 3.1, 6.8, mat=DOME_GREEN,
                  drum_r=2.5, drum_h=6.8, drum_mat=WHITE, drum_windows=6,
                  lantern=True, lantern_mat=GOLD, cross_h=2.4)
    # 8 outer green & gold domes along the gallery perimeter
    outer_pts = [
        (-19.5, -13.5), (0.0, -15.8), (19.5, -13.5),
        (-21.0, 0.0), (21.0, 0.0),
        (-19.5, 13.5), (0.0, 15.8), (19.5, 13.5),
    ]
    for du, dw in outer_pts:
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        pear_dome(p, dx, dz, y + 11.2, 2.35, 5.3, mat=DOME_GREEN,
                  drum_r=1.85, drum_h=5.2, drum_mat=WHITE, drum_windows=4,
                  lantern=True, lantern_mat=GOLD, cross_h=1.9)

    # === St. Sophia Belltower (76 m Baroque 4-tier tower facing the square) ===
    bx, bz = rot_plan(cx, cz, 56.0, 26.0, angle)
    # Tier 1: broad base with arched gateway
    bt1 = rect_ring(bx, bz, 10.5, 10.5, angle)
    foundation(p, bt1, y, y + 17.0, WHITE, skirt=10.0)
    cornice_ring(p, bt1, y + 16.2, 0.65, 0.9, WHITE)
    if lod < 2:
        for a, b in edges(bt1):
            f = Frame(a, b)
            p.arch(f, 0, f.length, y, y + 15.5,
                   f.length * 0.34, f.length * 0.66, y + 9.2, WHITE,
                   depth=1.2, reveal=SKY, pane=DARK, n=8)
    # Tier 2: pale sky-blue & white baroque body
    bt2 = rect_ring(bx, bz, 8.2, 8.2, angle)
    p.prism(bt2, y + 17.0, y + 36.0, SKY, top=WHITE)
    cornice_ring(p, bt2, y + 35.3, 0.55, 0.8, WHITE)
    if lod < 2:
        for a, b in edges(bt2):
            facade_bays(p, a, b, y + 17.0, y + 35.3, SKY, count=2,
                        win_w=1.8, win_h=7.0, pilaster_mat=WHITE, trim_mat=WHITE)
    # Tier 3: narrower belfry tier
    bt3 = rect_ring(bx, bz, 6.2, 6.2, angle)
    p.prism(bt3, y + 36.0, y + 51.0, SKY, top=WHITE)
    cornice_ring(p, bt3, y + 50.3, 0.5, 0.75, WHITE)
    if lod < 2:
        for a, b in edges(bt3):
            facade_bays(p, a, b, y + 36.0, y + 50.3, SKY, count=1,
                        win_w=2.6, win_h=6.8, pilaster_mat=WHITE, trim_mat=WHITE)
    # Tier 4: octagonal white lantern belfry
    bt4 = circle(bx, bz, 4.9, 8, angle)
    p.prism(bt4, y + 51.0, y + 60.5, WHITE, top=GOLD)
    cornice_ring(p, bt4, y + 59.9, 0.45, 0.65, WHITE)
    # Iconic gilded pear dome reaching ~76 m
    pear_dome(p, bx, bz, y + 60.5, 4.4, 10.5, mat=GOLD,
              drum_r=3.8, drum_h=1.4, drum_mat=WHITE, drum_windows=6,
              lantern=True, lantern_mat=GOLD, cross_h=3.6, n=[16, 10, 8][lod])
    return p


def st_sophia_collider():
    p = Part("st_sophia_collider", 2)
    cx, cz, y = SITES["st_sophia"]
    angle = 0.22
    p.prism(rect_ring(cx, cz, 26.0, 21.0, angle), y - 10.0, y + 11.2, STONE, top=STONE)
    p.prism(rect_ring(cx, cz, 19.0, 15.5, angle), y + 11.2, y + 18.8, STONE, top=STONE)
    p.prism(circle(cx, cz, 5.6, 8), y + 18.8, y + 42.0, STONE, top=STONE)

    bx, bz = rot_plan(cx, cz, 56.0, 26.0, angle)
    p.prism(rect_ring(bx, bz, 10.5, 10.5, angle), y - 10.0, y + 17.0, STONE, top=STONE)
    p.prism(rect_ring(bx, bz, 8.2, 8.2, angle), y + 17.0, y + 36.0, STONE, top=STONE)
    p.prism(rect_ring(bx, bz, 6.2, 6.2, angle), y + 36.0, y + 51.0, STONE, top=STONE)
    p.prism(circle(bx, bz, 4.9, 8, angle), y + 51.0, y + 71.0, STONE, top=STONE)
    return p


# -------------------------------------------- 3. St. Michael's Golden-Domed Monastery

def st_michaels(lod):
    p = Part(f"st_michaels_lod{lod}", lod, 103)
    cx, cz, y = SITES["st_michaels"]
    angle = -0.15

    # === Sky-blue cathedral with 7 gleaming gold domes ===
    base = rect_ring(cx, cz, 22.0, 19.0, angle)
    foundation(p, base, y, y + 0.6, PAVING, skirt=10.0)
    nave = rect_ring(cx, cz, 20.0, 17.0, angle)
    p.prism(nave, y + 0.6, y + 19.2, SKY, top=ROOF_GREEN)
    cornice_ring(p, nave, y + 18.5, 0.55, 0.8, WHITE)
    if lod < 2:
        for a, b in edges(nave):
            facade_bays(p, a, b, y + 0.6, y + 18.5, SKY,
                        count=max(3, round(dist(a, b) / 7.5)),
                        win_w=1.7, win_h=5.8, pilaster_mat=WHITE, trim_mat=WHITE)
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            span = 17.0 if abs(math.cos(side_ang)) < 0.5 else 20.0
            off = 20.0 if abs(math.cos(side_ang)) < 0.5 else 17.0
            f = Frame(
                rot_plan(cx, cz, *rot_plan(0, 0, -span, off, side_ang), angle),
                rot_plan(cx, cz, *rot_plan(0, 0, span, off, side_ang), angle),
            )
            gable_fronton(p, f, span, 7.2, y + 19.0, 6.2, SKY, WHITE, 0.7)

    # 7 gleaming gold pear domes
    pear_dome(p, cx, cz, y + 19.2, 5.4, 12.6, mat=GOLD,
              drum_r=4.7, drum_h=11.8, drum_mat=SKY, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=3.8, collar_mat=WHITE)
    for du, dw in ((-12.0, -10.5), (12.0, -10.5), (12.0, 10.5), (-12.0, 10.5)):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        pear_dome(p, dx, dz, y + 19.2, 3.1, 7.2, mat=GOLD,
                  drum_r=2.6, drum_h=6.6, drum_mat=SKY, drum_windows=6,
                  lantern=True, lantern_mat=GOLD, cross_h=2.5, collar_mat=WHITE)
    for dw in (-7.2, 7.2):
        dx, dz = rot_plan(cx, cz, -17.5, dw, angle)
        pear_dome(p, dx, dz, y + 19.2, 2.35, 5.5, mat=GOLD,
                  drum_r=1.9, drum_h=5.0, drum_mat=SKY, drum_windows=4,
                  lantern=True, lantern_mat=GOLD, cross_h=1.9, collar_mat=WHITE)

    # === 3-tier sky-blue & white belltower (~48 m) facing Mykhailivska Square ===
    bx, bz = rot_plan(cx, cz, -48.0, 18.0, angle)
    bt1 = rect_ring(bx, bz, 8.8, 8.8, angle)
    foundation(p, bt1, y, y + 13.5, SKY, skirt=10.0)
    cornice_ring(p, bt1, y + 12.8, 0.55, 0.8, WHITE)
    if lod < 2:
        for a, b in edges(bt1):
            f = Frame(a, b)
            p.arch(f, 0, f.length, y, y + 12.2,
                   f.length * 0.30, f.length * 0.70, y + 7.2, SKY,
                   depth=1.4, reveal=WHITE, pane=DARK, n=8)
    bt2 = rect_ring(bx, bz, 6.8, 6.8, angle)
    p.prism(bt2, y + 13.5, y + 25.5, SKY, top=WHITE)
    cornice_ring(p, bt2, y + 24.9, 0.5, 0.7, WHITE)
    if lod < 2:
        for a, b in edges(bt2):
            facade_bays(p, a, b, y + 13.5, y + 24.9, SKY, count=2,
                        win_w=1.5, win_h=5.4, pilaster_mat=WHITE, trim_mat=WHITE)
    bt3 = circle(bx, bz, 5.1, 8, angle)
    p.prism(bt3, y + 25.5, y + 34.5, SKY, top=WHITE)
    cornice_ring(p, bt3, y + 33.9, 0.45, 0.65, WHITE)
    # Clock dial hints on cardinal faces
    if lod < 2:
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            dx, dz = math.cos(side_ang + angle) * 5.0, math.sin(side_ang + angle) * 5.0
            cf = Frame((bx + dx - dz * 0.2, bz + dz + dx * 0.2),
                       (bx + dx + dz * 0.2, bz + dz - dx * 0.2))
            p.box(cf, -0.75, 0.75, y + 31.2, y + 32.7, 0.0, 0.12, CLOCK, "b")
    pear_dome(p, bx, bz, y + 34.5, 4.3, 9.2, mat=GOLD,
              drum_r=3.7, drum_h=1.2, drum_mat=WHITE, drum_windows=6,
              lantern=True, lantern_mat=GOLD, cross_h=3.2, n=[16, 10, 8][lod])
    return p


def st_michaels_collider():
    p = Part("st_michaels_collider", 2)
    cx, cz, y = SITES["st_michaels"]
    angle = -0.15
    p.prism(rect_ring(cx, cz, 22.0, 19.0, angle), y - 10.0, y + 19.2, STONE, top=STONE)
    p.prism(circle(cx, cz, 5.4, 8), y + 19.2, y + 43.0, STONE, top=STONE)
    bx, bz = rot_plan(cx, cz, -48.0, 18.0, angle)
    p.prism(rect_ring(bx, bz, 8.8, 8.8, angle), y - 10.0, y + 13.5, STONE, top=STONE)
    p.prism(rect_ring(bx, bz, 6.8, 6.8, angle), y + 13.5, y + 25.5, STONE, top=STONE)
    p.prism(circle(bx, bz, 5.1, 8, angle), y + 25.5, y + 44.0, STONE, top=STONE)
    return p


# ----------------------------------------------------------- 4. St. Andrew's Church

def st_andrews(lod):
    p = Part(f"st_andrews_lod{lod}", lod, 104)
    cx, cz, y = SITES["st_andrews"]
    angle = 0.40

    # Deep retaining stylobate perched on the steep Andriivskyi Descent hill.
    terrace = rect_ring(cx, cz, 17.5, 17.5, angle)
    ty = y + 4.8
    foundation(p, terrace, y, ty, WHITE, skirt=18.0)
    cornice_ring(p, terrace, ty - 0.55, 0.5, 0.65, WHITE)
    if lod < 2:
        # Balustrade parapet around the panoramic observation terrace
        rim = offset(terrace, -0.35)
        p.prism(rim, ty, ty + 1.15, WHITE)
        p.prism(offset(rim, -0.45)[::-1], ty, ty + 1.15, WHITE)
        p.cap(rim, ty + 1.15, WHITE)
        # Grand wide staircase descending along the south-west front
        sf = Frame(rot_plan(cx, cz, -6.5, 17.5, angle), rot_plan(cx, cz, 6.5, 17.5, angle))
        steps = 12 if lod == 0 else 4
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            sy_top = ty - t0 * 6.5
            p.box(sf, 0.4, 12.6, y - 6.0, sy_top, t0 * 10.5, t1 * 10.5, STONE, top=PAVING)
        for u in (0.0, 12.6):
            p.box(sf, u, u + 0.55, y - 6.0, ty + 0.6, 0.0, 10.8, WHITE, top=WHITE)

    # === Rastrelli Baroque turquoise & white cruciform church ===
    body = cross_ring(cx, cz, 12.2, 6.6, angle)
    p.prism(body, ty, ty + 16.5, TURQ, top=ROOF_GREEN)
    cornice_ring(p, body, ty + 15.8, 0.55, 0.85, WHITE)
    if lod < 2:
        for a, b in edges(body):
            if dist(a, b) > 5.0:
                facade_bays(p, a, b, ty, ty + 15.8, TURQ,
                            count=max(2, round(dist(a, b) / 5.5)),
                            win_w=1.25, win_h=5.2, pilaster_mat=WHITE, trim_mat=WHITE)
        # Baroque scroll frontons on the 4 cross arms
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            f = Frame(
                rot_plan(cx, cz, *rot_plan(0, 0, -6.6, 12.2, side_ang), angle),
                rot_plan(cx, cz, *rot_plan(0, 0, 6.6, 12.2, side_ang), angle),
            )
            gable_fronton(p, f, 6.6, 5.2, ty + 16.4, 4.6, TURQ, WHITE, 0.6)

    # Central towering emerald-green & gold pear dome (~50 m above terrace)
    pear_dome(p, cx, cz, ty + 16.5, 4.6, 11.4, mat=DOME_GREEN,
              drum_r=4.0, drum_h=12.8, drum_mat=WHITE, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=3.6, collar_mat=GOLD)
    # 4 delicate baroque corner turret domes with gold crowns
    for du, dw in ((-7.2, -7.2), (7.2, -7.2), (7.2, 7.2), (-7.2, 7.2)):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        tur = circle(dx, dz, 2.0, 8, angle)
        p.prism(tur, ty + 12.5, ty + 19.2, TURQ, top=WHITE)
        pear_dome(p, dx, dz, ty + 19.2, 2.15, 5.6, mat=DOME_GREEN,
                  drum_r=1.65, drum_h=5.2, drum_mat=WHITE, drum_windows=4,
                  lantern=True, lantern_mat=GOLD, cross_h=2.0, collar_mat=GOLD)
    return p


def st_andrews_collider():
    p = Part("st_andrews_collider", 2)
    cx, cz, y = SITES["st_andrews"]
    angle = 0.40
    ty = y + 4.8
    p.prism(rect_ring(cx, cz, 17.5, 17.5, angle), y - 18.0, ty, STONE, top=STONE)
    p.prism(cross_ring(cx, cz, 12.2, 6.6, angle), ty, ty + 16.5, STONE, top=STONE)
    p.prism(circle(cx, cz, 4.6, 8), ty + 16.5, ty + 40.0, STONE, top=STONE)
    sf = Frame(rot_plan(cx, cz, -6.5, 17.5, angle), rot_plan(cx, cz, 6.5, 17.5, angle))
    p.box(sf, 0.0, 13.0, y - 6.0, ty, 0.0, 10.8, STONE, top=STONE)
    return p


# --------------------------------------------------- 5. Golden Gate (Zoloti Vorota)

def golden_gate(lod):
    p = Part(f"golden_gate_lod{lod}", lod, 105)
    cx, cz, y = SITES["golden_gate"]
    angle = 0.12
    f = local_frame(cx, cz, angle)

    # === Massive fortified masonry gate piers with central open archway ===
    # Players can swing/walk right through the central 7.4 m vaulted passage!
    pier_y1 = y + 13.8
    for u0, u1 in ((-14.0, -3.7), (3.7, 14.0)):
        p.box(f, u0, u1, y - 8.0, pier_y1, -7.8, 7.8, STONE_OLD, top=TIMBER)
        # Authentic medieval opus mixtum red-brick horizontal courses
        if lod < 2:
            for k in range(4):
                by = y + 1.8 + k * 2.8
                p.box(f, u0 - 0.06, u1 + 0.06, by, by + 0.72, -7.86, 7.86, BRICK, "tu")
    # Vault bridge slab spanning above the central arch (y + 9.2 .. y + 13.8)
    p.box(f, -3.8, 3.8, y + 9.2, pier_y1, -7.8, 7.8, STONE_OLD, top=TIMBER)
    # Arch ring molding on both north & south faces
    if lod < 2:
        segs = 10 if lod == 0 else 5
        for side_w in (-7.82, 7.82):
            for i in range(segs):
                a0 = math.pi * i / segs
                a1 = math.pi * (i + 1) / segs
                r = 3.75
                p.beam(
                    f(-r * math.cos(a0), y + 5.5 + r * math.sin(a0), side_w),
                    f(-r * math.cos(a1), y + 5.5 + r * math.sin(a1), side_w),
                    0.55, BRICK, 4,
                )

    # Wing earthen/masonry bastion walls flanking the gatehouse
    for u0, u1 in ((-28.0, -14.0), (14.0, 28.0)):
        p.box(f, u0, u1, y - 8.0, y + 7.6, -4.6, 4.6, STONE_OLD, top=TIMBER)
        if lod < 2:
            # Sloped timber palisade / parapet on top of rampart walls
            p.box(f, u0, u1, y + 7.6, y + 10.0, -3.2, 3.2, TIMBER, top=ROOF_DARK)

    # === Overhanging oak timber defensive gallery ===
    p.box(f, -15.2, 15.2, pier_y1, pier_y1 + 3.4, -8.8, 8.8, TIMBER, top=ROOF_DARK)
    # Subtle pitched timber shingle roof around the chapel base
    gal = rect_ring(cx, cz, 15.4, 9.0, angle)
    hip_roof(p, gal, pier_y1 + 3.4, 3.8, 2.5, ROOF_DARK)

    # === Church of the Annunciation crowning the gate ===
    ch_y = pier_y1 + 5.4
    chapel = rect_ring(cx, cz, 5.4, 4.8, angle)
    p.prism(chapel, ch_y, ch_y + 5.4, WHITE, top=ROOF_DARK)
    if lod < 2:
        for a, b in edges(chapel):
            facade_bays(p, a, b, ch_y, ch_y + 5.0, BRICK,
                        count=3, win_w=0.65, win_h=2.0, pilaster_mat=WHITE, trim_mat=STONE_OLD)
    # Gleaming golden Byzantine/pear dome + Orthodox cross (~28 m total)
    pear_dome(p, cx, cz, ch_y + 5.4, 2.85, 5.2, mat=GOLD,
              drum_r=2.3, drum_h=3.6, drum_mat=WHITE, drum_windows=6,
              lantern=False, cross_h=2.4)
    return p


def golden_gate_collider():
    p = Part("golden_gate_collider", 2)
    cx, cz, y = SITES["golden_gate"]
    angle = 0.12
    f = local_frame(cx, cz, angle)
    # Twin gate piers leave the central 7.4 m archway open for swinging & traversal.
    for u0, u1 in ((-14.0, -3.7), (3.7, 14.0)):
        p.box(f, u0, u1, y - 8.0, y + 13.8, -7.8, 7.8, STONE, top=STONE)
    p.box(f, -3.8, 3.8, y + 9.2, y + 13.8, -7.8, 7.8, STONE, top=STONE)
    for u0, u1 in ((-28.0, -14.0), (14.0, 28.0)):
        p.box(f, u0, u1, y - 8.0, y + 10.0, -4.6, 4.6, STONE, top=STONE)
    p.box(f, -15.2, 15.2, y + 13.8, y + 17.2, -8.8, 8.8, STONE, top=STONE)
    p.prism(rect_ring(cx, cz, 5.4, 4.8, angle), y + 19.2, y + 29.0, STONE, top=STONE)
    return p


MODELS = {
    "lavra": (lavra, lavra_collider),
    "st_sophia": (st_sophia, st_sophia_collider),
    "st_michaels": (st_michaels, st_michaels_collider),
    "st_andrews": (st_andrews, st_andrews_collider),
    "golden_gate": (golden_gate, golden_gate_collider),
}

NAMES = {
    "lavra": "Kyiv-Pechersk Lavra",
    "st_sophia": "St. Sophia's Cathedral",
    "st_michaels": "St. Michael's Golden-Domed Monastery",
    "st_andrews": "St. Andrew's Church",
    "golden_gate": "Golden Gate",
}

RANGES = {0: 150, 1: 520}


def _export_all():
    import bpy

    def _export(obj, path):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        path.parent.mkdir(parents=True, exist_ok=True)
        visual = "collider" not in obj.name
        bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_normals=visual,
            export_texcoords=False,
            export_attributes=visual,
            export_vertex_color="NONE",
            export_materials="EXPORT" if visual else "NONE",
            export_animations=False,
            export_draco_mesh_compression_enable=visual,
            export_draco_position_quantization=18,
            export_draco_normal_quantization=10,
            export_draco_generic_quantization=20,
            export_copyright="Kyiv Verse sacred landmarks",
        )

    def _tris(obj):
        obj.data.calc_loop_triangles()
        return len(obj.data.loop_triangles)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    root = bpy.data.collections.new("KYIV_SACRED_LANDMARKS")
    bpy.context.scene.collection.children.link(root)

    chunks = []
    stats = {}
    for name, (build, build_collider) in MODELS.items():
        col = bpy.data.collections.new(name.upper())
        root.children.link(col)
        folder = WORLD / "landmarks" / name
        entry = stats[name] = {}
        xs = ys = zs = None
        for lod in range(3):
            obj = build(lod).finish(col)
            path = folder / f"visual_lod{lod}.glb"
            _export(obj, path)
            entry[f"lod{lod}"] = dict(
                triangles=_tris(obj),
                kB=round(path.stat().st_size / 1000, 1),
                materials=len(obj.data.materials),
            )
            if lod == 0:
                xs, ys, zs = zip(*((v.co.x, v.co.z, -v.co.y) for v in obj.data.vertices))
        cobj = build_collider().finish(col)
        cpath = folder / "collider.glb"
        _export(cobj, cpath)
        entry["collider"] = dict(triangles=_tris(cobj), kB=round(cpath.stat().st_size / 1000, 1))
        chunks.append(dict(
            id=f"landmark_{name}",
            name=NAMES[name],
            visualUrl=f"/world/landmarks/{name}/visual_lod2.glb",
            colliderUrl=f"/world/landmarks/{name}/collider.glb",
            bounds=dict(
                min=dict(x=int(min(xs)) - 1, y=int(min(ys)) - 1, z=int(min(zs)) - 1),
                max=dict(x=int(max(xs)) + 1, y=int(max(ys)) + 1, z=int(max(zs)) + 1),
            ),
            surfaceTag="building",
            details=[dict(url=f"/world/landmarks/{name}/visual_lod{lod}.glb", distance=RANGES[lod])
                     for lod in (0, 1)],
        ))
        print(name, json.dumps(entry), flush=True)

    out_json = HERE / "sacred_chunks.json"
    out_json.write_text(json.dumps(chunks, indent=2) + "\n")
    print(f"Wrote {out_json}", flush=True)


if __name__ == "__main__":
    if "--export" in sys.argv:
        _export_all()
