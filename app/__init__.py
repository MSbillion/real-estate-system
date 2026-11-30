"""
Flask application factory.

create_app() builds and configures the Flask application. Using a factory
(instead of a global `app = Flask(...)`) is the pattern recommended by the
Flask documentation: it makes the app easy to test and to configure
differently (e.g. a separate test database).
"""
from flask import Flask, render_template

from config import Config


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Database: open a connection per request, close it when the request ends
    from . import db
    db.init_app(app)

    # The price model: ONE instance for the whole application. It loads the
    # trained model file the first time a prediction is needed.
    from .price_model import PriceModel
    app.extensions["price_model"] = PriceModel(app.config["MODEL_PATH"])

    # Blueprints: each one groups the routes of one feature (module)
    from .routes.main import bp as main_bp
    from .routes.auth import bp as auth_bp
    from .routes.properties import bp as properties_bp
    from .routes.enquiries import bp as enquiries_bp
    from .routes.estimate import bp as estimate_bp
    from .routes.statistics import bp as statistics_bp

    app.register_blueprint(main_bp)                                  # /
    app.register_blueprint(auth_bp, url_prefix="/auth")              # /auth/...
    app.register_blueprint(properties_bp, url_prefix="/properties")  # /properties/...
    app.register_blueprint(enquiries_bp, url_prefix="/enquiries")    # /enquiries/...
    app.register_blueprint(estimate_bp, url_prefix="/estimate")      # /estimate/...
    app.register_blueprint(statistics_bp, url_prefix="/statistics")  # /statistics/

    register_error_pages(app)
    register_template_helpers(app)
    return app


def register_error_pages(app):
    """Show a clear message inside the normal layout instead of a bare
    error page (report, NFR-7)."""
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
    """Small formatting helpers available in every template."""
    from .constants import STATUS_LABELS

    @app.template_filter("num")
    def num(value):
        """85.0 -> '85', 85.5 -> '85.5', None -> '' (for form fields)."""
        if value is None or value == "":
            return ""
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        return str(value)

    @app.template_filter("euro")
    def euro(value):
        """320000 -> '€ 320,000'; None -> '-'"""
        return "-" if value is None else f"€ {value:,.0f}"

    @app.context_processor
    def inject_labels():
        # Makes `status_labels` usable in all templates
        return {"status_labels": STATUS_LABELS}
