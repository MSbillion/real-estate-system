"""
Market statistics and the training dataset.

    GET  /statistics/               charts: what the model learned, model scores   (public)
    GET  /statistics/price-map      3D map of the price per m² by district          (public)
    GET  /statistics/dataset        browse the 500 training properties             (public)
    GET  /statistics/dataset.csv    download the dataset file                       (public)
    GET, POST  /statistics/train    retrain the price model from the website        (admin only)
"""
import os

from flask import Blueprint, abort, current_app, render_template, request, send_file

from .. import db
from ..constants import DISTRICT_COORDINATES, DISTRICTS, PROPERTY_TYPES
from ..market_stats import (DATASET_SORTS, browse_dataset, district_map_data,
                            load_metrics, price_levels)
from .auth import admin_required
from .properties import map_point

bp = Blueprint("statistics", __name__)


@bp.route("/")
def statistics():
    dataset = current_app.config["DATASET_PATH"]
    return render_template(
        "statistics/statistics.html",
        districts=price_levels(dataset, "district"),
        types=price_levels(dataset, "property_type"),
        metrics=load_metrics(current_app.config["METRICS_PATH"]),
    )


@bp.route("/price-map")
def price_map():
    """Districts as 3D columns, the height is the average price per m²."""
    districts = district_map_data(current_app.config["DATASET_PATH"], DISTRICT_COORDINATES)
    listings = [map_point(p) for p in db.search_properties({})]
    return render_template("statistics/price_map.html",
                           districts=districts, listings=listings)


@bp.route("/dataset")
def dataset():
    district = request.args.get("district", "")
    ptype = request.args.get("type", "")
    sort = request.args.get("sort", "")
    filters = {
        "district": district if district in DISTRICTS else "",
        "type": ptype if ptype in PROPERTY_TYPES else "",
        "sort": sort if sort in DATASET_SORTS else "",
    }
    page = request.args.get("page", "1")
    result = browse_dataset(current_app.config["DATASET_PATH"],
                            filters["district"], filters["type"], filters["sort"],
                            page=int(page) if page.isdigit() else 1)
    return render_template("statistics/dataset.html", data=result, filters=filters,
                           sorts=DATASET_SORTS, districts=DISTRICTS,
                           property_types=PROPERTY_TYPES)


@bp.route("/dataset.csv")
def download_dataset():
    path = current_app.config["DATASET_PATH"]
    if not os.path.exists(path):
        abort(404)
    return send_file(path, mimetype="text/csv", as_attachment=True,
                     download_name="munich_properties_dataset.csv")


@bp.route("/train", methods=["GET", "POST"])
@admin_required
def train():
    """
    GET shows the scores of the current model; POST runs the same training
    as `python ml/train_model.py` and shows its output. The website uses the
    new model at once: PriceModel reloads the file when it changes.
    """
    config = current_app.config
    log_lines = None
    if request.method == "POST":
        # Imported only when a training run is requested
        from ml.train_model import train as train_model
        log_lines = []
        train_model(config["DATASET_PATH"], config["MODEL_PATH"], config["METRICS_PATH"],
                    config["DATABASE"], log=log_lines.append)
    return render_template("statistics/train.html", log_lines=log_lines,
                           metrics=load_metrics(config["METRICS_PATH"]))
