"""
Authentication: login, logout, and the login_required decorator.

How it works:
  1. The user submits username + password on /auth/login.
  2. We look the user up and compare the password with the stored hash.
  3. If correct, we store the user's id in Flask's `session`
     (a cookie signed with SECRET_KEY, so the browser cannot forge it).
  4. Before every request, load_logged_in_user() reads that id and puts the
     user row in `g.user`, so every route and template knows who is logged in.
"""
import functools

from flask import (Blueprint, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

from .. import db

bp = Blueprint("auth", __name__)


@bp.before_app_request
def load_logged_in_user():
    """Runs before EVERY request in the app: sets g.user (or None)."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = db.get_user_by_id(user_id)


def login_required(view):
    """Decorator: redirect to the login page if nobody is logged in."""
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please log in to continue.")
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped_view


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.get_user_by_username(username)

        # Same message for "unknown user" and "wrong password", so an attacker
        # cannot find out which usernames exist.
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid username or password.")
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome, {user['username']}!")
            # Only follow local "next" paths (prevents open-redirect attacks)
            next_url = request.args.get("next", "")
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("properties.manage")   # agent's management page
            return redirect(next_url)

    return render_template("auth/login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("main.index"))
