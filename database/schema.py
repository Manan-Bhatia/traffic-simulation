TABLES = {
    "nodes": """
        CREATE TABLE IF NOT EXISTS nodes (
            id INTEGER PRIMARY KEY,
            x INTEGER NOT NULL,
            y INTEGER NOT NULL,
            node_type TEXT NOT NULL,
            base_attraction REAL NOT NULL
        )
    """,
    "edges": """
        CREATE TABLE IF NOT EXISTS edges (
            from_node INTEGER NOT NULL,
            to_node INTEGER NOT NULL,
            distance REAL NOT NULL,
            capacity INTEGER NOT NULL,
            PRIMARY KEY (from_node, to_node),
            FOREIGN KEY (from_node) REFERENCES nodes(id),
            FOREIGN KEY (to_node) REFERENCES nodes(id)
        )
    """,
    "trips": """
        CREATE TABLE IF NOT EXISTS trips (
            vehicle_id INTEGER PRIMARY KEY,
            origin INTEGER NOT NULL,
            destination INTEGER NOT NULL,
            determination REAL NOT NULL,
            path TEXT NOT NULL,
            start_tick INTEGER NOT NULL,
            end_tick INTEGER,
            time_of_day REAL NOT NULL,
            FOREIGN KEY (origin) REFERENCES nodes(id),
            FOREIGN KEY (destination) REFERENCES nodes(id)
        )
    """,
    "trip_edges": """
        CREATE TABLE IF NOT EXISTS trip_edges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_id INTEGER NOT NULL,
            from_node INTEGER NOT NULL,
            to_node INTEGER NOT NULL,
            enter_tick INTEGER NOT NULL,
            exit_tick INTEGER,
            congestion_at_entry REAL NOT NULL,
            FOREIGN KEY (vehicle_id) REFERENCES trips(vehicle_id)
        )
    """,
    "edge_snapshots": """
        CREATE TABLE IF NOT EXISTS edge_snapshots (
            tick INTEGER NOT NULL,
            from_node INTEGER NOT NULL,
            to_node INTEGER NOT NULL,
            vehicle_count INTEGER NOT NULL,
            avg_speed REAL NOT NULL,
            PRIMARY KEY (tick, from_node, to_node)
        )
    """,
    "node_snapshots": """
        CREATE TABLE IF NOT EXISTS node_snapshots (
            tick INTEGER NOT NULL,
            node_id INTEGER NOT NULL,
            attraction REAL NOT NULL,
            PRIMARY KEY (tick, node_id)
        )
    """,
    "vehicle_position_log": """
        CREATE TABLE IF NOT EXISTS vehicle_position_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_id INTEGER NOT NULL,
            tick INTEGER NOT NULL,
            edge_from INTEGER NOT NULL,
            edge_to INTEGER NOT NULL,
            progress REAL NOT NULL,
            edges_completed INTEGER NOT NULL,
            elapsed_ticks INTEGER NOT NULL,
            FOREIGN KEY (vehicle_id) REFERENCES trips(vehicle_id)
        )
    """,
}

INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_trips_origin ON trips(origin)",
    "CREATE INDEX IF NOT EXISTS idx_trips_dest ON trips(destination)",
    "CREATE INDEX IF NOT EXISTS idx_trips_start ON trips(start_tick)",
    "CREATE INDEX IF NOT EXISTS idx_trip_edges_vehicle ON trip_edges(vehicle_id)",
    "CREATE INDEX IF NOT EXISTS idx_trip_edges_enter ON trip_edges(enter_tick)",
    "CREATE INDEX IF NOT EXISTS idx_edge_snap_tick ON edge_snapshots(tick)",
    "CREATE INDEX IF NOT EXISTS idx_node_snap_tick ON node_snapshots(tick)",
    "CREATE INDEX IF NOT EXISTS idx_vpos_vehicle ON vehicle_position_log(vehicle_id)",
    "CREATE INDEX IF NOT EXISTS idx_vpos_tick ON vehicle_position_log(tick)",
]
