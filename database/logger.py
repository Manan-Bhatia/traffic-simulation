from __future__ import annotations

import json
import sqlite3
from typing import TYPE_CHECKING, List, Tuple

from config import DatabaseConfig
from database.schema import INDEXES, TABLES

if TYPE_CHECKING:
    from simulation.grid import Grid
    from simulation.vehicle import Vehicle


class EventLogger:
    def __init__(self, db_cfg: DatabaseConfig):
        self.db_path = db_cfg.db_path
        self.batch_size = db_cfg.batch_size
        self.conn: sqlite3.Connection | None = None

        self._trip_starts: list = []
        self._trip_ends: list = []
        self._edge_enters: list = []
        self._edge_exits: list = []
        self._edge_snapshots: list = []
        self._node_snapshots: list = []
        self._position_logs: list = []

    def init(self, grid: Grid):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")

        for ddl in TABLES.values():
            self.conn.execute(ddl)
        for idx in INDEXES:
            self.conn.execute(idx)
        self.conn.commit()

        # Populate nodes and edges
        self.conn.execute("DELETE FROM nodes")
        self.conn.execute("DELETE FROM edges")
        for nid, node in grid.nodes.items():
            self.conn.execute(
                "INSERT INTO nodes (id, x, y, node_type, base_attraction) VALUES (?, ?, ?, ?, ?)",
                (node.id, node.col, node.row, node.node_type.value, node.base_attraction),
            )
        for (fn, tn), edge in grid.edges.items():
            self.conn.execute(
                "INSERT INTO edges (from_node, to_node, distance, capacity) VALUES (?, ?, ?, ?)",
                (fn, tn, edge.distance, edge.capacity),
            )
        self.conn.commit()

    def log_trip_start(self, vehicle: Vehicle, tick: int):
        self._trip_starts.append((
            vehicle.id, vehicle.origin, vehicle.destination,
            vehicle.determination, json.dumps(vehicle.path),
            vehicle.spawn_tick, vehicle.time_of_day,
        ))
        self._maybe_flush()

    def log_trip_end(self, vehicle: Vehicle, tick: int):
        self._trip_ends.append((tick, vehicle.id))
        self._maybe_flush()

    def log_edge_enter(self, vehicle: Vehicle, from_node: int, to_node: int,
                       tick: int, congestion: float):
        self._edge_enters.append((
            vehicle.id, from_node, to_node, tick, congestion,
        ))
        self._maybe_flush()

    def log_edge_exit(self, vehicle: Vehicle, from_node: int, to_node: int, tick: int):
        self._edge_exits.append((tick, vehicle.id, from_node, to_node))
        self._maybe_flush()

    def log_edge_snapshots(self, snapshots: list, tick: int):
        for fn, tn, count, speed in snapshots:
            self._edge_snapshots.append((tick, fn, tn, count, speed))
        self._maybe_flush()

    def log_node_snapshots(self, grid: Grid, tick: int):
        for nid, node in grid.nodes.items():
            self._node_snapshots.append((tick, nid, node.attraction))
        self._maybe_flush()

    def log_vehicle_position(self, vehicle: Vehicle, tick: int):
        if vehicle.current_edge is None:
            return
        self._position_logs.append((
            vehicle.id, tick,
            vehicle.current_edge[0], vehicle.current_edge[1],
            vehicle.progress_on_edge, vehicle.edges_completed,
            tick - vehicle.spawn_tick,
        ))
        self._maybe_flush()

    def _maybe_flush(self):
        total = (len(self._trip_starts) + len(self._trip_ends) +
                 len(self._edge_enters) + len(self._edge_exits) +
                 len(self._edge_snapshots) + len(self._node_snapshots) +
                 len(self._position_logs))
        if total >= self.batch_size:
            self.flush()

    def flush(self):
        if self.conn is None:
            return

        if self._trip_starts:
            self.conn.executemany(
                "INSERT OR IGNORE INTO trips (vehicle_id, origin, destination, determination, path, start_tick, time_of_day) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                self._trip_starts,
            )
            self._trip_starts.clear()

        if self._trip_ends:
            self.conn.executemany(
                "UPDATE trips SET end_tick = ? WHERE vehicle_id = ?",
                self._trip_ends,
            )
            self._trip_ends.clear()

        if self._edge_enters:
            self.conn.executemany(
                "INSERT INTO trip_edges (vehicle_id, from_node, to_node, enter_tick, congestion_at_entry) "
                "VALUES (?, ?, ?, ?, ?)",
                self._edge_enters,
            )
            self._edge_enters.clear()

        if self._edge_exits:
            # Update exit tick on the most recent matching trip_edge entry
            for exit_tick, vid, fn, tn in self._edge_exits:
                self.conn.execute(
                    "UPDATE trip_edges SET exit_tick = ? "
                    "WHERE rowid = (SELECT MAX(rowid) FROM trip_edges "
                    "WHERE vehicle_id = ? AND from_node = ? AND to_node = ? AND exit_tick IS NULL)",
                    (exit_tick, vid, fn, tn),
                )
            self._edge_exits.clear()

        if self._edge_snapshots:
            self.conn.executemany(
                "INSERT OR REPLACE INTO edge_snapshots (tick, from_node, to_node, vehicle_count, avg_speed) "
                "VALUES (?, ?, ?, ?, ?)",
                self._edge_snapshots,
            )
            self._edge_snapshots.clear()

        if self._node_snapshots:
            self.conn.executemany(
                "INSERT OR REPLACE INTO node_snapshots (tick, node_id, attraction) "
                "VALUES (?, ?, ?)",
                self._node_snapshots,
            )
            self._node_snapshots.clear()

        if self._position_logs:
            self.conn.executemany(
                "INSERT INTO vehicle_position_log "
                "(vehicle_id, tick, edge_from, edge_to, progress, edges_completed, elapsed_ticks) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                self._position_logs,
            )
            self._position_logs.clear()

        self.conn.commit()

    def close(self):
        if self.conn:
            self.flush()
            self.conn.close()
            self.conn = None
