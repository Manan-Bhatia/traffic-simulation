import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unittest
from config import GridConfig, NodeAttractionConfig
from simulation.grid import Grid, NodeType


class TestGrid(unittest.TestCase):
    def setUp(self):
        self.grid = Grid(GridConfig(), NodeAttractionConfig())

    def test_node_count(self):
        self.assertEqual(len(self.grid.nodes), 25)

    def test_node_ids(self):
        ids = set(self.grid.nodes.keys())
        self.assertEqual(ids, set(range(25)))

    def test_edge_count(self):
        # 5x5 grid, 4-directional: 2*(5*4) = 40 directed edges per axis pair
        # Horizontal: 5 rows * 4 pairs * 2 directions = 40
        # Vertical: 5 cols * 4 pairs * 2 directions = 40
        self.assertEqual(len(self.grid.edges), 80)

    def test_corner_neighbors(self):
        # Node 0 (top-left) should have 2 neighbors
        neighbors = self.grid.get_neighbors(0)
        self.assertEqual(len(neighbors), 2)
        self.assertIn(1, neighbors)   # right
        self.assertIn(5, neighbors)   # down

    def test_center_neighbors(self):
        # Node 12 (row=2, col=2) should have 4 neighbors
        neighbors = self.grid.get_neighbors(12)
        self.assertEqual(len(neighbors), 4)

    def test_edge_neighbor(self):
        # Node 2 (row=0, col=2) should have 3 neighbors
        neighbors = self.grid.get_neighbors(2)
        self.assertEqual(len(neighbors), 3)

    def test_node_types(self):
        # Rows 0-1: residential, row 2: mixed, row 3: commercial, row 4: industrial
        self.assertEqual(self.grid.nodes[0].node_type, NodeType.RESIDENTIAL)
        self.assertEqual(self.grid.nodes[5].node_type, NodeType.RESIDENTIAL)
        self.assertEqual(self.grid.nodes[10].node_type, NodeType.MIXED)
        self.assertEqual(self.grid.nodes[15].node_type, NodeType.COMMERCIAL)
        self.assertEqual(self.grid.nodes[20].node_type, NodeType.INDUSTRIAL)

    def test_edge_exists(self):
        edge = self.grid.get_edge(0, 1)
        self.assertIsNotNone(edge)
        self.assertEqual(edge.distance, 1.0)

    def test_edge_not_exists(self):
        edge = self.grid.get_edge(0, 12)
        self.assertIsNone(edge)

    def test_node_screen_pos(self):
        pos = self.grid.node_screen_pos(0, 100, 900, 900)
        self.assertAlmostEqual(pos[0], 100.0)
        self.assertAlmostEqual(pos[1], 100.0)

        pos = self.grid.node_screen_pos(24, 100, 900, 900)
        self.assertAlmostEqual(pos[0], 800.0)
        self.assertAlmostEqual(pos[1], 800.0)


if __name__ == "__main__":
    unittest.main()
