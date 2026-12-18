"""Flask application factory. A factory lets the tests create the app with a
separate test database."""
from flask import Flask, render_template, session

from config import Config


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    from . import db
    db.init_app(app)

    # One shared instance; the model file is loaded on first use
    from .price_model import PriceModel
    app.extensions["price_model"] = PriceModel(app.config["MODEL_PATH"])

    from .routes.main import bp as main_bp
    from .routes.auth import bp as auth_bp
    from .routes.properties import bp as properties_bp
    from .routes.enquiries import bp as enquiries_bp
    from .routes.estimate import bp as estimate_bp
    from .routes.statistics import bp as statistics_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(properties_bp, url_prefix="/properties")
    app.register_blueprint(enquiries_bp, url_prefix="/enquiries")
    app.register_blueprint(estimate_bp, url_prefix="/estimate")
    app.register_blueprint(statistics_bp, url_prefix="/statistics")

    register_error_pages(app)
    register_template_helpers(app)
    return app


def register_error_pages(app):
    """Errors are shown inside the normal layout (NFR-7)."""
    messages = {
        403: ("Not allowed", "You do not have permission to do this."),
        404: ("Not found", "The page or listing you are looking for does not exist."),
        405: ("Not allowed", "This action is not available this way."),
    }

    def handler(error):
        title, text = messages[error.code]
        return render_template("error.html", title=title, text=text), error.code

    for code in messages:
        app.register_error_handler(code, handler)


def register_template_helpers(app):
    from .constants import STATUS_LABELS

    @app.template_filter("num")
    def num(value):
        """85.0 -> '85', 85.5 -> '85.5', None -> ''"""
        if value is None or value == "":
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    @app.template_filter("euro")
    def euro(value):
        """320000 -> '€ 320,000'; None -> '-'"""
        return "-" if value is None else f"€ {value:,.0f}"

    # A global rather than a context variable, so imported macros can use it
    from .price_model import compare_price, waterfall
    app.jinja_env.globals["compare_price"] = compare_price
    app.jinja_env.globals["waterfall"] = waterfall

    @app.context_processor
    def inject_labels():
        return {"status_labels": STATUS_LABELS, "saved_ids": session.get("saved", [])}
