# Vehicle Travel Simulation

A grid-based vehicle travel simulation with real-time PyGame visualization, SQLite event logging, and scikit-learn ML models for ETA prediction, destination prediction, and traffic flow forecasting.

**Tech stack:** Python, PyGame, SQLite, NumPy, scikit-learn, pandas

## Project Structure

```
tracking/
├── main.py                          # Entry point (visual & headless modes)
├── config.py                        # All parameters as frozen dataclasses
├── requirements.txt                 # Python dependencies
├── simulation/
│   ├── engine.py                    # Core tick loop orchestrating all subsystems
│   ├── grid.py                      # 5x5 node/edge graph (Node, Edge, Grid)
│   ├── clock.py                     # SimClock: tick counter, time-of-day math
│   ├── vehicle.py                   # Vehicle state machine (SPAWNED→TRAVELING→ARRIVED)
│   ├── router.py                    # Gravity model destination selection + Dijkstra pathfinding
│   └── traffic.py                   # TrafficManager: per-edge vehicle counts & speed
├── database/
│   ├── schema.py                    # 7 table DDL definitions + indexes
│   └── logger.py                    # EventLogger: batched SQLite writes (WAL mode)
├── visualization/
│   ├── renderer.py                  # PyGame renderer (grid, vehicles, HUD, legend)
│   └── colors.py                    # Color constants and congestion gradient
├── ml/
│   ├── features.py                  # Feature extraction from SQLite for all 3 models
│   ├── eta_model.py                 # ETA regression (HistGradientBoostingRegressor)
│   ├── destination_model.py         # Destination 25-class classification
│   └── traffic_model.py             # Traffic flow regression with lag features
└── tests/
    ├── test_grid.py                 # Grid construction and adjacency
    ├── test_router.py               # Dijkstra and gravity model
    ├── test_traffic.py              # TrafficManager speed/congestion
    ├── test_engine.py               # Engine tick loop (mocked logger)
    └── test_logger.py               # EventLogger with temp SQLite files
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run with visualization (PyGame window, ESC to exit)
python main.py

# Run headless for data generation
python main.py --headless --ticks 14400 --seed 42

# Train ML models (requires simulation.db from a headless run)
python -m ml.eta_model --db simulation.db
python -m ml.destination_model --db simulation.db
python -m ml.traffic_model --db simulation.db
```

## CLI Reference

### Simulation

```
python main.py [--headless] [--ticks N] [--seed N]
```

| Flag | Default | Description |
|------|---------|-------------|
| `--headless` | off | Run without PyGame visualization |
| `--ticks N` | `0` | Number of ticks to simulate (0 = unlimited) |
| `--seed N` | `42` | Random seed for deterministic replay |

### ML Models

Each model script accepts `--db` and `--save`:

```bash
python -m ml.eta_model --db simulation.db --save eta_model.pkl
python -m ml.destination_model --db simulation.db --save destination_model.pkl
python -m ml.traffic_model --db simulation.db --save traffic_model.pkl
```

## Simulation Methodology

### Grid Topology

- **25 nodes** in a 5x5 grid. Node ID = `row * 5 + col` (0-24).
- **80 directed edges** with 4-directional adjacency (up/down/left/right). Each undirected connection yields two directed edges.
- All edges have uniform distance (`1.0`) and capacity (`10` vehicles).

### Node Types by Row

| Rows | Type | Base Attraction |
|------|------|-----------------|
| 0-1 | Residential | 0.3 |
| 2 | Mixed | 0.5 |
| 3 | Commercial | 0.8 |
| 4 | Industrial | 0.5 |

### Tick Loop

One tick equals one simulated minute. There are 1440 ticks per day. Each tick executes these steps in order:

1. **Advance clock** -- increment tick counter
2. **Update node attractions** -- apply time-of-day sinusoidal modulation per node type
3. **Spawn vehicles** -- each node independently spawns with probability `spawn_rate` (0.03), up to `max_vehicles` (200) active
4. **Move vehicles** -- advance along edges at congestion-adjusted speed
5. **Despawn stuck vehicles** -- remove vehicles exceeding 3x their expected trip duration
6. **Log edge/node snapshots** -- every 10 ticks, write aggregate state to DB
7. **Log vehicle positions** -- every 5 ticks, write per-vehicle position to DB

### Vehicle State Machine

```
SPAWNED → TRAVELING → ARRIVED
                    → DESPAWNED (timeout)
```

Each vehicle is created with an origin, destination, path, and determination factor. `advance()` returns a list of `(event_type, data)` tuples (`edge_exit`, `edge_enter`, `arrive`) that the engine processes for traffic updates and logging.

## Algorithms

### Gravity Model (Destination Selection)

The utility of destination `j` from origin `i` at time `t`:

