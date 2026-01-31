import math
from config import SimulationConfig


class SimClock:
    def __init__(self, sim_cfg: SimulationConfig):
        self.ticks_per_day = sim_cfg.ticks_per_day
        self.tick = 0

    def advance(self):
        self.tick += 1

    @property
    def day(self) -> int:
        return self.tick // self.ticks_per_day

    @property
    def tick_of_day(self) -> int:
        return self.tick % self.ticks_per_day

    @property
    def hour(self) -> float:
        return (self.tick_of_day / self.ticks_per_day) * 24.0

    @property
    def time_str(self) -> str:
        h = int(self.hour)
        m = int((self.hour - h) * 60)
        return f"Day {self.day + 1} {h:02d}:{m:02d}"

    def hour_fraction(self) -> float:
        return self.hour / 24.0

    def is_rush_hour(self) -> bool:
        h = self.hour
        return (7.0 <= h <= 9.0) or (16.5 <= h <= 18.5)

    def time_of_day_normalized(self) -> float:
        return self.tick_of_day / self.ticks_per_day
