"""Market statistics page: what the price model learned and how well it works."""
from flask import Blueprint, current_app, render_template

from ..market_stats import load_metrics, price_levels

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