```
U(j | i, t) = A(j,t)^alpha / d(i,j)^beta * (1 / (1 + C(j,t)))^gamma
```

| Parameter | Value | Role |
|-----------|-------|------|
| alpha | 1.0 | Attraction exponent |
| beta | 1.5 | Distance decay exponent |
| gamma | 0.8 | Congestion penalty exponent |

Utilities are normalized into a probability distribution and sampled via weighted random choice.

### Determination Factor

Each vehicle draws a determination value from `Beta(2, 5)`. With probability equal to the determination value, the vehicle ignores distance and congestion, selecting a destination by raw time-modulated attraction alone. This creates behavioral variance: most vehicles route rationally, but a tail of "determined" vehicles pick high-attraction destinations regardless of cost.

### Time-of-Day Attraction Modulation

Node attraction varies by type using sinusoidal functions of the hour:

- **Commercial**: peaks around 9am and 12pm, minimum floor 0.1
- **Residential**: peaks around 7pm, moderate morning, minimum floor 0.2
- **Industrial**: shift-based peaks around 6am and 2pm, minimum floor 0.1
- **Mixed**: balanced sinusoidal curve, minimum floor 0.3

### Congestion-Aware Dijkstra (Pathfinding)

Standard Dijkstra with dynamic edge weights:

```
weight(u, v) = distance / speed
speed = base_speed * max(0.1, 1 - vehicle_count / capacity)
```

Where `base_speed = 0.1` units/tick. At full capacity, speed drops to 10% of base. This means heavily congested edges are avoided in favor of longer but faster routes.

### Traffic Speed Model

```
speed(edge) = base_speed * max(0.1, 1.0 - vehicle_count / capacity)
```

Speed degrades linearly with the ratio of vehicles to capacity, with a hard floor at 10% of base speed.

## Database Schema

The SQLite database uses WAL journal mode and batched inserts (flush threshold: 100 buffered events across 7 internal buffers).

### Tables

**nodes** -- static grid topology
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Node ID (row*5+col) |
| x | INTEGER | Column position |
| y | INTEGER | Row position |
| node_type | TEXT | residential/commercial/industrial/mixed |
| base_attraction | REAL | Static attraction value |

**edges** -- directed edge topology
| Column | Type | Description |
|--------|------|-------------|
| from_node | INTEGER | Source node FK |
| to_node | INTEGER | Target node FK |
| distance | REAL | Edge length |
| capacity | INTEGER | Max vehicles before full congestion |

**trips** -- one row per vehicle journey
| Column | Type | Description |
|--------|------|-------------|
| vehicle_id | INTEGER PK | Unique vehicle ID |
| origin | INTEGER | Start node FK |
| destination | INTEGER | End node FK |
| determination | REAL | Beta(2,5) determination factor |
| path | TEXT | JSON array of node IDs |
| start_tick | INTEGER | Spawn tick |
| end_tick | INTEGER | Arrival/despawn tick (NULL if active) |
| time_of_day | REAL | Normalized time at spawn (0.0-1.0) |

**trip_edges** -- per-edge timing for each trip
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| vehicle_id | INTEGER | Trip FK |
| from_node | INTEGER | Edge source |
| to_node | INTEGER | Edge target |
| enter_tick | INTEGER | Tick entered edge |
| exit_tick | INTEGER | Tick exited edge (NULL if still on edge) |
| congestion_at_entry | REAL | vehicles/capacity ratio at entry time |

**edge_snapshots** -- periodic aggregate edge state (every 10 ticks)
| Column | Type | Description |
|--------|------|-------------|
| tick | INTEGER | Snapshot tick |
| from_node | INTEGER | Edge source |
| to_node | INTEGER | Edge target |
| vehicle_count | INTEGER | Vehicles on edge at snapshot time |
| avg_speed | REAL | Current speed on edge |

**node_snapshots** -- periodic node state (every 10 ticks)
| Column | Type | Description |
|--------|------|-------------|
| tick | INTEGER | Snapshot tick |
| node_id | INTEGER | Node FK |
| attraction | REAL | Current time-modulated attraction |

**vehicle_position_log** -- fine-grained position tracking (every 5 ticks)
| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| vehicle_id | INTEGER | Trip FK |
| tick | INTEGER | Current tick |
| edge_from | INTEGER | Current edge source |
| edge_to | INTEGER | Current edge target |
| progress | REAL | Position on edge (0.0-1.0) |
| edges_completed | INTEGER | Edges traversed so far |
| elapsed_ticks | INTEGER | Ticks since spawn |

## ML Models

All three models use `HistGradientBoosting*` from scikit-learn with `max_iter=200`, `max_depth=6`, `learning_rate=0.1`. Data is split 80/20 by time (no future leakage). Feature importance is computed via permutation importance.

### ETA Prediction

