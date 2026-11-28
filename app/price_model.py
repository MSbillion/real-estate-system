"""
PriceModel: the bridge between the web application and the trained model.

The model itself is trained offline by ml/train_model.py and saved to
ml/models/model.pkl. This class loads that file ONCE and then answers
predict() calls. It is used in four places (report, FR-4 and FR-11):
the estimation page, the listing detail page, the listing cards and the
add/edit form - so the prediction logic exists only here.
"""
import os

import joblib
import pandas as pd
from flask import current_app

# The model's input columns. ml/train_model.py imports this list too, so the
# training data and the prediction input always have the same columns.
FEATURES = ["district", "area_sqm", "rooms", "property_type", "year_built"]
CATEGORICAL_FEATURES = ["district", "property_type"]
NUMERIC_FEATURES = ["area_sqm", "rooms", "year_built"]


class PriceModel:
    def __init__(self, model_path):
        self.model_path = model_path
        self._pipeline = None        # the loaded scikit-learn pipeline
        self._loaded_mtime = None    # file timestamp when it was loaded

    def _get_pipeline(self):
        """
        Load the model file the first time it is needed.
        If the file is re-trained later (newer timestamp), load the new
        version automatically, so the server never needs a restart.
        Returns None if no model has been trained yet.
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
        """
        Estimate the price of one property.
        Returns the price in euros rounded to the nearest 1,000,
        or None if no model has been trained yet.
        """
        pipeline = self._get_pipeline()
        if pipeline is None:
            return None
        # One-row table with the same columns the model was trained on
        X = pd.DataFrame([{
            "district": district,
            "area_sqm": float(area_sqm),
            "rooms": int(rooms),
            "property_type": property_type,
            "year_built": int(year_built),
        }], columns=FEATURES)
        # The model predicts the price per m² (see ml/train_model.py)
        price_per_sqm = float(pipeline.predict(X)[0])
        return round(price_per_sqm * float(area_sqm), -3)

    def predict_for(self, record):
        """Convenience: predict from a dict or database row of a listing."""
        return self.predict(**{f: record[f] for f in FEATURES})


def get_price_model():
    """The single PriceModel instance created in create_app()."""
    return current_app.extensions["price_model"]
