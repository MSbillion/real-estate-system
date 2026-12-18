"""
Similar properties ("comparables"). A valuer checks an estimate against sales
of similar properties; this module does the same with the training dataset.

The distance between two properties adds up how different they are:
another district counts 2, another property type 1, and the size, rooms and
age count by how far apart they are (40% more area, 2 rooms or 25 years
each count about 1). The five closest rows are the comparables, and their
average price per m² times the area is a second, simple estimate to set
next to the one from the model.
"""
import math
import os

import pandas as pd

DISTRICT_WEIGHT = 2.0
TYPE_WEIGHT = 1.0
AREA_SCALE = math.log(1.4)     # 40% bigger or smaller counts 1
ROOMS_SCALE = 2.0
YEAR_SCALE = 25.0

_cache = {"path": None, "mtime": None, "data": None}


def _load(dataset_path):
    """The dataset, read again only when the file has changed (e.g. retraining)."""
    mtime = os.path.getmtime(dataset_path)
    if _cache["path"] != dataset_path or _cache["mtime"] != mtime:
        df = pd.read_csv(dataset_path)
        df.insert(0, "row", range(1, len(df) + 1))
        df["price_sqm"] = df["price"] / df["area_sqm"]
        _cache.update(path=dataset_path, mtime=mtime, data=df)
    return _cache["data"]


def distances(df, district, area_sqm, rooms, property_type, year_built):
    """How different every row of the dataset is from the given property."""
    # Area as a ratio: 10 m² more matters more for a studio than for a house
    area_ratio = (df["area_sqm"] / float(area_sqm)).map(math.log).abs()
    return ((df["district"] != district) * DISTRICT_WEIGHT
            + (df["property_type"] != property_type) * TYPE_WEIGHT
            + area_ratio / AREA_SCALE
            + (df["rooms"] - int(rooms)).abs() / ROOMS_SCALE
            + (df["year_built"] - int(year_built)).abs() / YEAR_SCALE)


def find_comparables(dataset_path, district, area_sqm, rooms, property_type,
                     year_built, count=5):
    """
    The `count` most similar properties of the dataset, closest first, and
    the estimate they suggest. None if there is no dataset.
    """
    if not os.path.exists(dataset_path):
        return None
    df = _load(dataset_path)
    distance = distances(df, district, area_sqm, rooms, property_type, year_built)
    closest = df.assign(distance=distance).nsmallest(count, "distance")

    rows = []
    for _, row in closest.iterrows():
        rows.append({
            "row": int(row["row"]),
            "district": row["district"],
            "property_type": row["property_type"],
            "area_sqm": float(row["area_sqm"]),
            "rooms": int(row["rooms"]),
            "year_built": int(row["year_built"]),
            "price": float(row["price"]),
            "price_sqm": round(float(row["price_sqm"])),
            # 100% = the same property; every 1.0 of distance costs 25 points
            "similarity": max(0, round(100 - 25 * float(row["distance"]))),
        })
    average_sqm = closest["price_sqm"].mean()
    return {
        "rows": rows,
        "average_sqm": round(float(average_sqm)),
        "suggested_price": round(float(average_sqm) * float(area_sqm), -3),
    }


def comparables_for(dataset_path, record):
    return find_comparables(dataset_path, record["district"], record["area_sqm"],
                            record["rooms"], record["property_type"],
                            record["year_built"])
