"""Destination Prediction Model - 25-class Classification

Usage: python -m ml.destination_model [--db simulation.db]
"""
from __future__ import annotations

import argparse
import pickle

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, classification_report, top_k_accuracy_score

from ml.features import destination_features, load_db, load_position_log, load_trips


def train_destination_model(db_path: str = "simulation.db", save_path: str = "destination_model.pkl"):
    conn = load_db(db_path)
    trips = load_trips(conn)
    position_log = load_position_log(conn)
    conn.close()

    X, y, feature_cols, df = destination_features(position_log, trips, db_path)

    if len(X) < 20:
        print(f"Only {len(X)} samples found. Need more data.")
        return

    print(f"Dataset: {X.shape[0]} samples, {X.shape[1]} features")
    print(f"Features: {feature_cols}")
    print(f"Unique destinations: {len(np.unique(y))}")

    # Time-based split
    split_idx = int(len(X) * 0.8)
    X_train, X_test = X[:split_idx], X[split_idx:]
    y_train, y_test = y[:split_idx], y[split_idx:]

    print(f"\nTrain: {len(X_train)}, Test: {len(X_test)}")

    model = HistGradientBoostingClassifier(
        max_iter=200,
        max_depth=6,
        learning_rate=0.1,
        random_state=42,
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test)

    top1 = accuracy_score(y_test, y_pred)
    print(f"\n--- Destination Prediction Results ---")
    print(f"Top-1 Accuracy: {top1:.4f}")

    # Top-3 accuracy
    classes = model.classes_
    if len(classes) >= 3:
        top3 = top_k_accuracy_score(y_test, y_prob, k=min(3, len(classes)), labels=classes)
        print(f"Top-3 Accuracy: {top3:.4f}")

    print(f"\nClassification Report (Top-1):")
    print(classification_report(y_test, y_pred, zero_division=0))

    with open(save_path, "wb") as f:
        pickle.dump({"model": model, "features": feature_cols, "classes": classes}, f)
    print(f"\nModel saved to {save_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="simulation.db")
    parser.add_argument("--save", default="destination_model.pkl")
    args = parser.parse_args()
    train_destination_model(args.db, args.save)
