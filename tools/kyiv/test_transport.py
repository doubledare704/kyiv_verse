"""Regression tests for the offline KTRN stop and deck projections."""
import struct
import unittest

import shapely as sh

from environment.generate_transport import (
    MODE_TRAM_CLASSIC, MODE_TRAM_MODERN, OUT_DIR, SURVEY_JSON, WORLD_MANIFEST, project_tram_stops,
)
from environment.bridge_decks import BridgeDeckSampler, align_bridge_decks


class BridgeDecks(unittest.TestCase):
    def test_released_bus_routes_match_bridge_carriageways(self):
        decks = BridgeDeckSampler(WORLD_MANIFEST, SURVEY_JSON)
        data = (OUT_DIR / "transit_routes.bin").read_bytes()
        count, = struct.unpack_from("<I", data, 8)
        checked = 0
        for i in range(count):
            start, size, _, _, _, mode = struct.unpack_from("<IHHHHB", data, 32 + 36 * i)
            if mode in (MODE_TRAM_CLASSIC, MODE_TRAM_MODERN):
                continue
            offset = 32 + 36 * count + start * 12
            points = list(struct.iter_unpack("<fff", data[offset:offset + size * 12]))
            samples = [decks.deck_height(x, z) for x, _, z in points]
            for j, height in enumerate(samples):
                if height is None or height - points[j][1] > 2:  # no deck, or a street below it
                    continue
                if (j and samples[j - 1] is not None) or (j + 1 < size and samples[j + 1] is not None):
                    self.assertAlmostEqual(points[j][1], height + 0.05, delta=0.02, msg=f"Route {i}, point {j}")
                    checked += 1
        self.assertGreater(checked, 400)

    def test_underpass_keeps_its_grade(self):
        points = [(0, 2, 0), (20, 3, 0), (40, 4, 0)]
        original = points.copy()
        align_bridge_decks(points, [None, 21, None])
        self.assertEqual(points, original)

    def test_gap_uses_distance_and_approaches_follow_both_slopes(self):
        points = [(0, 1, 0), (20, 1, 0), (30, 1, 0), (35, 1, 0),
                  (50, 1, 0), (60, 1, 0), (90, 23, 0)]
        align_bridge_decks(points, [None, 12, 13, None, 15, 16, None])
        for point, y in zip(points, [10, 12, 13, 13.5, 15, 16, 19]):
            self.assertAlmostEqual(point[1], y + 0.05)

    def test_approach_ends_when_existing_grade_is_reached(self):
        points = [(0, 14, 0), (30, 10, 0), (40, 10, 0), (50, 10, 0)]
        align_bridge_decks(points, [None, None, 10, 10])
        self.assertEqual(points[:2], [(0, 14, 0), (30, 10, 0)])


class TramStops(unittest.TestCase):
    def test_closest_track_stop_wins_and_distant_stops_are_ignored(self):
        line = sh.LineString([(0, 0), (500, 0)])
        tree = sh.STRtree([sh.Point(70, 4), sh.Point(86, 0), sh.Point(230, 10), sh.Point(350, 1)])
        self.assertEqual(project_tram_stops(line, tree, 7), [86, 350])

    def test_both_termini_leave_room_for_the_full_vehicle(self):
        line = sh.LineString([(0, 0), (500, 0)])
        tree = sh.STRtree([sh.Point(0, 0), sh.Point(500, 0)])
        self.assertEqual(project_tram_stops(line, tree, 7), [7, 493])
        self.assertEqual(project_tram_stops(line, tree, 12), [12, 488])

    def test_unmapped_corridor_has_no_synthetic_platforms(self):
        line = sh.LineString([(0, 0), (800, 0)])
        self.assertEqual(project_tram_stops(line, sh.STRtree([]), 12), [])


if __name__ == '__main__':
    unittest.main()
