"""
Property listings: search/filter, details, and management (CRUD).

Route map:

    GET        /properties/               search page with listing cards     (public)
    GET        /properties/<id>           details + enquiry form             (public)
    GET        /properties/manage         agent's listings table             (login required)
    GET, POST  /properties/new            add a listing                      (login required)
    GET, POST  /properties/<id>/edit      edit a listing                     (owner or admin)
    POST       /properties/<id>/delete    delete a listing                   (owner or admin)

Permission rule: an ADMIN can change any listing; an AGENT can change only
the listings they created.

The routes stay thin: SQL lives in db.py, form checks in validation.py and
the price prediction in price_model.py.
"""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from .. import db
from ..constants import DEFAULT_CITY, DISTRICTS, PROPERTY_TYPES, STATUSES
from ..price_model import get_price_model
from ..validation import validate_property_form
from .auth import login_required

bp = Blueprint("properties", __name__)


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def get_property_or_404(property_id):
    """Fetch one property, or stop with a 404 'not found' page."""
    prop = db.get_property(property_id)
    if prop is None:
        abort(404)
    return prop


def can_modify(prop):
    """True if the logged-in user may edit/delete this listing."""
    return g.user is not None and (
        g.user["role"] == "admin" or prop["created_by"] == g.user["id"]
    )


def require_modify_permission(prop):
    """Stop with 403 Forbidden if the user may not change this listing."""
    if not can_modify(prop):
        abort(403)


def _parse(value, cast):
    try:
        return cast(value)
    except (TypeError, ValueError):
        return None


def read_search_filters(args):
    """
    Clean the search form (URL query string). Unknown or invalid values are
    simply ignored, so a strange URL can never cause an error.
    """
    filters = {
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
    """Render the details page. Also used by routes/enquiries.py to show the
    enquiry form again with error messages."""
    return render_template(
        "properties/detail.html", prop=prop, can_modify=can_modify(prop),
        enquiry_values=enquiry_values or {}, enquiry_errors=enquiry_errors or {},
    ), status


def render_form(title, values, errors, prop=None):
    return render_template(
        "properties/form.html", title=title, values=values, errors=errors,
        prop=prop, districts=DISTRICTS, property_types=PROPERTY_TYPES,
        statuses=STATUSES, model_ready=get_price_model().is_available,
    )


# ---------------------------------------------------------------------
# Public pages: search and details
# ---------------------------------------------------------------------
@bp.route("/")
def list_properties():
    filters = read_search_filters(request.args)
    return render_template(
        "properties/list.html",
        properties=db.search_properties(filters), filters=filters,
        cities=db.list_cities(), districts=DISTRICTS,
        property_types=PROPERTY_TYPES, statuses=STATUSES,
        sort_options=db.SORT_OPTIONS,
    )


@bp.route("/<int:property_id>")
def detail(property_id):
    return render_detail(get_property_or_404(property_id))


# ---------------------------------------------------------------------
# Management (agent)
# ---------------------------------------------------------------------
@bp.route("/manage")
@login_required
def manage():
    return render_template("properties/manage.html",
                           properties=db.list_properties_for_user(g.user))


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    values, errors = {"city": DEFAULT_CITY}, {}       # GET: empty form
    if request.method == "POST":
        values = request.form                         # on error, show back what was typed
        data, errors = validate_property_form(request.form)
        if not errors:
            # Store the model's estimate next to the asking price (FR-11)
            data["estimated_price"] = get_price_model().predict_for(data)
            new_id = db.insert_property(data, g.user["id"])
            flash("Property added.")
            # Post/Redirect/Get: redirect after a successful POST so that
            # refreshing the page does not submit the form twice.
            return redirect(url_for("properties.detail", property_id=new_id))
    return render_form("Add property", values, errors)


@bp.route("/<int:property_id>/edit", methods=["GET", "POST"])
@login_required
def edit(property_id):
    prop = get_property_or_404(property_id)
    require_modify_permission(prop)

    values, errors = dict(prop), {}                   # GET: current values
    if request.method == "POST":
        values = request.form
        data, errors = validate_property_form(request.form)
        if not errors:
            data["estimated_price"] = get_price_model().predict_for(data)
            db.update_property(property_id, data)
            flash("Property updated.")
            return redirect(url_for("properties.detail", property_id=property_id))
    return render_form("Edit property", values, errors, prop)


@bp.route("/<int:property_id>/delete", methods=["POST"])  # POST only: a link click can't delete
@login_required
def delete(property_id):
    prop = get_property_or_404(property_id)
    require_modify_permission(prop)
    db.delete_property(property_id)
    flash(f"Deleted \"{prop['title']}\".")
    return redirect(url_for("properties.manage"))
