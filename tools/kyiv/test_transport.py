"""Regression tests for the offline KTRN stop projection."""
import unittest

import shapely as sh

from environment.generate_transport import project_tram_stops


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
