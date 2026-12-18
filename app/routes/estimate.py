"""
Price estimation (FR-4).

    GET, POST  /estimate/       form with property features -> predicted price
    GET        /estimate/api    the same prediction as JSON; used by the
                                live estimate on the add/edit listing form
"""
from flask import Blueprint, current_app, jsonify, render_template, request

from ..constants import DISTRICTS, PROPERTY_TYPES
from ..market_stats import load_metrics
from ..price_model import get_price_model
from ..validation import validate_features

bp = Blueprint("estimate", __name__)


@bp.route("/", methods=["GET", "POST"])
def estimate():
    model = get_price_model()
    values, errors, result = {}, {}, None

    if request.method == "POST":
        values = request.form
        data, errors = validate_features(request.form)
        if not errors:
            price = model.predict(**data)
            if price is not None:
                metrics = load_metrics(current_app.config["METRICS_PATH"]) or {}
                result = {"price": price, "per_sqm": price / data["area_sqm"],
                          "range": model.predict_range(**data),
                          "range_coverage": metrics.get("range_coverage")}

    return render_template("estimate/estimate.html",
                           values=values, errors=errors, result=result,
                           model_ready=model.is_available,
                           districts=DISTRICTS, property_types=PROPERTY_TYPES)


@bp.route("/api")
def estimate_api():
    """Example: /estimate/api?district=Schwabing&area_sqm=80&rooms=3
                              &property_type=apartment&year_built=2000"""
    data, errors = validate_features(request.args)
    if errors:
        return jsonify({"errors": errors}), 400
    price = get_price_model().predict(**data)
    if price is None:
        return jsonify({"errors": {"model": "The model has not been trained yet."}}), 503
    return jsonify({"estimated_price": price})
