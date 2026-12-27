"""Choose stable facade proportions and finishes in the projected Kyiv frame."""

from collections import Counter
from functools import lru_cache
import json
import re
import zlib

import numpy as np
import shapely as sh

from heights import number

# Index is the wall family read by wash.frag. Colors are artist-selected sRGB.
STYLES = (
    ("utility", 4, "787c7a 997e69 92979c"),
    ("Podil stucco", 2.65, "efbd86 c48368 e6d3a3 86b9ae c89f9b 9fb4ca"),
    ("limestone", 3.15, "e6c99d dfb480 dcc8ae f0d9ab c8976b"),
    ("brick", 2.8, "b66c50 b88666 b35e48 dba37b d1ae82"),
    ("panel", 3.2, "c7bcb2 ada9a6 b5b5ac b6afa0 a9998d"),
    ("Obolon bands", 3.0, "e7dfcc e1d2b3 d7ddd9 f1dfc8"),
    ("Darnytsia towers", 3.1, "d6d6d0 eac8a3 dadce0 e3c395 e8ded2"),
    ("curtain glass", 1.65, "507d92 558694 416580 668295"),
    ("industrial", 4.4, "a65f47 b68064 927865 879292"),
    ("house", 3.4, "deb888 be8977 a9b995 d9d1bb c59268"),
    ("Pechersk stone", 3.6, "d2b799 d2c7b6 e5d2ad c69875"),
    ("Left Bank balconies", 3.25, "ded2bd cbb8ad c5cfd4 d8be9d"),
)
NAMES = dict(
    white="ffffff",
    black="000000",
    grey="808080",
    gray="808080",
    silver="c0c0c0",
    lightgrey="d3d3d3",
    lightgray="d3d3d3",
    darkgrey="a9a9a9",
    darkgray="a9a9a9",
    red="ff0000",
    brown="a52a2a",
    sienna="a0522d",
    orange="ffa500",
    yellow="ffff00",
    green="008000",
    blue="0000ff",
    lightblue="add8e6",
    beige="f5f5dc",
    pink="ffc0cb",
    maroon="800000",
    gold="ffd700",
    cream="fffdd0",
    tan="d2b48c",
    ivory="fffff0",
)


@lru_cache(None)
def pigment(value):
    value = value.strip().lower().lstrip("#").replace(" ", "")
    value = NAMES.get(value, value)
    if re.fullmatch("[0-9a-f]{3}", value):
        value = "".join(c * 2 for c in value)
    if not re.fullmatch("[0-9a-f]{6}", value):
        return None
    rgb = np.array(list(bytes.fromhex(value))) / 255
    return np.rint(
        255 * np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    ).astype(np.uint8)


def family(tags, district, x, z, height, seed):
    kind = tags.get("building", tags.get("building:part"))
    material = tags.get("building:material")
    year = re.search(r"\d{4}", tags.get("start_date", tags.get("building:year", "")))
    built = int(year[0]) if year else 0
    if (
        kind
        in (
            "garage",
            "garages",
            "shed",
            "hut",
            "roof",
            "kiosk",
            "ruins",
            "construction",
            "tower",
            "church",
            "cathedral",
            "dome",
            "spire",
            "chimney",
        )
        or height < 2.6
    ):
        return 0
    if material in ("glass", "mirror", "скло") or (
        height > 24
        and (kind in ("office", "commercial") or "office" in tags)
        and (not built or built >= 1990)
    ):
        return 7
    if kind in ("industrial", "warehouse", "factory", "hangar", "manufacture"):
        return 8
    if material in ("brick", "bricks", "silicate_brick"):
        return 3
    if (
        kind in ("house", "detached", "semidetached_house", "cabin", "bungalow")
        or material == "wood"
    ):
        return 9
    if (
        material in ("stone", "limestone")
        or "Хрещатик" in tags.get("addr:street", "")
        or tags.get("building:architecture") == "stalinist_neoclassicism"
    ):
        return 2
    if material == "plaster" or 0 < built < 1920:
        return 1
    if material == "concrete" or 1956 <= built < 1991:
        return 4
    if height < 8 and x * x + z * z > 3500**2:
        return 9
    if district == "Подільський" and x > -3800 and z > -4400 and height < 27:
        return 1 if seed % 5 else 3
    if x * x + z * z < 1700**2 and height < 36:
        return 2 if abs(x + 0.38 * z) < 320 or seed % 3 else 1
    if district == "Печерський":
        return 7 if height > 60 and seed % 3 == 0 else 10
    if district == "Оболонський" and height > 16:
        return 5
    if district == "Дарницький" and height > 22:
        return 6
    if district in ("Деснянський", "Дніпровський") and height > 14:
        return 11 if seed % 4 else 4
    if built >= 2000 or height > 50:
        return 6 if seed % 2 else 10
    if district == "Шевченківський" and height < 25:
        return 3 if seed % 2 else 1
    if district in ("Святошинський", "Солом’янський") and height > 12:
        return 4 if seed % 4 else 3
    return 3 if height < 14 or seed % 3 == 0 else 4


