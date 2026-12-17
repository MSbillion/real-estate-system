"""
Generate the Munich property dataset used to train the price model.

    python ml/generate_dataset.py      ->  ml/data/properties.csv  (500 rows)

IMPORTANT (state this in the report): the dataset is SYNTHETIC. Individual
sale prices in Germany are not public, so the rows are generated, but the
price levels come from published market data:

  1. Each district has a typical price per square metre (DISTRICT_PRICE_SQM).
     SOURCE: average purchase price per m² of apartments in each Munich
     Stadtbezirk, data by Sprengnetter, published by David & Jacques
     Immobilien, "Immobilienpreise in München", updated 3 December 2026,
     https://davidundjacques.de/immobilienpreise/bayern/muenchen/
  2. The property type changes the price per m² (TYPE_FACTOR).
     SOURCE (houses): same page, houses 8,335 €/m² vs apartments
     9,381 €/m², so a house costs about 11% less per m² (factor 0.89).
     Studio and penthouse factors are my own assumptions.
  Assumptions 3 to 5 are my own and are not taken from a source:
  3. The age of the building matters (age_factor): new buildings cost more,
     1950-1980s buildings less, and pre-1920 "Altbau" has a small premium.
  4. More rooms for the same area adds a little value.
  5. Random noise of about +/-8% represents everything the features do not
     capture (condition, floor, view, negotiation...).

A fixed random seed makes the dataset identical every time it is generated,
so the training results can be reproduced.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import Config                          # noqa: E402
from app.constants import DISTRICTS, PROPERTY_TYPES  # noqa: E402

N_ROWS = 500
SEED = 42

# Average apartment price per m² in euros per Stadtbezirk (source 1).
# The official Stadtbezirk each short district name stands for is noted.
DISTRICT_PRICE_SQM = {
    "Altstadt": 11643,      # Altstadt-Lehel
    "Maxvorstadt": 12255,   # Maxvorstadt
    "Schwabing": 11208,     # Schwabing-West
    "Bogenhausen": 10925,   # Bogenhausen
    "Haidhausen": 10129,    # Au-Haidhausen
    "Neuhausen": 10079,     # Neuhausen-Nymphenburg
    "Sendling": 9745,       # Sendling
    "Giesing": 8828,        # Obergiesing
    "Pasing": 8396,         # Pasing-Obermenzing
    "Moosach": 9998,        # Moosach
    "Trudering": 8684,      # Trudering-Riem
    "Perlach": 8450,        # Ramersdorf-Perlach
}

# Price-per-m² multiplier by property type (house: source 2; others: assumption)
TYPE_FACTOR = {"apartment": 1.00, "studio": 1.06, "penthouse": 1.30, "house": 0.89}

# How common each type is, and its typical living-area range in m²
TYPE_SHARE = {"apartment": 0.60, "studio": 0.12, "penthouse": 0.08, "house": 0.20}
TYPE_AREA = {"apartment": (40, 130), "studio": (20, 40),
             "penthouse": (90, 220), "house": (110, 260)}


def age_factor(year):
    """Assumption 3: effect of the construction year on the price."""
    if year >= 2015:
        return 1.12      # new build
    if year >= 1990:
        return 1.00
    if year >= 1950:
        return 0.90      # post-war buildings, often need renovation
    if year >= 1920:
        return 0.95
    return 1.05          # Altbau (old building) premium


def generate(n_rows=N_ROWS, seed=SEED):
    assert set(DISTRICT_PRICE_SQM) == set(DISTRICTS)
    assert set(TYPE_FACTOR) == set(PROPERTY_TYPES)
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n_rows):
        district = rng.choice(DISTRICTS)
        ptype = rng.choice(list(TYPE_SHARE), p=list(TYPE_SHARE.values()))
        low, high = TYPE_AREA[ptype]
        area = round(float(rng.uniform(low, high)))

        if ptype == "studio":
            rooms = 1
        else:
            # roughly one room per 25-35 m², at least 2
            rooms = int(np.clip(round(area / rng.uniform(25, 35)), 2, 8))

        year = int(rng.choice([rng.integers(1890, 1920), rng.integers(1920, 1990),
                               rng.integers(1990, 2015), rng.integers(2015, 2026)],
                              p=[0.15, 0.40, 0.25, 0.20]))

        price_sqm = DISTRICT_PRICE_SQM[district] * TYPE_FACTOR[ptype] * age_factor(year)
        rooms_bonus = 1 + 0.02 * (rooms - area / 30)        # assumption 4
        noise = rng.normal(1.0, 0.08)                         # assumption 5
        price = area * price_sqm * rooms_bonus * noise

        rows.append({
            "district": district,
            "area_sqm": area,
            "rooms": rooms,
            "property_type": ptype,
            "year_built": year,
            "price": int(round(price, -3)),
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = generate()
    os.makedirs(os.path.dirname(Config.DATASET_PATH), exist_ok=True)
    df.to_csv(Config.DATASET_PATH, index=False)
    print(f"Saved {len(df)} rows to {Config.DATASET_PATH}\n")
    print(df.head().to_string(index=False))
    print("\nMedian price per district:")
    print(df.groupby("district")["price"].median().sort_values(ascending=False)
          .map("€ {:,.0f}".format).to_string())
