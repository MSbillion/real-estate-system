"""
Property listings: search, details, map and management.

    GET        /properties/               search page with listing cards     (public)
    GET        /properties/map            the same search shown on a map     (public)
    GET        /properties/<id>           details + enquiry form             (public)
    GET        /properties/manage         agent's listings table             (login required)
    GET, POST  /properties/new            add a listing                      (login required)
    GET, POST  /properties/<id>/edit      edit a listing                     (owner or admin)
    POST       /properties/<id>/delete    delete a listing                   (owner or admin)

An admin can change any listing; an agent only the listings they created.
"""
import math

from flask import (Blueprint, abort, current_app, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)

from .. import db
from ..comparables import comparables_for
from ..finance import BUYING_COSTS, DEFAULTS as FINANCE_DEFAULTS, payment_plan
from ..constants import (DEFAULT_CITY, DISTRICT_COORDINATES, DISTRICTS,
                         PROPERTY_TYPES, STATUSES, STATUS_LABELS)
from ..price_model import compare_price, get_price_model
from ..validation import validate_property_form
from .auth import login_required

bp = Blueprint("properties", __name__)


def get_property_or_404(property_id):
    prop = db.get_property(property_id)
    if prop is None:
        abort(404)
    return prop


def can_modify(prop):
    return g.user is not None and (
        g.user["role"] == "admin" or prop["created_by"] == g.user["id"]
    )


def require_modify_permission(prop):
    if not can_modify(prop):
        abort(403)


def _parse(value, cast):
    try:
        return cast(value)
    except (TypeError, ValueError):
        return None


def read_search_filters(args):
    """Invalid filter values are ignored, so a hand-edited URL never causes an error."""
    filters = {
        "q":         args.get("q", "").strip()[:100],
        "city":      args.get("city", "").strip(),
        "district":  args.get("district", ""),
        "type":      args.get("type", ""),
        "status":    args.get("status", ""),
        "min_price": _parse(args.get("min_price"), float),
        "max_price": _parse(args.get("max_price"), float),
        "min_rooms": _parse(args.get("min_rooms"), int),
        "sort":      args.get("sort", "newest"),
    }
    if filters["district"] not in DISTRICTS:
        filters["district"] = ""
    if filters["type"] not in PROPERTY_TYPES:
        filters["type"] = ""
    if filters["status"] not in STATUSES:
        filters["status"] = ""
    if filters["sort"] not in db.SORT_OPTIONS:
        filters["sort"] = "newest"
    return filters


def render_detail(prop, enquiry_values=None, enquiry_errors=None, status=200):
    """Also used by the enquiry route to show the form again with errors."""
    return render_template(
        "properties/detail.html", prop=prop, can_modify=can_modify(prop),
        price_range=get_price_model().predict_range_for(prop),
        explanation=get_price_model().explain_for(prop),
        comparables=comparables_for(current_app.config["DATASET_PATH"], prop),
        plan=payment_plan(prop["price"]), finance_defaults=FINANCE_DEFAULTS,
        buying_costs=BUYING_COSTS,
        enquiry_values=enquiry_values or {}, enquiry_errors=enquiry_errors or {},
    ), status


def render_form(title, values, errors, prop=None):
    return render_template(
        "properties/form.html", title=title, values=values, errors=errors,
        prop=prop, districts=DISTRICTS, property_types=PROPERTY_TYPES,
        statuses=STATUSES, model_ready=get_price_model().is_available,
    )


PER_PAGE = 12
MAX_SAVED = 50


def saved_ids():
    """Listings the visitor saved; kept in the session cookie, so no account is needed."""
    return session.get("saved", [])


@bp.route("/<int:property_id>/save", methods=["POST"])
def toggle_saved(property_id):
    if db.get_property(property_id) is None:
        abort(404)
    saved = [i for i in saved_ids() if i != property_id]
    is_saved = len(saved) == len(saved_ids())         # it was not saved yet
    if is_saved:
        saved = ([property_id] + saved)[:MAX_SAVED]
    session["saved"] = saved
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(saved=is_saved, count=len(saved))
    # Back to the page the button was on; only a local path is accepted
    target = request.form.get("next", "")
    if not target.startswith("/") or target.startswith("//"):
        target = url_for("properties.detail", property_id=property_id)
    return redirect(target)


@bp.route("/saved")
def saved_list():
    by_id = {p["id"]: p for p in db.get_properties_by_ids(saved_ids())}
    properties = [by_id[i] for i in saved_ids() if i in by_id]   # most recently saved first
    return render_template("properties/saved.html", properties=properties)


