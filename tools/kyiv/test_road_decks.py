"""Regression tests for traffic heights on bridges and streets."""

import struct
import unittest
from unittest.mock import Mock

import numpy as np

from environment.grade_roads import LANE, densify, slices, surface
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

    def test_released_lanes_and_cars_do_not_float(self):
        # Fizkultury street beside the hotel at Velyka Vasylkivska 55, where the lanes hung 1.4 m over a dip.
        data = (OUT_DIR / "road_grid_0_1.bin").read_bytes()
        table = np.frombuffer(data, LANE, struct.unpack_from("<I", data, 16)[0], 32)
        lines = [densify(q)[0] for q in slices(table, data, 32 + table.nbytes)]
        points = np.concatenate(lines)
        points = points[(np.abs(points[:, 0] + 540) < 250) & (np.abs(points[:, 2] - 1400) < 250)]
        self.assertGreater(len(points), 500)
        gap = points[:, 1] - np.fmax(*surface(points[:, [0, 2]]))
        self.assertLess(np.nanmax(np.abs(gap)), 0.4)

    def test_released_trees_and_props_stand_on_the_ground(self):
        # The leveled bank below the Podilskyi bridge, where willows and lamps hung up to 14 m in the air.
        for prefix, cell, size in (("veg", 24, 20), ("props", 8, 16)):
            data = (OUT_DIR.parent / f"environment/{prefix}_grid_0_-1.bin").read_bytes()
            start = 32 + cell * struct.unpack_from("<H", data, 6)[0] ** 2
            count, = struct.unpack_from("<I", data, 16)
            at = np.ndarray((count, 3), "<f4", data, start, (size, 4)).astype(float)
            self.assertGreater(count, 100)
            gap = at[:, 1] - np.fmax(*surface(at[:, [0, 2]]))
            self.assertLess(np.nanmax(np.abs(gap)), 0.6)
