"""GST rules and maths. No AI in this file: same input, same answer."""
import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

RATES = json.loads(Path(__file__).with_name("rates.json").read_text(encoding="utf-8"))


def lookup_rate(category, on):
    """Return the rate entry in force on that date, or None."""
    for entry in RATES:
        if entry["category"] != category:
            continue
        ends = date.fromisoformat(entry["to"]) if entry["to"] else date.max
        if date.fromisoformat(entry["from"]) <= on <= ends:
            return entry
    return None


def car_category(fuel, engine_cc, length_mm):
    """Return (category, None) or (None, the fact still needed)."""
    if fuel is None:
        return None, "fuel"
    if fuel == "electric":
        return "electric_car", None
    limit = 1500 if fuel == "diesel" else 1200
    # Breaking either limit is enough to be a large car.
    if (engine_cc and engine_cc > limit) or (length_mm and length_mm > 4000):
        return "large_car", None
    if engine_cc is None:
        return None, "engine_cc"
    if length_mm is None:
        return None, "length_mm"
    return "small_car", None


def money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def split_gst(amount, rate, inclusive):
    """Return (taxable value, GST, total)."""
    amount, rate = Decimal(str(amount)), Decimal(str(rate))
    if inclusive:
        taxable = money(amount * 100 / (100 + rate))
        return taxable, money(amount) - taxable, money(amount)
    tax = money(amount * rate / 100)
    return money(amount), tax, money(amount) + tax


def car_credit(seats, use):
    """Input tax credit on buying the car, under Section 17(5)(a)."""
    if seats and seats > 13:
        return "Not blocked by Section 17(5)(a): more than 13 seats including the driver."
    exceptions = {
        "passenger_transport": "transporting passengers",
        "driving_school": "driving training",
        "resale": "further supply of such vehicles",
    }
    if use in exceptions:
        return f"Allowed under the exception for {exceptions[use]} (Section 17(5)(a)), if the other credit conditions are met."
    return ("Blocked (Section 17(5)(a): up to 13 seats including the driver), unless the car is used for "
            "passenger transport, driving training or resale.")


def inr(value):
    """Indian digit grouping: 5000000 -> ₹50,00,000.00"""
    whole, paise = f"{money(Decimal(str(value))):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "₹" + ",".join(groups + [tail]) + "." + paise
