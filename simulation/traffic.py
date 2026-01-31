from __future__ import annotations

from typing import Dict, Tuple

from config import VehicleConfig
from simulation.grid import Grid


class TrafficManager:
    def __init__(self, grid: Grid, vehicle_cfg: VehicleConfig):
        self.grid = grid
        self.vehicle_cfg = vehicle_cfg

    def enter_edge(self, from_node: int, to_node: int):
        edge = self.grid.get_edge(from_node, to_node)
        if edge:
            edge.vehicle_count += 1

    def exit_edge(self, from_node: int, to_node: int):
        edge = self.grid.get_edge(from_node, to_node)
        if edge:
            edge.vehicle_count = max(0, edge.vehicle_count - 1)

    def get_speed(self, from_node: int, to_node: int) -> float:
        edge = self.grid.get_edge(from_node, to_node)
        if edge is None:
            return self.vehicle_cfg.base_speed
        ratio = edge.vehicle_count / max(edge.capacity, 1)
        factor = max(0.1, 1.0 - ratio)
        return self.vehicle_cfg.base_speed * factor

    def get_congestion_ratio(self, from_node: int, to_node: int) -> float:
        edge = self.grid.get_edge(from_node, to_node)
        if edge is None:
            return 0.0
        return edge.vehicle_count / max(edge.capacity, 1)

    def avg_path_congestion(self, path) -> float:
        if len(path) < 2:
            return 0.0
        total = 0.0
        for i in range(len(path) - 1):
            total += self.get_congestion_ratio(path[i], path[i + 1])
        return total / (len(path) - 1)

    def edge_snapshot(self) -> list:
        """Return list of (from, to, vehicle_count, speed) for all edges."""
        results = []
        for (fn, tn), edge in self.grid.edges.items():
            speed = self.get_speed(fn, tn)
            results.append((fn, tn, edge.vehicle_count, speed))
        return results
