"""
Central configuration for the application.

Keeping all settings in one place means the rest of the code never
hard-codes paths or secrets.
"""
import os

# Absolute path of the project root folder (the folder containing this file)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Used by Flask to sign session cookies. In production, set it as an
    # environment variable instead of using the development default.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

    # SQLite database file. It lives in /instance, which is not committed to git.
    DATABASE = os.path.join(BASE_DIR, "instance", "real_estate.db")

    # SQL file that defines the tables
    SCHEMA_FILE = os.path.join(BASE_DIR, "app", "schema.sql")

    # Password hashing algorithm. PBKDF2-SHA256 works on every Python build
    # (macOS's built-in Python lacks scrypt, Werkzeug's default).
    PASSWORD_HASH_METHOD = "pbkdf2:sha256"

    # Machine-learning files
    DATASET_PATH = os.path.join(BASE_DIR, "ml", "data", "properties.csv")
    MODEL_PATH = os.path.join(BASE_DIR, "ml", "models", "model.pkl")
    # Scores of the last training run, shown on the statistics page
    METRICS_PATH = os.path.join(BASE_DIR, "ml", "models", "metrics.json")
