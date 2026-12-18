"""Home page."""
from flask import Blueprint, current_app, render_template

from .. import db
from ..constants import DISTRICTS, PROPERTY_TYPES
from ..market_stats import load_metrics

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    metrics = load_metrics(current_app.config["METRICS_PATH"])
    accuracy = None
    if metrics:
        best = metrics["models"][metrics["best_model"]]
        accuracy = round(best["MAPE"] * 100, 1)
    return render_template(
        "index.html",
        stats=db.get_stats(),
        latest=db.latest_listings(),
        deals=db.best_deals(),
        district_rows=db.district_summary(),
        districts=DISTRICTS,
        property_types=PROPERTY_TYPES,
        accuracy=accuracy,
    )
