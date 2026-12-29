"""Kyiv modern & monumental skyline landmarks.

Models:
  1. motherland         — Motherland Monument / Batkivshchyna-Maty (102 m)
  2. olimpiyskiy        — NSC Olimpiyskiy Stadium
  3. kyiv_tv_tower      — Kyiv TV Tower (385 m)
  4. podil_ferris_wheel — Podil Ferris Wheel on Kontraktova Square (43 m)

Run directly through Blender to export GLBs and skyline_chunks.json without
touching manifest.json or generate.py:

  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      -P tools/kyiv/landmarks/skyline.py -- [names...]
"""

import json
import math
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).parent))
from kit import GLASS, PLAIN, WORLD, Frame, Part, body, circle, linear, oriented, sheet

# Exact spherical transverse Mercator projection from tools/kyiv/extract.py.
_EARTH_RADIUS = 6378137.0
_LAT0 = math.radians(50.44499969482422)
_LON0 = math.radians(30.524999618530273)


def wgs84_to_game(lat_deg, lon_deg):
    """Project (lat, lon) in WGS84 degrees to game metres (x east, z south)."""
    lam = math.radians(lon_deg) - _LON0
    phi = math.radians(lat_deg)
    b = math.cos(phi) * math.sin(lam)
    x = 0.5 * _EARTH_RADIUS * math.log((1.0 + b) / (1.0 - b))
    north = _EARTH_RADIUS * (math.atan2(math.tan(phi), math.cos(lam)) - _LAT0)
    return x, -north


# Material helpers: standard kit slots plus landmark_paint_* (supported by materialBinder.ts).
WHITE = "landmark_steel_white"
STEEL = "landmark_steel_grey"
METAL = "landmark_metal"
DARK_METAL = "landmark_metal_dark"
CONCRETE = "landmark_concrete"
CONCRETE_DARK = "landmark_concrete_dark"
GRANITE = "landmark_granite"
PAVING = "landmark_paving"
GLASS_BLUE = "landmark_glass_blue"
GLASS_DARK = "landmark_glass_dark"
GOLD = "landmark_gold"
LAWN = "landmark_lawn"
MARKING = "landmark_marking"
TRACK = "landmark_roof_tile"
SIGN_BLUE = "landmark_signage_blue"
SIGN_YELLOW = "landmark_signage"
LAMP = "landmark_emissive"
TV_RED = "landmark_paint_tv_red"
BLUE_SEAT = "landmark_paint_seat_blue"
YELLOW_SEAT = "landmark_paint_seat_yellow"

_EXTRA_COLORS = {
    TV_RED: "c83228",
    BLUE_SEAT: "2a6fb8",
    YELLOW_SEAT: "e2b82a",
}


def ensure_extra_materials():
    """Register custom landmark_paint_* materials with Blender Principled BSDF."""
    for name, hex_rgb in _EXTRA_COLORS.items():
        if bpy.data.materials.get(name):
            continue
        mat = bpy.data.materials.new(name)
        rgb = [linear(v) for v in bytes.fromhex(hex_rgb)]
        mat.use_nodes = True
        mat.use_backface_culling = True
        node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        node.inputs["Base Color"].default_value = (*rgb, 1.0)
        node.inputs["Roughness"].default_value = 0.65
        mat.diffuse_color = (*rgb, 1.0)


def _ensure_kit_extra():
    """Allow Part.finish() to resolve custom landmark_paint_* slots."""
    import kit

    for name, hex_rgb in _EXTRA_COLORS.items():
        kit.PALETTE.setdefault(name, hex_rgb)


_ensure_kit_extra()


