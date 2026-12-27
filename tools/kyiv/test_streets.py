import struct
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely as sh

from streets import Surface, markings, stripe, region_for, positions
from street_models import Model


def plane(slope):
    points = np.array(
        [[x, 10 + x * slope, z] for x, z in [(-5, -5), (5, -5), (5, 5), (-5, 5)]]
    )
    return Surface(points[[[0, 1, 2], [2, 3, 0]]])


class Placement(unittest.TestCase):
    def test_center_and_ring_are_disjoint(self):
        center = region_for("center")
        ring = region_for("grid_0_0")
        self.assertEqual(center.intersection(ring).area, 0)
        self.assertAlmostEqual(center.union(ring).area, 2100**2)

    def test_parking_exclusions_use_world_xz(self):
        for name, stride in [("parked", 20), ("props", 16)]:
            folder = Path("public/world")
            data = (folder / "environment" / f"{name}_center.bin").read_bytes()
            coords = positions(folder, "center", name, stride)
            self.assertEqual(len(coords), struct.unpack_from("<I", data, 16)[0])
            x, _, z = struct.unpack_from("<fff", data, 832 + stride)
            np.testing.assert_allclose(coords[1], [x, z])

    def test_crossings_are_left_to_the_prop_streamer(self):
        tile = SimpleNamespace(
            lines=[(sh.LineString([(-6, 0), (7, 0)]), 2)],
            roads=plane(0),
            crossings=[],
            counts={},
        )
        self.assertEqual(len(markings(tile).faces), 2)
        tile.crossings.append(sh.LineString([(0, -4), (0, 4)]))
        self.assertEqual(len(markings(tile).faces), 0)
        self.assertEqual(tile.counts["dashes"], 0)

    def test_stripe_needs_road_under_all_corners(self):
        paint = Model()
        corners = np.array([[0, -1], [0, 1], [3, 1], [3, -1]])
        stripe(paint, plane(0.05), corners + 4)
        self.assertEqual(paint.faces, [])
        stripe(paint, plane(0.05), corners)
        self.assertEqual(len(paint.faces), 2)
        for x, y, _ in paint.vertices:
            self.assertAlmostEqual(y, 10.035 + x * 0.05)


if __name__ == "__main__":
    unittest.main()
