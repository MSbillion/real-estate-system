"""
Create the database with Munich demo data: python scripts/init_db.py

This deletes all existing data. If a trained model exists, every demo listing
also gets its estimated price.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from werkzeug.security import generate_password_hash  # noqa: E402

from config import Config                                          # noqa: E402
from app.db import get_connection, init_db, refresh_estimates      # noqa: E402
from app.price_model import PriceModel                             # noqa: E402


# Demo accounts for development only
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
    # More listings, so that every district of the dataset has some
    ("Altbau flat near Rotkreuzplatz", "Parquet floors, stucco ceilings, U1 a few steps away.",
     "Neuhausen", "Nymphenburger Straße 140", "apartment", 92, 3, 1928, 815000, "for_sale", 1),
    ("Bright flat with loggia in Neuperlach", "Lift, cellar and parking space, shopping centre nearby.",
     "Perlach", "Fritz-Erler-Straße 22", "apartment", 78, 3, 1975, 580000, "for_sale", 2),
    ("Schwabing Altbau with bay window", "Quiet courtyard side, renovated bathroom, close to the Englischer Garten.",
     "Schwabing", "Hohenzollernstraße 55", "apartment", 96, 3, 1908, 1205000, "for_sale", 1),
    ("Family flat near Herkomerplatz", "Two balconies, garage space, schools within walking distance.",
     "Bogenhausen", "Ismaninger Straße 95", "apartment", 110, 4, 1965, 1115000, "for_sale", 2),
    ("Lehel penthouse with roof garden", "Large roof garden, lift, two parking spaces, five minutes to the Isar.",
     "Altstadt", "Thierschstraße 18", "penthouse", 125, 4, 2016, 1900000, "for_sale", 1),
    ("Modern studio in Obergiesing", "Fitted kitchen, south balcony, U2 Silberhornstraße around the corner.",
     "Giesing", "Martin-Luther-Straße 40", "studio", 34, 1, 2019, 320000, "for_sale", 2),
    ("Semi-detached house in Pasing", "Garden, carport and a converted attic, close to Pasing station.",
     "Pasing", "Bodenseestraße 115", "house", 148, 5, 2005, 1085000, "for_sale", 1),
    ("Two-room flat near Harras", "Sunny living room, cellar, good connections by U6 and S-Bahn.",
     "Sendling", "Lindwurmstraße 160", "apartment", 66, 2, 1958, 585000, "sold", 2),
    ("New flat in Moosach", "Energy class A, underfloor heating, underground parking.",
     "Moosach", "Feldmochinger Straße 50", "apartment", 81, 3, 2021, 920000, "for_sale", 1),
    ("Cosy two-room flat near the Gasteig", "Wooden floors, quiet bedroom to the courtyard.",
     "Haidhausen", "Rosenheimer Straße 70", "apartment", 54, 2, 1925, 545000, "reserved", 2),
    ("Garden flat in Trudering", "Private garden of 80 m², terrace, parking space.",
     "Trudering", "Truderinger Straße 250", "apartment", 88, 3, 1995, 690000, "for_sale", 1),
    ("Studio near the Pinakotheken", "Ideal for students, furnished on request.",
     "Maxvorstadt", "Augustenstraße 70", "studio", 28, 1, 1962, 375000, "for_sale", 2),
    ("Penthouse facing Nymphenburg", "Roof terrace with a view over the palace park, lift into the flat.",
     "Neuhausen", "Leonrodstraße 30", "penthouse", 140, 5, 2012, 1850000, "for_sale", 1),
    ("Detached house in Waldperlach", "Large plot, double garage, quiet street near the forest.",
     "Perlach", "Putzbrunner Straße 180", "house", 170, 6, 1988, 1285000, "for_sale", 2),
    ("Light flat near Münchner Freiheit", "Balcony, lift, short walk to the U3 and U6.",
     "Schwabing", "Belgradstraße 20", "apartment", 62, 2, 1999, 695000, "sold", 1),
    ("Villa in Herzogpark", "Listed 1930s villa with a mature garden, close to the Isar.",
     "Bogenhausen", "Möhlstraße 8", "house", 220, 7, 1932, 2145000, "for_sale", 1),
    ("Flat with Isar view", "Balcony towards the river, lift, underground parking.",
     "Giesing", "Candidstraße 12", "apartment", 75, 3, 2008, 660000, "for_sale", 2),
    ("Four-room flat for families", "Two bathrooms, balcony, playground in the courtyard.",
     "Sendling", "Implerstraße 33", "apartment", 98, 4, 1990, 830000, "for_sale", 1),
    ("Small flat in the old town", "Bright, quiet and only a few minutes from Marienplatz.",
     "Altstadt", "Hackenstraße 5", "apartment", 45, 2, 1950, 485000, "for_sale", 2),
    ("Affordable studio in Moosach", "Low service charges, close to the Olympia shopping centre.",
     "Moosach", "Pelkovenstraße 60", "studio", 32, 1, 1980, 280000, "for_sale", 1),
]

# Demo enquiries: (property id, name, email, phone, message, status)
DEMO_ENQUIRIES = [
    (1, "Anna Weber", "anna.weber@example.com", "+49 151 1234567",
     "Hello, is a viewing possible next week? We are a couple without pets.", "answered"),
    (3, "Lukas Schmidt", "lukas.schmidt@example.com", None,
     "Is the studio still available? I start my studies in April.", "new"),
    (4, "Sofia Rossi", "sofia.rossi@example.com", "+49 160 7654321",
     "Could you send me the energy certificate and the floor plan?", "new"),
]


def seed(conn):
    """Insert demo users, properties and enquiries."""
    for username, email, password, role in DEMO_USERS:
        conn.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, email, generate_password_hash(password, method=Config.PASSWORD_HASH_METHOD), role),
        )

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
            "INSERT INTO enquiries (property_id, name, email, phone, message, status)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            e,
        )
    conn.commit()


def create_demo_database(db_path, model_path):
    """Create the tables, add the demo data and, if a model exists, the estimates."""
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
