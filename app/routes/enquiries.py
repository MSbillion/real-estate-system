"""
Client enquiries (report, FR-5 and FR-10).

    POST  /enquiries/property/<id>   visitor sends the contact form on a listing  (public)
    GET   /enquiries/                agent views received enquiries              (login required)

An admin sees all enquiries; an agent sees the enquiries about their own
listings.
"""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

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
        # Show the details page again, with the messages and the typed values
        return render_detail(prop, request.form, errors, status=400)

    db.insert_enquiry(property_id, data)
    flash("Thank you! Your enquiry was sent. The agent will contact you soon.")
    return redirect(url_for("properties.detail", property_id=property_id))


@bp.route("/")
@login_required
def list_enquiries():
    return render_template("enquiries/list.html",
                           enquiries=db.list_enquiries_for_user(g.user))
