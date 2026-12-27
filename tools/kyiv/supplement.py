"""Find additional Microsoft footprints in the city, never replacing OSM geometry."""

import gzip
import json
from itertools import batched
from pathlib import Path
import sys

import numpy as np
import shapely as sh

from build import CENTER, read_features
from extract import boundary, world


def supplement(features, relation, output, files):
    city = boundary(relation)
    buildings, roads, cover = read_features(features, city.buffer(100))
    existing = sh.STRtree([p for p, _ in buildings])
    streets = sh.STRtree([line.buffer(width / 2, quad_segs=2) for line, width in roads])
    water = sh.STRtree([g for g, kind in cover if kind == 2])
    region = city.difference(CENTER)
    sh.prepare(region)
    count = heights = 0
    with Path(output).open("w") as out:
        for path in files:
            with gzip.open(path) as source:
                for batch in batched(source, 10000):
                    polygons = sh.from_geojson(batch)
                    polygons = sh.transform(polygons, world, interleaved=False)
                    polygons = polygons[
                        sh.is_valid(polygons) & sh.contains(region, polygons)
                    ]
                    # No detection confidence in these tiles. Reject tiny detections,
                    # implausible outlines, overlaps and even near misses with mapped walls.
                    area = sh.area(polygons)
                    polygons = polygons[
                        (area >= 24)
                        & (area < 12000)
                        & (sh.length(polygons) ** 2 < 65 * area)
                    ]
                    for index, margin in [(existing, 3), (streets, 0.5), (water, 0)]:
                        hits, _ = index.query(
                            polygons, predicate="dwithin", distance=margin
                        )
                        polygons = np.delete(polygons, np.unique(hits))
                    for poly in polygons:
                        print(
                            json.dumps(
                                [
                                    "building",
                                    {"building": "yes", "source": "microsoft"},
                                    poly.wkb_hex,
                                ]
                            ),
                            file=out,
                        )
                    count += len(polygons)
                    heights += sum(b'"height": null' not in row for row in batch)
            print(
                path,
                count,
                "additional, non-null heights in source:",
                heights,
                flush=True,
            )


if __name__ == "__main__":
    supplement(*sys.argv[1:4], sys.argv[4:])
