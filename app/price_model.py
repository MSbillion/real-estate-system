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

    def predict_for(self, record):
        """Predict from a listing row or form data."""
        return self.predict(**{f: record[f] for f in FEATURES})

    def predict_range_for(self, record):
        return self.predict_range(**{f: record[f] for f in FEATURES})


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
