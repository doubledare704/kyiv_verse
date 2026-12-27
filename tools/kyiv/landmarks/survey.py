"""Extract mapped bridge lines and the terrain under them.

python survey.py bridges.json N50E030.hgt.gz survey.json
bridges.json is an Overpass result (`out tags geom`) holding the ways listed below.
Coordinates are game metres (x east, z south); heights use the 30 m lattice of ../build.py.
"""

import gzip
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1]))
from build import DATUM, STEP, elevation
from extract import world

# First the outline, then carriageways, paths and tracks.
WAYS = {
    "parkovyi": "696988570 163254636",
    "glass": "696378604 660559170",
    "venetian": "995913744",
    "metro": "887624269 37558185 23260778 266169022 160683803 160684852",
    "rusanivka_metro": "887638300 23278430 107288485 266169024 8742081",
    "paton": "696376853 9451696 45985363",
    "pivnichnyi": "227851465 23145427 23145431",
    "pivdennyi": "696993388 244104746 4335942 23180724 23196401 264918912 483088890 483088891",
    "havanskyi": "281162435 83371634 90633829",
    "rybalskyi_foot": "281162633 8385841",
    "darnytskyi": "696988569 45143450 106747831 37836984 372515375 1589525084 483265483",
    "darnytsia_rail": "696988567 372515361 130231492 7701370",
    "podilskyi": "281162298 1228083603 1228083601 1227749045 1228083604 195033037 1227749044 661363522 835240851",
    "rybalskyi_rail": "281160300 244211418",
}
MARGIN = 120


def run(source, hgt, target):
    ways = {e["id"]: e for e in json.loads(Path(source).read_text())["elements"] if e["type"] == "way"}
    dem = np.frombuffer(gzip.open(hgt).read(), ">i2").reshape(3601, 3601).astype(float) - DATUM
    out = {}
    for name, ids in WAYS.items():
        lines = {
            i: [[round(v, 2) for v in world(p["lon"], p["lat"])] for p in ways[int(i)]["geometry"]]
            for i in ids.split()
        }
        points = np.array([p for line in lines.values() for p in line])
        low = np.floor((points.min(0) - MARGIN) / STEP).astype(int)
        high = np.ceil((points.max(0) + MARGIN) / STEP).astype(int)
        x, z = np.meshgrid(*(np.arange(a, b + 1) * STEP for a, b in zip(low, high)))
        heights = elevation(dem, np.column_stack((x.ravel(), z.ravel()))).reshape(x.shape)
        out[name] = dict(lines=lines, origin=(low * STEP).tolist(), heights=heights.round(2).tolist())
    Path(target).write_text(json.dumps(out, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    run(*sys.argv[1:])
