"""
Check the price model's method on real sales: python ml/evaluate_real_data.py

The website's dataset is generated, so this script runs the same pipeline
(same features, encoding, models, 80/20 split and scores as train_model.py)
on the Ames Housing dataset: 2,930 real house sales recorded by the city
assessor of Ames, Iowa, USA, 2006 to 2010.

Source: De Cock, D. (2011). Ames, Iowa: Alternative to the Boston Housing
Data as an End of Semester Regression Project. Journal of Statistics
Education, 19(3). http://jse.amstat.org/v19n3/decock/AmesHousing.txt

Nothing here is used by the website. Prices are in US dollars.
"""
import json
import os
import sys

import pandas as pd
from sklearn.model_selection import train_test_split

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from app.price_model import FEATURES                                   # noqa: E402
from ml.train_model import (RANDOM_STATE, build_pipeline,              # noqa: E402
                            candidate_models, evaluate)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
AMES_PATH = os.path.join(DATA_DIR, "AmesHousing.txt")
RESULTS_PATH = os.path.join(os.path.dirname(__file__), "models", "real_data_metrics.json")

SQFT_TO_SQM = 0.092903
BUILDING_TYPES = {"1Fam": "house", "TwnhsE": "townhouse", "Twnhs": "townhouse",
                  "Duplex": "duplex", "2fmCon": "two-family"}


def load_ames(path=AMES_PATH):
    """
    The Ames sales in the model's five columns. Only normal sales are kept
    (no foreclosures, family sales or unfinished new builds), and the five
    houses over 4,000 sq ft that the dataset's author recommends removing.
    """
    raw = pd.read_csv(path, sep="\t")
    raw = raw[(raw["Sale Condition"] == "Normal") & (raw["Gr Liv Area"] <= 4000)]
    return pd.DataFrame({
        "district": raw["Neighborhood"],
        "area_sqm": (raw["Gr Liv Area"] * SQFT_TO_SQM).round(1),
        "rooms": raw["TotRms AbvGrd"],
        "property_type": raw["Bldg Type"].map(BUILDING_TYPES),
        "year_built": raw["Year Built"],
        "price": raw["SalePrice"],
    }).reset_index(drop=True)


def district_average_scores(X_train, y_train, X_test, y_test):
    """
    Baseline without machine learning: the average price per m² of the
    district in the training rows x area. A model is only useful if it beats this.
    """
    per_sqm = (y_train / X_train["area_sqm"]).groupby(X_train["district"]).mean()
    overall = (y_train / X_train["area_sqm"]).mean()
    predictions = X_test["district"].map(per_sqm).fillna(overall) * X_test["area_sqm"]
    errors = (predictions - y_test).abs()
    return {
        "R2": 1 - ((predictions - y_test) ** 2).sum() / ((y_test - y_test.mean()) ** 2).sum(),
        "MAE": errors.mean(),
        "MAPE": (errors / y_test).mean(),
    }


def run(path=AMES_PATH, log=print):
    df = load_ames(path)
    X, y = df[FEATURES], df["price"]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_STATE)
    log(f"Ames real sales: {len(df)} rows ({len(X_train)} training, {len(X_test)} test)\n")

    results = {"District average (no ML)": district_average_scores(X_train, y_train, X_test, y_test)}
    for name, regressor in candidate_models().items():
        pipeline = build_pipeline(regressor).fit(X_train, y_train / X_train["area_sqm"])
        results[name] = evaluate(pipeline, X_test, y_test)

    log(f"{'Method':<26}{'R²':>8}{'Mean abs. error':>18}{'Mean % error':>15}")
    for name, s in results.items():
        log(f"{name:<26}{s['R2']:>8.3f}{'$ {:,.0f}'.format(s['MAE']):>18}{s['MAPE'] * 100:>14.1f}%")

    summary = {
        "dataset": "Ames Housing (De Cock, 2011), normal sales up to 4,000 sq ft",
        "rows": len(df), "train_rows": len(X_train), "test_rows": len(X_test),
        "currency": "USD",
        "results": {name: {k: round(float(v), 4) for k, v in s.items()}
                    for name, s in results.items()},
    }
    return summary


if __name__ == "__main__":
    summary = run()
    with open(RESULTS_PATH, "w") as file:
        json.dump(summary, file, indent=2)
    print(f"\nSaved the scores to {RESULTS_PATH}")
