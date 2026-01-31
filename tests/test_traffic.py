import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unittest
from config import GridConfig, NodeAttractionConfig, VehicleConfig
from simulation.grid import Grid
from simulation.traffic import TrafficManager


class TestTrafficManager(unittest.TestCase):
    def setUp(self):
        self.grid = Grid(GridConfig(), NodeAttractionConfig())
        self.traffic = TrafficManager(self.grid, VehicleConfig())

    def test_enter_exit_edge(self):
        edge = self.grid.get_edge(0, 1)
        self.assertEqual(edge.vehicle_count, 0)

        self.traffic.enter_edge(0, 1)
        self.assertEqual(edge.vehicle_count, 1)

        self.traffic.enter_edge(0, 1)
        self.assertEqual(edge.vehicle_count, 2)

        self.traffic.exit_edge(0, 1)
        self.assertEqual(edge.vehicle_count, 1)

    def test_exit_doesnt_go_negative(self):
        self.traffic.exit_edge(0, 1)
        edge = self.grid.get_edge(0, 1)
        self.assertEqual(edge.vehicle_count, 0)

    def test_speed_no_congestion(self):
        speed = self.traffic.get_speed(0, 1)
        self.assertAlmostEqual(speed, 0.1)

    def test_speed_with_congestion(self):
        # Fill edge to half capacity
        for _ in range(5):
            self.traffic.enter_edge(0, 1)
        speed = self.traffic.get_speed(0, 1)
        self.assertAlmostEqual(speed, 0.05)  # 0.1 * (1 - 5/10)

    def test_speed_full_congestion(self):
        # Fill to capacity
        for _ in range(10):
            self.traffic.enter_edge(0, 1)
        speed = self.traffic.get_speed(0, 1)
        self.assertAlmostEqual(speed, 0.01)  # 0.1 * max(0.1, 0) = 0.01

    def test_congestion_ratio(self):
        self.traffic.enter_edge(0, 1)
        self.traffic.enter_edge(0, 1)
        ratio = self.traffic.get_congestion_ratio(0, 1)
        self.assertAlmostEqual(ratio, 0.2)

    def test_avg_path_congestion(self):
        self.traffic.enter_edge(0, 1)
        self.traffic.enter_edge(0, 1)
        # Path: 0 -> 1 -> 2
        avg = self.traffic.avg_path_congestion([0, 1, 2])
        # Edge 0->1 has 2/10 = 0.2, edge 1->2 has 0/10 = 0.0
        self.assertAlmostEqual(avg, 0.1)

    def test_edge_snapshot(self):
        self.traffic.enter_edge(0, 1)
        snapshots = self.traffic.edge_snapshot()
        self.assertEqual(len(snapshots), len(self.grid.edges))
        # Find the 0->1 edge
        found = [s for s in snapshots if s[0] == 0 and s[1] == 1]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0][2], 1)  # vehicle_count


if __name__ == "__main__":
    unittest.main()
