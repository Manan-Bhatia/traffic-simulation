"""Traffic Flow Prediction Model - Regression

Usage: python -m ml.traffic_model [--db simulation.db]
"""
from __future__ import annotations

import argparse
import pickle

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, r2_score

from ml.features import load_db, load_edge_snapshots, load_node_snapshots, traffic_features


def train_traffic_model(db_path: str = "simulation.db", save_path: str = "traffic_model.pkl"):
    conn = load_db(db_path)
    edge_snapshots = load_edge_snapshots(conn)
    node_snapshots = load_node_snapshots(conn)
    conn.close()

    if len(edge_snapshots) < 100:
        print(f"Only {len(edge_snapshots)} edge snapshots. Need more data.")
        return

    X, y, feature_cols, df = traffic_features(edge_snapshots, node_snapshots)

    if len(X) < 20:
        print(f"Only {len(X)} usable samples after lag computation. Need more data.")
        return

    print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")
    print(f"Features: {feature_cols}")
    print(f"Target stats: mean={y.mean():.2f}, std={y.std():.2f}, max={y.max():.1f}")

    # Time-based split
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]

    print(f"\nTrain: {len(X_train)}, Test: {len(X_test)}")

    model = HistGradientBoostingRegressor(
        max_iter=200,
        max_depth=6,
        learning_rate=0.1,
        random_state=42,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)

    global_mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)

    print(f"\n--- Traffic Flow Prediction Results ---")
    print(f"Global MAE: {global_mae:.4f} vehicles")
    print(f"R²:         {r2:.4f}")

    # Per-edge MAE
    test_df = df.iloc[split_idx:].copy()
    test_df["y_pred"] = y_pred
    test_df["y_true"] = y_test
    per_edge = test_df.groupby(["from_node", "to_node"]).apply(
        lambda g: mean_absolute_error(g["y_true"], g["y_pred"]) if len(g) > 0 else 0
    )
    print(f"\nPer-edge MAE (top 10 worst):")
    for (fn, tn), mae in per_edge.nlargest(10).items():
        print(f"  Edge ({fn}->{tn}): MAE={mae:.4f}")

    # Feature importance via permutation
    print(f"\nFeature Importances (permutation):")
    perm = permutation_importance(model, X_test, y_test, n_repeats=10, random_state=42)
    for name, imp in sorted(zip(feature_cols, perm.importances_mean), key=lambda x: -x[1]):
        print(f"  {name:25s}: {imp:.4f}")

    with open(save_path, "wb") as f:
        pickle.dump({"model": model, "features": feature_cols}, f)
    print(f"\nModel saved to {save_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="simulation.db")
    parser.add_argument("--save", default="traffic_model.pkl")
    args = parser.parse_args()
    train_traffic_model(args.db, args.save)
