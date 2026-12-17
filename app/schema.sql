-- users 1:N properties (created_by), properties 1:N enquiries (property_id)

-- Children first, so the script can be re-run to reset the database
DROP TABLE IF EXISTS enquiries;
DROP TABLE IF EXISTS properties;
DROP TABLE IF EXISTS users;


CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    email         TEXT    NOT NULL UNIQUE,
    -- Salted hash from werkzeug.security, never the plain password
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'agent'
                          CHECK (role IN ('admin', 'agent')),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);


CREATE TABLE properties (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT    NOT NULL,
    description     TEXT,

    city            TEXT    NOT NULL DEFAULT 'Munich',
    district        TEXT    NOT NULL,
    address         TEXT,

    -- The five inputs of the price model
    property_type   TEXT    NOT NULL
                            CHECK (property_type IN ('apartment', 'studio', 'penthouse', 'house')),
    area_sqm        REAL    NOT NULL CHECK (area_sqm > 0),
    rooms           INTEGER NOT NULL CHECK (rooms >= 1),
    year_built      INTEGER NOT NULL,

    price           REAL    NOT NULL CHECK (price > 0),
    estimated_price REAL,               -- NULL until a model has been trained

    status          TEXT    NOT NULL DEFAULT 'for_sale'
                            CHECK (status IN ('for_sale', 'reserved', 'sold')),

    -- If the user is deleted, the listing stays without an owner
    created_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,

    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);


CREATE TABLE enquiries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Enquiries are deleted together with their listing
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    email       TEXT    NOT NULL,
    phone       TEXT,
    message     TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'new'
                        CHECK (status IN ('new', 'answered')),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);


-- Indexes for the search filters and the enquiry list
CREATE INDEX idx_properties_city     ON properties (city);
CREATE INDEX idx_properties_district ON properties (district);
CREATE INDEX idx_properties_type     ON properties (property_type);
CREATE INDEX idx_properties_price    ON properties (price);
CREATE INDEX idx_properties_rooms    ON properties (rooms);
CREATE INDEX idx_enquiries_property  ON enquiries (property_id);
