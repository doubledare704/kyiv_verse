"""Height provenance is kept separate from projected ground elevation."""

import re
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree


def number(raw):
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*(m|ft|')?\s*", raw or "")
    if not match:
        return 0.0
    return float(match[1].replace(",", ".")) * (
        0.3048 if match[2] in ("'", "ft") else 1
    )


def tagged(tags):
    height = number(tags.get("height")) or number(tags.get("building:height"))
    if 1 <= height <= 500:
        return height, "height"
    floors = number(tags.get("building:levels"))
    if 0 < floors <= 80:
        roof = number(tags.get("roof:height")) or 2.5 * number(tags.get("roof:levels"))
        return floors * 3.1 + min(roof, 20), "levels"
    return 0.0, "unknown"


def estimate(buildings):
    samples = defaultdict(list)
    missing = []
    for i, (poly, tags) in enumerate(buildings):
        height, source = tagged(tags)
        typ = tags.get("building", tags.get("building:part"))
        area = poly.area
        point = (*poly.centroid.coords[0], 300 * np.log(max(area, 1)))
        if height:
            samples[typ].append((*point, height))
            yield i, height, source
        else:
            missing.append((i, typ, point, area))
    trees = {
        k: cKDTree(np.array(values)[:, :3])
        for k, values in samples.items()
        if len(values) >= 3
    }
    for i, typ, point, area in missing:
        if typ in trees:
            _, ids = trees[typ].query(point, k=7, distance_upper_bound=850)
            heights = [samples[typ][j][3] for j in ids if j < len(samples[typ])]
            if len(heights) >= 3:
                yield i, float(np.median(heights)), "nearby"
                continue
        if typ in ("garages", "garage", "shed", "hut", "roof") or area < 35:
            height = 3.2
        elif typ in ("house", "detached", "semidetached_house", "cabin"):
            height = 6.2
        elif typ in ("apartments", "residential", "office", "hotel", "dormitory"):
            height = 15.5 if area < 650 else 27.9
        elif typ in ("warehouse", "industrial", "retail"):
            height = 8
        else:
            height = 5 if area < 200 else 9.3
        yield i, height, "default"