def active_filter_chips(filters):
    """One removable label per filter in use: (text, link to the same search without it)."""
    names = {"q": "“{}”", "city": "{}", "district": "{}", "type": "{}",
             "status": "{}", "min_rooms": "{}+ rooms",
             "min_price": "from € {:,.0f}", "max_price": "up to € {:,.0f}"}
    chips = []
    for key, text in names.items():
        value = filters.get(key)
        if value in ("", None):
            continue
        if key == "type":
            value = value.capitalize()
        if key == "status":
            value = STATUS_LABELS[value]
        rest = {k: v for k, v in request.args.items() if k not in (key, "page")}
        chips.append((text.format(value), url_for("properties.list_properties", **rest)))
    return chips


@bp.route("/")
def list_properties():
    filters = read_search_filters(request.args)
    results = db.search_properties(filters)
    pages = max(1, -(-len(results) // PER_PAGE))       # round up
    page = min(max(_parse(request.args.get("page"), int) or 1, 1), pages)
    shown = results[(page - 1) * PER_PAGE: page * PER_PAGE]
    page_args = {k: v for k, v in request.args.items() if k != "page"}
    return render_template(
        "properties/list.html",
        properties=shown, total=len(results), page=page, pages=pages, page_args=page_args,
        chips=active_filter_chips(filters), filters=filters,
        cities=db.list_cities(), districts=DISTRICTS,
        property_types=PROPERTY_TYPES, statuses=STATUSES,
        sort_options=db.SORT_OPTIONS,
    )


def map_point(prop):
    """
    Addresses are not geocoded, so a listing is placed at its district centre,
    shifted by an id-based offset so listings in one district do not overlap.
    """
    lat, lng = DISTRICT_COORDINATES.get(prop["district"], DISTRICT_COORDINATES["Altstadt"])
    angle = prop["id"] * 2.4
    comparison = compare_price(prop["price"], prop["estimated_price"])
    return {
        "id": prop["id"],
        "title": prop["title"],
        "district": prop["district"],
        "lat": lat + 0.004 * math.cos(angle),
        "lng": lng + 0.006 * math.sin(angle),
        "price": prop["price"],
        "estimate": prop["estimated_price"],
        "status": STATUS_LABELS[prop["status"]],
        "position": comparison[0] if comparison else None,
        "diff": round(comparison[1]) if comparison else None,
        "url": url_for("properties.detail", property_id=prop["id"]),
    }


@bp.route("/map")
def map_view():
    filters = read_search_filters(request.args)
    properties = db.search_properties(filters)
    return render_template("properties/map.html", points=[map_point(p) for p in properties],
                           filters=filters, query=request.query_string.decode())


@bp.route("/<int:property_id>")
def detail(property_id):
    return render_detail(get_property_or_404(property_id))


@bp.route("/manage")
@login_required
def manage():
    return render_template("properties/manage.html",
                           properties=db.list_properties_for_user(g.user))


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    values, errors = {"city": DEFAULT_CITY}, {}
    if request.method == "POST":
        values = request.form
        data, errors = validate_property_form(request.form)
        if not errors:
            # FR-11: store the estimate next to the asking price
            data["estimated_price"] = get_price_model().predict_for(data)
            new_id = db.insert_property(data, g.user["id"])
            flash("Property added.")
            # Post/Redirect/Get, so a page refresh does not submit twice
            return redirect(url_for("properties.detail", property_id=new_id))
    return render_form("Add property", values, errors)


@bp.route("/<int:property_id>/edit", methods=["GET", "POST"])
@login_required
def edit(property_id):
    prop = get_property_or_404(property_id)
    require_modify_permission(prop)

    values, errors = dict(prop), {}
    if request.method == "POST":
        values = request.form
        data, errors = validate_property_form(request.form)
        if not errors:
            data["estimated_price"] = get_price_model().predict_for(data)
            db.update_property(property_id, data)
            flash("Property updated.")
            return redirect(url_for("properties.detail", property_id=property_id))
    return render_form("Edit property", values, errors, prop)


# POST only, so following a link can never delete a listing
@bp.route("/<int:property_id>/delete", methods=["POST"])
@login_required
def delete(property_id):
    prop = get_property_or_404(property_id)
    require_modify_permission(prop)
    db.delete_property(property_id)
    flash(f"Deleted \"{prop['title']}\".")
    return redirect(url_for("properties.manage"))