def _rot(cx, cz, ux, uz, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    return cx + ux * c - uz * s, cz + ux * s + uz * c


def _disc(part, cx, cz, r, y, n, mat, up=True):
    ring = circle(cx, cz, r, n)
    part.cap(ring, y, mat, up=up)


def _cylinder(part, cx, cz, r0, r1, y0, y1, n, mat, cap_top=True, cap_bottom=False, smooth=True):
    part.lathe(cx, cz, [(r0, y0), (r1, y1)], n, mat, smooth=smooth)
    if cap_top and r1 > 1e-3:
        _disc(part, cx, cz, r1, y1, n, mat, up=True)
    if cap_bottom and r0 > 1e-3:
        _disc(part, cx, cz, r0, y0, n, mat, up=False)


def _ring_band(part, cx, cz, r_in, r_out, y0, y1, n, mat, smooth=True):
    """Hollow annular ring between r_in and r_out from y0 to y1."""
    outer = circle(cx, cz, r_out, n)
    inner = circle(cx, cz, r_in, n)
    part.prism(outer, y0, y1, mat, smooth=smooth)
    part.prism(inner[::-1], y0, y1, mat, smooth=smooth)
    for i in range(n):
        j = (i + 1) % n
        part.face(
            [(outer[i][0], y1, outer[i][1]), (outer[j][0], y1, outer[j][1]),
             (inner[j][0], y1, inner[j][1]), (inner[i][0], y1, inner[i][1])],
            mat,
        )
        part.face(
            [(inner[i][0], y0, inner[i][1]), (inner[j][0], y0, inner[j][1]),
             (outer[j][0], y0, outer[j][1]), (outer[i][0], y0, outer[i][1])],
            mat,
        )


def _ellipse_ring(cx, cz, rx, rz, n, yaw=0.0):
    c, s = math.cos(yaw), math.sin(yaw)
    pts = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        lx, lz = rx * math.cos(t), rz * math.sin(t)
        pts.append((cx + lx * c - lz * s, cz + lx * s + lz * c))
    return oriented(pts)


def _ellipse_band(part, cx, cz, rx_in, rz_in, rx_out, rz_out, y0, y1, n, mat, yaw=0.0, smooth=True):
    outer = _ellipse_ring(cx, cz, rx_out, rz_out, n, yaw)
    inner = _ellipse_ring(cx, cz, rx_in, rz_in, n, yaw)
    for i in range(n):
        j = (i + 1) % n
        part.face(
            [(outer[i][0], y1, outer[i][1]), (outer[j][0], y1, outer[j][1]),
             (inner[j][0], y1, inner[j][1]), (inner[i][0], y1, inner[i][1])],
            mat,
        )
        part.face(
            [(inner[i][0], y0, inner[i][1]), (inner[j][0], y0, inner[j][1]),
             (outer[j][0], y0, outer[j][1]), (outer[i][0], y0, outer[i][1])],
            mat,
        )
    part.prism(outer, y0, y1, mat, smooth=smooth)
    part.prism(inner[::-1], y0, y1, mat, smooth=smooth)


# =============================================================================
# 1. Motherland Monument / Batkivshchyna-Maty (102 m total)
# =============================================================================
# 50.4265°N, 30.5631°E -> Pechersk hill overlooking the Dnipro.
# Terrain center y = 84.36 m, slope down to 75.67 m on the flanks.
MX, MZ = wgs84_to_game(50.4265, 30.5631)
MY = 84.36
M_FOUNDATION = 72.0
# Facing east-southeast towards the Dnipro river.
M_YAW = 0.28
M_FRAME = Frame(
    (MX, MZ),
    (MX - math.sin(M_YAW), MZ + math.cos(M_YAW)),
    y=MY,
)


def motherland(lod):
    p = Part(f"motherland_lod{lod}", lod, 101)
    fine = lod == 0
    n_base = [32, 16, 8][lod]
    n_fig = [20, 12, 6][lod]
    f = M_FRAME

    # --- Stepped bastion / museum plinth anchored deep into the Dnipro bluff ---
    plaza = circle(MX, MZ, 30.0, n_base)
    p.prism(plaza, M_FOUNDATION, MY + 1.8, GRANITE, top=PAVING, smooth=False)
    terrace = circle(MX, MZ, 24.5, n_base)
    p.prism(terrace, MY + 1.8, MY + 4.5, CONCRETE_DARK, top=PAVING, smooth=False)

    # --- Sloped 40 m concrete museum pedestal (MY + 4.5 to MY + 40.0) ---
    ped_profile = [
        (22.5, MY + 4.5),
        (21.2, MY + 9.0),
        (19.0, MY + 16.0),
        (16.2, MY + 24.5),
        (13.2, MY + 33.0),
        (11.4, MY + 37.8),
        (12.2, MY + 39.2),
        (11.6, MY + 40.0),
    ]
    if lod == 2:
        ped_profile = [(22.5, MY + 4.5), (16.5, MY + 23.0), (11.8, MY + 40.0)]
    p.lathe(MX, MZ, ped_profile, n_base, CONCRETE, smooth=False)
    _disc(p, MX, MZ, 11.6, MY + 40.0, n_base, CONCRETE_DARK, up=True)

    # Vertical structural ribs / buttresses around the sloped pedestal
    n_ribs = 16 if fine else (8 if lod == 1 else 0)
    for i in range(n_ribs):
        a = 2.0 * math.pi * i / n_ribs
        x0, z0 = MX + 22.8 * math.cos(a), MZ + 22.8 * math.sin(a)
        x1, z1 = MX + 11.9 * math.cos(a), MZ + 11.9 * math.sin(a)
        p.beam((x0, MY + 4.5, z0), (x1, MY + 38.6, z1), 0.9 if fine else 1.2, CONCRETE_DARK, 4)

    # Recessed museum entrance portals on lower drum
    if lod < 2:
        for i in range(8):
            a = 2.0 * math.pi * i / 8
            px, pz = MX + 21.6 * math.cos(a), MZ + 21.6 * math.sin(a)
            tx, tz = -math.sin(a), math.cos(a)
            pf = Frame((px - tx * 2.6, pz - tz * 2.6), (px + tx * 2.6, pz + tz * 2.6), y=MY)
            p.box(pf, 0.4, 4.8, 4.5, 8.6, -0.8, 0.6, GLASS_DARK, "bu")
            p.box(pf, 0.0, 5.2, 8.6, 9.3, -0.8, 1.0, DARK_METAL, "bu")

    # Observation collar ring at y = 40 m
    if lod < 2:
        _ring_band(p, MX, MZ, 10.2, 12.6, MY + 38.8, MY + 40.2, n_base, DARK_METAL, smooth=False)

    # --- 62 m Stainless-steel Motherland figure (MY + 40.0 to MY + 102.0) ---
    # Base plinth directly under the skirt
    _cylinder(p, MX, MZ, 8.0, 7.3, MY + 40.0, MY + 41.8, n_fig, DARK_METAL, cap_top=True, smooth=False)

    # Sculpted draped torso + skirt lofted bottom-to-top
    robe_sections = [
        (0.0, 41.5, 0.0, 6.8, 5.8),
        (0.0, 46.5, 0.1, 6.1, 5.0),
        (0.0, 53.0, 0.15, 5.3, 4.3),
        (0.0, 60.0, 0.2, 4.4, 3.6),
        (0.0, 66.5, 0.25, 3.6, 3.0),   # waist
        (0.0, 72.5, 0.3, 4.3, 3.4),    # chest
        (0.0, 77.2, 0.2, 5.1, 3.2),    # shoulders
        (0.0, 79.4, 0.1, 2.0, 1.8),    # neck base
        (0.0, 81.0, 0.05, 1.4, 1.35),  # neck
    ]
    if lod == 2:
        robe_sections = [robe_sections[0], robe_sections[2], robe_sections[4], robe_sections[6], robe_sections[8]]
    body(p, f, robe_sections, n_fig, WHITE, smooth=True)

    # Vertical robe drapery folds / pleats for iconic metallic facet lines
    n_pleats = 12 if fine else (8 if lod == 1 else 0)
    for i in range(n_pleats):
        a = 2.0 * math.pi * i / n_pleats
        r_bot, r_mid, r_top = 6.9, 5.2, 3.7
        u0, w0 = r_bot * math.cos(a), r_bot * 0.85 * math.sin(a)
        u1, w1 = r_mid * math.cos(a), r_mid * 0.82 * math.sin(a) + 0.15
        u2, w2 = r_top * math.cos(a), r_top * 0.82 * math.sin(a) + 0.25
        p.beam(f(u0, 41.8, w0), f(u1, 55.0, w1), 0.72 if fine else 0.95, METAL, 4)
        p.beam(f(u1, 55.0, w1), f(u2, 66.5, w2), 0.55 if fine else 0.75, METAL, 4)

    # Sculpted head & flowing hair/drapery band
    head_sections = [
        (0.0, 80.9, 0.1, 1.3, 1.25),
        (0.0, 82.4, 0.15, 1.9, 2.0),
        (0.0, 84.0, 0.05, 1.75, 1.9),
        (0.0, 85.1, -0.1, 1.05, 1.2),
    ]
    body(p, f, head_sections, max(8, n_fig // 2), WHITE, smooth=True)
    if lod < 2:
        # Swept back metallic hair / mantle behind head
        cape = [
            (-1.8, 77.2, -2.2), (1.8, 77.2, -2.2),
            (2.8, 66.0, -3.5), (3.8, 52.0, -4.6),
            (-3.8, 52.0, -4.6), (-2.8, 66.0, -3.5),
        ]
        sheet(p, f, cape, METAL, 0.55)

    # --- Right arm raised overhead holding the 16 m sword (reaches MY + 102 m) ---
    r_shoulder = f(-4.5, 76.4, 0.3)
    r_elbow = f(-6.8, 82.5, 0.9)
    r_hand = f(-5.8, 88.2, 1.0)
    arm_n = 8 if fine else (6 if lod == 1 else 4)
    p.beam(r_shoulder, r_elbow, 2.3, WHITE, arm_n)
    p.beam(r_elbow, r_hand, 1.9, WHITE, arm_n)
    # Fist / hilt
    p.beam(f(-5.8, 85.8, 1.0), f(-5.8, 88.8, 1.0), 0.75, DARK_METAL, 6)
    # Crossguard
    p.beam(f(-8.0, 88.6, 1.0), f(-3.6, 88.6, 1.0), 0.8, GOLD, 4)
    # 16 m straight sword blade tapering to exact MY + 102.0 m
    blade_pts = [
        (-6.6, 88.8, 1.22), (-5.0, 88.8, 1.22),
        (-5.25, 98.8, 1.15), (-5.8, 102.0, 1.0),
        (-6.35, 98.8, 1.15),
    ]
    sheet(p, f, blade_pts, WHITE, 0.44)
    if lod < 2:
        # Raised central sword ridge
        p.beam(f(-5.8, 88.8, 1.26), f(-5.8, 101.6, 1.02), 0.24, STEEL, 4)

    # --- Left arm raised holding the 13 m × 8 m shield with Ukrainian Tryzub ---
    l_shoulder = f(4.5, 76.4, 0.3)
    l_elbow = f(7.8, 80.5, 0.9)
    l_hand = f(8.8, 85.6, 1.5)
    p.beam(l_shoulder, l_elbow, 2.3, WHITE, arm_n)
    p.beam(l_elbow, l_hand, 1.9, WHITE, arm_n)

    # Shield plate (approx 8.2 m wide × 13.0 m tall) facing out towards the Dnipro
    sc_u, sc_y, sc_w = 9.0, 86.2, 2.1
    shield_outer = [
        (sc_u - 4.1, sc_y + 5.8, sc_w),
        (sc_u + 4.1, sc_y + 5.8, sc_w),
        (sc_u + 4.1, sc_y - 1.2, sc_w),
        (sc_u + 2.7, sc_y - 4.6, sc_w),
        (sc_u,       sc_y - 6.8, sc_w),
        (sc_u - 2.7, sc_y - 4.6, sc_w),
        (sc_u - 4.1, sc_y - 1.2, sc_w),
    ]
    sheet(p, f, shield_outer, METAL, 0.65)
    # Beveled metallic rim
    if lod < 2:
        for a, b in zip(shield_outer, shield_outer[1:] + shield_outer[:1]):
            p.beam(f(*a), f(*b), 0.42, DARK_METAL, 4)

    # Ukrainian Trident (Tryzub) relief emblem on the front face of the shield
    tw = sc_w + 0.16
    trident_thick = 0.42 if fine else 0.55
    # Center spear
    p.beam(f(sc_u, sc_y - 3.6, tw), f(sc_u, sc_y + 3.8, tw), trident_thick, GOLD, 4)
    # Left & right outer prongs
    for s in (-1, 1):
        p.beam(f(sc_u + s * 2.1, sc_y - 1.2, tw), f(sc_u + s * 2.1, sc_y + 2.8, tw), trident_thick, GOLD, 4)
        p.beam(f(sc_u + s * 2.1, sc_y - 1.2, tw), f(sc_u, sc_y - 3.6, tw), trident_thick, GOLD, 4)
        # Inner scroll crossbars
        p.beam(f(sc_u, sc_y - 0.6, tw), f(sc_u + s * 2.1, sc_y + 0.5, tw), trident_thick * 0.85, GOLD, 4)
        p.beam(f(sc_u + s * 1.1, sc_y - 2.1, tw), f(sc_u + s * 1.1, sc_y + 1.4, tw), trident_thick * 0.72, GOLD, 4)

    return p


def motherland_collider():
    p = Part("motherland_collider", 2)
    p.prism(circle(MX, MZ, 30.0, 12), M_FOUNDATION, MY + 1.8, CONCRETE, top=CONCRETE)
    p.prism(circle(MX, MZ, 24.5, 12), MY + 1.8, MY + 4.5, CONCRETE, top=CONCRETE)
    p.lathe(MX, MZ, [(22.5, MY + 4.5), (11.8, MY + 40.0)], 12, CONCRETE, smooth=False)
    _disc(p, MX, MZ, 11.8, MY + 40.0, 12, CONCRETE, up=True)
    p.lathe(MX, MZ, [(7.2, MY + 40.0), (4.6, MY + 78.0), (2.2, MY + 85.0)], 8, CONCRETE, smooth=False)
    f = M_FRAME
    p.box(f, -6.7, -4.9, 76.0, 102.0, 0.4, 1.6, CONCRETE)
    p.box(f, 4.9, 13.1, 79.4, 92.0, 1.1, 2.5, CONCRETE)
    return p


# =============================================================================
# 2. NSC Olimpiyskiy Stadium
# =============================================================================
# 50.4334°N, 30.5218°E -> Bowl set into the western slope of Cherepanova Hill.
# Pitch y = 38.41 m, east hill rises to ~64.7 m, west side ~42-47 m.
OX, OZ = wgs84_to_game(50.4334, 30.5218)
OY = 38.5
O_FOUNDATION = 33.5
# Slight rotation matching the real stadium alignment (~N-S).
O_YAW = -0.14


def olimpiyskiy(lod):
    p = Part(f"olimpiyskiy_lod{lod}", lod, 202)
    fine = lod == 0
    n = [48, 28, 16][lod]
    yaw = O_YAW

    # --- Stadium pitch, markings & running track ---
    track_outer = _ellipse_ring(OX, OZ, 72.0, 96.0, n, yaw)
    p.cap(track_outer, OY + 0.35, TRACK, up=True)
    pitch_oval = _ellipse_ring(OX, OZ, 56.0, 80.0, n, yaw)
    p.cap(pitch_oval, OY + 0.50, LAWN, up=True)

    # White pitch lines (rectangular football field inside oval)
    if lod < 2:
        pf = Frame(
            (OX, OZ),
            (OX - math.sin(yaw), OZ + math.cos(yaw)),
            y=OY + 0.58,
        )
        hw, hl = 34.0, 52.5
        for a, b in (
            ((-hw, -hl), (hw, -hl)), ((hw, -hl), (hw, hl)),
            ((hw, hl), (-hw, hl)), ((-hw, hl), (-hw, -hl)),
            ((-hw, 0), (hw, 0)),
        ):
            p.beam(pf(a[0], 0, a[1]), pf(b[0], 0, b[1]), 0.45, MARKING, 3)

    # --- Outer foundation skirt anchored into Cherepanova Hill ---
    outer_wall_rx, outer_wall_rz = 122.0, 148.0
    plinth = _ellipse_ring(OX, OZ, outer_wall_rx + 5.0, outer_wall_rz + 5.0, n, yaw)
    p.prism(plinth, O_FOUNDATION, OY + 5.5, CONCRETE_DARK, top=PAVING, smooth=False)

    # --- Exterior glazed facade & concrete concourse ring ---
    facade_ring = _ellipse_ring(OX, OZ, outer_wall_rx, outer_wall_rz, n, yaw)
    p.prism(facade_ring, OY + 5.5, OY + 10.0, CONCRETE, smooth=False)
    p.prism(
        facade_ring, OY + 10.0, OY + 34.5, GLASS_BLUE,
        smooth=True, width=4.0, floors=5, base=0, style=GLASS,
    )
    p.prism(facade_ring, OY + 34.5, OY + 37.5, WHITE, smooth=False)

    # --- Inner stepped seating bowl (2 tiers with blue/yellow Kyiv seat bands) ---
    # Lower tier (OY + 1.5 -> OY + 15.0)
    tiers = [
        (72.0, 96.0, 88.0, 112.0, OY + 0.5, OY + 10.5, BLUE_SEAT),
        (88.0, 112.0, 96.0, 120.0, OY + 10.5, OY + 15.0, YELLOW_SEAT),
        (96.0, 120.0, 102.0, 126.0, OY + 15.0, OY + 16.5, CONCRETE_DARK),  # concourse
        (100.0, 124.0, 113.0, 138.0, OY + 16.5, OY + 27.5, BLUE_SEAT),
        (113.0, 138.0, 120.0, 146.0, OY + 27.5, OY + 34.5, YELLOW_SEAT),
    ]
    if lod == 2:
        tiers = [
            (72.0, 96.0, 98.0, 122.0, OY + 0.5, OY + 16.5, BLUE_SEAT),
            (98.0, 122.0, 120.0, 146.0, OY + 16.5, OY + 34.5, YELLOW_SEAT),
        ]
    for rx0, rz0, rx1, rz1, y0, y1, mat in tiers:
        inner = _ellipse_ring(OX, OZ, rx0, rz0, n, yaw)
        outer = _ellipse_ring(OX, OZ, rx1, rz1, n, yaw)
        for i in range(n):
            j = (i + 1) % n
            # Inward-facing sloped bowl surface
            p.face(
                [(inner[j][0], y0, inner[j][1]), (inner[i][0], y0, inner[i][1]),
                 (outer[i][0], y1, outer[i][1]), (outer[j][0], y1, outer[j][1])],
                mat, smooth=True,
            )

    # Top bowl rim promenade connecting seating bowl to outer glazed facade
    _ellipse_band(p, OX, OZ, 120.0, 146.0, 122.5, 148.5, OY + 34.5, OY + 37.5, n, CONCRETE, yaw, smooth=False)

    # --- Iconic perimeter columns supporting the tensioned roof ring ---
    n_cols = 36 if fine else (20 if lod == 1 else 12)
    c_yaw, s_yaw = math.cos(yaw), math.sin(yaw)
    for i in range(n_cols):
        t = 2.0 * math.pi * i / n_cols
        lx0, lz0 = 126.5 * math.cos(t), 152.5 * math.sin(t)
        lx1, lz1 = 123.5 * math.cos(t), 149.5 * math.sin(t)
        x0, z0 = OX + lx0 * c_yaw - lz0 * s_yaw, OZ + lx0 * s_yaw + lz0 * c_yaw
        x1, z1 = OX + lx1 * c_yaw - lz1 * s_yaw, OZ + lx1 * s_yaw + lz1 * c_yaw
        p.beam((x0, OY + 5.0, z0), (x1, OY + 43.0, z1), 1.6 if fine else 2.2, WHITE, 6 if fine else 4)
        if fine:
            # Cantilever roof outrigger strut inward
            lxi, lzi = 104.0 * math.cos(t), 129.0 * math.sin(t)
            xi, zi = OX + lxi * c_yaw - lzi * s_yaw, OZ + lxi * s_yaw + lzi * c_yaw
            p.beam((x1, OY + 43.0, z1), (xi, OY + 39.8, zi), 0.75, STEEL, 4)

    # --- Tensioned translucent roof canopy ring ---
    # Gently scalloped outer compression ring overhanging the upper seating tier
    roof_n = n
    outer_pts = _ellipse_ring(OX, OZ, 125.0, 151.0, roof_n, yaw)
    mid_pts = _ellipse_ring(OX, OZ, 94.0, 118.0, roof_n, yaw)
    inner_pts = _ellipse_ring(OX, OZ, 64.0, 88.0, roof_n, yaw)

    for i in range(roof_n):
        j = (i + 1) % roof_n
        ti = 2.0 * math.pi * i / roof_n
        tj = 2.0 * math.pi * j / roof_n
        # Characteristic wave around the outer stadium roof
        yo_i = OY + 42.5 + 1.8 * math.cos(2.0 * ti)
        yo_j = OY + 42.5 + 1.8 * math.cos(2.0 * tj)
        ym_i = OY + 40.8 + 1.2 * math.cos(2.0 * ti)
        ym_j = OY + 40.8 + 1.2 * math.cos(2.0 * tj)
        yi_i = OY + 39.2 + 0.8 * math.cos(2.0 * ti)
        yi_j = OY + 39.2 + 0.8 * math.cos(2.0 * tj)

        # Outer white membrane ring (top & underside)
        p.face([(outer_pts[i][0], yo_i, outer_pts[i][1]), (outer_pts[j][0], yo_j, outer_pts[j][1]),
                (mid_pts[j][0], ym_j, mid_pts[j][1]), (mid_pts[i][0], ym_i, mid_pts[i][1])], WHITE, smooth=True)
        p.face([(mid_pts[i][0], ym_i - 0.5, mid_pts[i][1]), (mid_pts[j][0], ym_j - 0.5, mid_pts[j][1]),
                (outer_pts[j][0], yo_j - 0.5, outer_pts[j][1]), (outer_pts[i][0], yo_i - 0.5, outer_pts[i][1])],
               STEEL, smooth=True)

        # Inner translucent skylight ring
        p.face([(mid_pts[i][0], ym_i, mid_pts[i][1]), (mid_pts[j][0], ym_j, mid_pts[j][1]),
                (inner_pts[j][0], yi_j, inner_pts[j][1]), (inner_pts[i][0], yi_i, inner_pts[i][1])],
               GLASS_BLUE, smooth=True)
        p.face([(inner_pts[i][0], yi_i - 0.4, inner_pts[i][1]), (inner_pts[j][0], yi_j - 0.4, inner_pts[j][1]),
                (mid_pts[j][0], ym_j - 0.4, mid_pts[j][1]), (mid_pts[i][0], ym_i - 0.4, mid_pts[i][1])],
               GLASS_BLUE, smooth=True)

        # Outer fascia thickness
        p.face([(outer_pts[i][0], yo_i - 1.6, outer_pts[i][1]), (outer_pts[j][0], yo_j - 1.6, outer_pts[j][1]),
                (outer_pts[j][0], yo_j, outer_pts[j][1]), (outer_pts[i][0], yo_i, outer_pts[i][1])],
               WHITE, smooth=True)
        # Inner compression ring / floodlight band
        p.face([(inner_pts[j][0], yi_j - 1.2, inner_pts[j][1]), (inner_pts[i][0], yi_i - 1.2, inner_pts[i][1]),
                (inner_pts[i][0], yi_i, inner_pts[i][1]), (inner_pts[j][0], yi_j, inner_pts[j][1])],
               LAMP if lod < 2 else WHITE, smooth=True)

    # Roof tension cables / ribs at fine & mid LOD
    if lod < 2:
        step = max(1, roof_n // (24 if fine else 12))
        for i in range(0, roof_n, step):
            p.beam(
                (outer_pts[i][0], OY + 43.2, outer_pts[i][1]),
                (inner_pts[i][0], OY + 39.4, inner_pts[i][1]),
                0.45 if fine else 0.7, STEEL, 4,
            )

    return p


def olimpiyskiy_collider():
    p = Part("olimpiyskiy_collider", 2)
    n = 20
    # Pitch floor
    p.cap(_ellipse_ring(OX, OZ, 74.0, 98.0, n, O_YAW), OY + 0.45, CONCRETE, up=True)
    # Outer stadium shell
    p.prism(_ellipse_ring(OX, OZ, 123.0, 149.0, n, O_YAW), O_FOUNDATION, OY + 37.5, CONCRETE, smooth=False)
    # Inner seating slope
    inner = _ellipse_ring(OX, OZ, 72.0, 96.0, n, O_YAW)
    outer = _ellipse_ring(OX, OZ, 120.0, 146.0, n, O_YAW)
    for i in range(n):
        j = (i + 1) % n
        p.face(
            [(inner[j][0], OY + 0.5, inner[j][1]), (inner[i][0], OY + 0.5, inner[i][1]),
             (outer[i][0], OY + 34.5, outer[i][1]), (outer[j][0], OY + 34.5, outer[j][1])],
            CONCRETE,
        )
    # Roof ring
    _ellipse_band(p, OX, OZ, 64.0, 88.0, 125.0, 151.0, OY + 39.0, OY + 42.8, n, CONCRETE, O_YAW, smooth=False)
    return p


# =============================================================================
# 3. Kyiv TV Tower (385 m total)
# =============================================================================
# 50.4712°N, 30.4539°E -> Near Dorohozhychi / Babyn Yar.
# Median surrounding ground y ≈ 98.0 m (slope 87.5–123.3 m).
# Foundation piers drop to 84.0 m so all 4 legs remain firmly grounded.
TX, TZ = wgs84_to_game(50.4712, 30.4539)
TY = 98.0
T_FOUNDATION = 84.0


def _tower_radius(h):
    """Profile radius (m) of the iconic hyperboloid-to-mast Kyiv TV Tower."""
    if h <= 80.0:
        t = h / 80.0
        # Dramatic curved inward flare from 28 m at base to 9.2 m at lower deck.
        return 28.0 - 18.8 * (t ** 0.62)
    if h <= 200.0:
        t = (h - 80.0) / 120.0
        return 9.2 - 3.6 * t
    if h <= 290.0:
        t = (h - 200.0) / 90.0
        return 4.2 - 1.8 * t
    t = (h - 290.0) / 95.0
    return 1.9 - 1.35 * t


def kyiv_tv_tower(lod):
    p = Part(f"kyiv_tv_tower_lod{lod}", lod, 303)
    fine = lod == 0
    # 4 splayed primary legs anchored along diagonals (NE, NW, SW, SE)
    leg_angles = [math.pi / 4.0 + i * math.pi / 2.0 for i in range(4)]

    # --- Massive concrete foundation piers for all 4 legs ---
    for a in leg_angles:
        px, pz = TX + 28.0 * math.cos(a), TZ + 28.0 * math.sin(a)
        _cylinder(p, px, pz, 5.2, 4.2, T_FOUNDATION, TY + 6.0, 8 if fine else 6, CONCRETE_DARK, cap_top=True, smooth=False)

    # Central ground utility pavilion below the 4-leg arch
    _cylinder(p, TX, TZ, 13.0, 12.6, T_FOUNDATION, TY + 9.0, 8, CONCRETE, cap_top=True, smooth=False)
    if lod < 2:
        _cylinder(p, TX, TZ, 12.8, 12.8, TY + 3.5, TY + 6.8, 8, GLASS_DARK, cap_top=False, smooth=False)

    # --- 4-leg splayed lattice base (0 m -> 80 m) ---
    base_steps = 8 if fine else (5 if lod == 1 else 3)
    for k in range(base_steps):
        h0 = 80.0 * k / base_steps
        h1 = 80.0 * (k + 1) / base_steps
        r0, r1 = _tower_radius(h0), _tower_radius(h1)
        mat = TV_RED if (k // (2 if fine else 1)) % 2 == 0 else WHITE
        brace_mat = mat
        leg_size = 2.4 - 0.8 * (k / base_steps)
        if lod == 2:
            leg_size *= 1.35
        for i in range(4):
            a0 = leg_angles[i]
            a1 = leg_angles[(i + 1) % 4]
            p00 = (TX + r0 * math.cos(a0), TY + h0, TZ + r0 * math.sin(a0))
            p01 = (TX + r1 * math.cos(a0), TY + h1, TZ + r1 * math.sin(a0))
            p10 = (TX + r0 * math.cos(a1), TY + h0, TZ + r0 * math.sin(a1))
            p11 = (TX + r1 * math.cos(a1), TY + h1, TZ + r1 * math.sin(a1))
            # Primary leg chord
            p.beam(p00, p01, leg_size, mat, 6 if fine else 4)
            # Horizontal ring tie
            if k > 0:
                p.beam(p00, p10, 0.9 if fine else 1.2, brace_mat, 4)
            # Diagonal X-bracing between legs (skip lowest arch opening for iconic look)
            if k >= (1 if fine else 0) and lod < 2:
                b_size = 0.65 if fine else 0.85
                p.beam(p00, p11, b_size, brace_mat, 3)
                p.beam(p10, p01, b_size, brace_mat, 3)

    # Central elevator core tube rising from utility pavilion through both decks
    _cylinder(p, TX, TZ, 3.8, 3.0, TY + 9.0, TY + 200.0, 10 if fine else 6, WHITE, cap_top=True, smooth=True)

    # --- Lower observation / equipment deck (h = 78 m to 86 m) ---
    n_deck = 16 if fine else 8
    _cylinder(p, TX, TZ, 10.5, 14.8, TY + 76.0, TY + 79.0, n_deck, STEEL, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 14.8, 14.8, TY + 79.0, TY + 84.5, n_deck, WHITE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 15.0, 15.0, TY + 80.2, TY + 83.2, n_deck, GLASS_DARK, cap_top=False, smooth=False)
    _cylinder(p, TX, TZ, 14.8, 13.0, TY + 84.5, TY + 86.2, n_deck, TV_RED, cap_top=True, smooth=False)

    # --- Main tapering octagonal lattice shaft (h = 84 m to 200 m) ---
    n_shaft = 8 if fine else (6 if lod == 1 else 4)
    shaft_steps = 12 if fine else (8 if lod == 1 else 6)
    shaft_angles = [2.0 * math.pi * i / n_shaft for i in range(n_shaft)]
    for k in range(shaft_steps):
        h0 = 84.0 + 116.0 * k / shaft_steps
        h1 = 84.0 + 116.0 * (k + 1) / shaft_steps
        r0, r1 = _tower_radius(h0), _tower_radius(h1)
        band = int((h0 - 80.0) / 24.0)
        mat = TV_RED if band % 2 == 1 else WHITE
        if lod == 2:
            # Bold solid banded octagonal shaft at far LOD so silhouette never shimmers
            _cylinder(p, TX, TZ, r0, r1, TY + h0, TY + h1, 6, mat, cap_top=False, smooth=False)
            continue
        chord = 0.95 if fine else 1.25
        for i in range(n_shaft):
            a0 = shaft_angles[i]
            a1 = shaft_angles[(i + 1) % n_shaft]
            p00 = (TX + r0 * math.cos(a0), TY + h0, TZ + r0 * math.sin(a0))
            p01 = (TX + r1 * math.cos(a0), TY + h1, TZ + r1 * math.sin(a0))
            p10 = (TX + r0 * math.cos(a1), TY + h0, TZ + r0 * math.sin(a1))
            p11 = (TX + r1 * math.cos(a1), TY + h1, TZ + r1 * math.sin(a1))
            p.beam(p00, p01, chord, mat, 4)
            p.beam(p00, p10, 0.55 if fine else 0.75, mat, 3)
            if fine or (k % 2 == 0):
                p.beam(p00, p11, 0.42 if fine else 0.6, mat, 3)

    # --- Upper technical / observation deck (h = 196 m to 206 m) ---
    _cylinder(p, TX, TZ, 6.2, 11.4, TY + 195.0, TY + 198.0, n_deck, STEEL, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 11.4, 11.4, TY + 198.0, TY + 203.5, n_deck, WHITE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 11.6, 11.6, TY + 199.4, TY + 202.2, n_deck, GLASS_DARK, cap_top=False, smooth=False)
    _cylinder(p, TX, TZ, 11.4, 9.8, TY + 203.5, TY + 205.5, n_deck, TV_RED, cap_top=True, smooth=False)
    if lod < 2:
        _cylinder(p, TX, TZ, 11.8, 11.8, TY + 202.6, TY + 203.4, n_deck, LAMP, cap_top=False, smooth=False)

    # --- Slender red-and-white upper antenna mast (h = 205 m to 385 m) ---
    mast_bands = [
        (205.0, 235.0, 4.1, 3.3, WHITE),
        (235.0, 265.0, 3.3, 2.6, TV_RED),
        (265.0, 295.0, 2.6, 2.0, WHITE),
        (295.0, 325.0, 1.9, 1.4, TV_RED),
        (325.0, 355.0, 1.4, 0.95, WHITE),
        (355.0, 385.0, 0.95, 0.35, TV_RED),
    ]
    n_mast = 8 if fine else 6
    for h0, h1, r0, r1, mat in mast_bands:
        _cylinder(p, TX, TZ, r0, r1, TY + h0, TY + h1, n_mast, mat, cap_top=True, smooth=True)
        # Small intermediate antenna collars at fine LOD
        if fine and h1 < 350.0:
            _cylinder(p, TX, TZ, r1 + 0.9, r1 + 0.9, TY + h1 - 0.8, TY + h1 + 0.8, n_mast, DARK_METAL, cap_top=True, smooth=False)

    # Top glowing aviation warning beacon at 385 m
    _cylinder(p, TX, TZ, 0.9, 0.5, TY + 383.5, TY + 386.0, 6, LAMP, cap_top=True, smooth=True)

    return p


def kyiv_tv_tower_collider():
    p = Part("kyiv_tv_tower_collider", 2)
    leg_angles = [math.pi / 4.0 + i * math.pi / 2.0 for i in range(4)]
    for a in leg_angles:
        p0 = (TX + 28.0 * math.cos(a), T_FOUNDATION, TZ + 28.0 * math.sin(a))
        p1 = (TX + 9.2 * math.cos(a), TY + 80.0, TZ + 9.2 * math.sin(a))
        p.beam(p0, p1, 3.2, CONCRETE, 4)
    _cylinder(p, TX, TZ, 13.0, 12.6, T_FOUNDATION, TY + 9.0, 8, CONCRETE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 4.2, 3.2, TY + 9.0, TY + 80.0, 6, CONCRETE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 14.8, 14.8, TY + 77.0, TY + 86.0, 8, CONCRETE, cap_top=True, cap_bottom=True, smooth=False)
    _cylinder(p, TX, TZ, 9.2, 5.6, TY + 86.0, TY + 198.0, 8, CONCRETE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 11.5, 11.5, TY + 196.0, TY + 205.5, 8, CONCRETE, cap_top=True, cap_bottom=True, smooth=False)
    _cylinder(p, TX, TZ, 4.0, 0.5, TY + 205.5, TY + 385.0, 6, CONCRETE, cap_top=True, smooth=False)
    return p


# =============================================================================
# 4. Podil Ferris Wheel — Kontraktova Square (43 m total)
# =============================================================================
# 50.4646°N, 30.5177°E -> Flat square in Podil (y = 12.47 m).
FX, FZ = wgs84_to_game(50.4646, 30.5177)
FY = 12.5
F_FOUNDATION = 10.5
# Align wheel face roughly with Kontraktova Square axis.
F_YAW = 0.52
F_HUB_Y = 23.0
F_RADIUS = 19.5


def podil_ferris_wheel(lod):
    p = Part(f"podil_ferris_wheel_lod{lod}", lod, 404)
    fine = lod == 0
    f = Frame(
        (FX, FZ),
        (FX + math.cos(F_YAW), FZ + math.sin(F_YAW)),
        y=FY,
    )
    # In local frame f: u = along wheel plane (left/right), w = axle direction (front/back), y = up.

    # --- Base boarding platform & operator booth ---
    p.box(f, -12.5, 12.5, F_FOUNDATION - FY, 0.9, -9.0, 9.0, GRANITE, "u", top=PAVING)
    p.box(f, -11.0, 11.0, 0.9, 1.5, -7.2, 7.2, CONCRETE, "u", top=PAVING)
    # White boarding kiosk beside wheel
    p.box(f, 7.2, 11.6, 1.5, 4.5, 2.2, 6.2, WHITE, "u", top=DARK_METAL)
    if lod < 2:
        p.box(f, 7.5, 11.3, 2.2, 3.9, 6.2, 6.35, GLASS_BLUE, "bu")

    # --- 4 white A-frame support legs flanking the wheel plane ---
    leg_w = 3.2
    leg_size = 0.95 if fine else 1.25
    for s_w in (-1, 1):
        w = s_w * leg_w
        hub = f(0.0, F_HUB_Y, w)
        for s_u in (-1, 1):
            foot = f(s_u * 9.8, 1.3, w * 1.65)
            p.beam(foot, hub, leg_size, WHITE, 6 if fine else 4)
        # Cross tie beam midway up each A-frame
        if lod < 2:
            p.beam(f(-5.4, 11.0, w * 1.3), f(5.4, 11.0, w * 1.3), 0.5, STEEL, 4)

    # Central horizontal axle hub
    p.beam(f(0.0, F_HUB_Y, -leg_w - 0.8), f(0.0, F_HUB_Y, leg_w + 0.8), 2.2, DARK_METAL, 8 if fine else 6)
    if lod < 2:
        p.beam(f(0.0, F_HUB_Y, -leg_w - 1.0), f(0.0, F_HUB_Y, leg_w + 1.0), 1.3, WHITE, 8 if fine else 6)

    # --- Double-ring spoked wheel rim ---
    n_spokes = 24 if fine else (16 if lod == 1 else 12)
    rim_w = 1.65
    r_out = F_RADIUS
    r_in = F_RADIUS - 1.75
    rim_size = 0.52 if fine else 0.72
    spoke_size = 0.28 if fine else 0.42

    for i in range(n_spokes):
        t0 = 2.0 * math.pi * i / n_spokes
        t1 = 2.0 * math.pi * (i + 1) / n_spokes
        c0, s0 = math.cos(t0), math.sin(t0)
        c1, s1 = math.cos(t1), math.sin(t1)

        # Two parallel rim planes (front & back)
        for sw in (-1, 1):
            w = sw * rim_w
            p.beam(f(r_out * c0, F_HUB_Y + r_out * s0, w), f(r_out * c1, F_HUB_Y + r_out * s1, w), rim_size, WHITE, 4)
            if lod < 2:
                p.beam(f(r_in * c0, F_HUB_Y + r_in * s0, w), f(r_in * c1, F_HUB_Y + r_in * s1, w), rim_size * 0.8, WHITE, 4)
            # Radial spoke from hub to rim
            p.beam(f(0.0, F_HUB_Y, w), f(r_out * c0, F_HUB_Y + r_out * s0, w), spoke_size, WHITE, 3)

        # Transverse rim rungs & glowing LED accent on rim
        p.beam(
            f(r_out * c0, F_HUB_Y + r_out * s0, -rim_w),
            f(r_out * c0, F_HUB_Y + r_out * s0, rim_w),
            0.34, STEEL, 4,
        )
        if fine:
            p.beam(
                f(r_in * c0, F_HUB_Y + r_in * s0, -rim_w),
                f(r_in * c0, F_HUB_Y + r_in * s0, rim_w),
                0.28, STEEL, 3,
            )

        # --- Suspended passenger cabin hanging vertically from pivot ---
        cu = r_out * c0
        cy = F_HUB_Y + r_out * s0
        # Cabin hangs below the rim pin (height ~2.4 m, width ~2.2 m, depth ~2.0 m)
        if fine:
            # Hanger arm
            p.beam(f(cu, cy, 0.0), f(cu, cy - 1.15, 0.0), 0.16, DARK_METAL, 3)
            # Lower white shell
            p.box(f, cu - 1.0, cu + 1.0, cy - 2.65, cy - 1.85, -0.95, 0.95, WHITE)
            # Tinted glass cabin window band
            p.box(f, cu - 0.92, cu + 0.92, cy - 1.85, cy - 0.95, -0.88, 0.88, GLASS_BLUE)
            # White cabin roof cap
            p.box(f, cu - 0.86, cu + 0.86, cy - 0.95, cy - 0.65, -0.82, 0.82, WHITE)
        else:
            p.box(f, cu - 0.95, cu + 0.95, cy - 2.55, cy - 0.7, -0.9, 0.9, WHITE if i % 2 == 0 else GLASS_BLUE)

    # Outer rim LED halo ring (lod 0 & 1)
    if lod < 2:
        for i in range(n_spokes):
            t0 = 2.0 * math.pi * i / n_spokes
            t1 = 2.0 * math.pi * (i + 1) / n_spokes
            p.beam(
                f((r_out + 0.28) * math.cos(t0), F_HUB_Y + (r_out + 0.28) * math.sin(t0), rim_w + 0.08),
                f((r_out + 0.28) * math.cos(t1), F_HUB_Y + (r_out + 0.28) * math.sin(t1), rim_w + 0.08),
                0.18, LAMP, 3,
            )

    return p


def podil_ferris_wheel_collider():
    p = Part("podil_ferris_wheel_collider", 2)
    f = Frame(
        (FX, FZ),
        (FX + math.cos(F_YAW), FZ + math.sin(F_YAW)),
        y=FY,
    )
    p.box(f, -12.5, 12.5, F_FOUNDATION - FY, 1.5, -9.0, 9.0, CONCRETE, "u")
    # Two simplified A-frame support walls
    for sw in (-1, 1):
        w = sw * 3.2
        p.beam(f(-9.5, 1.3, w * 1.5), f(0.0, F_HUB_Y, w), 1.4, CONCRETE, 4)
        p.beam(f(9.5, 1.3, w * 1.5), f(0.0, F_HUB_Y, w), 1.4, CONCRETE, 4)
    # Simplified polygonal wheel drum
    n = 12
    rim_pts = [
        (F_RADIUS * math.cos(2.0 * math.pi * i / n), F_HUB_Y + F_RADIUS * math.sin(2.0 * math.pi * i / n))
        for i in range(n)
    ]
    for i in range(n):
        j = (i + 1) % n
        p.beam(f(rim_pts[i][0], rim_pts[i][1], 0.0), f(rim_pts[j][0], rim_pts[j][1], 0.0), 3.6, CONCRETE, 4)
    return p


# =============================================================================
# Registry & standalone exporter
# =============================================================================
MODELS = {
    "motherland": (motherland, motherland_collider),
    "olimpiyskiy": (olimpiyskiy, olimpiyskiy_collider),
    "kyiv_tv_tower": (kyiv_tv_tower, kyiv_tv_tower_collider),
    "podil_ferris_wheel": (podil_ferris_wheel, podil_ferris_wheel_collider),
}

DISPLAY_NAMES = {
    "motherland": "Motherland Monument",
    "olimpiyskiy": "NSC Olimpiyskiy Stadium",
    "kyiv_tv_tower": "Kyiv TV Tower",
    "podil_ferris_wheel": "Podil Ferris Wheel",
}

RANGES = {0: 150, 1: 520}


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
        export_copyright="© OpenStreetMap contributors, ODbL 1.0",
    )


def _triangles(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def export_all(names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ensure_extra_materials()
    root = bpy.data.collections.new("SKYLINE_LANDMARKS")
    bpy.context.scene.collection.children.link(root)

    chunks = []
    stats = {}
    for name in names:
        build, build_collider = MODELS[name]
        home = bpy.data.collections.new(name.upper())
        root.children.link(home)
        folder = WORLD / "landmarks" / name
        entry = stats[name] = {}
        xs = ys = zs = None
        for lod in range(3):
            col = bpy.data.collections.new(f"{name}_LOD{lod}")
            home.children.link(col)
            obj = build(lod).finish(col)
            path = folder / f"visual_lod{lod}.glb"
            _export(obj, path)
            entry[f"lod{lod}"] = dict(
                triangles=_triangles(obj),
                kB=round(path.stat().st_size / 1000, 1),
                materials=len(obj.data.materials),
            )
            if lod == 0:
                xs, ys, zs = zip(*((v.co.x, v.co.z, -v.co.y) for v in obj.data.vertices))
        col_c = bpy.data.collections.new(f"{name}_COLLIDER")
        home.children.link(col_c)
        cobj = build_collider().finish(col_c)
        cpath = folder / "collider.glb"
        _export(cobj, cpath)
        entry["collider"] = dict(
            triangles=_triangles(cobj),
            kB=round(cpath.stat().st_size / 1000, 1),
        )
        chunks.append(dict(
            id=f"landmark_{name}",
            name=DISPLAY_NAMES.get(name, name.replace("_", " ").title()),
            visualUrl=f"/world/landmarks/{name}/visual_lod2.glb",
            colliderUrl=f"/world/landmarks/{name}/collider.glb",
            bounds=dict(
                min=dict(x=int(min(xs)) - 1, y=int(min(ys)) - 1, z=int(min(zs)) - 1),
                max=dict(x=int(max(xs)) + 1, y=int(max(ys)) + 1, z=int(max(zs)) + 1),
            ),
            surfaceTag="building",
            details=[
                dict(url=f"/world/landmarks/{name}/visual_lod{lod}.glb", distance=RANGES[lod])
                for lod in (0, 1)
            ],
        ))
        print(f"EXPORTED {name} {json.dumps(entry)}", flush=True)

    out_path = Path(__file__).parent / "skyline_chunks.json"
    out_path.write_text(json.dumps(chunks, indent=2) + "\n")
    print(f"WROTE {out_path}", flush=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    export_all(args or list(MODELS))
