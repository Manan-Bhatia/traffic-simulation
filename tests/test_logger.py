import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
import sqlite3
import tempfile
import unittest

from config import DatabaseConfig, GridConfig, NodeAttractionConfig
from database.logger import EventLogger
from simulation.grid import Grid
from simulation.vehicle import Vehicle


class TestEventLogger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db_path = self.tmp.name

        from dataclasses import replace
        self.db_cfg = replace(DatabaseConfig(), db_path=self.db_path)
        self.grid = Grid(GridConfig(), NodeAttractionConfig())
        self.logger = EventLogger(self.db_cfg)
        self.logger.init(self.grid)
        Vehicle.reset_id_counter()

    def tearDown(self):
        self.logger.close()
        os.unlink(self.db_path)

    def _make_vehicle(self, origin=0, dest=24, path=None):
        if path is None:
            path = [0, 1, 2, 3, 4, 9, 14, 19, 24]
        return Vehicle(
            origin=origin, destination=dest, path=path,
            determination=0.3, spawn_tick=10, time_of_day=0.5,
        )

    def test_nodes_written(self):
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        conn.close()
        self.assertEqual(count, 25)

    def test_edges_written(self):
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        conn.close()
        self.assertEqual(count, 80)

    def test_trip_start_and_end(self):
        v = self._make_vehicle()
        self.logger.log_trip_start(v, 10)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        row = conn.execute("SELECT * FROM trips WHERE vehicle_id = ?", (v.id,)).fetchone()
        conn.close()

        self.assertIsNotNone(row)
        self.assertEqual(row[1], 0)   # origin
        self.assertEqual(row[2], 24)  # destination
        self.assertIsNone(row[6])     # end_tick not set yet

        v.end_tick = 50
        self.logger.log_trip_end(v, 50)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        row = conn.execute("SELECT end_tick FROM trips WHERE vehicle_id = ?", (v.id,)).fetchone()
        conn.close()
        self.assertEqual(row[0], 50)

    def test_edge_enter_and_exit(self):
        v = self._make_vehicle()
        self.logger.log_trip_start(v, 10)
        self.logger.log_edge_enter(v, 0, 1, 10, 0.1)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM trip_edges WHERE vehicle_id = ? AND from_node = 0 AND to_node = 1",
            (v.id,)
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertEqual(row["enter_tick"], 10)
        self.assertIsNone(row["exit_tick"])

        self.logger.log_edge_exit(v, 0, 1, 20)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        row = conn.execute(
            "SELECT exit_tick FROM trip_edges WHERE vehicle_id = ? AND from_node = 0 AND to_node = 1",
            (v.id,)
        ).fetchone()
        conn.close()
        self.assertEqual(row[0], 20)

    def test_edge_snapshots(self):
        snapshots = [(0, 1, 3, 0.08), (1, 2, 1, 0.1)]
        self.logger.log_edge_snapshots(snapshots, tick=100)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        rows = conn.execute("SELECT * FROM edge_snapshots WHERE tick = 100").fetchall()
        conn.close()
        self.assertEqual(len(rows), 2)

    def test_node_snapshots(self):
        self.logger.log_node_snapshots(self.grid, tick=100)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM node_snapshots WHERE tick = 100").fetchone()[0]
        conn.close()
        self.assertEqual(count, 25)

    def test_vehicle_position_log(self):
        v = self._make_vehicle()
        v.progress_on_edge = 0.5
        v.edges_completed = 2
        self.logger.log_trip_start(v, 10)
        self.logger.log_vehicle_position(v, tick=15)
        self.logger.flush()

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM vehicle_position_log WHERE vehicle_id = ?", (v.id,)
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertAlmostEqual(row["progress"], 0.5)

    def test_batch_flush(self):
        """Verify that auto-flush happens at batch_size."""
        from dataclasses import replace
        cfg = replace(self.db_cfg, batch_size=5)
        logger2 = EventLogger(cfg)
        logger2.init(self.grid)

        for i in range(6):
            Vehicle.reset_id_counter()
            v = self._make_vehicle()
            v._next_id = i + 100  # unique IDs
            v2 = Vehicle(origin=0, destination=24,
                         path=[0, 1, 2, 3, 4, 9, 14, 19, 24],
                         determination=0.3, spawn_tick=i, time_of_day=0.5)
            logger2.log_trip_start(v2, i)

        # Should have auto-flushed by now
        conn = sqlite3.connect(self.db_path)
        count = conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0]
        conn.close()
        self.assertGreater(count, 0)
        logger2.close()


if __name__ == "__main__":
    unittest.main()
