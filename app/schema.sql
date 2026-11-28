-- =====================================================================
-- Database schema for the Real Estate Search and Sales Management System
--
-- Three tables (see report, section 1.5):
--   users       - agents who log in and manage listings (admin / agent)
--   properties  - the property listings that are searched and sold
--   enquiries   - contact requests sent by visitors about a listing
--
-- Relationships (both one-to-many):
--   one user      -> many properties   (properties.created_by -> users.id)
--   one property  -> many enquiries    (enquiries.property_id -> properties.id)
-- =====================================================================

-- Drop old tables so this script can be re-run to reset the database.
-- (children first, because they depend on their parents)
DROP TABLE IF EXISTS enquiries;
DROP TABLE IF EXISTS properties;
DROP TABLE IF EXISTS users;


-- ---------------------------------------------------------------------
-- USERS
-- ---------------------------------------------------------------------
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    email         TEXT    NOT NULL UNIQUE,
    -- We never store plain passwords, only a salted hash (werkzeug.security).
    password_hash TEXT    NOT NULL,
    -- admin: manages everything; agent: manages own listings
    role          TEXT    NOT NULL DEFAULT 'agent'
                          CHECK (role IN ('admin', 'agent')),
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);


-- ---------------------------------------------------------------------
-- PROPERTIES
-- ---------------------------------------------------------------------
CREATE TABLE properties (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT    NOT NULL,
    description     TEXT,

    -- Location
    city            TEXT    NOT NULL DEFAULT 'Munich',
    district        TEXT    NOT NULL,
    address         TEXT,

    -- Features (exactly the ones the AI model uses to estimate the price)
    property_type   TEXT    NOT NULL
                            CHECK (property_type IN ('apartment', 'studio', 'penthouse', 'house')),
    area_sqm        REAL    NOT NULL CHECK (area_sqm > 0),
    rooms           INTEGER NOT NULL CHECK (rooms >= 1),
    year_built      INTEGER NOT NULL,

    -- Prices: asking price entered by the agent, and the model's estimate
    price           REAL    NOT NULL CHECK (price > 0),
    estimated_price REAL,               -- NULL until a model has been trained

    -- Sale information (the "sales management" part)
    status          TEXT    NOT NULL DEFAULT 'for_sale'
                            CHECK (status IN ('for_sale', 'reserved', 'sold')),

    -- Who created the listing. If that user is deleted, the listing stays
    -- but loses its owner (SET NULL) instead of being deleted.
    created_by      INTEGER REFERENCES users(id) ON DELETE SET NULL,

    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);


-- ---------------------------------------------------------------------
-- ENQUIRIES
-- ---------------------------------------------------------------------
CREATE TABLE enquiries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    -- If the listing is deleted, its enquiries are deleted with it (CASCADE)
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    email       TEXT    NOT NULL,
    phone       TEXT,
    message     TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);


-- ---------------------------------------------------------------------
-- INDEXES
-- Speed up the search/filter page and the enquiry list.
-- ---------------------------------------------------------------------
CREATE INDEX idx_properties_city     ON properties (city);
CREATE INDEX idx_properties_district ON properties (district);
CREATE INDEX idx_properties_type     ON properties (property_type);
CREATE INDEX idx_properties_price    ON properties (price);
CREATE INDEX idx_properties_rooms    ON properties (rooms);
CREATE INDEX idx_enquiries_property  ON enquiries (property_id);
