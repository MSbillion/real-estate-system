"""
Loads the model trained by ml/train_model.py and makes predictions (FR-4,
FR-11). Every price estimate in the application goes through this module.
"""
import os

import joblib
import numpy as np
import pandas as pd
from flask import current_app

from .constants import PRICE_MARGIN_PERCENT

# Shared with ml/train_model.py, so training and prediction use the same columns
FEATURES = ["district", "area_sqm", "rooms", "property_type", "year_built"]
CATEGORICAL_FEATURES = ["district", "property_type"]
NUMERIC_FEATURES = ["area_sqm", "rooms", "year_built"]

FEATURE_NAMES = {"district": "District", "area_sqm": "Size", "rooms": "Rooms",
                 "property_type": "Type", "year_built": "Year built"}


class PriceModel:
    def __init__(self, model_path):
        self.model_path = model_path
        self._pipeline = None
        self._loaded_mtime = None

    def _get_pipeline(self):
        """
        Loads the model on first use and again whenever the file changes, so a
        retrained model is used without restarting the server. None if no
        model has been trained yet.
        """
        if not os.path.exists(self.model_path):
            return None
        mtime = os.path.getmtime(self.model_path)
        if self._pipeline is None or mtime != self._loaded_mtime:
            self._pipeline = joblib.load(self.model_path)
            self._loaded_mtime = mtime
        return self._pipeline

    @property
    def is_available(self):
        return self._get_pipeline() is not None

    def predict(self, district, area_sqm, rooms, property_type, year_built):
        """Price in euros rounded to 1,000, or None without a trained model."""
        pipeline = self._get_pipeline()
        if pipeline is None:
            return None
        X = _input_row(district, area_sqm, rooms, property_type, year_built)
        # The model predicts the price per m²
        price_per_sqm = float(pipeline.predict(X)[0])
        return round(price_per_sqm * float(area_sqm), -3)

    def predict_range(self, district, area_sqm, rooms, property_type, year_built):
        """(low, high) in euros, or None if the model is not a Random Forest."""
        pipeline = self._get_pipeline()
        if pipeline is None or not hasattr(pipeline.named_steps["model"], "estimators_"):
            return None
        X = _input_row(district, area_sqm, rooms, property_type, year_built)
        low, high = tree_price_range(pipeline, X)
        return round(float(low[0]), -3), round(float(high[0]), -3)

    def explain(self, district, area_sqm, rooms, property_type, year_built):
        """
        "Why this price?": the estimate split into a starting value and what
        each of the five inputs added or took away, in euros. None if the
        model is not a Random Forest.
        """
        pipeline = self._get_pipeline()
        if pipeline is None or not hasattr(pipeline.named_steps["model"], "estimators_"):
            return None
        X = _input_row(district, area_sqm, rooms, property_type, year_built)
        start, parts = tree_contributions(pipeline, X)
        area = float(area_sqm)
        values = {"district": district, "area_sqm": f"{area:g} m²", "rooms": rooms,
                  "property_type": property_type, "year_built": year_built}
        steps = [{"feature": f, "label": FEATURE_NAMES[f], "value": str(values[f]),
                  "amount": round(float(parts[f]) * area, -2)}
                 for f in sorted(FEATURES, key=lambda f: -abs(parts[f]))]
        return {"start": round(float(start) * area, -2),
                "start_per_sqm": round(float(start)),
                "steps": steps}

    def predict_for(self, record):
        """Predict from a listing row or form data."""
        return self.predict(**{f: record[f] for f in FEATURES})

    def predict_range_for(self, record):
        return self.predict_range(**{f: record[f] for f in FEATURES})

    def explain_for(self, record):
        return self.explain(**{f: record[f] for f in FEATURES})


def _input_row(district, area_sqm, rooms, property_type, year_built):
    return pd.DataFrame([{
        "district": district,
        "area_sqm": float(area_sqm),
        "rooms": int(rooms),
        "property_type": property_type,
        "year_built": int(year_built),
    }], columns=FEATURES)


# The range covers the middle 80% of the individual trees' estimates
RANGE_PERCENTILES = (10, 90)


