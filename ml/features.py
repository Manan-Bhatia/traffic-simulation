from __future__ import annotations

import json
import sqlite3
from typing import Optional

import numpy as np
import pandas as pd


def load_db(db_path: str = "simulation.db") -> sqlite3.Connection:
    return sqlite3.connect(db_path)


def load_trips(conn: sqlite3.Connection) -> pd.DataFrame:
    df = pd.read_sql_query(
        "SELECT t.*, n1.x AS origin_x, n1.y AS origin_y, n1.node_type AS origin_type, "
        "n2.x AS dest_x, n2.y AS dest_y, n2.node_type AS dest_type "
        "FROM trips t "
        "JOIN nodes n1 ON t.origin = n1.id "
        "JOIN nodes n2 ON t.destination = n2.id "
        "WHERE t.end_tick IS NOT NULL",
        conn,
    )
    df["duration"] = df["end_tick"] - df["start_tick"]
    df["path_length"] = df["path"].apply(lambda p: len(json.loads(p)) - 1)
    df["manhattan_dist"] = (df["dest_x"] - df["origin_x"]).abs() + (df["dest_y"] - df["origin_y"]).abs()
    return df


def load_trip_edges(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT te.*, e.distance, e.capacity "
        "FROM trip_edges te "
        "JOIN edges e ON te.from_node = e.from_node AND te.to_node = e.to_node "
        "WHERE te.exit_tick IS NOT NULL",
        conn,
    )


