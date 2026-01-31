import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import unittest
from unittest.mock import MagicMock
from config import Config
from simulation.clock import SimClock
from simulation.grid import Grid
from simulation.engine import SimulationEngine
from simulation.vehicle import Vehicle


class TestSimulationEngine(unittest.TestCase):
    def setUp(self):
        self.cfg = Config()
        self.grid = Grid(self.cfg.grid, self.cfg.node_attraction)
        self.clock = SimClock(self.cfg.simulation)
        self.logger = MagicMock()
        self.engine = SimulationEngine(self.grid, self.clock, self.logger, self.cfg)
        Vehicle.reset_id_counter()

    def test_initial_state(self):
        stats = self.engine.stats()
        self.assertEqual(stats["active"], 0)
        self.assertEqual(stats["completed"], 0)
        self.assertEqual(stats["avg_duration"], 0.0)

    def test_step_advances_clock(self):
        self.engine.step()
        self.assertEqual(self.clock.tick, 1)

    def test_vehicles_spawn_over_time(self):
        for _ in range(100):
            self.engine.step()
        stats = self.engine.stats()
        # With spawn_rate=0.03 and 25 nodes, expect some vehicles after 100 ticks
        self.assertGreater(stats["active"] + stats["completed"], 0)

    def test_vehicles_complete_trips(self):
        for _ in range(500):
            self.engine.step()
        stats = self.engine.stats()
        self.assertGreater(stats["completed"], 0)

    def test_max_vehicles_cap(self):
        for _ in range(2000):
            self.engine.step()
        stats = self.engine.stats()
        self.assertLessEqual(stats["active"], self.cfg.vehicle.max_vehicles)

    def test_logger_called(self):
        for _ in range(50):
            self.engine.step()
        # Logger should have been called for trip starts, edge events, etc.
        self.assertTrue(self.logger.log_trip_start.called or
                        self.logger.log_edge_snapshots.called)

    def test_finalize_calls_logger(self):
        self.engine.finalize()
        self.logger.flush.assert_called_once()
        self.logger.close.assert_called_once()


class TestSimClock(unittest.TestCase):
    def setUp(self):
        from config import SimulationConfig
        self.clock = SimClock(SimulationConfig())

    def test_initial_state(self):
        self.assertEqual(self.clock.tick, 0)
        self.assertEqual(self.clock.day, 0)

    def test_advance(self):
        self.clock.advance()
        self.assertEqual(self.clock.tick, 1)

    def test_day_rollover(self):
        for _ in range(1440):
            self.clock.advance()
        self.assertEqual(self.clock.day, 1)
        self.assertEqual(self.clock.tick_of_day, 0)

    def test_hour(self):
        # At tick 360 (out of 1440), should be 6:00
        for _ in range(360):
            self.clock.advance()
        self.assertAlmostEqual(self.clock.hour, 6.0)

    def test_rush_hour(self):
        # 8am = tick 480
        for _ in range(480):
            self.clock.advance()
        self.assertTrue(self.clock.is_rush_hour())

    def test_not_rush_hour(self):
        # 2pm = tick 840
        for _ in range(840):
            self.clock.advance()
        self.assertFalse(self.clock.is_rush_hour())

    def test_time_str(self):
        for _ in range(90):
            self.clock.advance()
        self.assertEqual(self.clock.time_str, "Day 1 01:30")


if __name__ == "__main__":
    unittest.main()
