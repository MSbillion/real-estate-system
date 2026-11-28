"""
AI price estimation (report, FR-4).

    GET, POST  /estimate/       form with property features -> predicted price
    GET        /estimate/api    the same prediction as JSON; used by the
                                live estimate on the add/edit listing form
"""
from flask import Blueprint, jsonify, render_template, request

from ..constants import DISTRICTS, PROPERTY_TYPES
from ..price_model import get_price_model
from ..validation import validate_features

bp = Blueprint("estimate", __name__)


@bp.route("/", methods=["GET", "POST"])
def estimate():
    model = get_price_model()
    values, errors, result = {}, {}, None

    if request.method == "POST":
        values = request.form                    # show back what the user typed
        data, errors = validate_features(request.form)
        if not errors:
            price = model.predict(**data)
            if price is not None:
                result = {"price": price, "per_sqm": price / data["area_sqm"]}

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
