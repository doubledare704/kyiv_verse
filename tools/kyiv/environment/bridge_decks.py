"""Offline grade interpolation on released bridge carriageways for KRGD and KTRN."""

import json
import math
from pathlib import Path
import struct
import sys

import DracoPy
import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from streets import Surface


def asphalt(path: Path):
    """Use only drivable asphalt, excluding trusses, upper railway decks and pylons."""
    raw = path.read_bytes()
    size = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + size])
    for node in doc["nodes"]:
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if doc["materials"][prim["material"]]["name"] != "landmark_asphalt":
                continue
            ext = prim["extensions"]["KHR_draco_mesh_compression"]
            view = doc["bufferViews"][ext["bufferView"]]
            start = 28 + size + view.get("byteOffset", 0)
            mesh = DracoPy.decode(raw[start : start + view["byteLength"]])
            yield mesh.points.astype(float)[mesh.faces]


class BridgeDeckSampler:
    def __init__(self, manifest: Path, survey: Path):
        corridors = [
            sh.LineString(coords).buffer(24.0)
            for info in json.loads(survey.read_text()).values()
            if isinstance(info, dict)
            for coords in (info.get("lines") or {}).values()
            if len(coords) >= 2
        ]
        self.corridor_union = sh.union_all(corridors)
        sh.prepare(self.corridor_union)
        decks = []
        for chunk in json.loads(manifest.read_text())["chunks"]:
            if chunk.get("surfaceTag") == "bridge":
                path = manifest.parent.parent / chunk["details"][0]["url"].lstrip("/")
                decks.extend(asphalt(path))
        self.surface = Surface(np.concatenate(decks))

    def in_bridge_corridor(self, x: float, z: float) -> bool:
        return bool(sh.contains_xy(self.corridor_union, x, z))

    def deck_height(self, x: float, z: float) -> float | None:
        return self.surface.height((x, z))


def align_bridge_decks(points, heights, *, allow_isolated=False, terrain=None):
    """Fit (x, y, z) samples to a deck, retaining fallback elevations off the span."""
    if len(points) != len(heights):
        raise ValueError("Each route point requires a deck sample")
    # A single overlap can be a road crossing under a bridge.
    hits = {i for i, h in enumerate(heights) if h is not None}
    on_deck = {i for i in hits if allow_isolated or i - 1 in hits or i + 1 in hits}
    for i in on_deck:
        x, _, z = points[i]
        points[i] = (x, heights[i] + 0.05, z)

    # Interpolate a single missed sample between two confirmed spans.
    for i in sorted(on_deck):
        if i + 1 in on_deck or i + 2 not in on_deck:
            continue
        x, _, z = points[i + 1]
        a, b, c = points[i]
        d, e, f = points[i + 2]
        left = math.hypot(x - a, z - c)
        right = math.hypot(x - d, z - f)
        fraction = left / (left + right) if left + right else 0.5
        points[i + 1] = (x, b + (e - b) * fraction, z)
        on_deck.add(i + 1)

    for i in sorted(on_deck):
        for step in (-1, 1):
            j = i + step
            # Extend a 10% approach until it meets the existing road grade.
            while 0 <= j < len(points) and j not in on_deck:
                x, y, z = points[j]
                a, b, c = points[j - step]
                rise = 0.10 * math.hypot(x - a, z - c)
                ramp = min(b + rise, max(b - rise, y))
                # A descending approach may meet terrain before its nominal endpoint.
                if terrain is not None and ramp < y:
                    ramp = max(ramp, terrain.height(x, z) + 0.05)
                if ramp == y:
                    break
                points[j] = (x, ramp, z)
                j += step
