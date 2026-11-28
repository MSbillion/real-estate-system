"""
Fixed lists of allowed values.

These MUST match the CHECK constraints in schema.sql. They are used by the
forms (dropdown options), by validation, by the dataset generator and by
the price-estimation model, so every part of the system uses the same values.
"""

# The system is limited to one example market (see report, section 1)
DEFAULT_CITY = "Munich"

# Munich districts used in the listings, the dataset and the model
DISTRICTS = [
    "Altstadt", "Maxvorstadt", "Schwabing", "Bogenhausen", "Haidhausen",
    "Neuhausen", "Sendling", "Giesing", "Pasing", "Moosach", "Trudering",
    "Perlach",
]

PROPERTY_TYPES = ["apartment", "studio", "penthouse", "house"]

STATUSES = ["for_sale", "reserved", "sold"]

# How a status is shown to users
STATUS_LABELS = {"for_sale": "For sale", "reserved": "Reserved", "sold": "Sold"}