def load_edge_snapshots(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("SELECT * FROM edge_snapshots", conn)


def load_node_snapshots(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query("SELECT * FROM node_snapshots", conn)


def load_position_log(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT vpl.*, t.origin, t.destination, t.determination, t.path, "
        "t.start_tick, t.time_of_day, "
        "n1.x AS edge_from_x, n1.y AS edge_from_y, "
        "n2.x AS edge_to_x, n2.y AS edge_to_y "
        "FROM vehicle_position_log vpl "
        "JOIN trips t ON vpl.vehicle_id = t.vehicle_id "
        "JOIN nodes n1 ON vpl.edge_from = n1.id "
        "JOIN nodes n2 ON vpl.edge_to = n2.id "
        "WHERE t.end_tick IS NOT NULL",
        conn,
    )


def eta_features(trips: pd.DataFrame, conn: sqlite3.Connection) -> tuple:
    """Extract features and labels for ETA prediction."""
    # Count active vehicles at each trip start
    all_starts = trips[["start_tick"]].copy()
    # Approximate active vehicles: count trips where start_tick <= t < end_tick
    # For efficiency, we precompute per-trip

    # Get avg congestion at start for each trip
    trip_edge_df = pd.read_sql_query(
        "SELECT vehicle_id, AVG(congestion_at_entry) as avg_congestion_start "
        "FROM trip_edges "
        "GROUP BY vehicle_id",
        conn,
    )
    df = trips.merge(trip_edge_df, on="vehicle_id", how="left")
    df["avg_congestion_start"] = df["avg_congestion_start"].fillna(0)

    # Time-based features
    df["hour"] = df["time_of_day"] * 24.0
    df["rush_hour"] = ((df["hour"].between(7, 9)) | (df["hour"].between(16.5, 18.5))).astype(int)
    df["sin_time"] = np.sin(2 * np.pi * df["time_of_day"])
    df["cos_time"] = np.cos(2 * np.pi * df["time_of_day"])

    feature_cols = [
        "origin_x", "origin_y", "dest_x", "dest_y",
        "manhattan_dist", "path_length", "determination",
        "hour", "rush_hour", "sin_time", "cos_time",
        "avg_congestion_start",
    ]
    X = df[feature_cols].values.astype(np.float64)
    y = df["duration"].values.astype(np.float64)
    return X, y, feature_cols, df


def destination_features(position_log: pd.DataFrame, trips: pd.DataFrame,
                         db_path: str = "simulation.db") -> tuple:
    """Extract features for destination prediction from partial trajectories.

    Uses position observations at ~30% trip completion.
    """
    # Compute total path length per trip
    trip_path_len = trips.set_index("vehicle_id")["path_length"]

    df = position_log.copy()
    df["path_length"] = df["vehicle_id"].map(trip_path_len)
    df["completion_frac"] = df["edges_completed"] / df["path_length"].clip(lower=1)

    # Filter to observations near 30% completion
    df = df[(df["completion_frac"] >= 0.2) & (df["completion_frac"] <= 0.4)]
    # Take one observation per vehicle (closest to 30%)
    df["dist_from_target"] = (df["completion_frac"] - 0.3).abs()
    df = df.sort_values("dist_from_target").drop_duplicates(subset="vehicle_id", keep="first")

    if len(df) == 0:
        return np.array([]), np.array([]), [], df

    # Heading direction
    df["heading_x"] = df["edge_to_x"] - df["edge_from_x"]
    df["heading_y"] = df["edge_to_y"] - df["edge_from_y"]

    # Origin info from trips
    origin_info = trips.set_index("vehicle_id")[["origin", "time_of_day"]]
    origin_nodes = pd.read_sql_query("SELECT id, x, y FROM nodes", load_db(db_path))
    origin_xy = origin_nodes.set_index("id")

    df["origin"] = df["vehicle_id"].map(origin_info["origin"])
    df["time_of_day"] = df["vehicle_id"].map(origin_info["time_of_day"])
    df["origin_x"] = df["origin"].map(origin_xy["x"])
    df["origin_y"] = df["origin"].map(origin_xy["y"])

    df["sin_time"] = np.sin(2 * np.pi * df["time_of_day"])
    df["cos_time"] = np.cos(2 * np.pi * df["time_of_day"])

    feature_cols = [
        "origin_x", "origin_y",
        "edge_from_x", "edge_from_y", "edge_to_x", "edge_to_y",
        "progress", "edges_completed", "elapsed_ticks",
        "heading_x", "heading_y",
        "sin_time", "cos_time",
    ]
    X = df[feature_cols].values.astype(np.float64)
    y = df["destination"].values.astype(np.int64)
    return X, y, feature_cols, df


def traffic_features(edge_snapshots: pd.DataFrame, node_snapshots: pd.DataFrame,
                     ticks_per_day: int = 1440, horizon: int = 30) -> tuple:
    """Extract features for traffic flow prediction.

    Predict vehicle_count at tick+horizon from current and lagged features.
    """
    es = edge_snapshots.copy()
    es = es.sort_values(["from_node", "to_node", "tick"])

    # Create lag features per edge
    lags = [10, 20, 30]
    for lag in lags:
        shifted = es.groupby(["from_node", "to_node"])["vehicle_count"].shift(lag // 10)
        es[f"count_lag_{lag}"] = shifted
        speed_shifted = es.groupby(["from_node", "to_node"])["avg_speed"].shift(lag // 10)
        es[f"speed_lag_{lag}"] = speed_shifted

    # Count deltas
    es["count_delta_10"] = es["vehicle_count"] - es.get("count_lag_10", 0)

    # Target: count at tick + horizon
    target_shift = horizon // 10
    es["target_count"] = es.groupby(["from_node", "to_node"])["vehicle_count"].shift(-target_shift)

    # Time features
    es["time_of_day"] = (es["tick"] % ticks_per_day) / ticks_per_day
    es["sin_time"] = np.sin(2 * np.pi * es["time_of_day"])
    es["cos_time"] = np.cos(2 * np.pi * es["time_of_day"])

    # Edge position features
    es["edge_id"] = es["from_node"] * 100 + es["to_node"]

    # Drop rows with NaN
    es = es.dropna()

    feature_cols = [
        "from_node", "to_node", "vehicle_count", "avg_speed",
        "count_lag_10", "count_lag_20", "count_lag_30",
        "speed_lag_10", "speed_lag_20", "speed_lag_30",
        "count_delta_10",
        "sin_time", "cos_time",
    ]
    X = es[feature_cols].values.astype(np.float64)
    y = es["target_count"].values.astype(np.float64)
    return X, y, feature_cols, es
