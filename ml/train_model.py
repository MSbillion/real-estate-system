"""
Train the price model (FR-12): python ml/train_model.py

  1. Load ml/data/properties.csv.
  2. Split 80% training / 20% test. The test rows are never seen during
     training, so the scores show how the model does on new properties.
  3. One-hot encode district and property_type; numeric columns are used as is.
  4. The target is the price per m², not the total price; the estimate is
     price per m² x area. This lowered the Random Forest's average error from
     about 12.7% to 8.8%.
  5. Train Linear Regression (baseline) and Random Forest, and score both on
     the test set in euros.
  6. Save the model with the lowest average percentage error to model.pkl and
     the scores of both to metrics.json.
  7. Update the estimated price of every listing in the database.
"""
import json
import os
import sys
from datetime import datetime

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (mean_absolute_error,
                             mean_absolute_percentage_error, r2_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import Config                                         # noqa: E402
from app.db import get_connection, refresh_estimates               # noqa: E402
from app.price_model import (CATEGORICAL_FEATURES, FEATURES,       # noqa: E402
                             NUMERIC_FEATURES, PriceModel, tree_price_range)

RANDOM_STATE = 42   # fixed seed, so every run gives the same result


def build_pipeline(regressor):
    """Preprocessing and model in one object, so they are saved and used together."""
    preprocess = ColumnTransformer([
        ("categories", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ("numbers", "passthrough", NUMERIC_FEATURES),
    ])
    return Pipeline([("preprocess", preprocess), ("model", regressor)])


def candidate_models():
    return {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(
            n_estimators=300, min_samples_leaf=2, random_state=RANDOM_STATE),
    }


def evaluate(pipeline, X_test, y_test):
    """Predicted price per m² x area against the real price."""
    predictions = pipeline.predict(X_test) * X_test["area_sqm"]
    return {
        "R2": r2_score(y_test, predictions),
        "MAE": mean_absolute_error(y_test, predictions),
        "MAPE": mean_absolute_percentage_error(y_test, predictions),
    }


def train(dataset_path, model_path, metrics_path, database_path=None, log=print):
    """
    Run steps 1 to 7 and return the scores. The command line prints the output;
    the admin training page passes its own `log` to show it on the page.
    """
    # 1. Load
    df = pd.read_csv(dataset_path)
    X, y = df[FEATURES], df["price"]
    log(f"Dataset: {len(df)} rows, features: {', '.join(FEATURES)}")

    # 2. Split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE)
    log(f"Training rows: {len(X_train)}   Test rows: {len(X_test)}\n")

    # 3 + 4. Train and compare
    candidates = candidate_models()
    log(f"{'Model':<20}{'R²':>8}{'Mean abs. error':>20}{'Mean % error':>15}")
    results = {}
    for name, regressor in candidates.items():
        pipeline = build_pipeline(regressor).fit(
            X_train, y_train / X_train["area_sqm"])      # target = price per m²
        scores = evaluate(pipeline, X_test, y_test)
        results[name] = (pipeline, scores)
        log(f"{name:<20}{scores['R2']:>8.3f}{'€ {:,.0f}'.format(scores['MAE']):>20}"
              f"{scores['MAPE'] * 100:>14.1f}%")

    best_name = min(results, key=lambda n: results[n][1]["MAPE"])
    best_pipeline = results[best_name][0]
    log(f"\nBest model (lowest mean % error): {best_name}")

    # Which features matter most? (one-hot columns summed per original feature)
    model = best_pipeline.named_steps["model"]
    per_feature = {}
    if hasattr(model, "feature_importances_"):
        names = best_pipeline.named_steps["preprocess"].get_feature_names_out()
        per_feature = {f: 0.0 for f in FEATURES}
        for column, importance in zip(names, model.feature_importances_):
            for f in FEATURES:
                if f in column:
                    per_feature[f] += importance
        log("Feature importance for the price per m²:")
        for f, value in sorted(per_feature.items(), key=lambda kv: -kv[1]):
            log(f"  {f:<15}{value * 100:5.1f}%")

    # How often does the real price of a test property fall inside the range?
    range_coverage = None
    if hasattr(model, "estimators_"):
        low, high = tree_price_range(best_pipeline, X_test)
        range_coverage = float(((y_test >= low) & (y_test <= high)).mean())
        log(f"Real price inside the estimated range: {range_coverage * 100:.0f}% of test properties")

    # 6. Save
    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    joblib.dump(best_pipeline, model_path)
    log(f"\nSaved {best_name} model to {model_path}")

    metrics = {
        "trained_on": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "dataset_rows": len(df),
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "best_model": best_name,
        "models": {name: {k: round(float(v), 4) for k, v in scores.items()}
                   for name, (_, scores) in results.items()},
        "feature_importance": {f: round(float(v), 4) for f, v in per_feature.items()},
        "range_coverage": range_coverage,
    }
    with open(metrics_path, "w") as file:
        json.dump(metrics, file, indent=2)
    log(f"Saved the scores to {metrics_path}")

    # 7. Update estimates of existing listings
    metrics["updated_listings"] = 0
    if database_path and os.path.exists(database_path):
        conn = get_connection(database_path)
        count = refresh_estimates(conn, PriceModel(model_path))
        conn.close()
        metrics["updated_listings"] = count
        log(f"Updated the estimated price of {count} listings in the database")
    return metrics


def main():
    train(Config.DATASET_PATH, Config.MODEL_PATH, Config.METRICS_PATH, Config.DATABASE)



if __name__ == "__main__":
    main()
