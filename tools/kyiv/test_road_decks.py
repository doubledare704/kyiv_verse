"""Regression tests for bridge traffic heights in the offline KRGD generator."""

import struct
import unittest
from unittest.mock import Mock

from environment.generate_road_graph import (
    BridgeDeckSampler,
    OUT_DIR,
    SURVEY_JSON,
    WORLD_MANIFEST,
    align_road_decks,
)


class RoadDecks(unittest.TestCase):
    def test_darnytskyi_uses_asphalt_instead_of_arch_or_water_fallback(self):
        decks = BridgeDeckSampler(WORLD_MANIFEST, SURVEY_JSON)
        for x, z in [(4204.98, 3280.38), (4220.42, 3299.34), (4540.45, 3150.40)]:
            self.assertAlmostEqual(decks.deck_height(x, z), 19, delta=0.1)
        self.assertIsNone(decks.deck_height(4213, 3217))

    def test_released_darnytskyi_traffic_rides_both_carriageways(self):
        decks = BridgeDeckSampler(WORLD_MANIFEST, SURVEY_JSON)
        data = (OUT_DIR / "road_grid_2_2.bin").read_bytes()
        count, = struct.unpack_from("<I", data, 16)
        directions = set()
        for i in range(count):
            start, size = struct.unpack_from("<IH", data, 32 + i * 28 + 8)
            offset = 32 + count * 28 + start * 12
            points = list(struct.iter_unpack("<fff", data[offset:offset + size * 12]))
            for x, y, z in points:
                if 4120 < x < 4300 and 3100 < z < 3350:
                    self.assertAlmostEqual(y, decks.deck_height(x, z) + 0.05, delta=0.02)
                    directions.add(points[-1][0] > points[0][0])
        self.assertEqual(directions, {False, True})

    def test_grade_crosses_tile_boundary_and_leaves_underpass_alone(self):
        lanes = {"west": [(1, 2, 0, 2)], "east": [(2, 3, 0, 2), (4, 5, 2, 2)]}
        crossing = [(5, 3, -10), (5, 3, 10)]
        points = {"west": [(-20, 10, 0), (0, 10, 0)],
                  "east": [(0, 10, 0), (20, 10, 0), *crossing]}
        align_road_decks(lanes, points, {("east", 0): [19, 19]}, Mock())
        self.assertEqual(points["west"], [(-20, 17.05, 0), (0, 19.05, 0)])
        self.assertEqual(points["east"][:2], [(0, 19.05, 0), (20, 19.05, 0)])
        self.assertEqual(points["east"][2:], crossing)

    def test_descent_cannot_cut_through_approach_terrain(self):
        lanes = {"road": [(1, 2, 0, 3)]}
        points = {"road": [(0, 9.55, 0), (20, 9.55, 0), (40, 9.55, 0)]}
        terrain = Mock()
        terrain.height.return_value = 8.3
        align_road_decks(lanes, points, {("road", 0): [6, None, None]}, terrain)
        self.assertAlmostEqual(points["road"][1][1], 8.35)
