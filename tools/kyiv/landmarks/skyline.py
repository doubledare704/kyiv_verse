"""Kyiv modern & monumental skyline landmarks.

Models:
  1. motherland         — Motherland Monument / Batkivshchyna-Maty (102 m total)
  2. olimpiyskiy        — NSC Olimpiyskiy Stadium (306 × 236 m, 80-mast PTFE roof)
  3. kyiv_tv_tower      — Kyiv TV Tower (385 m open-truss red-and-white lattice)
  4. podil_ferris_wheel — Podil Ferris Wheel on Kontraktova Square (43 m, 30 cabins)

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
SIGN_BLUE = "landmark_signage_blue"
SIGN_YELLOW = "landmark_signage"
LAMP = "landmark_emissive"

# Custom paint slots automatically picked up by materialBinder.ts via PAINT_PREFIX.
TV_RED = "landmark_paint_tv_red"
BLUE_SEAT = "landmark_paint_seat_blue"
YELLOW_SEAT = "landmark_paint_seat_yellow"
TRACK_BLUE = "landmark_paint_track_blue"
PTFE_CREAM = "landmark_paint_ptfe_cream"
STEEL_SILVER = "landmark_paint_steel_silver"
PEDESTAL_LIGHT = "landmark_paint_pedestal_light"

_EXTRA_COLORS = {
    TV_RED: "c83024",
    BLUE_SEAT: "1f62b5",
    YELLOW_SEAT: "e6bc2c",
    TRACK_BLUE: "2f7dc4",
    PTFE_CREAM: "edeae0",
    STEEL_SILVER: "cdd4da",
    PEDESTAL_LIGHT: "b9b7b0",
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
        node.inputs["Roughness"].default_value = 0.55 if "silver" in name else 0.72
        mat.diffuse_color = (*rgb, 1.0)


def _ensure_kit_extra():
    """Allow Part.finish() to resolve custom landmark_paint_* slots."""
    import kit

    for name, hex_rgb in _EXTRA_COLORS.items():
        kit.PALETTE.setdefault(name, hex_rgb)


_ensure_kit_extra()


def _disc(part, cx, cz, r, y, n, mat, up=True):
    part.cap(circle(cx, cz, r, n), y, mat, up=up)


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
# 50.4265°N, 30.5631°E -> Pechersk hills overlooking the Dnipro.
# Terrain center y = 84.36 m, flanks down to 75.67 m.
MX, MZ = wgs84_to_game(50.4265, 30.5631)
MY = 84.36
M_FOUNDATION = 72.0
# Facing east-southeast toward the Dnipro river.
M_YAW = 0.28
M_FRAME = Frame(
    (MX, MZ),
    (MX - math.sin(M_YAW), MZ + math.cos(M_YAW)),
    y=MY,
)


def motherland(lod):
    p = Part(f"motherland_lod{lod}", lod, 101)
    fine = lod == 0
    n_oct = 8 if lod == 2 else (16 if lod == 1 else 24)
    n_fig = [24, 14, 8][lod]
    f = M_FRAME

    # --- Broad stepped octagonal granite/concrete museum bastion ---
    p.prism(circle(MX, MZ, 34.0, n_oct), M_FOUNDATION, MY + 1.8, GRANITE, top=PAVING, smooth=False)
    p.prism(circle(MX, MZ, 29.5, 8), MY + 1.8, MY + 5.2, CONCRETE_DARK, top=PAVING, smooth=False)
    p.prism(circle(MX, MZ, 25.5, 8), MY + 5.2, MY + 8.8, PEDESTAL_LIGHT, top=PAVING, smooth=False)

    # Museum grand entrance portals around the lower octagonal drum
    if lod < 2:
        for i in range(8):
            a = 2.0 * math.pi * i / 8.0 + math.pi / 8.0
            px, pz = MX + 24.4 * math.cos(a), MZ + 24.4 * math.sin(a)
            tx, tz = -math.sin(a), math.cos(a)
            pf = Frame((px - tx * 4.2, pz - tz * 4.2), (px + tx * 4.2, pz + tz * 4.2), y=MY)
            p.box(pf, 0.4, 8.0, 5.2, 8.2, -1.2, 0.8, GLASS_DARK, "bu")
            p.box(pf, 0.0, 8.4, 8.2, 9.1, -1.2, 1.4, DARK_METAL, "bu")
            if fine:
                for u in (1.8, 4.2, 6.6):
                    p.beam(pf(u, 5.2, 1.0), pf(u, 8.2, 1.0), 0.36, GRANITE, 4)

    # --- Sloped 40 m conical concrete museum pedestal (MY + 8.8 -> MY + 40.0) ---
    ped_profile = [
        (23.2, MY + 8.8),
        (21.4, MY + 14.0),
        (19.0, MY + 21.0),
        (16.4, MY + 28.0),
        (13.6, MY + 34.5),
        (12.2, MY + 36.6),   # lower observation deck (real height 36.6 m)
        (12.8, MY + 37.2),
        (11.6, MY + 39.2),
        (10.8, MY + 40.0),
    ]
    if lod == 2:
        ped_profile = [(23.2, MY + 8.8), (17.2, MY + 24.5), (11.6, MY + 40.0)]
    p.lathe(MX, MZ, ped_profile, n_oct, PEDESTAL_LIGHT, smooth=False)
    _disc(p, MX, MZ, 11.2, MY + 40.0, n_oct, CONCRETE_DARK, up=True)

    # Bold sloped vertical ribs flanking the conical museum base
    n_ribs = 16 if fine else (8 if lod == 1 else 0)
    for i in range(n_ribs):
        a = 2.0 * math.pi * i / n_ribs
        p0 = (MX + 23.6 * math.cos(a), MY + 8.8, MZ + 23.6 * math.sin(a))
        p1 = (MX + 12.2 * math.cos(a), MY + 36.8, MZ + 12.2 * math.sin(a))
        p.beam(p0, p1, 0.95 if fine else 1.3, CONCRETE_DARK, 4)

    # Public observation deck ring at 36.6 m
    if lod < 2:
        _ring_band(p, MX, MZ, 11.0, 13.4, MY + 36.4, MY + 37.4, n_oct, DARK_METAL, smooth=False)
        _ring_band(p, MX, MZ, 10.0, 11.8, MY + 39.0, MY + 40.2, n_oct, STEEL, smooth=False)

    # --- 62 m Stainless-steel Motherland figure (MY + 40.0 -> MY + 102.0) ---
    _cylinder(p, MX, MZ, 8.2, 7.2, MY + 40.0, MY + 42.0, n_fig, DARK_METAL, cap_top=True, smooth=False)

    # Graceful draped stainless-steel silhouette
    robe_sections = [
        (0.0, 41.8, 0.0, 6.9, 5.8),    # wide flared hem
        (0.0, 46.5, 0.1, 6.2, 5.0),
        (0.0, 52.5, 0.15, 5.4, 4.3),
        (0.0, 59.0, 0.2, 4.5, 3.6),
        (0.0, 65.5, 0.25, 3.65, 2.95), # cinched waist
        (0.0, 71.5, 0.35, 4.35, 3.4),  # chest/draped bodice
        (0.0, 76.2, 0.25, 5.25, 3.2),  # broad heroic shoulders
        (0.0, 78.6, 0.15, 2.05, 1.8),  # collar/neck base
        (0.0, 80.5, 0.1, 1.38, 1.32),  # neck
    ]
    if lod == 2:
        robe_sections = [robe_sections[0], robe_sections[2], robe_sections[4], robe_sections[6], robe_sections[8]]
    body(p, f, robe_sections, n_fig, STEEL_SILVER, smooth=True)

    # Flowing metallic vertical drapery pleats catching highlights around the robe
    n_pleats = 14 if fine else (8 if lod == 1 else 0)
    for i in range(n_pleats):
        a = 2.0 * math.pi * i / n_pleats
        r_bot, r_mid, r_top = 7.05, 5.15, 3.65
        u0, w0 = r_bot * math.cos(a), r_bot * 0.84 * math.sin(a)
        u1, w1 = r_mid * math.cos(a), r_mid * 0.80 * math.sin(a) + 0.15
        u2, w2 = r_top * math.cos(a), r_top * 0.80 * math.sin(a) + 0.25
        pleat_mat = WHITE if i % 2 == 0 else METAL
        p.beam(f(u0, 42.0, w0), f(u1, 55.0, w1), 0.72 if fine else 0.95, pleat_mat, 4)
        p.beam(f(u1, 55.0, w1), f(u2, 66.0, w2), 0.56 if fine else 0.78, pleat_mat, 4)

    # Diagonal sash/belt across waist & chest
    if lod < 2:
        for i in range(12 if fine else 8):
            t0 = 2.0 * math.pi * i / (12 if fine else 8)
            t1 = 2.0 * math.pi * (i + 1) / (12 if fine else 8)
            p.beam(
                f(3.75 * math.cos(t0), 65.5, 3.05 * math.sin(t0) + 0.25),
                f(3.75 * math.cos(t1), 65.5, 3.05 * math.sin(t1) + 0.25),
                0.55, STEEL, 4,
            )

    # Sculpted head with swept classical hair / mantle
    head_sections = [
        (0.0, 80.4, 0.1, 1.32, 1.25),
        (0.0, 82.0, 0.18, 1.95, 2.05),
        (0.0, 83.7, 0.08, 1.82, 1.95),
        (0.0, 84.9, -0.08, 1.1, 1.25),
    ]
    body(p, f, head_sections, max(8, n_fig // 2), STEEL_SILVER, smooth=True)
    if lod < 2:
        # Dramatic wind-swept steel cloak trailing behind the warrior
        cape = [
            (-2.4, 76.4, -2.2), (2.4, 76.4, -2.2),
            (3.6, 65.0, -3.6), (4.8, 49.0, -5.0),
            (-4.8, 49.0, -5.0), (-3.6, 65.0, -3.6),
        ]
        sheet(p, f, cape, METAL, 0.6)
        if fine:
            p.beam(f(-2.4, 76.4, -2.2), f(-4.8, 49.0, -5.0), 0.7, WHITE, 4)
            p.beam(f(2.4, 76.4, -2.2), f(4.8, 49.0, -5.0), 0.7, WHITE, 4)

    # --- Right arm raised overhead holding 16 m double-edged straight sword ---
    arm_n = 8 if fine else (6 if lod == 1 else 4)
    r_shoulder = f(-4.6, 75.6, 0.35)
    r_elbow = f(-6.9, 81.8, 0.9)
    r_hand = f(-5.8, 87.2, 1.0)
    p.beam(r_shoulder, r_elbow, 2.35, STEEL_SILVER, arm_n)
    p.beam(r_elbow, r_hand, 1.95, STEEL_SILVER, arm_n)
    # Fist & sword hilt
    p.beam(f(-5.8, 85.2, 1.0), f(-5.8, 87.8, 1.0), 0.8, DARK_METAL, 6)
    # Bold crossguard
    p.beam(f(-8.2, 87.8, 1.0), f(-3.4, 87.8, 1.0), 0.88, GOLD, 4)
    # Double-edged 16 m blade reaching exact MY + 102.0 m
    blade_pts = [
        (-6.75, 88.0, 1.24), (-4.85, 88.0, 1.24),
        (-5.18, 98.4, 1.14), (-5.8, 102.0, 1.0),
        (-6.42, 98.4, 1.14),
    ]
    sheet(p, f, blade_pts, WHITE, 0.48)
    if lod < 2:
        # Central blade fuller ridge for crisp specular read
        p.beam(f(-5.8, 88.0, 1.28), f(-5.8, 101.6, 1.03), 0.28, STEEL, 4)

    # --- Left arm raised holding 13 m × 8 m faceted shield with Ukrainian Tryzub ---
    l_shoulder = f(4.6, 75.6, 0.35)
    l_elbow = f(7.9, 80.2, 0.95)
    l_hand = f(9.0, 85.8, 1.55)
    p.beam(l_shoulder, l_elbow, 2.35, STEEL_SILVER, arm_n)
    p.beam(l_elbow, l_hand, 1.95, STEEL_SILVER, arm_n)

    # Faceted heraldic shield facing outward toward the Dnipro
    sc_u, sc_y, sc_w = 9.2, 86.2, 2.15
    shield_outer = [
        (sc_u - 4.1, sc_y + 6.0, sc_w),
        (sc_u + 4.1, sc_y + 6.0, sc_w),
        (sc_u + 4.1, sc_y - 1.0, sc_w),
        (sc_u + 2.8, sc_y - 4.6, sc_w),
        (sc_u,       sc_y - 6.8, sc_w),
        (sc_u - 2.8, sc_y - 4.6, sc_w),
        (sc_u - 4.1, sc_y - 1.0, sc_w),
    ]
    sheet(p, f, shield_outer, STEEL_SILVER, 0.72)
    if lod < 2:
        for a, b in zip(shield_outer, shield_outer[1:] + shield_outer[:1]):
            p.beam(f(*a), f(*b), 0.48, DARK_METAL, 4)

    # Crisp raised Ukrainian Tryzub (trident) emblem
    tw = sc_w + 0.18
    tr_thick = 0.48 if fine else 0.58
    tr_mat = GOLD
    # Central spear
    p.beam(f(sc_u, sc_y - 3.9, tw), f(sc_u, sc_y + 4.0, tw), tr_thick, tr_mat, 4)
    # Left & right outer tines + scroll braces
    for s in (-1, 1):
        p.beam(f(sc_u + s * 2.2, sc_y - 1.4, tw), f(sc_u + s * 2.2, sc_y + 3.0, tw), tr_thick, tr_mat, 4)
        p.beam(f(sc_u + s * 2.2, sc_y - 1.4, tw), f(sc_u, sc_y - 3.9, tw), tr_thick, tr_mat, 4)
        p.beam(f(sc_u, sc_y - 0.7, tw), f(sc_u + s * 2.2, sc_y + 0.5, tw), tr_thick * 0.85, tr_mat, 4)
        p.beam(f(sc_u + s * 1.15, sc_y - 2.3, tw), f(sc_u + s * 1.15, sc_y + 1.5, tw), tr_thick * 0.72, tr_mat, 4)
        # Inner curved shoulder flourish
        p.beam(f(sc_u + s * 1.15, sc_y + 1.5, tw), f(sc_u + s * 2.2, sc_y + 2.4, tw), tr_thick * 0.65, tr_mat, 4)

    return p


def motherland_collider():
    p = Part("motherland_collider", 2)
    p.prism(circle(MX, MZ, 34.0, 12), M_FOUNDATION, MY + 1.8, CONCRETE, top=CONCRETE)
    p.prism(circle(MX, MZ, 25.5, 8), MY + 1.8, MY + 8.8, CONCRETE, top=CONCRETE)
    p.lathe(MX, MZ, [(23.2, MY + 8.8), (11.6, MY + 40.0)], 12, CONCRETE, smooth=False)
    _disc(p, MX, MZ, 11.6, MY + 40.0, 12, CONCRETE, up=True)
    p.lathe(MX, MZ, [(7.2, MY + 40.0), (4.6, MY + 77.0), (2.2, MY + 85.0)], 8, CONCRETE, smooth=False)
    f = M_FRAME
    p.box(f, -6.9, -4.8, 75.0, 102.0, 0.4, 1.6, CONCRETE)
    p.box(f, 4.9, 13.4, 79.0, 92.5, 1.1, 2.6, CONCRETE)
    return p


# =============================================================================
# 2. NSC Olimpiyskiy Stadium (306 × 236 m, 80-mast wavy PTFE membrane roof)
# =============================================================================
# 50.4334°N, 30.5218°E -> Cherepanova Hill bowl.
# Pitch y = 38.41 m, east hillside climbs to ~64.7 m, west side ~42-47 m.
OX, OZ = wgs84_to_game(50.4334, 30.5218)
# Pitch terrain inside the oval spans 36.68–47.29 m; sit pitch cleanly above it (+10.0 m).
OY = 48.5
O_FOUNDATION = 33.5
O_YAW = -0.14


def olimpiyskiy(lod):
    p = Part(f"olimpiyskiy_lod{lod}", lod, 202)
    fine = lod == 0
    # 80 sectors at LOD0 match the real gmp Architekten / sbp 80-bay spoke-wheel roof!
    n = [80, 40, 20][lod]
    yaw = O_YAW
    c_yaw, s_yaw = math.cos(yaw), math.sin(yaw)

    def ept(rx, rz, t, y):
        lx, lz = rx * math.cos(t), rz * math.sin(t)
        return (OX + lx * c_yaw - lz * s_yaw, y, OZ + lx * s_yaw + lz * c_yaw)

    # --- Iconic BLUE Olympic running track & 105 × 68 m natural grass pitch ---
    track_outer = _ellipse_ring(OX, OZ, 72.0, 96.0, n, yaw)
    p.cap(track_outer, OY + 0.35, TRACK_BLUE, up=True)
    # Inner white curb separating track from pitch
    pitch_oval = _ellipse_ring(OX, OZ, 56.0, 80.0, n, yaw)
    p.cap(pitch_oval, OY + 0.50, LAWN, up=True)

    # UEFA 105 × 68 m pitch markings + center circle + goal frames
    if lod < 2:
        pf = Frame((OX, OZ), (OX - math.sin(yaw), OZ + math.cos(yaw)), y=OY + 0.58)
        hw, hl = 34.0, 52.5
        for a, b in (
            ((-hw, -hl), (hw, -hl)), ((hw, -hl), (hw, hl)),
            ((hw, hl), (-hw, hl)), ((-hw, hl), (-hw, -hl)),
            ((-hw, 0), (hw, 0)),
            # Penalty boxes
            ((-20.15, -hl), (-20.15, -hl + 16.5)), ((20.15, -hl), (20.15, -hl + 16.5)),
            ((-20.15, -hl + 16.5), (20.15, -hl + 16.5)),
            ((-20.15, hl), (-20.15, hl - 16.5)), ((20.15, hl), (20.15, hl - 16.5)),
            ((-20.15, hl - 16.5), (20.15, hl - 16.5)),
        ):
            p.beam(pf(a[0], 0, a[1]), pf(b[0], 0, b[1]), 0.45, MARKING, 3)
        if fine:
            for i in range(16):
                a0 = 2.0 * math.pi * i / 16.0
                a1 = 2.0 * math.pi * (i + 1) / 16.0
                p.beam(
                    pf(9.15 * math.cos(a0), 0, 9.15 * math.sin(a0)),
                    pf(9.15 * math.cos(a1), 0, 9.15 * math.sin(a1)),
                    0.4, MARKING, 3,
                )

    # --- Exterior foundation skirt & wide concrete podium into Cherepanova Hill ---
    outer_rx, outer_rz = 118.0, 153.0
    plinth = _ellipse_ring(OX, OZ, outer_rx + 8.0, outer_rz + 8.0, n, yaw)
    p.prism(plinth, O_FOUNDATION, OY + 5.8, CONCRETE_DARK, top=PAVING, smooth=False)

    # --- Curved blue-silver faceted glass curtain wall wrapping the exterior ---
    facade_ring = _ellipse_ring(OX, OZ, outer_rx, outer_rz, n, yaw)
    p.prism(facade_ring, OY + 5.8, OY + 10.2, CONCRETE, smooth=False)
    p.prism(
        facade_ring, OY + 10.2, OY + 35.8, GLASS_BLUE,
        smooth=True, width=4.0, floors=6, base=0, style=GLASS,
    )
    # Sleek silver outer fascia ring
    p.prism(facade_ring, OY + 35.8, OY + 38.2, STEEL_SILVER, smooth=False)

    # --- Two-tier elliptical seating bowl (blue & yellow Kyiv sectors) ---
    tiers = [
        (72.0, 96.0, 86.0, 110.0, OY + 0.5, OY + 10.0, BLUE_SEAT),
        (86.0, 110.0, 94.0, 118.0, OY + 10.0, OY + 14.8, YELLOW_SEAT),
        (94.0, 118.0, 99.0, 123.0, OY + 14.8, OY + 16.4, CONCRETE_DARK),
        (97.5, 121.5, 108.5, 136.5, OY + 16.4, OY + 27.5, BLUE_SEAT),
        (108.5, 136.5, 115.5, 148.5, OY + 27.5, OY + 35.6, YELLOW_SEAT),
    ]
    if lod == 2:
        tiers = [
            (72.0, 96.0, 96.0, 121.0, OY + 0.5, OY + 16.4, BLUE_SEAT),
            (96.0, 121.0, 115.5, 148.5, OY + 16.4, OY + 35.6, YELLOW_SEAT),
        ]
    for rx0, rz0, rx1, rz1, y0, y1, mat in tiers:
        inner = _ellipse_ring(OX, OZ, rx0, rz0, n, yaw)
        outer = _ellipse_ring(OX, OZ, rx1, rz1, n, yaw)
        for i in range(n):
            j = (i + 1) % n
            p.face(
                [(inner[j][0], y0, inner[j][1]), (inner[i][0], y0, inner[i][1]),
                 (outer[i][0], y1, outer[i][1]), (outer[j][0], y1, outer[j][1])],
                mat, smooth=True,
            )

    # Upper promenade collar connecting inner bowl top to outer curtain wall
    _ellipse_band(p, OX, OZ, 115.5, 148.5, 118.5, 153.5, OY + 35.6, OY + 38.2, n, CONCRETE, yaw, smooth=False)

    # --- 80 slender white/steel angled exterior masts (real count!) ---
    n_masts = 80 if fine else (40 if lod == 1 else 20)
    for i in range(n_masts):
        t = 2.0 * math.pi * i / n_masts
        # Dramatic outward lean from facade base to outer compression ring
        base_pt = ept(outer_rx + 5.8, outer_rz + 5.8, t, OY + 5.6)
        top_pt = ept(outer_rx + 2.2, outer_rz + 2.2, t, OY + 44.5 + 1.8 * math.cos(2.0 * t))
        p.beam(base_pt, top_pt, 1.05 if fine else 1.55, WHITE, 4)
        if fine and i % 2 == 0:
            # Diagonal upper tie-cable outrigger inward to flying mast crown
            fly_pt = ept(92.0, 121.0, t, OY + 43.0 + 1.2 * math.cos(2.0 * t))
            p.beam(top_pt, fly_pt, 0.28, STEEL, 3)

    # --- Floating wavy translucent white/cream PTFE membrane roof ---
    # 65 m deep spoke-wheel canopy ring with undulating waves and glowing oval skylights
    outer_pts = _ellipse_ring(OX, OZ, outer_rx + 3.0, outer_rz + 3.0, n, yaw)
    mid_pts = _ellipse_ring(OX, OZ, 90.0, 120.0, n, yaw)
    inner_pts = _ellipse_ring(OX, OZ, 62.0, 88.0, n, yaw)

    for i in range(n):
        j = (i + 1) % n
        ti = 2.0 * math.pi * i / n
        tj = 2.0 * math.pi * j / n
        # Smooth stadium saddle wave + subtle 40-bay PTFE scallop pleats
        scallop_i = 0.9 * abs(math.sin(20.0 * ti)) if lod < 2 else 0.0
        scallop_j = 0.9 * abs(math.sin(20.0 * tj)) if lod < 2 else 0.0
        yo_i = OY + 43.2 + 2.0 * math.cos(2.0 * ti) + scallop_i * 0.4
        yo_j = OY + 43.2 + 2.0 * math.cos(2.0 * tj) + scallop_j * 0.4
        ym_i = OY + 41.4 + 1.4 * math.cos(2.0 * ti) + scallop_i
        ym_j = OY + 41.4 + 1.4 * math.cos(2.0 * tj) + scallop_j
        yi_i = OY + 39.2 + 0.9 * math.cos(2.0 * ti)
        yi_j = OY + 39.2 + 0.9 * math.cos(2.0 * tj)

        # Outer PTFE cream/white membrane bay (alternating slightly for crisp bay rhythm)
        bay_mat = PTFE_CREAM if (i % 2 == 0) else WHITE
        p.face([(outer_pts[i][0], yo_i, outer_pts[i][1]), (outer_pts[j][0], yo_j, outer_pts[j][1]),
                (mid_pts[j][0], ym_j, mid_pts[j][1]), (mid_pts[i][0], ym_i, mid_pts[i][1])], bay_mat, smooth=True)
        p.face([(mid_pts[i][0], ym_i - 0.55, mid_pts[i][1]), (mid_pts[j][0], ym_j - 0.55, mid_pts[j][1]),
                (outer_pts[j][0], yo_j - 0.55, outer_pts[j][1]), (outer_pts[i][0], yo_i - 0.55, outer_pts[i][1])],
               STEEL, smooth=True)

        # Inner translucent skylight bay ("domes of light" effect every 4th sector)
        inner_mat = LAMP if (lod < 2 and i % 4 == 1) else GLASS_BLUE
        p.face([(mid_pts[i][0], ym_i, mid_pts[i][1]), (mid_pts[j][0], ym_j, mid_pts[j][1]),
                (inner_pts[j][0], yi_j, inner_pts[j][1]), (inner_pts[i][0], yi_i, inner_pts[i][1])],
               inner_mat, smooth=True)
        p.face([(inner_pts[i][0], yi_i - 0.45, inner_pts[i][1]), (inner_pts[j][0], yi_j - 0.45, inner_pts[j][1]),
                (mid_pts[j][0], ym_j - 0.45, mid_pts[j][1]), (mid_pts[i][0], ym_i - 0.45, mid_pts[i][1])],
               GLASS_BLUE, smooth=True)

        # Sleek outer compression edge beam
        p.face([(outer_pts[i][0], yo_i - 1.5, outer_pts[i][1]), (outer_pts[j][0], yo_j - 1.5, outer_pts[j][1]),
                (outer_pts[j][0], yo_j, outer_pts[j][1]), (outer_pts[i][0], yo_i, outer_pts[i][1])],
               WHITE, smooth=True)
        # Inner tension ring with glowing floodlight ribbon
        p.face([(inner_pts[j][0], yi_j - 1.1, inner_pts[j][1]), (inner_pts[i][0], yi_i - 1.1, inner_pts[i][1]),
                (inner_pts[i][0], yi_i, inner_pts[i][1]), (inner_pts[j][0], yi_j, inner_pts[j][1])],
               LAMP if lod < 2 else WHITE, smooth=True)

    # Radial roof cables & subtle flying-mast pinnacles on top of membrane peaks
    if lod < 2:
        step = max(1, n // (40 if fine else 20))
        for i in range(0, n, step):
            ti = 2.0 * math.pi * i / n
            p.beam(
                (outer_pts[i][0], OY + 44.2 + 2.0 * math.cos(2.0 * ti), outer_pts[i][1]),
                (inner_pts[i][0], OY + 39.4 + 0.9 * math.cos(2.0 * ti), inner_pts[i][1]),
                0.36 if fine else 0.65, STEEL, 3,
            )
            if fine:
                # Short white flying mast poking upward through the PTFE peak
                p.beam(
                    (mid_pts[i][0], OY + 40.2 + 1.4 * math.cos(2.0 * ti), mid_pts[i][1]),
                    (mid_pts[i][0], OY + 44.8 + 1.4 * math.cos(2.0 * ti), mid_pts[i][1]),
                    0.32, WHITE, 3,
                )

    return p


def olimpiyskiy_collider():
    p = Part("olimpiyskiy_collider", 2)
    n = 20
    p.cap(_ellipse_ring(OX, OZ, 74.0, 98.0, n, O_YAW), OY + 0.45, CONCRETE, up=True)
    p.prism(_ellipse_ring(OX, OZ, 119.0, 154.0, n, O_YAW), O_FOUNDATION, OY + 38.2, CONCRETE, smooth=False)
    inner = _ellipse_ring(OX, OZ, 72.0, 96.0, n, O_YAW)
    outer = _ellipse_ring(OX, OZ, 115.5, 148.5, n, O_YAW)
    for i in range(n):
        j = (i + 1) % n
        p.face(
            [(inner[j][0], OY + 0.5, inner[j][1]), (inner[i][0], OY + 0.5, inner[i][1]),
             (outer[i][0], OY + 35.6, outer[i][1]), (outer[j][0], OY + 35.6, outer[j][1])],
            CONCRETE,
        )
    _ellipse_band(p, OX, OZ, 62.0, 88.0, 121.0, 156.0, OY + 39.2, OY + 43.8, n, CONCRETE, O_YAW, smooth=False)
    return p


# =============================================================================
# 3. Kyiv TV Tower (385 m open-truss red-and-white lattice steel spire)
# =============================================================================
# 50.4712°N, 30.4539°E -> World's tallest all-welded lattice steel structure.
# Real base footprint ~90 m across diagonals (r ≈ 44 m at ground level).
TX, TZ = wgs84_to_game(50.4712, 30.4539)
TY = 98.0
T_FOUNDATION = 84.0


def _tower_radius(h):
    """Profile radius (m) of the sweeping curved 4-leg base into octagonal shaft."""
    if h <= 82.0:
        t = h / 82.0
        # Sweeping concave curve from 43 m at base down to 9.8 m at the lower deck.
        return 43.0 * ((1.0 - t) ** 1.55) + 9.8 * (t ** 0.72)
    if h <= 200.0:
        t = (h - 82.0) / 118.0
        return 9.8 - 3.6 * t
    if h <= 290.0:
        t = (h - 200.0) / 90.0
        return 4.4 - 1.9 * t
    t = (h - 290.0) / 95.0
    return 1.95 - 1.4 * t


def kyiv_tv_tower(lod):
    p = Part(f"kyiv_tv_tower_lod{lod}", lod, 303)
    fine = lod == 0
    # 4 splayed inclined lattice legs on diagonals (NE, NW, SW, SE)
    leg_angles = [math.pi / 4.0 + i * math.pi / 2.0 for i in range(4)]

    # --- Concrete foundation piers anchoring all 4 legs deeply ---
    r_base = _tower_radius(0.0)
    for a in leg_angles:
        px, pz = TX + r_base * math.cos(a), TZ + r_base * math.sin(a)
        _cylinder(p, px, pz, 5.8, 4.6, T_FOUNDATION, TY + 6.5, 8 if fine else 6, CONCRETE_DARK, cap_top=True, smooth=False)

    # Low technical pavilion under the grand central arch
    _cylinder(p, TX, TZ, 12.5, 12.0, T_FOUNDATION, TY + 8.5, 8, CONCRETE, cap_top=True, smooth=False)
    if lod < 2:
        _cylinder(p, TX, TZ, 12.2, 12.2, TY + 3.2, TY + 6.4, 8, GLASS_DARK, cap_top=False, smooth=False)

    # --- 4 sweeping open-truss curved lattice legs (0 m -> 82 m) ---
    base_steps = 10 if fine else (6 if lod == 1 else 4)
    for k in range(base_steps):
        h0 = 82.0 * k / base_steps
        h1 = 82.0 * (k + 1) / base_steps
        r0, r1 = _tower_radius(h0), _tower_radius(h1)
        band = int(h0 / 20.5)
        mat = TV_RED if band % 2 == 0 else WHITE
        chord = 2.15 - 0.65 * (k / base_steps)
        if lod == 2:
            chord *= 1.35
        for i in range(4):
            a0 = leg_angles[i]
            a1 = leg_angles[(i + 1) % 4]
            p00 = (TX + r0 * math.cos(a0), TY + h0, TZ + r0 * math.sin(a0))
            p01 = (TX + r1 * math.cos(a0), TY + h1, TZ + r1 * math.sin(a0))
            p10 = (TX + r0 * math.cos(a1), TY + h0, TZ + r0 * math.sin(a1))
            p11 = (TX + r1 * math.cos(a1), TY + h1, TZ + r1 * math.sin(a1))
            # Main tubular leg chord
            p.beam(p00, p01, chord, mat, 6 if fine else 4)
            # Horizontal perimeter tie beam
            if k > 0:
                p.beam(p00, p10, 0.95 if fine else 1.25, mat, 4)
            # Open diagonal X-bracing between legs (keep lowest arch open)
            if k >= 1:
                b_size = 0.62 if fine else (0.8 if lod == 1 else 0.95)
                p.beam(p00, p11, b_size, mat, 3)
                p.beam(p10, p01, b_size, mat, 3)
            # Inner radial brace tying each leg toward the 4 m central elevator core
            if fine and k >= 1 and k % 2 == 0:
                p.beam(p00, (TX, TY + h0, TZ), 0.55, STEEL, 3)

    # Central 4 m diameter elevator core tube rising cleanly through the open lattice
    _cylinder(p, TX, TZ, 2.35, 2.05, TY + 8.5, TY + 200.0, 10 if fine else 6, WHITE, cap_top=True, smooth=True)

    # --- Lower hexagonal/octagonal technical deck (h = 78 m to 88 m) ---
    n_deck = 8
    _cylinder(p, TX, TZ, 10.6, 15.8, TY + 77.0, TY + 80.5, n_deck, STEEL, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 15.8, 15.8, TY + 80.5, TY + 85.8, n_deck, WHITE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 16.0, 16.0, TY + 81.6, TY + 84.6, n_deck, GLASS_DARK, cap_top=False, smooth=False)
    _cylinder(p, TX, TZ, 15.8, 13.6, TY + 85.8, TY + 87.8, n_deck, TV_RED, cap_top=True, smooth=False)

    # --- Main tapering OPEN octagonal lattice shaft (h = 86 m to 200 m) ---
    # Open truss at ALL 3 LODs so it reads as authentic steel lattice, never a solid block!
    n_shaft = 8 if fine else (6 if lod == 1 else 4)
    shaft_steps = 14 if fine else (8 if lod == 1 else 5)
    shaft_angles = [2.0 * math.pi * i / n_shaft for i in range(n_shaft)]
    for k in range(shaft_steps):
        h0 = 86.0 + 114.0 * k / shaft_steps
        h1 = 86.0 + 114.0 * (k + 1) / shaft_steps
        r0, r1 = _tower_radius(h0), _tower_radius(h1)
        band = int((h0 - 80.0) / 22.8)
        mat = TV_RED if band % 2 == 1 else WHITE
        chord = 0.88 if fine else (1.15 if lod == 1 else 1.45)
        for i in range(n_shaft):
            a0 = shaft_angles[i]
            a1 = shaft_angles[(i + 1) % n_shaft]
            p00 = (TX + r0 * math.cos(a0), TY + h0, TZ + r0 * math.sin(a0))
            p01 = (TX + r1 * math.cos(a0), TY + h1, TZ + r1 * math.sin(a0))
            p10 = (TX + r0 * math.cos(a1), TY + h0, TZ + r0 * math.sin(a1))
            p11 = (TX + r1 * math.cos(a1), TY + h1, TZ + r1 * math.sin(a1))
            p.beam(p00, p01, chord, mat, 4)
            p.beam(p00, p10, 0.52 if fine else 0.72, mat, 3)
            p.beam(p00, p11, 0.42 if fine else 0.62, mat, 3)
            if fine:
                p.beam(p10, p01, 0.40, mat, 3)

    # --- Upper technical / observation deck (h = 196 m to 207 m) ---
    _cylinder(p, TX, TZ, 6.4, 12.2, TY + 195.5, TY + 198.8, n_deck, STEEL, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 12.2, 12.2, TY + 198.8, TY + 204.2, n_deck, WHITE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 12.4, 12.4, TY + 200.0, TY + 202.9, n_deck, GLASS_DARK, cap_top=False, smooth=False)
    _cylinder(p, TX, TZ, 12.2, 10.2, TY + 204.2, TY + 206.4, n_deck, TV_RED, cap_top=True, smooth=False)
    if lod < 2:
        _cylinder(p, TX, TZ, 12.6, 12.6, TY + 203.2, TY + 204.1, n_deck, LAMP, cap_top=False, smooth=False)

    # --- Slender red-and-white banded antenna spire (h = 206 m to 385 m) ---
    mast_bands = [
        (206.0, 236.0, 4.1, 3.3, WHITE),
        (236.0, 266.0, 3.3, 2.55, TV_RED),
        (266.0, 296.0, 2.55, 1.95, WHITE),
        (296.0, 326.0, 1.95, 1.4, TV_RED),
        (326.0, 356.0, 1.4, 0.92, WHITE),
        (356.0, 385.0, 0.92, 0.34, TV_RED),
    ]
    n_mast = 8 if fine else 6
    for h0, h1, r0, r1, mat in mast_bands:
        _cylinder(p, TX, TZ, r0, r1, TY + h0, TY + h1, n_mast, mat, cap_top=True, smooth=True)
        if fine and h1 < 350.0:
            _cylinder(p, TX, TZ, r1 + 1.15, r1 + 1.15, TY + h1 - 0.75, TY + h1 + 0.75, n_mast, DARK_METAL, cap_top=True, smooth=False)

    # Vivid top aviation beacon at exact 385 m height
    _cylinder(p, TX, TZ, 0.95, 0.5, TY + 383.8, TY + 386.2, 6, LAMP, cap_top=True, smooth=True)
    return p


def kyiv_tv_tower_collider():
    p = Part("kyiv_tv_tower_collider", 2)
    r_base = _tower_radius(0.0)
    for a in (math.pi / 4.0 + i * math.pi / 2.0 for i in range(4)):
        p0 = (TX + r_base * math.cos(a), T_FOUNDATION, TZ + r_base * math.sin(a))
        p1 = (TX + 9.8 * math.cos(a), TY + 82.0, TZ + 9.8 * math.sin(a))
        p.beam(p0, p1, 3.4, CONCRETE, 4)
    _cylinder(p, TX, TZ, 12.5, 12.0, T_FOUNDATION, TY + 8.5, 8, CONCRETE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 3.2, 2.6, TY + 8.5, TY + 82.0, 6, CONCRETE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 15.8, 15.8, TY + 77.5, TY + 87.5, 8, CONCRETE, cap_top=True, cap_bottom=True, smooth=False)
    _cylinder(p, TX, TZ, 9.6, 5.8, TY + 87.5, TY + 198.0, 8, CONCRETE, cap_top=True, smooth=False)
    _cylinder(p, TX, TZ, 12.2, 12.2, TY + 196.0, TY + 206.4, 8, CONCRETE, cap_top=True, cap_bottom=True, smooth=False)
    _cylinder(p, TX, TZ, 4.0, 0.5, TY + 206.4, TY + 385.0, 6, CONCRETE, cap_top=True, smooth=False)
    return p


# =============================================================================
# 4. Podil Ferris Wheel — Kontraktova Square (43 m, 30 enclosed glass cabins)
# =============================================================================
# 50.4646°N, 30.5177°E -> Flat square in Podil (y = 12.47 m).
FX, FZ = wgs84_to_game(50.4646, 30.5177)
FY = 12.5
F_FOUNDATION = 10.5
F_YAW = 0.52
F_HUB_Y = 23.0
F_RADIUS = 19.5


def podil_ferris_wheel(lod):
    p = Part(f"podil_ferris_wheel_lod{lod}", lod, 404)
    fine = lod == 0
    f = Frame((FX, FZ), (FX + math.cos(F_YAW), FZ + math.sin(F_YAW)), y=FY)

    # --- Neat stepped Kontraktova granite & white boarding platform ---
    p.box(f, -13.0, 13.0, F_FOUNDATION - FY, 0.85, -9.2, 9.2, GRANITE, "u", top=PAVING)
    p.box(f, -11.4, 11.4, 0.85, 1.45, -7.4, 7.4, CONCRETE, "u", top=PAVING)
    # Operator booth + boarding canopy beside the wheel
    p.box(f, 7.4, 11.8, 1.45, 4.4, 2.2, 6.2, WHITE, "u", top=DARK_METAL)
    if lod < 2:
        p.box(f, 7.7, 11.5, 2.1, 3.8, 6.2, 6.38, GLASS_BLUE, "bu")
        # Access ramp rail posts
        for u in (-11.0, -5.5, 0.0, 5.5):
            p.beam(f(u, 1.45, 7.0), f(u, 2.45, 7.0), 0.14, DARK_METAL, 4)
        p.beam(f(-11.0, 2.45, 7.0), f(5.5, 2.45, 7.0), 0.12, STEEL, 4)

    # --- 4 crisp white A-frame support legs flanking the wheel plane ---
    leg_w = 3.25
    leg_size = 0.92 if fine else 1.25
    for s_w in (-1, 1):
        w = s_w * leg_w
        hub = f(0.0, F_HUB_Y, w)
        for s_u in (-1, 1):
            foot = f(s_u * 10.0, 1.35, w * 1.65)
            p.beam(foot, hub, leg_size, WHITE, 6 if fine else 4)
            # Dark steel anchor shoe plate at base
            if lod < 2:
                p.box(f, s_u * 10.0 - 0.8, s_u * 10.0 + 0.8, 1.3, 1.9, w * 1.65 - 0.8, w * 1.65 + 0.8, DARK_METAL, "u")
        if lod < 2:
            # Horizontal & diagonal A-frame cross ties
            p.beam(f(-5.5, 10.8, w * 1.3), f(5.5, 10.8, w * 1.3), 0.48, STEEL, 4)
            p.beam(f(-2.8, 16.8, w * 1.15), f(2.8, 16.8, w * 1.15), 0.42, STEEL, 4)

    # Central horizontal hub drum with contrasting steel cap medallion
    p.beam(f(0.0, F_HUB_Y, -leg_w - 0.85), f(0.0, F_HUB_Y, leg_w + 0.85), 2.35, DARK_METAL, 8 if fine else 6)
    if lod < 2:
        p.beam(f(0.0, F_HUB_Y, -leg_w - 1.05), f(0.0, F_HUB_Y, leg_w + 1.05), 1.35, SIGN_BLUE, 8 if fine else 6)

    # --- Double-ring spoked wheel rim (real Kontraktova wheel has 30 cabins!) ---
    n_cabins = 30 if fine else (18 if lod == 1 else 12)
    rim_w = 1.68
    r_out = F_RADIUS
    r_in = F_RADIUS - 1.8
    rim_size = 0.48 if fine else 0.72
    spoke_size = 0.24 if fine else 0.38

    for i in range(n_cabins):
        t0 = 2.0 * math.pi * i / n_cabins
        t1 = 2.0 * math.pi * (i + 1) / n_cabins
        c0, s0 = math.cos(t0), math.sin(t0)
        c1, s1 = math.cos(t1), math.sin(t1)

        for sw in (-1, 1):
            w = sw * rim_w
            p.beam(f(r_out * c0, F_HUB_Y + r_out * s0, w), f(r_out * c1, F_HUB_Y + r_out * s1, w), rim_size, WHITE, 4)
            if lod < 2:
                p.beam(f(r_in * c0, F_HUB_Y + r_in * s0, w), f(r_in * c1, F_HUB_Y + r_in * s1, w), rim_size * 0.78, STEEL, 4)
                # Diagonal lattice web between inner and outer rims
                p.beam(f(r_in * c0, F_HUB_Y + r_in * s0, w), f(r_out * c1, F_HUB_Y + r_out * s1, w), 0.18, WHITE, 3)
            # Slender tension spoke from hub to rim
            p.beam(f(0.0, F_HUB_Y, w), f(r_out * c0, F_HUB_Y + r_out * s0, w), spoke_size, WHITE, 3)

        # Transverse rim rungs
        p.beam(
            f(r_out * c0, F_HUB_Y + r_out * s0, -rim_w),
            f(r_out * c0, F_HUB_Y + r_out * s0, rim_w),
            0.30, STEEL, 4,
        )

        # --- Enclosed glass-windowed white gondola cabin hanging vertically ---
        cu = r_out * c0
        cy = F_HUB_Y + r_out * s0
        if fine:
            p.beam(f(cu, cy, 0.0), f(cu, cy - 1.05, 0.0), 0.16, DARK_METAL, 3)
            p.box(f, cu - 0.92, cu + 0.92, cy - 2.65, cy - 1.88, -0.90, 0.90, WHITE)
            p.box(f, cu - 0.86, cu + 0.86, cy - 1.88, cy - 0.98, -0.84, 0.84, GLASS_BLUE)
            p.box(f, cu - 0.82, cu + 0.82, cy - 0.98, cy - 0.68, -0.80, 0.80, WHITE)
            # Corner window mullions
            p.box(f, cu - 0.90, cu - 0.78, cy - 1.88, cy - 0.98, -0.88, 0.88, DARK_METAL)
            p.box(f, cu + 0.78, cu + 0.90, cy - 1.88, cy - 0.98, -0.88, 0.88, DARK_METAL)
        else:
            p.box(f, cu - 0.92, cu + 0.92, cy - 2.55, cy - 0.7, -0.88, 0.88, WHITE if i % 2 == 0 else GLASS_BLUE)

    # Outer LED halo accent ring (lod 0 & 1)
    if lod < 2:
        for i in range(n_cabins):
            t0 = 2.0 * math.pi * i / n_cabins
            t1 = 2.0 * math.pi * (i + 1) / n_cabins
            p.beam(
                f((r_out + 0.28) * math.cos(t0), F_HUB_Y + (r_out + 0.28) * math.sin(t0), rim_w + 0.1),
                f((r_out + 0.28) * math.cos(t1), F_HUB_Y + (r_out + 0.28) * math.sin(t1), rim_w + 0.1),
                0.18, LAMP, 3,
            )

    return p


def podil_ferris_wheel_collider():
    p = Part("podil_ferris_wheel_collider", 2)
    f = Frame((FX, FZ), (FX + math.cos(F_YAW), FZ + math.sin(F_YAW)), y=FY)
    p.box(f, -13.0, 13.0, F_FOUNDATION - FY, 1.45, -9.2, 9.2, CONCRETE, "u")
    for sw in (-1, 1):
        w = sw * 3.25
        p.beam(f(-9.8, 1.35, w * 1.5), f(0.0, F_HUB_Y, w), 1.4, CONCRETE, 4)
        p.beam(f(9.8, 1.35, w * 1.5), f(0.0, F_HUB_Y, w), 1.4, CONCRETE, 4)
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
