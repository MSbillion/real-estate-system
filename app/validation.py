"""
Server-side validation of all forms (NFR-6). The browser checks can be
bypassed, so these are the ones that protect the data.

Each function returns (data, errors): the cleaned values, and a dict of
field name -> message that is empty when the input is valid.
"""
import re
from datetime import date

from .constants import DISTRICTS, PROPERTY_TYPES, STATUSES

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _number(form, field, cast, low, high, message, data, errors):
    try:
        value = cast(form.get(field, ""))
    except (TypeError, ValueError):
        value = None
    data[field] = value
    if value is None or not (low <= value <= high):
        errors[field] = message


def validate_features(form):
    """The five model inputs; used by the estimate page and the listing form."""
    data, errors = {}, {}
    this_year = date.today().year

    data["district"] = form.get("district", "")
    if data["district"] not in DISTRICTS:
        errors["district"] = "Choose a district."

    data["property_type"] = form.get("property_type", "")
    if data["property_type"] not in PROPERTY_TYPES:
        errors["property_type"] = "Choose a property type."

    _number(form, "area_sqm", float, 10, 1000,
            "Area must be between 10 and 1,000 m².", data, errors)
    _number(form, "rooms", int, 1, 20,
            "Rooms must be a whole number between 1 and 20.", data, errors)
    _number(form, "year_built", int, 1800, this_year,
            f"Year must be between 1800 and {this_year}.", data, errors)
    return data, errors


def validate_property_form(form):
    data, errors = validate_features(form)

    data["title"] = form.get("title", "").strip()
    data["description"] = form.get("description", "").strip() or None
    data["city"] = form.get("city", "").strip().title()
    data["address"] = form.get("address", "").strip() or None

    if not data["title"]:
        errors["title"] = "Title is required."
    elif len(data["title"]) > 120:
        errors["title"] = "Title must be at most 120 characters."
    if not data["city"]:
        errors["city"] = "City is required."

    data["status"] = form.get("status", "for_sale")
    if data["status"] not in STATUSES:
        errors["status"] = "Choose a valid status."

    _number(form, "price", float, 1000, 100_000_000,
            "Price must be a number between 1,000 and 100,000,000.", data, errors)
    return data, errors


def validate_enquiry_form(form):
    """Contact form on a listing (FR-5)."""
    data, errors = {}, {}
    data["name"] = form.get("name", "").strip()
    data["email"] = form.get("email", "").strip()
    data["phone"] = form.get("phone", "").strip() or None
    data["message"] = form.get("message", "").strip()

    if not data["name"]:
        errors["name"] = "Please enter your name."
    elif len(data["name"]) > 100:
        errors["name"] = "Name must be at most 100 characters."
    if not EMAIL_PATTERN.match(data["email"]):
        errors["email"] = "Please enter a valid e-mail address."
    if data["phone"] and not re.fullmatch(r"[0-9 +()/-]{5,25}", data["phone"]):
        errors["phone"] = "Phone may contain digits, spaces and + ( ) / - only."
    if not data["message"]:
        errors["message"] = "Please write a message."
    elif len(data["message"]) > 2000:
        errors["message"] = "Message must be at most 2,000 characters."
    return data, errors
