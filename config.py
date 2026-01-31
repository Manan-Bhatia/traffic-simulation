from dataclasses import dataclass, field
from typing import Dict, Tuple


@dataclass(frozen=True)
class GridConfig:
    rows: int = 5
    cols: int = 5
    base_edge_distance: float = 1.0
    base_edge_capacity: int = 10


@dataclass(frozen=True)
class NodeAttractionConfig:
    residential_base: float = 0.3
    commercial_base: float = 0.8
    industrial_base: float = 0.5
    mixed_base: float = 0.5


@dataclass(frozen=True)
class VehicleConfig:
    base_speed: float = 0.1
    spawn_rate: float = 0.03
    max_vehicles: int = 200
    despawn_timeout_multiplier: float = 3.0


@dataclass(frozen=True)
class GravityConfig:
    alpha: float = 1.0   # attraction exponent
    beta: float = 1.5    # distance decay exponent
    gamma: float = 0.8   # congestion penalty exponent
    determination_a: float = 2.0  # Beta distribution param a
    determination_b: float = 5.0  # Beta distribution param b


@dataclass(frozen=True)
class SimulationConfig:
    ticks_per_day: int = 1440  # 1 tick = 1 minute
    snapshot_interval: int = 10
    position_log_interval: int = 5
    seed: int = 42


@dataclass(frozen=True)
class DatabaseConfig:
    db_path: str = "simulation.db"
    batch_size: int = 100


@dataclass(frozen=True)
class VisualizationConfig:
    screen_width: int = 600
    screen_height: int = 600
    margin: int = 70
    node_radius: int = 16
    vehicle_radius: int = 5
    fps: int = 30
    ticks_per_frame: int = 1


@dataclass(frozen=True)
class Config:
    grid: GridConfig = field(default_factory=GridConfig)
    node_attraction: NodeAttractionConfig = field(default_factory=NodeAttractionConfig)
    vehicle: VehicleConfig = field(default_factory=VehicleConfig)
    gravity: GravityConfig = field(default_factory=GravityConfig)
    simulation: SimulationConfig = field(default_factory=SimulationConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    visualization: VisualizationConfig = field(default_factory=VisualizationConfig)
