"""
Client enquiries (FR-5, FR-10).

    POST  /enquiries/property/<id>   visitor sends the contact form on a listing  (public)
    GET   /enquiries/                agent views received enquiries              (login required)
    POST  /enquiries/<id>/status     mark an enquiry as new or answered          (owner or admin)

An admin sees all enquiries; an agent sees the enquiries about their own
listings.
"""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .. import db
from ..validation import validate_enquiry_form
from .auth import login_required
from .properties import get_property_or_404, render_detail

bp = Blueprint("enquiries", __name__)


@bp.route("/property/<int:property_id>", methods=["POST"])
def create(property_id):
    prop = get_property_or_404(property_id)
    data, errors = validate_enquiry_form(request.form)
    if errors:
        return render_detail(prop, request.form, errors, status=400)

    db.insert_enquiry(property_id, data)
    flash("Thank you! Your enquiry was sent. The agent will contact you soon.")
    return redirect(url_for("properties.detail", property_id=property_id))


@bp.route("/")
@login_required
def list_enquiries():
    return render_template("enquiries/list.html",
                           enquiries=db.list_enquiries_for_user(g.user))


@bp.route("/<int:enquiry_id>/status", methods=["POST"])
@login_required
def set_status(enquiry_id):
    enquiry = db.get_enquiry(enquiry_id)
    if enquiry is None:
        abort(404)
    # Same rule as for listings: the admin or the listing's agent
    if g.user["role"] != "admin" and enquiry["property_owner"] != g.user["id"]:
        abort(403)
    status = request.form.get("status")
    if status not in ("new", "answered"):
        abort(400)
    db.set_enquiry_status(enquiry_id, status)
    flash(f"Enquiry from {enquiry['name']} marked as {status}.")
    return redirect(url_for("enquiries.list_enquiries"))


@bp.app_context_processor
def inject_new_enquiry_count():
    """Count of new enquiries for the menu badge."""
    if g.get("user") is None:
        return {}
    return {"new_enquiries": db.count_new_enquiries(g.user)}
