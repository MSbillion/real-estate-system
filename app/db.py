"""
Data-access layer: all SQL of the web application is in this module.

Every query uses "?" placeholders, so values are sent separately from the SQL
text and cannot cause SQL injection.
"""
import sqlite3

from flask import current_app, g


def get_connection(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    # SQLite only enforces foreign keys when this is switched on
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path, schema_path):
    conn = get_connection(db_path)
    with open(schema_path, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


def get_db():
    """One connection per request, opened on first use."""
    if "db" not in g:
        g.db = get_connection(current_app.config["DATABASE"])
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app):
    app.teardown_appcontext(close_db)


def get_user_by_id(user_id):
    return get_db().execute(
        "SELECT id, username, email, role FROM users WHERE id = ?", (user_id,)
    ).fetchone()


def get_user_by_username(username):
    return get_db().execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()


PROPERTY_FIELDS = ["title", "description", "city", "district", "address",
                   "property_type", "area_sqm", "rooms", "year_built",
                   "price", "estimated_price", "status"]

# The user only picks a key; the ORDER BY text comes from this fixed dictionary,
# because ORDER BY cannot use "?" placeholders.
SORT_OPTIONS = {
    "newest":     ("Newest first",        "created_at DESC, id DESC"),
    "price_asc":  ("Price: low to high",  "price ASC"),
    "price_desc": ("Price: high to low",  "price DESC"),
    "area_desc":  ("Area: largest first", "area_sqm DESC"),
}


def search_properties(filters):
    """Each filled-in filter adds one WHERE condition and one parameter."""
    conditions, params = [], []

    if filters.get("q"):
        # Words anywhere in the title, description, address or district
        # "%" and "_" are wildcards in LIKE, so they are escaped to be searched as text
        for word in filters["q"].split()[:5]:
            word = word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            conditions.append("(" + " OR ".join(f"{column} LIKE ? ESCAPE '\\'" for column in
                              ("title", "description", "address", "district")) + ")")
            params.extend(["%" + word + "%"] * 4)
    if filters.get("city"):
        conditions.append("city = ? COLLATE NOCASE")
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
    """Cities that have listings, for the search dropdown."""
    return [row["city"] for row in
            get_db().execute("SELECT DISTINCT city FROM properties ORDER BY city")]


def get_property(property_id):
    return get_db().execute(
        """SELECT p.*, u.username AS created_by_name
           FROM properties p
           LEFT JOIN users u ON u.id = p.created_by
           WHERE p.id = ?""",
        (property_id,),
    ).fetchone()


def list_properties_for_user(user):
    """Admin sees all listings, an agent only their own."""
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
    return get_db().execute(
        """SELECT COUNT(*)                                             AS total,
                  COALESCE(SUM(status = 'for_sale'), 0)                AS for_sale,
                  COALESCE(SUM(status = 'sold'), 0)                    AS sold,
                  COUNT(DISTINCT district)                             AS districts
           FROM properties"""
    ).fetchone()


def get_properties_by_ids(ids):
    """The listings with these ids; one "?" per id, so the values never enter the SQL text."""
    ids = [int(i) for i in ids]
    if not ids:
        return []
    marks = ", ".join("?" * len(ids))
    return get_db().execute(f"SELECT * FROM properties WHERE id IN ({marks})", ids).fetchall()


def latest_listings(limit=6):
    """Newest listings that are still for sale, for the home page."""
    return get_db().execute(
        """SELECT * FROM properties WHERE status = 'for_sale'
           ORDER BY created_at DESC, id DESC LIMIT ?""", (limit,)).fetchall()


def best_deals(limit=3):
    """For-sale listings whose asking price is furthest below the AI estimate."""
    return get_db().execute(
        """SELECT *, (price - estimated_price) * 100.0 / estimated_price AS diff
           FROM properties
           WHERE status = 'for_sale' AND estimated_price > 0 AND price < estimated_price
           ORDER BY diff LIMIT ?""", (limit,)).fetchall()


def district_summary():
    """Number of listings and average asking price per m² in each district."""
    return get_db().execute(
        """SELECT district, COUNT(*) AS listings,
                  ROUND(AVG(price / area_sqm)) AS per_sqm
           FROM properties GROUP BY district ORDER BY per_sqm DESC""").fetchall()


def insert_property(data, user_id):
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
    Recalculate estimated_price of every listing; returns how many were updated.
    Takes a connection instead of using get_db() because the training and
    setup scripts call it outside a web request.
    """
    rows = conn.execute(
        "SELECT id, district, area_sqm, rooms, property_type, year_built FROM properties"
    ).fetchall()
    for row in rows:
        conn.execute("UPDATE properties SET estimated_price = ? WHERE id = ?",
                     (price_model.predict_for(row), row["id"]))
    conn.commit()
    return len(rows)


def insert_enquiry(property_id, data):
    db = get_db()
    db.execute(
        """INSERT INTO enquiries (property_id, name, email, phone, message)
           VALUES (?, ?, ?, ?, ?)""",
        (property_id, data["name"], data["email"], data["phone"], data["message"]),
    )
    db.commit()


def list_enquiries_for_user(user):
    """Admin sees all enquiries, an agent those about their own listings."""
    sql = """SELECT e.*, p.title AS property_title, p.district AS property_district
             FROM enquiries e
             JOIN properties p ON p.id = e.property_id"""
    params = []
    if user["role"] != "admin":
        sql += " WHERE p.created_by = ?"
        params.append(user["id"])
    # New enquiries first, then answered; newest first within each group
    sql += " ORDER BY e.status = 'answered', e.created_at DESC, e.id DESC"
    return get_db().execute(sql, params).fetchall()


def get_enquiry(enquiry_id):
    """Includes the listing's owner for the permission check."""
    return get_db().execute(
        """SELECT e.*, p.created_by AS property_owner
           FROM enquiries e JOIN properties p ON p.id = e.property_id
           WHERE e.id = ?""", (enquiry_id,)).fetchone()


def set_enquiry_status(enquiry_id, status):
    db = get_db()
    db.execute("UPDATE enquiries SET status = ? WHERE id = ?", (status, enquiry_id))
    db.commit()


def count_new_enquiries(user):
    sql = """SELECT COUNT(*) FROM enquiries e
             JOIN properties p ON p.id = e.property_id
             WHERE e.status = 'new'"""
    params = []
    if user["role"] != "admin":
        sql += " AND p.created_by = ?"
        params.append(user["id"])
    return get_db().execute(sql, params).fetchone()[0]
