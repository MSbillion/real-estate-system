"""
Data-access layer.

ALL SQL in the web application lives in this module. Routes never write SQL
themselves; they call the functions below (get_property, search_properties,
insert_enquiry, ...). This keeps the routes thin and puts every database
operation in one place (report, section 1.6).

Every query uses "?" placeholders: the values are sent to SQLite separately
from the SQL text, which prevents SQL injection.
"""
import sqlite3

from flask import current_app, g


# =====================================================================
# Connections
# =====================================================================
def get_connection(db_path):
    """Open a connection to the SQLite database file."""
    conn = sqlite3.connect(db_path)
    # Return rows that behave like dictionaries: row["city"] instead of row[3]
    conn.row_factory = sqlite3.Row
    # SQLite does NOT enforce foreign keys unless we switch them on
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path, schema_path):
    """Create (or re-create) all tables by running the schema.sql file."""
    conn = get_connection(db_path)
    with open(schema_path, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def get_db():
    """Return the connection for the current request, opening it if needed."""
    if "db" not in g:
        g.db = get_connection(current_app.config["DATABASE"])
    return g.db


def close_db(exception=None):
    """Close the request's connection (called automatically by Flask)."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    """Register close_db so Flask runs it at the end of every request."""
    app.teardown_appcontext(close_db)


# =====================================================================
# Users
# =====================================================================
def get_user_by_id(user_id):
    return get_db().execute(
        "SELECT id, username, email, role FROM users WHERE id = ?", (user_id,)
    ).fetchone()


def get_user_by_username(username):
    return get_db().execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()


# =====================================================================
# Properties
# =====================================================================
# Columns written by the add/edit form (same order used in the SQL below)
PROPERTY_FIELDS = ["title", "description", "city", "district", "address",
                   "property_type", "area_sqm", "rooms", "year_built",
                   "price", "estimated_price", "status"]

# Allowed sort orders. The user only chooses a KEY; the SQL text comes from
# this fixed dictionary, so nothing the user types ends up inside ORDER BY.
SORT_OPTIONS = {
    "newest":     ("Newest first",        "created_at DESC, id DESC"),
    "price_asc":  ("Price: low to high",  "price ASC"),
    "price_desc": ("Price: high to low",  "price DESC"),
    "area_desc":  ("Area: largest first", "area_sqm DESC"),
}


def search_properties(filters):
    """
    Return the listings matching the search filters.

    `filters` is the cleaned search form (see routes/properties.py). Each
    filter that is filled in adds one condition to the WHERE clause; the
    values go into the separate `params` list, never into the SQL text.
    """
    conditions, params = [], []

    if filters.get("city"):
        conditions.append("city = ? COLLATE NOCASE")   # case-insensitive match
        params.append(filters["city"])
    if filters.get("district"):
        conditions.append("district = ?")
        params.append(filters["district"])
    if filters.get("type"):
        conditions.append("property_type = ?")
        params.append(filters["type"])
    if filters.get("status"):
        conditions.append("status = ?")
        params.append(filters["status"])
    if filters.get("min_price") is not None:
        conditions.append("price >= ?")
        params.append(filters["min_price"])
    if filters.get("max_price") is not None:
        conditions.append("price <= ?")
        params.append(filters["max_price"])
    if filters.get("min_rooms") is not None:
        conditions.append("rooms >= ?")
        params.append(filters["min_rooms"])

    sql = "SELECT * FROM properties"
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY " + SORT_OPTIONS.get(filters.get("sort"), SORT_OPTIONS["newest"])[1]
    return get_db().execute(sql, params).fetchall()


def list_cities():
    """Cities that actually have listings (for the search dropdown)."""
    return [row["city"] for row in
            get_db().execute("SELECT DISTINCT city FROM properties ORDER BY city")]


def get_property(property_id):
    """One listing plus the creator's username, or None."""
    return get_db().execute(
        """SELECT p.*, u.username AS created_by_name
           FROM properties p
           LEFT JOIN users u ON u.id = p.created_by
           WHERE p.id = ?""",
        (property_id,),
    ).fetchone()


def list_properties_for_user(user):
    """Listings shown on the management page: admin sees all, agent sees own."""
    sql = """SELECT p.*, u.username AS created_by_name,
                    (SELECT COUNT(*) FROM enquiries e WHERE e.property_id = p.id)
                        AS enquiry_count
             FROM properties p
             LEFT JOIN users u ON u.id = p.created_by"""
    params = []
    if user["role"] != "admin":
        sql += " WHERE p.created_by = ?"
        params.append(user["id"])
    sql += " ORDER BY p.created_at DESC, p.id DESC"
    return get_db().execute(sql, params).fetchall()


def get_stats():
    """Numbers shown on the home page."""
    return get_db().execute(
        """SELECT COUNT(*)                                             AS total,
                  COALESCE(SUM(status = 'for_sale'), 0)                AS for_sale,
                  COALESCE(SUM(status = 'sold'), 0)                    AS sold,
                  COUNT(DISTINCT district)                             AS districts
           FROM properties"""
    ).fetchone()


def insert_property(data, user_id):
    """Create a listing and return its new id."""
    db = get_db()
    cursor = db.execute(
        f"""INSERT INTO properties ({", ".join(PROPERTY_FIELDS)}, created_by)
            VALUES ({", ".join("?" * len(PROPERTY_FIELDS))}, ?)""",
        [data[f] for f in PROPERTY_FIELDS] + [user_id],
    )
    db.commit()
    return cursor.lastrowid


def update_property(property_id, data):
    db = get_db()
    db.execute(
        f"""UPDATE properties
            SET {", ".join(f + " = ?" for f in PROPERTY_FIELDS)},
                updated_at = datetime('now')
            WHERE id = ?""",
        [data[f] for f in PROPERTY_FIELDS] + [property_id],
    )
    db.commit()


def delete_property(property_id):
    db = get_db()
    db.execute("DELETE FROM properties WHERE id = ?", (property_id,))
    db.commit()


def refresh_estimates(conn, price_model):
    """
    Re-calculate estimated_price for every listing with the current model.

    Takes an explicit connection because it is also called from the command
    line (ml/train_model.py, scripts/init_db.py), outside a web request.
    Returns the number of listings updated.
    """
    rows = conn.execute(
        "SELECT id, district, area_sqm, rooms, property_type, year_built FROM properties"
    ).fetchall()
    for row in rows:
        conn.execute("UPDATE properties SET estimated_price = ? WHERE id = ?",
                     (price_model.predict_for(row), row["id"]))
    conn.commit()
    return len(rows)


# =====================================================================
# Enquiries
# =====================================================================
def insert_enquiry(property_id, data):
    db = get_db()
    db.execute(
        """INSERT INTO enquiries (property_id, name, email, phone, message)
           VALUES (?, ?, ?, ?, ?)""",
        (property_id, data["name"], data["email"], data["phone"], data["message"]),
    )
    db.commit()


def list_enquiries_for_user(user):
    """Admin sees all enquiries; an agent sees enquiries about own listings."""
    sql = """SELECT e.*, p.title AS property_title, p.district AS property_district
             FROM enquiries e
             JOIN properties p ON p.id = e.property_id"""
    params = []
    if user["role"] != "admin":
        sql += " WHERE p.created_by = ?"
        params.append(user["id"])
    sql += " ORDER BY e.created_at DESC, e.id DESC"
    return get_db().execute(sql, params).fetchall()