def tree_price_range(pipeline, X):
    """
    Each of the Random Forest's trees makes its own estimate. The spread of
    those estimates shows how sure the model is: when the trees agree the
    range is narrow. Returns two arrays (low, high) of prices for the rows of X.
    """
    encoded = pipeline.named_steps["preprocess"].transform(X)
    per_tree = np.array([tree.predict(encoded)
                         for tree in pipeline.named_steps["model"].estimators_])
    low, high = np.percentile(per_tree, RANGE_PERCENTILES, axis=0)
    area = X["area_sqm"].to_numpy(dtype=float)
    return low * area, high * area


def tree_contributions(pipeline, X):
    """
    Explains the forest's price per m² for the first row of X.

    Every tree starts at the average price per m² of its training rows (the
    root node). Each split the property goes through on its way to a leaf
    moves that value up or down, and the move is credited to the input the
    split looked at. The leaf value is the tree's estimate, so per tree:
    start + all moves = estimate. Averaged over all trees, the same holds for
    the forest. Returns (start, {feature: contribution}) in euros per m².
    """
    preprocess = pipeline.named_steps["preprocess"]
    forest = pipeline.named_steps["model"]
    row = preprocess.transform(X)
    if hasattr(row, "toarray"):
        row = row.toarray()
    # The trees compare in float32, so the row must too, or a value right on
    # a threshold could take the other branch than predict() does
    row = np.asarray(row, dtype=np.float32)[0]

    # Encoded column -> original input, e.g. "categories__district_Pasing" -> district
    owner = []
    for name in preprocess.get_feature_names_out():
        column = name.split("__", 1)[1]
        owner.append(next(f for f in FEATURES if column.startswith(f)))

    start = 0.0
    parts = dict.fromkeys(FEATURES, 0.0)
    for estimator in forest.estimators_:
        tree = estimator.tree_
        node = 0
        start += tree.value[0][0][0]
        while tree.children_left[node] != -1:          # -1 marks a leaf
            column = tree.feature[node]
            if row[column] <= tree.threshold[node]:
                child = tree.children_left[node]
            else:
                child = tree.children_right[node]
            change = tree.value[child][0][0] - tree.value[node][0][0]
            parts[owner[column]] += change
            node = child

    count = len(forest.estimators_)
    return start / count, {f: value / count for f, value in parts.items()}


def waterfall(explanation):
    """
    Bar positions for the "why this price?" chart, in percent of its width.
    Each bar runs from the running total before a step to the total after it.
    The axis starts a little below the smallest total and not at zero, because
    otherwise the starting value would fill the chart and the steps would be
    too thin to see. static/js/what_if.js draws the same chart in the browser.
    """
    totals = [explanation["start"]]
    for step in explanation["steps"]:
        totals.append(totals[-1] + step["amount"])
    low, high = min(totals) * 0.85, max(totals) * 1.02
    scale = lambda value: (value - low) / (high - low) * 100

    rows = [{"label": "Starting point", "value": "average per m² × size",
             "amount": explanation["start"], "kind": "start",
             "left": 0, "width": scale(totals[0])}]
    for step, before, after in zip(explanation["steps"], totals, totals[1:]):
        rows.append({"label": step["label"], "value": step["value"],
                     "amount": step["amount"],
                     "kind": "up" if step["amount"] >= 0 else "down",
                     "left": scale(min(before, after)),
                     "width": max(abs(scale(after) - scale(before)), 0.4)})
    rows.append({"label": "Estimate", "value": "", "amount": totals[-1],
                 "kind": "total", "left": 0, "width": scale(totals[-1])})
    return rows


def get_price_model():
    return current_app.extensions["price_model"]


def compare_price(price, estimate):
    """
    FR-11: returns ("high" | "low" | "fair", difference in percent), or None
    without an estimate. Used by the listing labels and the map colours.
    """
    if not estimate:
        return None
    diff = (price - estimate) / estimate * 100
    if diff > PRICE_MARGIN_PERCENT:
        return "high", diff
    if diff < -PRICE_MARGIN_PERCENT:
        return "low", diff
    return "fair", diff
