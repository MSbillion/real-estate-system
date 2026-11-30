"""
Numbers for the market statistics page.

Two sources:
  * the training dataset (ml/data/properties.csv): average price per m²
    per district and per property type, i.e. what the model learned from;
  * ml/models/metrics.json, written by ml/train_model.py: the scores of the
    last training run and how much each feature matters.
"""
import json
import os

import pandas as pd

# Readable names for the model's input columns
FEATURE_LABELS = {
    "district": "District",
    "year_built": "Year built",
    "property_type": "Property type",
    "area_sqm": "Area (m²)",
    "rooms": "Rooms",
}


def price_levels(dataset_path, column):
    """
    Average price per m² for each value of `column` (e.g. each district),
    most expensive first. Returns [] if the dataset file is missing.
    """
    if not os.path.exists(dataset_path):
        return []
    df = pd.read_csv(dataset_path)
    df["price_sqm"] = df["price"] / df["area_sqm"]
    grouped = (df.groupby(column)["price_sqm"]
                 .agg(["mean", "count"])
                 .sort_values("mean", ascending=False))
    return [{"name": name, "price_sqm": row["mean"], "count": int(row["count"])}
            for name, row in grouped.iterrows()]


def load_metrics(metrics_path):
    """
    Scores of the last training run, or None if the model has not been
    trained yet. Feature importance is turned into a sorted list of
    (label, share) pairs for the bar chart.
    """
    if not os.path.exists(metrics_path):
        return None
    with open(metrics_path) as file:
        metrics = json.load(file)
    importance = metrics.get("feature_importance", {})
    metrics["importance"] = sorted(
        ((FEATURE_LABELS.get(f, f), share) for f, share in importance.items()),
        key=lambda pair: -pair[1])
    return metrics
