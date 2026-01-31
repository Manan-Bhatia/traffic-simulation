import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import random
import unittest
from config import GravityConfig, GridConfig, NodeAttractionConfig
from simulation.grid import Grid
from simulation.router import Router


class TestRouter(unittest.TestCase):
    def setUp(self):
        self.grid = Grid(GridConfig(), NodeAttractionConfig())
        self.rng = random.Random(42)
        self.router = Router(self.grid, GravityConfig(), self.rng)

    def test_dijkstra_adjacent(self):
        path = self.router.dijkstra(0, 1)
        self.assertEqual(path, [0, 1])

    def test_dijkstra_same_node(self):
        path = self.router.dijkstra(5, 5)
        self.assertEqual(path, [5])

    def test_dijkstra_diagonal(self):
        # (0,0) to (1,1) = node 0 to node 6, should be 2 steps
        path = self.router.dijkstra(0, 6)
        self.assertIsNotNone(path)
        self.assertEqual(len(path), 3)
        self.assertEqual(path[0], 0)
        self.assertEqual(path[-1], 6)

    def test_dijkstra_long_path(self):
        # Corner to corner: (0,0) to (4,4) = node 0 to 24
        path = self.router.dijkstra(0, 24)
        self.assertIsNotNone(path)
        self.assertEqual(len(path), 9)  # 8 steps: 4 right + 4 down

    def test_shortest_distance(self):
        d = self.router.shortest_distance(0, 24)
        self.assertEqual(d, 8.0)

    def test_select_destination(self):
        dest = self.router.select_destination(0, 12.0)
        self.assertIn(dest, range(25))
        self.assertNotEqual(dest, 0)

    def test_select_destination_determined(self):
        # High determination should still return valid dest
        dest = self.router.select_destination(12, 12.0, determination=1.0)
        self.assertIn(dest, range(25))
        self.assertNotEqual(dest, 12)

    def test_congestion_aware_path(self):
        def speed_fn(fn, tn):
            return 0.1  # uniform speed
        path = self.router.congestion_aware_path(0, 24, speed_fn)
        self.assertIsNotNone(path)
        self.assertEqual(path[0], 0)
        self.assertEqual(path[-1], 24)


if __name__ == "__main__":
    unittest.main()
