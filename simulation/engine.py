from __future__ import annotations

import random
from typing import Dict, List, Optional

from config import Config
from simulation.clock import SimClock
from simulation.grid import Grid
from simulation.router import Router
from simulation.traffic import TrafficManager
from simulation.vehicle import Vehicle, VehicleState


class SimulationEngine:
    def __init__(self, grid: Grid, clock: SimClock,
                 logger, cfg: Config):
        self.grid = grid
        self.clock = clock
        self.logger = logger
        self.cfg = cfg

        self.rng = random.Random(cfg.simulation.seed)
        self.traffic = TrafficManager(grid, cfg.vehicle)
        self.router = Router(grid, cfg.gravity, self.rng)

        self.vehicles: Dict[int, Vehicle] = {}
        self._completed_count: int = 0
        self._total_duration: float = 0.0

    def active_vehicles(self) -> List[Vehicle]:
        return [v for v in self.vehicles.values()
                if v.state in (VehicleState.SPAWNED, VehicleState.TRAVELING)]

    def stats(self) -> dict:
        active = len(self.active_vehicles())
        avg_dur = (self._total_duration / self._completed_count
                   if self._completed_count > 0 else 0.0)
        return {
            "active": active,
            "completed": self._completed_count,
            "avg_duration": avg_dur,
            "tick": self.clock.tick,
        }

    def step(self):
        """Execute one simulation tick."""
        self.clock.advance()
        self._update_node_attractions()
        self._spawn_vehicles()
        self._move_vehicles()
        self._despawn_timeout()
        self._log_snapshots()
        self._log_positions()

    def _update_node_attractions(self):
        hour = self.clock.hour
        for nid, node in self.grid.nodes.items():
            node.attraction = self.router._time_modulated_attraction(node, hour)

    def _spawn_vehicles(self):
        active_count = len(self.active_vehicles())
        if active_count >= self.cfg.vehicle.max_vehicles:
            return

        for nid in self.grid.nodes:
            if active_count >= self.cfg.vehicle.max_vehicles:
                break
            if self.rng.random() < self.cfg.vehicle.spawn_rate:
                vehicle = self._create_vehicle(nid)
                if vehicle is not None:
                    self.vehicles[vehicle.id] = vehicle
                    active_count += 1

    def _create_vehicle(self, origin: int) -> Optional[Vehicle]:
        determination = self.rng.betavariate(
            self.cfg.gravity.determination_a,
            self.cfg.gravity.determination_b,
        )
        hour = self.clock.hour

        def congestion_fn(o, d):
            path = self.router.dijkstra(o, d)
            if path:
                return self.traffic.avg_path_congestion(path)
            return 0.0

        dest = self.router.select_destination(
            origin, hour,
            congestion_fn=congestion_fn,
            determination=determination,
        )

        path = self.router.congestion_aware_path(
            origin, dest,
            get_speed_fn=self.traffic.get_speed,
        )

        if path is None or len(path) < 2:
            return None

        vehicle = Vehicle(
            origin=origin,
            destination=dest,
            path=path,
            determination=determination,
            spawn_tick=self.clock.tick,
            time_of_day=self.clock.time_of_day_normalized(),
        )

        # Register on first edge
        self.traffic.enter_edge(path[0], path[1])

        self.logger.log_trip_start(vehicle, self.clock.tick)
        self.logger.log_edge_enter(vehicle, path[0], path[1], self.clock.tick,
                                   self.traffic.get_congestion_ratio(path[0], path[1]))

        return vehicle

    def _move_vehicles(self):
        to_remove = []
        for vid, vehicle in self.vehicles.items():
            if vehicle.state != VehicleState.TRAVELING:
                if vehicle.state == VehicleState.ARRIVED:
                    to_remove.append(vid)
                continue

            edge = vehicle.current_edge
            speed = self.traffic.get_speed(edge[0], edge[1])
            edge_obj = self.grid.get_edge(edge[0], edge[1])
            distance = edge_obj.distance if edge_obj else 1.0

            events = vehicle.advance(speed, distance)

            for event_type, data in events:
                if event_type == "edge_exit":
                    self.traffic.exit_edge(data["edge"][0], data["edge"][1])
                    self.logger.log_edge_exit(vehicle, data["edge"][0], data["edge"][1],
                                              self.clock.tick)
                elif event_type == "edge_enter":
                    self.traffic.enter_edge(data["edge"][0], data["edge"][1])
                    self.logger.log_edge_enter(vehicle, data["edge"][0], data["edge"][1],
                                               self.clock.tick,
                                               self.traffic.get_congestion_ratio(
                                                   data["edge"][0], data["edge"][1]))
                elif event_type == "arrive":
                    vehicle.end_tick = self.clock.tick
                    self._completed_count += 1
                    self._total_duration += vehicle.trip_duration
                    self.logger.log_trip_end(vehicle, self.clock.tick)
                    to_remove.append(vid)

        for vid in to_remove:
            if vid in self.vehicles:
                del self.vehicles[vid]

    def _despawn_timeout(self):
        timeout_mult = self.cfg.vehicle.despawn_timeout_multiplier
        to_remove = []
        for vid, vehicle in self.vehicles.items():
            if vehicle.state != VehicleState.TRAVELING:
                continue
            path_len = len(vehicle.path) - 1
            expected = path_len / max(self.cfg.vehicle.base_speed, 0.01)
            elapsed = self.clock.tick - vehicle.spawn_tick
            if elapsed > expected * timeout_mult:
                vehicle.state = VehicleState.DESPAWNED
                vehicle.end_tick = self.clock.tick
                # Clean up edge count
                if vehicle.current_edge:
                    self.traffic.exit_edge(vehicle.current_edge[0], vehicle.current_edge[1])
                self.logger.log_trip_end(vehicle, self.clock.tick)
                self._completed_count += 1
                self._total_duration += vehicle.end_tick - vehicle.spawn_tick
                to_remove.append(vid)

        for vid in to_remove:
            del self.vehicles[vid]

    def _log_snapshots(self):
        if self.clock.tick % self.cfg.simulation.snapshot_interval == 0:
            self.logger.log_edge_snapshots(self.traffic.edge_snapshot(), self.clock.tick)
            self.logger.log_node_snapshots(self.grid, self.clock.tick)

    def _log_positions(self):
        if self.clock.tick % self.cfg.simulation.position_log_interval == 0:
            for v in self.active_vehicles():
                if v.current_edge:
                    self.logger.log_vehicle_position(v, self.clock.tick)

    def finalize(self):
        self.logger.flush()
        self.logger.close()
