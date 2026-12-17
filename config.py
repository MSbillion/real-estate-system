"""Application settings."""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Signs the session cookie. Set it as an environment variable in production.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    DATABASE = os.path.join(BASE_DIR, "instance", "real_estate.db")

    SCHEMA_FILE = os.path.join(BASE_DIR, "app", "schema.sql")

    # PBKDF2 instead of Werkzeug's default scrypt, which macOS's built-in
    # Python does not support.
    PASSWORD_HASH_METHOD = "pbkdf2:sha256"

    DATASET_PATH = os.path.join(BASE_DIR, "ml", "data", "properties.csv")
    MODEL_PATH = os.path.join(BASE_DIR, "ml", "models", "model.pkl")
    METRICS_PATH = os.path.join(BASE_DIR, "ml", "models", "metrics.json")
