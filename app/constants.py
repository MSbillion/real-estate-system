"""
Allowed values shared by the forms, validation, the dataset generator and the
model. They must match the CHECK constraints in schema.sql.
"""

DEFAULT_CITY = "Munich"

DISTRICTS = [
    "Altstadt", "Maxvorstadt", "Schwabing", "Bogenhausen", "Haidhausen",
    "Neuhausen", "Sendling", "Giesing", "Pasing", "Moosach", "Trudering",
    "Perlach",
]

PROPERTY_TYPES = ["apartment", "studio", "penthouse", "house"]

STATUSES = ["for_sale", "reserved", "sold"]

STATUS_LABELS = {"for_sale": "For sale", "reserved": "Reserved", "sold": "Sold"}

# FR-11: an asking price within this margin of the estimate counts as "in line".
# The model's average error is about 8%, so smaller differences mean little.
PRICE_MARGIN_PERCENT = 5

# Approximate district centres (latitude, longitude) for the map
DISTRICT_COORDINATES = {
    "Altstadt": (48.1372, 11.5755), "Maxvorstadt": (48.1500, 11.5650),
    "Schwabing": (48.1650, 11.5850), "Bogenhausen": (48.1530, 11.6200),
    "Haidhausen": (48.1300, 11.5950), "Neuhausen": (48.1550, 11.5300),
    "Sendling": (48.1180, 11.5400), "Giesing": (48.1100, 11.5800),
    "Pasing": (48.1450, 11.4600), "Moosach": (48.1800, 11.5100),
    "Trudering": (48.1200, 11.6700), "Perlach": (48.0900, 11.6400),
}
