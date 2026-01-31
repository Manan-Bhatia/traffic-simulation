"""ETA Prediction Model - Regression

Usage: python -m ml.eta_model [--db simulation.db]
"""
from __future__ import annotations

import argparse
import pickle
import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from ml.features import eta_features, load_db, load_trips


def train_eta_model(db_path: str = "simulation.db", save_path: str = "eta_model.pkl"):
    conn = load_db(db_path)
    trips = load_trips(conn)

    if len(trips) < 20:
        print(f"Only {len(trips)} completed trips found. Need more data.")
        conn.close()
        return

    X, y, feature_cols, df = eta_features(trips, conn)
    conn.close()

    print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")
    print(f"Features: {feature_cols}")
    print(f"Label stats: mean={y.mean():.1f}, std={y.std():.1f}, min={y.min():.1f}, max={y.max():.1f}")

    # Time-based split (80/20)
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

    mae = mean_absolute_error(y_test, y_pred)
    rmse = np.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    print(f"\n--- ETA Prediction Results ---")
    print(f"MAE:  {mae:.2f} ticks")
    print(f"RMSE: {rmse:.2f} ticks")
    print(f"R²:   {r2:.4f}")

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
    parser.add_argument("--save", default="eta_model.pkl")
    args = parser.parse_args()
    train_eta_model(args.db, args.save)
