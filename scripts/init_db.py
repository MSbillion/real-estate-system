"""
Create the database and fill it with Munich demo data.

Run from the project root:
    python scripts/init_db.py

WARNING: this deletes all existing data and starts fresh.
If a trained model exists (ml/models/model.pkl), every demo listing also
gets its AI estimated price.
"""
import os
import sys

# Allow "import config" / "import app.db" when running this file directly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from werkzeug.security import generate_password_hash  # noqa: E402  (installed with Flask)

from config import Config                                          # noqa: E402
from app.db import get_connection, init_db, refresh_estimates      # noqa: E402
from app.price_model import PriceModel                             # noqa: E402


# Demo accounts (development only - change before any real use)
DEMO_USERS = [
    # (username, email, password, role)
    ("admin", "admin@example.com", "admin123", "admin"),
    ("agent", "agent@example.com", "agent123", "agent"),
]

# Demo listings: (title, description, district, address, type, area_sqm,
#                 rooms, year_built, price, status, created_by user id)
DEMO_PROPERTIES = [
    ("Bright Altbau apartment near the university", "High ceilings, renovated 2021, balcony to the courtyard.",
     "Maxvorstadt", "Amalienstraße 40", "apartment", 85, 3, 1905, 940000, "for_sale", 1),
    ("Family house with garden", "Quiet street, garage, 400 m² plot, close to S-Bahn.",
     "Trudering", "Wasserburger Landstraße 210", "house", 165, 6, 1998, 1390000, "for_sale", 1),
    ("Compact studio for students", "Fully furnished, 5 minutes to U-Bahn Giselastraße.",
     "Schwabing", "Leopoldstraße 88", "studio", 30, 1, 2012, 390000, "reserved", 2),
    ("Penthouse with Alps view", "Roof terrace of 60 m², lift directly into the flat.",
     "Bogenhausen", "Prinzregentenstraße 120", "penthouse", 160, 5, 2018, 2290000, "for_sale", 1),
    ("Renovated two-room flat", "New kitchen and bathroom, low service charges.",
     "Sendling", "Plinganserstraße 25", "apartment", 58, 2, 1972, 455000, "for_sale", 2),
    ("Spacious family apartment", "Four bedrooms, two bathrooms, near the Isar.",
     "Giesing", "Tegernseer Landstraße 70", "apartment", 105, 4, 1960, 790000, "sold", 2),
    ("New-build apartment with terrace", "Energy class A+, underfloor heating, underground parking.",
     "Pasing", "Landsberger Straße 480", "apartment", 74, 3, 2023, 640000, "for_sale", 1),
    ("Old town apartment by Marienplatz", "Rare offer in the historic centre.",
     "Altstadt", "Sendlinger Straße 12", "apartment", 68, 2, 1955, 955000, "for_sale", 1),
    ("Townhouse close to the park", "Three floors, small garden, quiet residential area.",
     "Moosach", "Dachauer Straße 300", "house", 135, 5, 1985, 815000, "for_sale", 2),
    ("Haidhausen classic with balcony", "Popular French Quarter, close to Ostbahnhof.",
     "Haidhausen", "Weißenburger Straße 9", "apartment", 72, 3, 1910, 745000, "for_sale", 2),
]

# Demo enquiries: (property id, name, email, phone, message)
DEMO_ENQUIRIES = [
    (1, "Anna Weber", "anna.weber@example.com", "+49 151 1234567",
     "Hello, is a viewing possible next week? We are a couple without pets."),
    (3, "Lukas Schmidt", "lukas.schmidt@example.com", None,
     "Is the studio still available? I start my studies in April."),
    (4, "Sofia Rossi", "sofia.rossi@example.com", "+49 160 7654321",
     "Could you send me the energy certificate and the floor plan?"),
]


def seed(conn):
    """Insert demo users, properties and enquiries."""
    for username, email, password, role in DEMO_USERS:
        conn.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, email, generate_password_hash(password, method=Config.PASSWORD_HASH_METHOD), role),
        )

    # "?" placeholders = parameterized query, which prevents SQL injection.
    for p in DEMO_PROPERTIES:
        conn.execute(
            """INSERT INTO properties
               (title, description, district, address, property_type, area_sqm,
                rooms, year_built, price, status, created_by)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            p,
        )

    for e in DEMO_ENQUIRIES:
        conn.execute(
            "INSERT INTO enquiries (property_id, name, email, phone, message) VALUES (?, ?, ?, ?, ?)",
            e,
        )
    conn.commit()


def create_demo_database(db_path, model_path):
    """Create tables, add demo data and (if a model exists) AI estimates."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    init_db(db_path, Config.SCHEMA_FILE)
    conn = get_connection(db_path)
    seed(conn)
    model = PriceModel(model_path)
    estimated = refresh_estimates(conn, model) if model.is_available else 0
    conn.close()
    return estimated


if __name__ == "__main__":
    estimated = create_demo_database(Config.DATABASE, Config.MODEL_PATH)
    print(f"Database created at {Config.DATABASE}")
    print(f"  users: {len(DEMO_USERS)}   properties: {len(DEMO_PROPERTIES)}   "
          f"enquiries: {len(DEMO_ENQUIRIES)}")
    if estimated:
        print(f"  AI estimates added to {estimated} listings")
    else:
        print("  No trained model found - run ml/train_model.py to add AI estimates")
