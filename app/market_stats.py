"""
Data for the statistics pages: price levels and rows of the training dataset,
and the scores of the last training run (metrics.json).
"""
import json
import os

import pandas as pd

FEATURE_LABELS = {
    "district": "District",
    "year_built": "Year built",
    "property_type": "Property type",
    "area_sqm": "Area (m²)",
    "rooms": "Rooms",
}


def price_levels(dataset_path, column):
    """Average price per m² per value of `column`, most expensive first."""
    if not os.path.exists(dataset_path):
        return []
    df = pd.read_csv(dataset_path)
    df["price_sqm"] = df["price"] / df["area_sqm"]
    grouped = (df.groupby(column)["price_sqm"]
                 .agg(["mean", "count"])
                 .sort_values("mean", ascending=False))
    return [{"name": name, "price_sqm": row["mean"], "count": int(row["count"])}
            for name, row in grouped.iterrows()]


def district_map_data(dataset_path, coordinates):
    """
    One entry per district for the 3D price map: where it is, its average
    price per m² and a few more figures for the pop-up. Sorted from the most
    expensive district, so "rank" is the position in that order.
    """
    if not os.path.exists(dataset_path):
        return []
    df = pd.read_csv(dataset_path)
    df["price_sqm"] = df["price"] / df["area_sqm"]
    grouped = df.groupby("district").agg(
        price_sqm=("price_sqm", "mean"),
        cheapest_sqm=("price_sqm", "min"),
        dearest_sqm=("price_sqm", "max"),
        median_price=("price", "median"),
        median_area=("area_sqm", "median"),
        count=("price", "size"),
    ).sort_values("price_sqm", ascending=False)

    districts = []
    for rank, (name, row) in enumerate(grouped.iterrows(), start=1):
        if name not in coordinates:
            continue
        lat, lng = coordinates[name]
        districts.append({
            "name": name, "lat": lat, "lng": lng, "rank": rank,
            "price_sqm": round(row["price_sqm"]),
            "cheapest_sqm": round(row["cheapest_sqm"]),
            "dearest_sqm": round(row["dearest_sqm"]),
            "median_price": round(row["median_price"], -3),
            "median_area": round(row["median_area"]),
            "count": int(row["count"]),
        })
    return districts


def load_metrics(metrics_path):
    """Scores of the last training run, or None if no model has been trained."""
    if not os.path.exists(metrics_path):
        return None
    with open(metrics_path) as file:
        metrics = json.load(file)
    importance = metrics.get("feature_importance", {})
    metrics["importance"] = sorted(
        ((FEATURE_LABELS.get(f, f), share) for f, share in importance.items()),
        key=lambda pair: -pair[1])
    return metrics


# Sort options of the dataset browser: key -> (label, column, ascending)
DATASET_SORTS = {
    "": ("File order", None, True),
    "price_desc": ("Price, highest first", "price", False),
    "price_asc": ("Price, lowest first", "price", True),
    "sqm_desc": ("Price per m², highest first", "price_sqm", False),
    "area_desc": ("Area, biggest first", "area_sqm", False),
    "year_asc": ("Year built, oldest first", "year_built", True),
}


def browse_dataset(dataset_path, district="", property_type="", sort="",
                   page=1, per_page=50):
    """
    One filtered, sorted page of the dataset. "row" keeps the original row
    number from the CSV file, so a row can be found again in the file.
    """
    if not os.path.exists(dataset_path):
        return None
    df = pd.read_csv(dataset_path)
    all_rows = len(df)
    df.insert(0, "row", range(1, all_rows + 1))
    df["price_sqm"] = df["price"] / df["area_sqm"]

    if district:
        df = df[df["district"] == district]
    if property_type:
        df = df[df["property_type"] == property_type]
    _, column, ascending = DATASET_SORTS.get(sort, DATASET_SORTS[""])
    if column:
        df = df.sort_values(column, ascending=ascending, kind="stable")

    total = len(df)
    pages = max(1, -(-total // per_page))
    page = min(max(1, page), pages)
    start = (page - 1) * per_page
    return {
        "rows": df.iloc[start:start + per_page].to_dict("records"),
        "all_rows": all_rows,
        "total": total,
        "page": page,
        "pages": pages,
        "first": start + 1 if total else 0,
        "last": min(start + per_page, total),
    }
