"""
Train the property price-estimation model (report, FR-12).

    python ml/train_model.py

Steps:
  1. Load the dataset (ml/data/properties.csv).
  2. Split it: 80% for training, 20% kept aside for testing. The test rows
     are never seen during training, so the scores show how well the model
     works on NEW properties.
  3. Pre-process: district and property_type are text, which a model cannot
     use directly. One-hot encoding turns each value into its own 0/1 column
     (e.g. district_Schwabing = 1). Numeric columns are used as they are.
  4. Target: the models learn the PRICE PER m², not the total price.
     Price is roughly "area x price per m²", and the price per m² depends
     on district, type and age - the way agents themselves think about
     prices. The final price is the predicted price per m² x area.
     (Tested: this cut the Random Forest's mean error from 13% to 8%.)
  5. Train two models and compare them on the test set (in euros):
       - Linear Regression    - simple baseline
       - Random Forest        - many decision trees whose answers are
                                averaged; it handles non-linear effects
                                such as the "Altbau premium" well
  6. The model with the lowest mean percentage error is saved to
     ml/models/model.pkl with joblib, and the scores of both models are
     saved to ml/models/metrics.json for the statistics page.
  7. If the application database exists, update the estimated price of
     every listing with the new model.
"""
import json
import os
import sys
from datetime import date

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
                             NUMERIC_FEATURES, PriceModel)

RANDOM_STATE = 42   # fixed seed -> the same results every run


def build_pipeline(regressor):
    """Pre-processing + model in one object, so it is saved and used as one."""
    preprocess = ColumnTransformer([
        # handle_unknown="ignore": an unseen district does not crash prediction
        ("categories", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ("numbers", "passthrough", NUMERIC_FEATURES),
    ])
    return Pipeline([("preprocess", preprocess), ("model", regressor)])


def evaluate(pipeline, X_test, y_test):
    """Scores in euros: predicted price per m² x area vs. the real price."""
    predictions = pipeline.predict(X_test) * X_test["area_sqm"]
    return {
        "R2": r2_score(y_test, predictions),
        "MAE": mean_absolute_error(y_test, predictions),
        "MAPE": mean_absolute_percentage_error(y_test, predictions),
    }


def main():
    # 1. Load
    df = pd.read_csv(Config.DATASET_PATH)
    X, y = df[FEATURES], df["price"]
    print(f"Dataset: {len(df)} rows, features: {', '.join(FEATURES)}")

    # 2. Split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE)
    print(f"Training rows: {len(X_train)}   Test rows: {len(X_test)}\n")

    # 3 + 4. Train and compare
    candidates = {
        "Linear Regression": LinearRegression(),
        "Random Forest": RandomForestRegressor(
            n_estimators=300, min_samples_leaf=2, random_state=RANDOM_STATE),
    }
    print(f"{'Model':<20}{'R²':>8}{'Mean abs. error':>20}{'Mean % error':>15}")
    results = {}
    for name, regressor in candidates.items():
        pipeline = build_pipeline(regressor).fit(
            X_train, y_train / X_train["area_sqm"])      # target = price per m²
        scores = evaluate(pipeline, X_test, y_test)
        results[name] = (pipeline, scores)
        print(f"{name:<20}{scores['R2']:>8.3f}{'€ {:,.0f}'.format(scores['MAE']):>20}"
              f"{scores['MAPE'] * 100:>14.1f}%")

    best_name = min(results, key=lambda n: results[n][1]["MAPE"])
    best_pipeline = results[best_name][0]
    print(f"\nBest model (lowest mean % error): {best_name}")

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
        print("Feature importance for the price per m²:")
        for f, value in sorted(per_feature.items(), key=lambda kv: -kv[1]):
            print(f"  {f:<15}{value * 100:5.1f}%")

    # 6. Save
    os.makedirs(os.path.dirname(Config.MODEL_PATH), exist_ok=True)
    joblib.dump(best_pipeline, Config.MODEL_PATH)
    print(f"\nSaved {best_name} model to {Config.MODEL_PATH}")

    # The scores of this run, so the website can show them (statistics page)
    metrics = {
        "trained_on": date.today().isoformat(),
        "dataset_rows": len(df),
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "best_model": best_name,
        "models": {name: {k: round(float(v), 4) for k, v in scores.items()}
                   for name, (_, scores) in results.items()},
        "feature_importance": {f: round(float(v), 4) for f, v in per_feature.items()},
    }
    with open(Config.METRICS_PATH, "w") as file:
        json.dump(metrics, file, indent=2)
    print(f"Saved the scores to {Config.METRICS_PATH}")

    # 7. Update estimates of existing listings
    if os.path.exists(Config.DATABASE):
        conn = get_connection(Config.DATABASE)
        count = refresh_estimates(conn, PriceModel(Config.MODEL_PATH))
        conn.close()
        print(f"Updated the estimated price of {count} listings in the database")


if __name__ == "__main__":
    main()
