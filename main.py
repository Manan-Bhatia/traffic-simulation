import argparse
import sys
import time

import pygame

from config import Config


def parse_args():
    parser = argparse.ArgumentParser(description="Vehicle Travel Simulation")
    parser.add_argument("--headless", action="store_true", help="Run without visualization")
    parser.add_argument("--ticks", type=int, default=0, help="Number of ticks to run (0 = unlimited)")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    return parser.parse_args()


def main():
    args = parse_args()

    from dataclasses import replace
    cfg = Config()
    sim_cfg = replace(cfg.simulation, seed=args.seed)
    cfg = replace(cfg, simulation=sim_cfg)

    from simulation.grid import Grid
    from simulation.clock import SimClock
    from simulation.engine import SimulationEngine
    from database.logger import EventLogger

    grid = Grid(cfg.grid, cfg.node_attraction)
    clock = SimClock(cfg.simulation)
    logger = EventLogger(cfg.database)
    logger.init(grid)

    engine = SimulationEngine(grid, clock, logger, cfg)

    if args.headless:
        _run_headless(engine, args.ticks, cfg)
    else:
        _run_visual(engine, args.ticks, cfg, grid)


def _run_headless(engine, max_ticks, cfg):
    tick = 0
    report_interval = 500
    while max_ticks == 0 or tick < max_ticks:
        engine.step()
        tick += 1
        if tick % report_interval == 0:
            stats = engine.stats()
            print(f"Tick {tick}: {stats['active']} active, "
                  f"{stats['completed']} completed, "
                  f"avg_dur={stats['avg_duration']:.1f}, "
                  f"time={engine.clock.time_str}")
    engine.finalize()
    print(f"Simulation complete: {tick} ticks")


def _run_visual(engine, max_ticks, cfg, grid):
    from visualization.renderer import Renderer

    renderer = Renderer(grid, cfg.visualization)
    renderer.init()

    py_clock = pygame.time.Clock()
    tick = 0
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                renderer.handle_resize(event.w, event.h)

        for _ in range(cfg.visualization.ticks_per_frame):
            if max_ticks > 0 and tick >= max_ticks:
                running = False
                break
            engine.step()
            tick += 1

        stats = engine.stats()
        renderer.draw(
            vehicles=engine.active_vehicles(),
            clock=engine.clock,
            active_count=stats["active"],
            completed_count=stats["completed"],
            avg_duration=stats["avg_duration"],
            fps=py_clock.get_fps(),
        )
        py_clock.tick(cfg.visualization.fps)

    engine.finalize()
    pygame.quit()


if __name__ == "__main__":
    main()
