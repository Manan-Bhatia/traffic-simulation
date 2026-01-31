# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Build & Run Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run with visualization (pygame window, ESC to exit)
python main.py

# Run headless for data generation
python main.py --headless --ticks 14400 --seed 42

# Run all tests
python -m unittest discover -s tests -v

# Run a single test file
python -m unittest tests.test_grid -v

# Run a single test method
python -m unittest tests.test_grid.TestGrid.test_node_count

# Train ML models (requires simulation.db from a headless run)
python -m ml.eta_model --db simulation.db
python -m ml.destination_model --db simulation.db
python -m ml.traffic_model --db simulation.db
```

## Architecture

This is a 5x5 grid-based vehicle travel simulation with real-time PyGame visualization, SQLite event logging, and scikit-learn ML models.

### Simulation Tick Loop (`simulation/engine.py`)

Each tick (1 tick = 1 minute, 1440 ticks/day) executes in order:
1. Advance clock
2. Update time-modulated node attractions
3. Probabilistically spawn vehicles (gravity model destination selection + congestion-aware Dijkstra pathfinding)
4. Move all vehicles along edges (speed reduced by congestion)
5. Despawn stuck vehicles (>3x expected duration)
6. Write periodic edge/node snapshots (every 10 ticks) and vehicle positions (every 5 ticks) to DB

### Module Dependency Flow

```
main.py → SimulationEngine → Router, TrafficManager, Vehicle
                            → EventLogger → SQLite
                            → SimClock
       → Renderer (pygame, only in visual mode)

ml/*.py → features.py → SQLite (reads) → sklearn models
```

No circular dependencies. `config.py` is imported by all modules but imports nothing from the project.

### Key Design Patterns

- **Config**: All parameters are frozen dataclasses in `config.py`. Override via `dataclasses.replace()`.
- **Batched DB writes**: `EventLogger` accumulates events in 7 in-memory buffers and flushes when total >= `batch_size` (100). Uses WAL journal mode.
- **Vehicle events**: `Vehicle.advance()` returns a list of `(event_type, data)` tuples that the engine processes for traffic state updates and logging.
- **Deterministic simulation**: Seeded `random.Random` instance passed through engine and router. Same seed = same results.
- **Determination factor**: Per-vehicle Beta(2,5)-distributed value. High determination = ignores distance/congestion, picks by raw attraction. Creates behavioral variance for ML.

### Grid Layout

Node types are determined by row: rows 0-1 residential, row 2 mixed, row 3 commercial, row 4 industrial. Node ID = row*5 + col. Time-of-day modulates attraction differently per type (commercial peaks during work hours, residential peaks evening).

### Database Schema (`database/schema.py`)

Seven tables: `nodes`, `edges` (static topology), `trips` (one row per vehicle journey), `trip_edges` (per-edge timing with congestion), `edge_snapshots`/`node_snapshots` (periodic aggregate state), `vehicle_position_log` (fine-grained positions for destination prediction).

### ML Models

All three use `HistGradientBoosting*` with 80/20 time-based splits (no future leakage). Feature extraction in `ml/features.py` reads directly from SQLite. Models are standalone scripts that load DB, extract features, train, print metrics, and pickle the model.

### Tests

Tests use `unittest` with `setUp`/`tearDown`. Engine tests mock the logger with `MagicMock()`. Logger tests use `tempfile.NamedTemporaryFile` for isolated SQLite files. Call `Vehicle.reset_id_counter()` between tests for ID isolation.
