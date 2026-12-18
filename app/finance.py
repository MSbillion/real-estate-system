"""
Monthly mortgage payment and the extra costs of buying a property in Munich.
The same formula is used in static/js/payment.js, so the first figures can be
shown by the server and the calculator still works without JavaScript.
"""

# Extra costs on top of the price in Bavaria (approximate, shown as a guide)
BUYING_COSTS = [
    ("Property transfer tax", 3.5),      # Grunderwerbsteuer, Bavaria
    ("Notary and land registry", 2.0),
    ("Agent commission", 3.57),          # buyer's half of 7.14%
]
DEFAULTS = {"deposit": 20, "rate": 3.8, "years": 25}


def monthly_payment(loan, yearly_rate, years):
    """Annuity formula: the same payment every month until the loan is repaid."""
    months = int(years * 12)
    if loan <= 0 or months <= 0:
        return 0.0
    rate = yearly_rate / 100 / 12
    if rate == 0:
        return loan / months
    return loan * rate / (1 - (1 + rate) ** -months)


def payment_plan(price, deposit=DEFAULTS["deposit"], rate=DEFAULTS["rate"], years=DEFAULTS["years"]):
    """Figures for the calculator on the details page."""
    extra = [(name, price * percent / 100) for name, percent in BUYING_COSTS]
    loan = price * (1 - deposit / 100)
    monthly = monthly_payment(loan, rate, years)
    return {
        "loan": loan,
        "monthly": monthly,
        "interest": monthly * years * 12 - loan,
        "extra_costs": extra,
        "cash_needed": price - loan + sum(amount for _, amount in extra),
    }