class Architecture:
    def __init__(self, features):
        self.names, polygons = [], []
        for line in open(features):
            if not line.startswith('["district"'):
                continue
            _, tags, shape = json.loads(line)
            name = tags.get("name", "")
            if name.endswith(" район"):
                self.names.append(name.split()[0])
                polygons.append(sh.from_wkb(shape))
        self.index = sh.STRtree(polygons)
        self.styles = Counter()
        self.districts = Counter()
        self.mapped = Counter()

    def design(self, point, tags, height, slot=""):
        x, z = point.coords[0]
        ids = self.index.query(point, predicate="within")
        district = self.names[ids[0]] if len(ids) else "outskirts"
        self.districts[district] += 1
        seed = zlib.crc32(f"{x:.1f},{z:.1f}".encode())
        style = family(tags, district, x, z, height, seed)
        label, width, palette = STYLES[style]
        self.styles[label] += 1
        levels = number(tags.get("building:levels")) - number(
            tags.get("building:min_level")
        )
        if levels <= 0 or levels > 120:
            levels = round(
                height / (4.5 if style == 8 else 3.5 if style in (1, 2, 7) else 3.1)
            )
        levels = max(1, min(120, round(levels)))
        roof_palette = "535564 625952 636675 464e57"
        material = tags.get("roof:material", "")
        if material in ("metal", "tin", "metal_sheet", "metal sheet", "eternit"):
            roof_palette = "82949a 788187 517973"
        elif material in ("grass", "glass", "slate", "tar_paper", "asphalt"):
            roof_palette = dict(grass="658152", glass="53809a", slate="55606d").get(
                material, "44424a"
            )
        elif (
            style in (1, 9)
            or material == "roof_tiles"
            or tags.get("roof:shape") in ("hipped", "gabled", "mansard")
        ):
            roof_palette = "995445 577a74 823f37 536371 776457"

        def color(key, choices, variant):
            slot_name, _, suffix = slot.partition("_")
            tint = pigment(suffix) if slot_name == key else None
            prefix = "building" if key == "wall" else "roof"
            if tint is None:
                tint = pigment(
                    tags.get(prefix + ":colour", tags.get(prefix + ":color", ""))
                )
            if tint is not None:
                self.mapped[key] += 1
                return tint
            colors = choices.split()
            return pigment(colors[variant % len(colors)])

        return (
            color("wall", palette, seed >> 8),
            color("roof", roof_palette, seed >> 16),
            width,
            levels,
            style * 256 + seed % 256,
        )


def wall_data(u, y, bottom, top, design):
    _, _, _, levels, style = design
    # Fixed point bay, signed floor, total floor count, family and building seed.
    data = np.empty((len(y), 4), dtype=np.uint16)
    data[:, 0] = np.clip(np.rint(u * 128), 0, 65535)
    data[:, 1] = np.clip(
        np.rint((y - bottom) * levels * 128 / max(0.1, top - bottom)) + 8192, 0, 65535
    )
    data[:, 2] = levels
    data[:, 3] = style
    return data
