"""Kyiv historic & sacred skyline landmarks.

Exports MODELS = {lavra, st_sophia, st_michaels, st_andrews, golden_gate}, each a
(build_visual(lod), build_collider()) pair matching towers.py / maidan.py.

Authoring uses game metres: x east, y up, z south (kit.Part converts to Blender
Z-up on finish() and the glTF exporter converts back to Y-up).

Can also be executed directly inside Blender to export all 5 GLB sets and emit
tools/kyiv/landmarks/sacred_chunks.json without touching manifest.json:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \\
        -P tools/kyiv/landmarks/sacred.py -- [--export [--golden-gate]]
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
    WORLD,
    Frame,
    Part,
    circle,
    dist,
    edges,
    offset,
    oriented,
)

# Register custom historic colors under landmark_paint_* so src/render/materialBinder.ts
# binds them automatically with WeaveKind.Paint without modifying src/.
SACRED_PALETTE = dict(
    landmark_paint_sacred_white="f4f0e8",
    landmark_paint_sacred_cream="e7cf93",       # Great Lavra soft yellow-ochre stucco
    landmark_paint_sacred_ochre="c9a45c",       # Baroque gold-ochre trim
    landmark_paint_sacred_sky="3c92d8",         # St. Michael's vivid sky-blue
    landmark_paint_sacred_sophia_turq="3a9b96", # St. Sophia Belltower turquoise-blue
    landmark_paint_sacred_turquoise="2ea8a0",   # St. Andrew's Rastrelli turquoise
    landmark_paint_sacred_dome_green="1f6e4a",  # Rich emerald-green copper domes
    landmark_paint_sacred_roof_green="2d7a56",  # Baroque green sheet-metal roofs
    landmark_paint_sacred_brick="964232",       # Golden Gate opus mixtum red plinthos
    landmark_paint_sacred_timber="5c3c22",      # Golden Gate dark oak hoarding
    landmark_paint_sacred_shingle="3d332c",     # Golden Gate dark timber shingle roof
    landmark_paint_sacred_stone_old="b9aa93",   # Golden Gate ancient limestone courses
)
PALETTE.update(SACRED_PALETTE)

WHITE = "landmark_paint_sacred_white"
CREAM = "landmark_paint_sacred_cream"
OCHRE = "landmark_paint_sacred_ochre"
SKY = "landmark_paint_sacred_sky"
SOPHIA_TURQ = "landmark_paint_sacred_sophia_turq"
TURQ = "landmark_paint_sacred_turquoise"
DOME_GREEN = "landmark_paint_sacred_dome_green"
ROOF_GREEN = "landmark_paint_sacred_roof_green"
BRICK = "landmark_paint_sacred_brick"
TIMBER = "landmark_paint_sacred_timber"
SHINGLE = "landmark_paint_sacred_shingle"
STONE_OLD = "landmark_paint_sacred_stone_old"

GOLD = "landmark_gold"
STONE = "landmark_stone_light"
GRANITE = "landmark_granite"
PAVING = "landmark_paving"
DARK = "landmark_window"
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
    golden_gate=(-824.77, -428.95, 106.76),
)

# ------------------------------------------------------------------ Helpers


def rot_plan(cx, cz, u, w, angle=0.0):
    c, s = math.cos(angle), math.sin(angle)
    return (cx + u * c - w * s, cz + u * s + w * c)


def rect_ring(cx, cz, hw, hd, angle=0.0):
    return oriented([
        rot_plan(cx, cz, -hw, -hd, angle),
        rot_plan(cx, cz, hw, -hd, angle),
        rot_plan(cx, cz, hw, hd, angle),
        rot_plan(cx, cz, -hw, hd, angle),
    ])


def local_frame(cx, cz, angle=0.0, y=0.0):
    return Frame(rot_plan(cx, cz, -1.0, 0.0, angle), rot_plan(cx, cz, 1.0, 0.0, angle), y)


def cross_ring(cx, cz, arm_l, arm_w, angle=0.0):
    L, W = arm_l, arm_w
    pts = [
        (-W, -L), (W, -L), (W, -W), (L, -W),
        (L, W), (W, W), (W, L), (-W, L),
        (-W, W), (-L, W), (-L, -W), (-W, -W),
    ]
    return oriented([rot_plan(cx, cz, u, w, angle) for u, w in pts])


def foundation(part, ring, y_ground, y_top, mat, skirt=8.0):
    part.prism(ring, y_ground - skirt, y_top, mat, top=mat)


def cornice_ring(part, ring, y, out=0.48, h=0.72, mat=WHITE):
    prof = [(0, 0), (out * 0.45, h * 0.38), (out, h * 0.62), (out, h), (0, h)]
    if part.lod == 2:
        prof = [(0, 0), (out, h * 0.7), (0, h)]
    part.sweep(ring, y, prof, mat)


def hip_roof(part, ring, y, inset, rise, mat, top=None):
    part.sweep(ring, y, [(0, 0), (-inset, rise)], mat)
    part.cap(offset(ring, -inset), y + rise, top or mat)


def gable_fronton(part, frame, u_c, half_w, y0, h, mat, trim=WHITE, depth=0.68, accent=None):
    """Ukrainian Baroque double-curved volute pediment with optional gilded medallion."""
    lod = part.lod
    n = [10, 6, 3][lod]
    pts = []
    for i in range(n + 1):
        t = i / n
        u = u_c - half_w + 2 * half_w * t
        s = math.sin(math.pi * t)
        y = y0 + h * (0.26 * s + 0.74 * (s ** 3))
        pts.append((u, y))
    front = [frame(u, y, depth) for u, y in pts] + [frame(u_c + half_w, y0, depth), frame(u_c - half_w, y0, depth)]
    back = [frame(u, y, -depth * 0.45) for u, y in reversed(pts)]
    part.face(front, mat)
    if lod < 2:
        for (u0, y_a), (u1, y_b) in zip(pts, pts[1:]):
            part.face([
                frame(u0, y_a, depth), frame(u1, y_b, depth),
                frame(u1, y_b, -depth * 0.45), frame(u0, y_a, -depth * 0.45),
            ], trim)
        part.face(
            [frame(u_c - half_w, y0, -depth * 0.45), frame(u_c + half_w, y0, -depth * 0.45)] + back,
            mat,
        )
        if accent and lod == 0:
            part.box(frame, u_c - 0.85, u_c + 0.85, y0 + h * 0.25, y0 + h * 0.56, depth, depth + 0.16, accent, "b")


def facade_bays(part, a, b, y0, y1, wall_mat, count=3, win_w=1.4, win_h=3.6, win_y=None,
                pilaster_mat=WHITE, trim_mat=WHITE, paired_cols=False, arch_top=True,
                band_mat=None):
    """Baroque elevation with pilasters (or paired columns), cornices, and arched windows."""
    f = Frame(a, b)
    lod = part.lod
    if lod == 2:
        part.wall(a, b, y0, y1, wall_mat, MASONRY, (0, count), (0, 2), 2)
        return
    part.wall(a, b, y0, y1, wall_mat)
    bay = f.length / count
    wy0 = y0 + (y1 - y0) * 0.30 if win_y is None else win_y
    wy1 = min(y1 - 1.4, wy0 + win_h)
    for i in range(count):
        uc = bay * (i + 0.5)
        hw = min(win_w * 0.5, bay * 0.26)
        if wy1 > wy0 + 0.8:
            part.box(f, uc - hw, uc + hw, wy0, wy1, 0.02, 0.09, DARK, "b")
            if lod == 0:
                part.box(f, uc - hw - 0.18, uc + hw + 0.18, wy0 - 0.22, wy0, 0.0, 0.28, trim_mat, "bu")
                part.box(f, uc - hw - 0.20, uc - hw, wy0, wy1, 0.0, 0.22, trim_mat, "b")
                part.box(f, uc + hw, uc + hw + 0.20, wy0, wy1, 0.0, 0.22, trim_mat, "b")
                if arch_top:
                    r = hw + 0.16
                    k = 6
                    for j in range(k):
                        t0 = math.pi * j / k
                        t1 = math.pi * (j + 1) / k
                        part.beam(
                            f(uc - r * math.cos(t0), wy1 + r * 0.72 * math.sin(t0), 0.14),
                            f(uc - r * math.cos(t1), wy1 + r * 0.72 * math.sin(t1), 0.14),
                            0.20, trim_mat, 4,
                        )
    # Pilasters / paired Corinthian-style columns separating bays
    if lod == 0:
        for i in range(count + 1):
            u = min(max(bay * i, 0.38), f.length - 0.38)
            if paired_cols:
                for off in (-0.34, 0.34):
                    uu = min(max(u + off, 0.2), f.length - 0.2)
                    px, pz = f.plan(uu, 0.26)
                    part.lathe(px, pz, [(0.26, y0), (0.21, y0 + 0.5), (0.19, y1 - 1.0),
                                        (0.28, y1 - 0.45), (0.28, y1 - 0.25)], 6, pilaster_mat, smooth=True)
            else:
                part.box(f, u - 0.30, u + 0.30, y0, y1 - 0.35, 0.0, 0.30, pilaster_mat, "bu")
                part.box(f, u - 0.44, u + 0.44, y1 - 0.95, y1 - 0.30, 0.0, 0.44, trim_mat, "bu")
        if band_mat:
            part.box(f, 0.0, f.length, y0 + (y1 - y0) * 0.22, y0 + (y1 - y0) * 0.25, 0.0, 0.18, band_mat, "b")


def pear_dome(part, cx, cz, y_base, radius, height, mat=GOLD,
              drum_r=None, drum_h=0.0, drum_mat=WHITE, drum_windows=6,
              lantern=True, lantern_mat=None, cross_h=None, n=None,
              collar_mat=None, flute=0.04, base_ring_mat=None):
    """Authentic Ukrainian Baroque pear-shaped dome with windowed drum, lantern & cross."""
    lod = part.lod
    segs = n or [18, 10, 6][lod]
    y_dome = y_base
    if drum_h > 0.0:
        dr = drum_r or radius * 0.90
        part.lathe(cx, cz, [
            (dr * 1.08, y_base - 0.25),
            (dr * 1.04, y_base + 0.5),
            (dr, y_base + 0.8),
            (dr, y_base + drum_h - 0.7),
            (dr * 1.14, y_base + drum_h - 0.3),
            (dr * 1.14, y_base + drum_h),
        ], segs, drum_mat, smooth=True)
        if base_ring_mat and lod < 2:
            part.lathe(cx, cz, [
                (dr * 1.16, y_base + drum_h - 0.32),
                (dr * 1.18, y_base + drum_h - 0.05),
                (dr * 1.02, y_base + drum_h + 0.25),
            ], segs, base_ring_mat, smooth=True)
        if lod < 2 and drum_windows > 0:
            w_count = drum_windows if lod == 0 else max(4, drum_windows // 2)
            for i in range(w_count):
                a = 2 * math.pi * i / w_count
                dx, dz = math.cos(a), -math.sin(a)
                f = Frame((cx + dx * dr, cz + dz * dr), (cx + dx * dr - dz, cz + dz * dr + dx))
                wh = min(drum_h * 0.54, max(1.0, drum_h - 1.6))
                wy = y_base + (drum_h - wh) * 0.48
                ww = max(0.32, dr * 0.22)
                part.box(f, -ww, ww, wy, wy + wh, -0.02, 0.14, DARK, "b")
                if lod == 0:
                    pa = a + math.pi / w_count
                    px, pz = cx + math.cos(pa) * (dr + 0.06), cz - math.sin(pa) * (dr + 0.06)
                    part.beam((px, y_base + 0.5, pz), (px, y_base + drum_h - 0.4, pz),
                              max(0.24, dr * 0.10), collar_mat or drum_mat, 4)
        y_dome = y_base + drum_h

    # Pronounced Ukrainian Baroque pear cupola silhouette
    prof = [
        (radius * 0.96, y_dome),
        (radius * 1.22, y_dome + height * 0.17),
        (radius * 1.18, y_dome + height * 0.33),
        (radius * 0.92, y_dome + height * 0.50),
        (radius * 0.58, y_dome + height * 0.67),
        (radius * 0.29, y_dome + height * 0.80),
        (radius * 0.18, y_dome + height * 0.89),
        (radius * 0.22, y_dome + height * 0.94),
        (0.0, y_dome + height),
    ]
    if lod == 2:
        prof = prof[::2] + [prof[-1]]
    part.lathe(cx, cz, prof, segs, mat, smooth=True, flute=flute if (lod == 0 and radius > 2.0) else 0.0)

    top_y = y_dome + height
    if lantern and height >= 2.8 and lod < 2:
        lh = height * 0.28
        lr = radius * 0.25
        lmat = lantern_mat or GOLD
        part.lathe(cx, cz, [
            (lr * 1.18, top_y - 0.28),
            (lr * 0.98, top_y + lh * 0.46),
            (lr * 1.32, top_y + lh * 0.62),
            (lr * 0.82, top_y + lh * 0.82),
            (0.0, top_y + lh),
        ], max(6, segs // 2), lmat, smooth=True)
        top_y += lh

    ch = cross_h if cross_h is not None else max(1.6, height * 0.28)
    if ch > 0.2:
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
                fw = ch * 0.22
                fy = top_y + ch * 0.30
                part.beam((cx - fw, fy - fw * 0.28, cz), (cx + fw, fy + fw * 0.28, cz),
                          thick * 0.72, GOLD, 4)


def clock_dials(part, cx, cz, radius, y, size=1.8, angle=0.0):
    if part.lod >= 2:
        return
    for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
        dx = math.cos(side_ang + angle) * radius
        dz = math.sin(side_ang + angle) * radius
        cf = Frame((cx + dx - dz * 0.2, cz + dz + dx * 0.2),
                   (cx + dx + dz * 0.2, cz + dz - dx * 0.2))
        hs = size * 0.5
        part.box(cf, -hs - 0.22, hs + 0.22, y - hs - 0.22, y + hs + 0.22, 0.0, 0.10, GOLD, "b")
        part.box(cf, -hs, hs, y - hs, y + hs, 0.08, 0.16, CLOCK, "b")


def classical_tier(part, cx, cz, y0, height, radius, wall_mat, trim_mat=WHITE,
                   n_cols=16, col_mat=WHITE, core_dark=True, cornice_out=0.75,
                   band_mat=None):
    """Cylindrical classical belltower tier with perimeter columns & recessed belfry arches."""
    lod = part.lod
    segs = [28, 14, 8][lod]
    inner_r = radius * 0.80
    part.lathe(cx, cz, [(inner_r, y0), (inner_r, y0 + height)], segs,
               DARK if core_dark else wall_mat, smooth=True)
    part.lathe(cx, cz, [(radius, y0), (radius, y0 + height * 0.20)], segs, wall_mat, smooth=True)
    part.lathe(cx, cz, [
        (radius, y0 + height * 0.78),
        (radius, y0 + height - 0.85),
        (radius + cornice_out, y0 + height - 0.50),
        (radius + cornice_out, y0 + height),
        (inner_r, y0 + height),
    ], segs, trim_mat, smooth=True)
    if band_mat and lod < 2:
        part.lathe(cx, cz, [
            (radius + 0.06, y0 + height * 0.19),
            (radius + 0.06, y0 + height * 0.23),
        ], segs, band_mat, smooth=True)
    cols = n_cols if lod == 0 else max(8, n_cols // 2) if lod == 1 else 0
    if cols > 0:
        col_r = max(0.28, (2 * math.pi * radius / cols) * 0.16)
        for i in range(cols):
            a = 2 * math.pi * i / cols
            px = cx + math.cos(a) * (radius - col_r * 0.35)
            pz = cz - math.sin(a) * (radius - col_r * 0.35)
            part.lathe(px, pz, [
                (col_r * 1.28, y0 + height * 0.18),
                (col_r, y0 + height * 0.24),
                (col_r * 0.86, y0 + height * 0.74),
                (col_r * 1.38, y0 + height * 0.80),
            ], 6 if lod == 0 else 4, col_mat, smooth=True)
    elif lod == 2:
        part.lathe(cx, cz, [(radius * 0.98, y0 + height * 0.20), (radius * 0.98, y0 + height * 0.78)],
                   segs, wall_mat, smooth=True)


# --------------------------------------------------------- 1. Kyiv-Pechersk Lavra

def lavra(lod):
    p = Part(f"lavra_lod{lod}", lod, 101)
    cx, cz, y = SITES["lavra"]
    angle = -0.18

    # === Great Lavra Belltower (96.5 m tall, 28.8 m base diameter, yellow-ochre & white) ===
    bx, bz = rot_plan(cx, cz, -28.0, 4.0, angle)
    foundation(p, rect_ring(bx, bz, 19.0, 19.0, angle), y, y + 0.6, PAVING, skirt=12.0)

    # Tier 1: massive rusticated octagonal base (28.8 m diameter = 14.4 m radius, 0..22 m)
    t1 = circle(bx, bz, 14.4, 8, math.pi / 8 + angle)
    p.prism(t1, y, y + 22.0, CREAM, top=WHITE)
    cornice_ring(p, t1, y + 21.0, 0.95, 1.15, WHITE)
    if lod < 2:
        for a, b in edges(t1):
            f = Frame(a, b)
            p.arch(f, 0, f.length, y + 0.6, y + 20.5,
                   f.length * 0.30, f.length * 0.70, y + 12.2, CREAM,
                   depth=1.5, reveal=WHITE, pane=DARK, n=8)
    # Tier 2: 32 Doric columns (22..45 m)
    classical_tier(p, bx, bz, y + 22.0, 23.0, 12.0, CREAM, WHITE,
                   n_cols=32 if lod == 0 else 16, col_mat=WHITE, cornice_out=0.88, band_mat=WHITE)
    # Tier 3: 16 Ionic columns (45..64 m)
    classical_tier(p, bx, bz, y + 45.0, 19.0, 9.6, CREAM, WHITE,
                   n_cols=16, col_mat=WHITE, cornice_out=0.78, band_mat=WHITE)
    # Tier 4: 8 Corinthian columns + 4 chiming clock dials (64..77 m)
    classical_tier(p, bx, bz, y + 64.0, 13.0, 7.2, CREAM, WHITE,
                   n_cols=8, col_mat=WHITE, cornice_out=0.68, band_mat=GOLD)
    clock_dials(p, bx, bz, 7.15, y + 71.0, size=2.2, angle=angle)
    # Gilded ribbed pear dome + lantern + cross reaching exact ~96.5 m
    pear_dome(p, bx, bz, y + 77.0, 6.4, 12.2, mat=GOLD,
              drum_r=5.6, drum_h=1.8, drum_mat=WHITE, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=5.0, n=[24, 12, 8][lod], flute=0.05)

    # === Dormition Cathedral (Uspenskyi Sobor) — true 3:2 ratio, pure white & 7 gold domes ===
    ux, uz = rot_plan(cx, cz, 42.0, -6.0, angle)
    foundation(p, rect_ring(ux, uz, 26.5, 19.0, angle), y, y + 0.8, GRANITE, skirt=12.0)

    nave = cross_ring(ux, uz, 24.0, 13.0, angle)
    p.prism(nave, y + 0.8, y + 20.5, WHITE, top=ROOF_GREEN)
    cornice_ring(p, nave, y + 19.7, 0.55, 0.85, WHITE)
    if lod < 2:
        for a, b in edges(nave):
            if dist(a, b) > 9.0:
                facade_bays(p, a, b, y + 0.8, y + 19.7, WHITE, count=3,
                            win_w=1.8, win_h=6.2, pilaster_mat=WHITE, trim_mat=OCHRE,
                            band_mat=OCHRE)
    for du, dw in ((-16.0, -12.0), (16.0, -12.0), (16.0, 12.0), (-16.0, 12.0)):
        px, pz = rot_plan(ux, uz, du, dw, angle)
        p.prism(rect_ring(px, pz, 5.2, 4.8, angle), y + 0.8, y + 16.0, WHITE, top=ROOF_GREEN)
        pear_dome(p, px, pz, y + 16.0, 3.4, 7.6, mat=GOLD,
                  drum_r=2.8, drum_h=6.4, drum_mat=WHITE, drum_windows=6,
                  cross_h=2.5, base_ring_mat=GOLD)
    pear_dome(p, ux, uz, y + 20.5, 6.4, 14.8, mat=GOLD,
              drum_r=5.5, drum_h=12.8, drum_mat=WHITE, drum_windows=8,
              cross_h=4.4, base_ring_mat=GOLD, flute=0.05)
    for du in (-14.5, 14.5):
        px, pz = rot_plan(ux, uz, du, 0.0, angle)
        pear_dome(p, px, pz, y + 20.5, 3.7, 8.6, mat=GOLD,
                  drum_r=3.1, drum_h=7.0, drum_mat=WHITE, drum_windows=6,
                  cross_h=2.7, base_ring_mat=GOLD)
    if lod < 2:
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            off = 24.0 if abs(math.cos(side_ang)) < 0.5 else 24.0
            f = Frame(
                rot_plan(ux, uz, *rot_plan(0, 0, -13.0, off, side_ang), angle),
                rot_plan(ux, uz, *rot_plan(0, 0, 13.0, off, side_ang), angle),
            )
            gable_fronton(p, f, 13.0, 9.8, y + 20.3, 8.0, WHITE, OCHRE, 0.85, accent=GOLD)

    # Low monastery wall connecting belltower and cathedral forecourt
    wf = Frame(rot_plan(cx, cz, -10.0, 12.0, angle), rot_plan(cx, cz, 18.0, 12.0, angle))
    p.box(wf, 0, wf.length, y - 3.0, y + 4.8, -0.7, 0.7, WHITE, top=ROOF_GREEN)
    return p


def lavra_collider():
    p = Part("lavra_collider", 2)
    cx, cz, y = SITES["lavra"]
    angle = -0.18
    bx, bz = rot_plan(cx, cz, -28.0, 4.0, angle)
    p.prism(rect_ring(bx, bz, 19.0, 19.0, angle), y - 12.0, y + 0.6, STONE, top=STONE)
    p.prism(circle(bx, bz, 14.4, 8, math.pi / 8 + angle), y, y + 22.0, STONE, top=STONE)
    p.prism(circle(bx, bz, 12.0, 8, angle), y + 22.0, y + 45.0, STONE, top=STONE)
    p.prism(circle(bx, bz, 9.6, 8, angle), y + 45.0, y + 64.0, STONE, top=STONE)
    p.prism(circle(bx, bz, 7.2, 8, angle), y + 64.0, y + 91.0, STONE, top=STONE)

    ux, uz = rot_plan(cx, cz, 42.0, -6.0, angle)
    p.prism(rect_ring(ux, uz, 26.5, 19.0, angle), y - 12.0, y + 20.5, STONE, top=STONE)
    p.prism(circle(ux, uz, 6.4, 8), y + 20.5, y + 48.0, STONE, top=STONE)
    return p


# ------------------------------------------------------ 2. St. Sophia's Cathedral

def st_sophia(lod):
    p = Part(f"st_sophia_lod{lod}", lod, 102)
    cx, cz, y = SITES["st_sophia"]
    angle = 0.22

    # === Cathedral: white Ukrainian Baroque walls, green pilasters/cornices, 13 domes ===
    outer = rect_ring(cx, cz, 26.0, 21.0, angle)
    foundation(p, outer, y, y + 0.6, PAVING, skirt=10.0)
    p.prism(outer, y + 0.6, y + 11.4, WHITE, top=ROOF_GREEN)
    cornice_ring(p, outer, y + 10.7, 0.50, 0.72, ROOF_GREEN)
    if lod < 2:
        for a, b in edges(outer):
            facade_bays(p, a, b, y + 0.6, y + 10.7, WHITE,
                        count=max(3, round(dist(a, b) / 7.5)),
                        win_w=1.5, win_h=4.4, pilaster_mat=ROOF_GREEN, trim_mat=WHITE,
                        band_mat=ROOF_GREEN)

    inner = rect_ring(cx, cz, 19.0, 15.5, angle)
    p.prism(inner, y + 11.4, y + 19.0, WHITE, top=ROOF_GREEN)
    cornice_ring(p, inner, y + 18.2, 0.55, 0.80, ROOF_GREEN)
    if lod < 2:
        for a, b in edges(inner):
            facade_bays(p, a, b, y + 11.4, y + 18.2, WHITE,
                        count=max(2, round(dist(a, b) / 7.0)),
                        win_w=1.4, win_h=3.8, pilaster_mat=ROOF_GREEN, trim_mat=WHITE)
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            span = 15.5 if abs(math.cos(side_ang)) < 0.5 else 19.0
            off = 19.0 if abs(math.cos(side_ang)) < 0.5 else 15.5
            f = Frame(
                rot_plan(cx, cz, *rot_plan(0, 0, -span, off, side_ang), angle),
                rot_plan(cx, cz, *rot_plan(0, 0, span, off, side_ang), angle),
            )
            gable_fronton(p, f, span, 7.8, y + 18.8, 5.6, WHITE, ROOF_GREEN, 0.70, accent=GOLD)

    # 13 domes: 1 central gold (Christ) + 12 emerald-green & gold (Apostles)
    pear_dome(p, cx, cz, y + 19.0, 5.8, 12.6, mat=GOLD,
              drum_r=5.0, drum_h=11.4, drum_mat=WHITE, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=4.0, collar_mat=ROOF_GREEN,
              base_ring_mat=GOLD, flute=0.05)
    for du, dw in ((-9.8, -8.2), (9.8, -8.2), (9.8, 8.2), (-9.8, 8.2)):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        pear_dome(p, dx, dz, y + 19.0, 3.2, 7.2, mat=DOME_GREEN,
                  drum_r=2.55, drum_h=7.0, drum_mat=WHITE, drum_windows=6,
                  lantern=True, lantern_mat=GOLD, cross_h=2.5,
                  collar_mat=ROOF_GREEN, base_ring_mat=GOLD)
    for du, dw in (
        (-19.5, -13.5), (0.0, -15.8), (19.5, -13.5),
        (-21.0, 0.0), (21.0, 0.0),
        (-19.5, 13.5), (0.0, 15.8), (19.5, 13.5),
    ):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        pear_dome(p, dx, dz, y + 11.4, 2.45, 5.6, mat=DOME_GREEN,
                  drum_r=1.9, drum_h=5.4, drum_mat=WHITE, drum_windows=4,
                  lantern=True, lantern_mat=GOLD, cross_h=2.0,
                  collar_mat=ROOF_GREEN, base_ring_mat=GOLD)

    # === St. Sophia Belltower (76 m, iconic turquoise-and-white Baroque 4 tiers) ===
    bx, bz = rot_plan(cx, cz, 56.0, 26.0, angle)
    bt1 = rect_ring(bx, bz, 10.6, 10.6, angle)
    foundation(p, bt1, y, y + 17.5, SOPHIA_TURQ, skirt=10.0)
    cornice_ring(p, bt1, y + 16.6, 0.70, 0.95, WHITE)
    if lod < 2:
        for a, b in edges(bt1):
            f = Frame(a, b)
            p.arch(f, 0, f.length, y, y + 16.0,
                   f.length * 0.34, f.length * 0.66, y + 9.4, SOPHIA_TURQ,
                   depth=1.3, reveal=WHITE, pane=DARK, n=8)
    bt2 = rect_ring(bx, bz, 8.2, 8.2, angle)
    p.prism(bt2, y + 17.5, y + 36.5, SOPHIA_TURQ, top=WHITE)
    cornice_ring(p, bt2, y + 35.7, 0.60, 0.85, WHITE)
    if lod < 2:
        for a, b in edges(bt2):
            facade_bays(p, a, b, y + 17.5, y + 35.7, SOPHIA_TURQ, count=2,
                        win_w=1.8, win_h=7.2, pilaster_mat=WHITE, trim_mat=WHITE,
                        paired_cols=True, band_mat=GOLD)
    bt3 = rect_ring(bx, bz, 6.2, 6.2, angle)
    p.prism(bt3, y + 36.5, y + 51.5, SOPHIA_TURQ, top=WHITE)
    cornice_ring(p, bt3, y + 50.7, 0.55, 0.80, WHITE)
    if lod < 2:
        for a, b in edges(bt3):
            facade_bays(p, a, b, y + 36.5, y + 50.7, SOPHIA_TURQ, count=1,
                        win_w=2.8, win_h=7.0, pilaster_mat=WHITE, trim_mat=WHITE,
                        paired_cols=True, band_mat=GOLD)
    bt4 = circle(bx, bz, 4.9, 8, angle)
    p.prism(bt4, y + 51.5, y + 60.5, WHITE, top=GOLD)
    cornice_ring(p, bt4, y + 59.8, 0.48, 0.70, WHITE)
    pear_dome(p, bx, bz, y + 60.5, 4.6, 10.6, mat=GOLD,
              drum_r=3.9, drum_h=1.4, drum_mat=SOPHIA_TURQ, drum_windows=6,
              lantern=True, lantern_mat=GOLD, cross_h=3.6, n=[18, 10, 8][lod],
              base_ring_mat=GOLD, flute=0.05)
    return p


def st_sophia_collider():
    p = Part("st_sophia_collider", 2)
    cx, cz, y = SITES["st_sophia"]
    angle = 0.22
    p.prism(rect_ring(cx, cz, 26.0, 21.0, angle), y - 10.0, y + 11.4, STONE, top=STONE)
    p.prism(rect_ring(cx, cz, 19.0, 15.5, angle), y + 11.4, y + 19.0, STONE, top=STONE)
    p.prism(circle(cx, cz, 5.8, 8), y + 19.0, y + 43.0, STONE, top=STONE)

    bx, bz = rot_plan(cx, cz, 56.0, 26.0, angle)
    p.prism(rect_ring(bx, bz, 10.6, 10.6, angle), y - 10.0, y + 17.5, STONE, top=STONE)
    p.prism(rect_ring(bx, bz, 8.2, 8.2, angle), y + 17.5, y + 36.5, STONE, top=STONE)
    p.prism(rect_ring(bx, bz, 6.2, 6.2, angle), y + 36.5, y + 51.5, STONE, top=STONE)
    p.prism(circle(bx, bz, 4.9, 8, angle), y + 51.5, y + 71.5, STONE, top=STONE)
    return p


# -------------------------------------------- 3. St. Michael's Golden-Domed Monastery

def st_michaels(lod):
    p = Part(f"st_michaels_lod{lod}", lod, 103)
    cx, cz, y = SITES["st_michaels"]
    angle = -0.15

    # === Vivid sky-blue cathedral with crisp white pilasters & 7 gleaming gold domes ===
    foundation(p, rect_ring(cx, cz, 22.0, 19.0, angle), y, y + 0.6, PAVING, skirt=10.0)
    nave = rect_ring(cx, cz, 20.0, 17.0, angle)
    p.prism(nave, y + 0.6, y + 19.4, SKY, top=ROOF_GREEN)
    cornice_ring(p, nave, y + 18.6, 0.58, 0.85, WHITE)
    if lod < 2:
        for a, b in edges(nave):
            facade_bays(p, a, b, y + 0.6, y + 18.6, SKY,
                        count=max(3, round(dist(a, b) / 7.5)),
                        win_w=1.75, win_h=6.0, pilaster_mat=WHITE, trim_mat=WHITE,
                        paired_cols=True, band_mat=WHITE)
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            span = 17.0 if abs(math.cos(side_ang)) < 0.5 else 20.0
            off = 20.0 if abs(math.cos(side_ang)) < 0.5 else 17.0
            f = Frame(
                rot_plan(cx, cz, *rot_plan(0, 0, -span, off, side_ang), angle),
                rot_plan(cx, cz, *rot_plan(0, 0, span, off, side_ang), angle),
            )
            gable_fronton(p, f, span, 7.6, y + 19.2, 6.6, SKY, WHITE, 0.72, accent=GOLD)

    pear_dome(p, cx, cz, y + 19.4, 5.6, 13.0, mat=GOLD,
              drum_r=4.8, drum_h=12.0, drum_mat=SKY, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=4.0, collar_mat=WHITE,
              base_ring_mat=GOLD, flute=0.05)
    for du, dw in ((-12.0, -10.5), (12.0, -10.5), (12.0, 10.5), (-12.0, 10.5)):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        pear_dome(p, dx, dz, y + 19.4, 3.2, 7.5, mat=GOLD,
                  drum_r=2.6, drum_h=6.8, drum_mat=SKY, drum_windows=6,
                  lantern=True, lantern_mat=GOLD, cross_h=2.6,
                  collar_mat=WHITE, base_ring_mat=GOLD)
    for dw in (-7.2, 7.2):
        dx, dz = rot_plan(cx, cz, -17.5, dw, angle)
        pear_dome(p, dx, dz, y + 19.4, 2.45, 5.8, mat=GOLD,
                  drum_r=1.95, drum_h=5.2, drum_mat=SKY, drum_windows=4,
                  lantern=True, lantern_mat=GOLD, cross_h=2.0,
                  collar_mat=WHITE, base_ring_mat=GOLD)

    # === 3-tier sky-blue & gold Belltower (~48 m) ===
    bx, bz = rot_plan(cx, cz, -48.0, 18.0, angle)
    bt1 = rect_ring(bx, bz, 8.8, 8.8, angle)
    foundation(p, bt1, y, y + 13.5, SKY, skirt=10.0)
    cornice_ring(p, bt1, y + 12.7, 0.58, 0.85, WHITE)
    if lod < 2:
        for a, b in edges(bt1):
            f = Frame(a, b)
            p.arch(f, 0, f.length, y, y + 12.2,
                   f.length * 0.30, f.length * 0.70, y + 7.2, SKY,
                   depth=1.4, reveal=WHITE, pane=DARK, n=8)
    bt2 = rect_ring(bx, bz, 6.8, 6.8, angle)
    p.prism(bt2, y + 13.5, y + 25.5, SKY, top=WHITE)
    cornice_ring(p, bt2, y + 24.8, 0.52, 0.75, WHITE)
    if lod < 2:
        for a, b in edges(bt2):
            facade_bays(p, a, b, y + 13.5, y + 24.8, SKY, count=2,
                        win_w=1.5, win_h=5.4, pilaster_mat=WHITE, trim_mat=WHITE,
                        paired_cols=True)
    bt3 = circle(bx, bz, 5.1, 8, angle)
    p.prism(bt3, y + 25.5, y + 34.5, SKY, top=WHITE)
    cornice_ring(p, bt3, y + 33.8, 0.48, 0.70, WHITE)
    clock_dials(p, bx, bz, 5.05, y + 31.8, size=1.7, angle=angle)
    pear_dome(p, bx, bz, y + 34.5, 4.5, 9.5, mat=GOLD,
              drum_r=3.8, drum_h=1.3, drum_mat=WHITE, drum_windows=6,
              lantern=True, lantern_mat=GOLD, cross_h=3.2, n=[18, 10, 8][lod],
              base_ring_mat=GOLD, flute=0.05)
    return p


def st_michaels_collider():
    p = Part("st_michaels_collider", 2)
    cx, cz, y = SITES["st_michaels"]
    angle = -0.15
    p.prism(rect_ring(cx, cz, 22.0, 19.0, angle), y - 10.0, y + 19.4, STONE, top=STONE)
    p.prism(circle(cx, cz, 5.6, 8), y + 19.4, y + 44.0, STONE, top=STONE)
    bx, bz = rot_plan(cx, cz, -48.0, 18.0, angle)
    p.prism(rect_ring(bx, bz, 8.8, 8.8, angle), y - 10.0, y + 13.5, STONE, top=STONE)
    p.prism(rect_ring(bx, bz, 6.8, 6.8, angle), y + 13.5, y + 25.5, STONE, top=STONE)
    p.prism(circle(bx, bz, 5.1, 8, angle), y + 25.5, y + 44.5, STONE, top=STONE)
    return p


# ----------------------------------------------------------- 4. St. Andrew's Church

def st_andrews(lod):
    p = Part(f"st_andrews_lod{lod}", lod, 104)
    cx, cz, y = SITES["st_andrews"]
    angle = 0.40

    # Massive 15 m-high stylobate retaining foundation on steep Andriivskyi Descent slope.
    terrace = rect_ring(cx, cz, 19.0, 17.5, angle)
    ty = y + 5.2
    foundation(p, terrace, y, ty, WHITE, skirt=18.0)
    cornice_ring(p, terrace, ty - 0.60, 0.55, 0.72, WHITE)
    if lod < 2:
        # Blind arched niches along the lower retaining wall
        for a, b in edges(terrace):
            f = Frame(a, b)
            n_arch = 3
            bay = f.length / n_arch
            for i in range(n_arch):
                p.box(f, bay * (i + 0.2), bay * (i + 0.8), y - 4.5, ty - 1.4, 0.02, 0.10, DARK, "b")
        # Balustrade parapet around the panoramic viewing platform
        rim = offset(terrace, -0.35)
        p.prism(rim, ty, ty + 1.2, WHITE)
        p.prism(offset(rim, -0.45)[::-1], ty, ty + 1.2, WHITE)
        p.cap(rim, ty + 1.2, WHITE)
        # Grand wide staircase descending toward Andriivskyi Descent
        sf = Frame(rot_plan(cx, cz, -6.5, 17.5, angle), rot_plan(cx, cz, 6.5, 17.5, angle))
        steps = 14 if lod == 0 else 4
        for i in range(steps):
            t0, t1 = i / steps, (i + 1) / steps
            sy_top = ty - t0 * 7.2
            p.box(sf, 0.4, 12.6, y - 6.0, sy_top, t0 * 11.5, t1 * 11.5, STONE, top=PAVING)
        for u in (0.0, 12.6):
            p.box(sf, u, u + 0.60, y - 6.0, ty + 0.7, 0.0, 11.8, WHITE, top=WHITE)

    # === Rastrelli Baroque church (31.7 x 20.4 m footprint, turquoise & white Corinthian) ===
    body = cross_ring(cx, cz, 15.8, 6.8, angle)
    p.prism(body, ty, ty + 16.5, TURQ, top=ROOF_GREEN)
    cornice_ring(p, body, ty + 15.7, 0.58, 0.88, WHITE)
    if lod < 2:
        for a, b in edges(body):
            if dist(a, b) > 5.0:
                facade_bays(p, a, b, ty, ty + 15.7, TURQ,
                            count=max(2, round(dist(a, b) / 5.5)),
                            win_w=1.3, win_h=5.4, pilaster_mat=WHITE, trim_mat=WHITE,
                            paired_cols=True)
        for side_ang in (0, math.pi / 2, math.pi, -math.pi / 2):
            off = 15.8
            f = Frame(
                rot_plan(cx, cz, *rot_plan(0, 0, -6.8, off, side_ang), angle),
                rot_plan(cx, cz, *rot_plan(0, 0, 6.8, off, side_ang), angle),
            )
            gable_fronton(p, f, 6.8, 5.4, ty + 16.3, 4.8, TURQ, WHITE, 0.65, accent=GOLD)

    # Central towering emerald-green & gold pear dome (~50 m above terrace)
    pear_dome(p, cx, cz, ty + 16.5, 4.8, 11.6, mat=DOME_GREEN,
              drum_r=4.1, drum_h=13.0, drum_mat=WHITE, drum_windows=8,
              lantern=True, lantern_mat=GOLD, cross_h=3.8, collar_mat=GOLD,
              base_ring_mat=GOLD, flute=0.05)
    # 4 slender Baroque corner turret cupolas on tall octagonal turquoise towers
    for du, dw in ((-7.4, -7.4), (7.4, -7.4), (7.4, 7.4), (-7.4, 7.4)):
        dx, dz = rot_plan(cx, cz, du, dw, angle)
        p.prism(circle(dx, dz, 2.05, 8, angle), ty + 12.2, ty + 19.6, TURQ, top=WHITE)
        pear_dome(p, dx, dz, ty + 19.6, 2.25, 5.8, mat=DOME_GREEN,
                  drum_r=1.68, drum_h=5.5, drum_mat=WHITE, drum_windows=4,
                  lantern=True, lantern_mat=GOLD, cross_h=2.1,
                  collar_mat=GOLD, base_ring_mat=GOLD)
    return p


def st_andrews_collider():
    p = Part("st_andrews_collider", 2)
    cx, cz, y = SITES["st_andrews"]
    angle = 0.40
    ty = y + 5.2
    p.prism(rect_ring(cx, cz, 19.0, 17.5, angle), y - 18.0, ty, STONE, top=STONE)
    p.prism(cross_ring(cx, cz, 15.8, 6.8, angle), ty, ty + 16.5, STONE, top=STONE)
    p.prism(circle(cx, cz, 4.8, 8), ty + 16.5, ty + 41.0, STONE, top=STONE)
    sf = Frame(rot_plan(cx, cz, -6.5, 17.5, angle), rot_plan(cx, cz, 6.5, 17.5, angle))
    p.box(sf, 0.0, 13.0, y - 6.0, ty, 0.0, 11.8, STONE, top=STONE)
    return p


# --------------------------------------------------- 5. Golden Gate (Zoloti Vorota)

# © OpenStreetMap contributors, ways 27830130 and 514581230–514581298.
# Origin is the drum centre. Local +w points down the passage towards the southern steps.
GATE_ANGLE = math.atan(1 / 3)
CLAY = "landmark_paint_gate_clay"
OAK = "landmark_paint_gate_oak"
PALETTE.update({CLAY: "cc8064", OAK: "896047"})


def gate_vault(p, f, start, end, height, collider):
    # Extrude the whole intrados, including both spandrels. The southern outer
    # portal sits below the main tower, so its arch has a lower spring line.
    radius = 3.25
    spring = 4.0 if height == 8 else 5.7
    segments = [20, 10, 6][p.lod]
    for left, right in ((-5.2, -radius), (radius, 5.2)):
        p.box(f, left, right, -2, height, start, end, CLAY, "tu")
    p.box(f, -5.2, 5.2, height, height + 0.9, start, end, CLAY, "u", top="landmark_roof")
    arc = [(-math.cos(i * math.pi / segments), math.sin(i * math.pi / segments))
           for i in range(segments + 1)]
    for i, ((a, b), (c, d)) in enumerate(zip(arc, arc[1:])):
        x, y = a * radius, spring + b * radius
        xx, yy = c * radius, spring + d * radius
        p.face([f(x, y, start), f(xx, yy, start), f(xx, yy, end), f(x, y, end)], BRICK)
        for sign, w in ((-1, start), (1, end)):
            p.face([f(x, y, w), f(xx, yy, w), f(xx, height, w), f(x, height, w)][::sign], CLAY)
            if collider or p.lod == 2:
                continue
            outer = radius + 0.46
            w += sign * 0.035
            p.face([f(x, y, w), f(xx, yy, w), f(c * outer, spring + d * outer, w),
                    f(a * outer, spring + b * outer, w)][::sign], BRICK if i % 3 else STONE_OLD)
    if collider:
        return
    for sign, w in ((-1, start), (1, end)):
        if w == 8.8 and sign < 0:
            continue
        if w == 8.8:
            p.box(f, -5.2, 5.2, 13.45, 13.85, w, w + .17, BRICK)
            for x in (-3.6, -1.8, 0, 1.8, 3.6):
                p.box(f, x - .18, x + .18, 11, 12.45, w, w + .06, DARK)
        for side in (-1, 1):
            x = side * (radius + .23)
            p.box(f, x - .23, x + .23, -1, spring, w - .05, w + .05, BRICK)
        if p.lod == 0:
            for i in range(27 if w == 8.8 else -3, round(height * 3)):
                y = i / 3
                half = math.sqrt(max(0, (radius + .47)**2 - max(0, y - spring)**2))
                for left, right in ((-5.2, -half), (half, 5.2)):
                    p.wall(f.plan(sign * left, w + sign * .018),
                           f.plan(sign * right, w + sign * .018), f.y + y, f.y + y + .055, BRICK)
    w = start + .45 if start < 0 else end - .45
    if start < 0:
        for side in (-1, 1):
            x = side * 4.75
            for depth in (-10.3, -8.8, -7.3, -5.8, 6.1, 7.6):
                p.box(f, x - .45, x + .45, 13.9, 14.9, depth - .37, depth + .37, CLAY,
                      "u", top="landmark_roof")
        for x in (-4.8, -3.15, -1.57, 0, 1.57, 3.15, 4.8):
            p.box(f, x - .38, x + .38, 13.9, 14.9, 7.9, 8.8, CLAY, "u", top="landmark_roof")
    for x in (-4.8, -3.15, -1.57, 0, 1.57, 3.15, 4.8):
        p.box(f, x - .38, x + .38, height + .9, height + 1.9, w - .45, w + .45,
              CLAY, "u", top="landmark_roof")
    if p.lod < 2:
        # Raised portcullis leaves the player route through the museum passable.
        w = start + .58
        for i in range(-6, 7):
            x = i * .47
            p.box(f, x - .075, x + .075, spring + .1, spring + radius, w, w + .15, TIMBER)
        for i in range(5):
            h = spring + .34 + .6 * i
            p.box(f, -radius, radius, h, h + .13, w - .09, w + .22, TIMBER)


def gate_rampart(p, f, side, collider):
    def box(a, b, low, high, start, end, mat):
        p.box(f, *sorted((side * a, side * b)), low, high, start, end, mat)

    for start, end, height in ((-12.3, -10, 6), (-10, -6.4, 8), (-6.4, -5, 10), (-5, 4.75, 13)):
        box(5.2, 11.8, -2, height, start, end, TIMBER)
        if not collider and p.lod < 2:
            box(5.2, 11.9, height - .25, height + .05, start - .1, end + .06, SHINGLE)
            if p.lod == 0:
                for i in range(-3, height * 3):
                    y = i / 3
                    mat = OAK if i % 4 else TIMBER
                    near, far = (end, start) if side > 0 else (start, end)
                    p.wall(f.plan(11.85 * side, near), f.plan(11.85 * side, far),
                           f.y + y, f.y + y + .28, mat)
                    if y >= height - 2 or start == -12.3:
                        right, left = sorted((11.8 * side, 5.2 * side), reverse=True)
                        p.wall(f.plan(right, start - .025), f.plan(left, start - .025),
                               f.y + y, f.y + y + .28, mat)
    # Sloping log revetment on the south side.
    a, b = side * 5.2, side * 11.8
    p.face([f(a, -.9, 13.3), f(b, -.9, 13.3), f(b, 10, 4.75), f(a, 10, 4.75)][::side], SHINGLE)
    p.face([f(b, -2, 13.3), f(b, -2, 4.75), f(b, 10, 4.75), f(b, -.9, 13.3)][::side], TIMBER)
    box(5.2, 14.6, 13, 15.35, 1.5, 6, TIMBER)
    p.face([f(14.6 * side, 15.35, 6), f(14.6 * side, 15.35, 1.5),
            f(14.6 * side, 16.25, 3.75)][::side], OAK)
    for w in (1.1, 6.4):
        p.face([f(a, 15.35, w), f(15 * side, 15.35, w), f(15 * side, 16.25, 3.75),
                f(a, 16.25, 3.75)][::(side if w > 3 else -side)], SHINGLE)
    if collider or p.lod == 2:
        return
    for i in range(6):
        x = 5.8 + i * 1.56
        box(x, x + .72, 14, 14.85, 1.46, 6.04, "landmark_screen")
    for w in (1.85, 3.2, 4.5):
        p.beam(f(side * 11.7, 10.5, w), f(side * 14.2, 13, w), .53, OAK)
    for w in (-11.9, -9.5, -6, -4.5, -.3, 4.45):
        height = 6 if w < -10 else 8 if w < -6.4 else 10 if w < -5 else 13
        box(11.8, 12.1, -1.4, height, w - .17, w + .17, TIMBER)
    if p.lod == 0:
        for i in range(7):
            y = 13.08 + .32 * i
            for w in (1.47, 6.03):
                if 14 <= y < 14.85:
                    continue
                box(5.2, 14.63, y, y + .23, w - .025, w + .025, OAK)
        for i in range(17):
            x = side * (5.4 + i * .39)
            p.beam(f(x, -.9, 13.35), f(x, 10, 4.8), .48, OAK if i % 5 else TIMBER)


def gate_chapel(p, f, collider):
    cx, cz = f.p
    p.box(f, -5.2, 5.2, 13.9, 19, -5, 5, CLAY, "u", top="landmark_roof")
    if not collider:
        # Three curved zakomary on each elevation with a higher central vault.
        for a, b in edges(rect_ring(cx, cz, 5.2, 5, GATE_ANGLE)):
            front = Frame(a, b, f.y)
            bay = front.length / 3
            n = [10, 6, 4][p.lod]
            for i in range(3):
                mid = (i + .5) * bay
                rise = 2 if i == 1 else 1
                curve = [(mid - bay * .5 * math.cos(j * math.pi / n), 19 + rise * math.sin(j * math.pi / n))
                         for j in range(n + 1)]
                for (u, h), (v, k) in zip(curve, curve[1:]):
                    p.face([front(u, 18.95), front(v, 18.95), front(v, k), front(u, h)], CLAY)
                    p.face([front(u, h, .15), front(v, k, .15), front(v, k, -2), front(u, h, -2)], "landmark_roof")
                if p.lod < 2:
                    for (u, h), (v, k) in zip(curve, curve[1:]):
                        p.face([front(u, h - .15, .04), front(v, k - .15, .04),
                                front(v, k, .04), front(u, h, .04)], BRICK)
                    p.box(front, mid - .32, mid + .32, 16.1, 18.7, .01, .08, DARK)
                    p.box(front, i * bay, i * bay + .24, 14, 19, 0, .21, BRICK)
                    if p.lod == 0:
                        for x in (mid - .4, mid + .4):
                            p.box(front, x - .08, x + .08, 16.05, 18.8, 0, .13, STONE_OLD, "b")
                        p.box(front, mid - .49, mid + .49, 16, 16.13, 0, .16, STONE_OLD, "b")
                        for j in range(4):
                            p.box(front, mid - .95, mid + .95, 15 + j * .22, 15.1 + j * .22, 0, .1, BRICK)
        hip_roof(p, rect_ring(cx, cz, 5.18, 4.98, GATE_ANGLE), f.y + 19, 3.6, 2.3, "landmark_roof")
    else:
        p.box(f, -4, 4, 19, 21, -4, 4, STONE, "u")
    n = [24, 16, 8][p.lod]
    p.lathe(cx, cz, [(2, f.y + 20), (2, f.y + 25)], n, CLAY, smooth=False)
    p.lathe(cx, cz, [(r, f.y + h) for r, h in ((2, 24.8), (2.23, 25), (2, 25.7),
                                                (1.48, 26.4), (.74, 26.8), (0, 27.15))], n, GOLD)
    if collider:
        return
    if p.lod < 2:
        for h in (21.37, 24.26, 24.64):
            p.lathe(cx, cz, [(2, f.y + h), (2.13, f.y + h + .07), (2, f.y + h + .15)], n, BRICK)
        for a, b in edges(circle(cx, cz, 2.18, 8)):
            frame = Frame(a, b, f.y)
            mid = frame.length / 2
            p.box(frame, mid - .23, mid + .23, 21.7, 24, 0, .04, DARK, "b")
            p.box(frame, 0, .19, 21, 24.8, -.2, .08, BRICK)
    p.box(f, -.085, .085, 26.9, 29.25, -.085, .085, GOLD)
    p.box(f, -.7, .7, 28.37, 28.52, -.09, .09, GOLD)


def golden_gate(lod, collider=False):
    p = Part("golden_gate_collider" if collider else f"golden_gate_lod{lod}", lod, 105)
    cx, cz, y = SITES["golden_gate"]
    f = Frame((cx, cz), rot_plan(cx, cz, 1, 0, GATE_ANGLE), y)
    gate_vault(p, f, -12.3, 8.8, 13, collider)
    gate_vault(p, f, 8.8, 13.3, 8, collider)
    for side in (-1, 1):
        gate_rampart(p, f, side, collider)
    gate_chapel(p, f, collider)
    return p


def golden_gate_collider():
    return golden_gate(2, collider=True)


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


def _export_all(only=None):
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
        if only and name != only:
            continue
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
    if only:
        chunks = [chunks[0] if c["id"] == chunks[0]["id"] else c for c in json.loads(out_json.read_text())]
    out_json.write_text(json.dumps(chunks, indent=2) + "\n")
    print(f"Wrote {out_json}", flush=True)


if __name__ == "__main__":
    if "--export" in sys.argv:
        _export_all("golden_gate" if "--golden-gate" in sys.argv else None)