**Task:** Predict total trip duration (in ticks) at spawn time.

**Model:** `HistGradientBoostingRegressor`

**Features (12):**
| Feature | Description |
|---------|-------------|
| origin_x, origin_y | Origin node coordinates |
| dest_x, dest_y | Destination node coordinates |
| manhattan_dist | Manhattan distance between origin and destination |
| path_length | Number of edges in planned path |
| determination | Vehicle determination factor |
| hour | Hour of day (0-24) |
| rush_hour | Binary flag for rush hour (7-9am, 4:30-6:30pm) |
| sin_time, cos_time | Cyclical time encoding |
| avg_congestion_start | Average congestion ratio across path edges at trip start |

**Evaluation:** MAE, RMSE, R^2

### Destination Prediction

**Task:** Predict destination node (25 classes) from a partial trajectory observed at ~30% trip completion.

**Model:** `HistGradientBoostingClassifier`

**Features (13):**
| Feature | Description |
|---------|-------------|
| origin_x, origin_y | Origin node coordinates |
| edge_from_x, edge_from_y | Current edge start coordinates |
| edge_to_x, edge_to_y | Current edge end coordinates |
| progress | Progress on current edge (0.0-1.0) |
| edges_completed | Number of edges traversed |
| elapsed_ticks | Ticks elapsed since spawn |
| heading_x, heading_y | Direction vector of current edge |
| sin_time, cos_time | Cyclical time encoding |

**Observation window:** Positions between 20-40% trip completion, selecting the observation closest to 30%.

**Evaluation:** Top-1 accuracy, Top-3 accuracy, per-class classification report

### Traffic Flow Prediction

**Task:** Predict vehicle count on an edge 30 ticks into the future.

**Model:** `HistGradientBoostingRegressor`

**Features (13):**
| Feature | Description |
|---------|-------------|
| from_node, to_node | Edge identifier |
| vehicle_count | Current vehicle count |
| avg_speed | Current speed on edge |
| count_lag_10 | Vehicle count 10 ticks ago |
| count_lag_20 | Vehicle count 20 ticks ago |
| count_lag_30 | Vehicle count 30 ticks ago |
| speed_lag_10 | Speed 10 ticks ago |
| speed_lag_20 | Speed 20 ticks ago |
| speed_lag_30 | Speed 30 ticks ago |
| count_delta_10 | Change in count over last 10 ticks |
| sin_time, cos_time | Cyclical time encoding |

**Evaluation:** Global MAE, per-edge MAE (top 10 worst), R^2

## Configuration

All parameters live in `config.py` as frozen dataclasses. Override via `dataclasses.replace()`.

| Config Section | Parameter | Default | Description |
|----------------|-----------|---------|-------------|
| GridConfig | rows, cols | 5, 5 | Grid dimensions |
| GridConfig | base_edge_distance | 1.0 | Uniform edge length |
| GridConfig | base_edge_capacity | 10 | Vehicles per edge before full congestion |
| VehicleConfig | base_speed | 0.1 | Units/tick at zero congestion |
| VehicleConfig | spawn_rate | 0.03 | Per-node per-tick spawn probability |
| VehicleConfig | max_vehicles | 200 | Global active vehicle cap |
| VehicleConfig | despawn_timeout_multiplier | 3.0 | Despawn if elapsed > multiplier * expected |
| GravityConfig | alpha | 1.0 | Attraction exponent |
| GravityConfig | beta | 1.5 | Distance decay exponent |
| GravityConfig | gamma | 0.8 | Congestion penalty exponent |
| GravityConfig | determination_a, determination_b | 2.0, 5.0 | Beta distribution parameters |
| SimulationConfig | ticks_per_day | 1440 | 1 tick = 1 minute |
| SimulationConfig | snapshot_interval | 10 | Ticks between edge/node snapshots |
| SimulationConfig | position_log_interval | 5 | Ticks between vehicle position logs |
| DatabaseConfig | batch_size | 100 | Flush threshold for buffered DB writes |
| VisualizationConfig | screen_width, screen_height | 600, 600 | Initial PyGame window size |
| VisualizationConfig | fps | 30 | Target render framerate |
| VisualizationConfig | ticks_per_frame | 1 | Simulation ticks per rendered frame |

## Testing

48 tests across 5 test files using `unittest`.

```bash
# Run all tests
python -m unittest discover -s tests -v

# Run a single test file
python -m unittest tests.test_grid -v

# Run a single test method
python -m unittest tests.test_grid.TestGrid.test_node_count
```

**Test conventions:**
- Engine tests mock the logger with `unittest.mock.MagicMock()`
- Logger tests use `tempfile.NamedTemporaryFile` for isolated SQLite databases
- `Vehicle.reset_id_counter()` is called between tests for ID isolation
