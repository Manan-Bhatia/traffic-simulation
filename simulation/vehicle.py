from __future__ import annotations

from enum import Enum
from typing import List, Optional, Tuple


class VehicleState(Enum):
    SPAWNED = "spawned"
    TRAVELING = "traveling"
    ARRIVED = "arrived"
    DESPAWNED = "despawned"


class Vehicle:
    _next_id: int = 0

    def __init__(self, origin: int, destination: int, path: List[int],
                 determination: float, spawn_tick: int, time_of_day: float):
        self.id = Vehicle._next_id
        Vehicle._next_id += 1
        self.origin = origin
        self.destination = destination
        self.path = path  # list of node IDs from origin to destination
        self.determination = determination
        self.spawn_tick = spawn_tick
        self.time_of_day = time_of_day

        self.state = VehicleState.SPAWNED
        self.path_index = 0  # index of current node in path
        self.progress_on_edge: float = 0.0  # 0.0 to 1.0
        self.current_edge: Optional[Tuple[int, int]] = None
        self.edges_completed: int = 0
        self.end_tick: Optional[int] = None

        if len(self.path) > 1:
            self.current_edge = (self.path[0], self.path[1])
            self.state = VehicleState.TRAVELING

    @property
    def current_node(self) -> int:
        return self.path[self.path_index]

    @property
    def trip_duration(self) -> Optional[int]:
        if self.end_tick is not None:
            return self.end_tick - self.spawn_tick
        return None

    def advance(self, speed: float, edge_distance: float) -> List[Tuple[str, dict]]:
        """Advance vehicle along its path. Returns list of events."""
        events = []
        if self.state != VehicleState.TRAVELING:
            return events

        self.progress_on_edge += speed / edge_distance

        while self.progress_on_edge >= 1.0 and self.state == VehicleState.TRAVELING:
            self.progress_on_edge -= 1.0
            self.edges_completed += 1
            self.path_index += 1

            events.append(("edge_exit", {
                "vehicle_id": self.id,
                "edge": self.current_edge,
            }))

            if self.path_index >= len(self.path) - 1:
                self.state = VehicleState.ARRIVED
                self.current_edge = None
                self.progress_on_edge = 0.0
                events.append(("arrive", {"vehicle_id": self.id}))
                break

            self.current_edge = (self.path[self.path_index], self.path[self.path_index + 1])
            events.append(("edge_enter", {
                "vehicle_id": self.id,
                "edge": self.current_edge,
            }))

        return events

    @classmethod
    def reset_id_counter(cls):
        cls._next_id = 0
