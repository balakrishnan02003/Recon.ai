"""Reading facts out of a message.

Numbers and explicit words are read by code. Mistral only judges meaning:
what the question is about and what the car is used for.
"""
import json
import logging
import re
from datetime import date

from gst import llm

UNITS = {"cr": 10_000_000, "crore": 10_000_000, "crores": 10_000_000,
         "l": 100_000, "lac": 100_000, "lacs": 100_000, "lakh": 100_000, "lakhs": 100_000,
         "k": 1_000, "thousand": 1_000}

AMOUNT = re.compile(
    r"(?P<cue>₹|\brs\.?|\binr\b|\bfor\b|\bat\b|\bprice(?:d)?(?: is| of)?\b|\bcost(?:s)?\b|\bon\b|\bof\b)?\s*"
    r"(?<![\w.,-])(?P<num>\d[\d,]*(?:\.\d+)?)\s*"
    r"(?P<unit>crores?|cr|lakhs?|lacs?|l|k|thousand)?(?!\w|%|,\d|\.\d|\s*(?:cc\b|mm\b|seat|litre|liter|%))")

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def find_amount(text, any_number=False):
    """A rupee amount. Small bare numbers count only when any_number is set."""
    text = text.lower()
    for match in AMOUNT.finditer(text):
        number = float(match["num"].replace(",", ""))
        unit, cue = match["unit"], match["cue"]
        is_year = not unit and 2000 <= number <= 2099 and "," not in match["num"]
        if is_year:
            continue
        # "1.2L petrol" is an engine size, not 1.2 lakh.
        if unit == "l" and number <= 6 and not cue:
            continue
        if unit:
            return round(number * UNITS[unit], 2)
        currency = cue and cue.startswith(("₹", "rs", "inr"))
        if currency or any_number or number >= 10_000:
            return number
    return None


def find_date(text):
    """A purchase date written in the message, or None."""
    text = text.lower()
    try:
        if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text):
            return date(int(m[3]), int(m[2]), int(m[1]))
        month = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
        if m := re.search(rf"\b(?:(\d{{1,2}})(?:st|nd|rd|th)?\s+)?{month}\s+(20\d\d)\b", text):
            return date(int(m[3]), MONTHS.index(m[2]) + 1, int(m[1] or 1))
    except ValueError:
        return None
    if m := re.search(r"\b(?:in|during|year)\s+(20\d\d)\b", text):
        return date(int(m[1]), 1, 1)
    return None


def read_explicit(text):
    """Facts stated in so many words."""
    low = text.lower()
    facts = {}
    if (amount := find_amount(low)) is not None:
        facts["price"] = amount
    if m := re.search(r"(\d{3,4})\s*cc\b", low):
        facts["engine_cc"] = int(m[1])
    elif m := re.search(r"\b([0-6]\.\d)\s*(?:l\b|litre|liter)", low):
        facts["engine_cc"] = int(float(m[1]) * 1000)
    if m := re.search(r"(\d{4})\s*mm\b", low):
        facts["length_mm"] = int(m[1])
    elif m := re.search(r"\b([2-6](?:\.\d+)?)\s*(?:m|metres?|meters?)\b", low):
        facts["length_mm"] = int(float(m[1]) * 1000)
    if m := re.search(r"(\d{1,2})\s*-?\s*seat", low):
        facts["seats"] = int(m[1])
    if re.search(r"\b(electric|ev)\b", low):
        facts["fuel"] = "electric"
    elif m := re.search(r"\b(petrol|diesel|cng|lpg)\b", low):
        facts["fuel"] = m[1]
    if re.search(r"(exclud(?:es|ed|ing)?|excl\.?|before|without|plus|\+)\s*(of\s+)?gst", low):
        facts["inclusive"] = False
    elif re.search(r"(includ(?:es|ed|ing)?|incl\.?|inclusive of|with)\s*(of\s+)?gst|ex-?showroom", low):
        facts["inclusive"] = True
    if re.search(r"\b(used|second[- ]?hand|pre[- ]?owned)\s+(car|vehicle|suv)\b|second[- ]?hand|pre[- ]?owned", low):
        facts["used_car"] = True
    if (when := find_date(low)) is not None:
        facts["date"] = when
    return facts


SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "enum": ["car_purchase", "gst_calculation", "other"]},
        "use": {"type": "string",
                "enum": ["unknown", "personal", "business", "passenger_transport", "driving_school", "resale"]},
    },
    "required": ["topic", "use"],
}

PROMPT = """Read this question from an accountant and fill in the JSON.
topic: "car_purchase" if it is about buying a car, SUV or other passenger vehicle.
"gst_calculation" if it only asks to work out GST on an amount. Otherwise "other".
use: what the vehicle is used for, only if the question says so. Otherwise "unknown".
"passenger_transport" means taxi or hire. "resale" means a dealer buying it to sell.

Question: {question}"""


VEHICLE_WORDS = re.compile(r"\b(cars?|suv|sedan|hatchback|vehicle|taxi|cab|seater)\b|\d\s*-?\s*seater", re.I)
USES = [("passenger_transport", r"\b(taxi|cab|hire|rental)\b"),
        ("driving_school", r"\bdriving (school|training)\b"),
        ("resale", r"\b(dealer|resale|re-?sell)"),
        ("personal", r"\bpersonal\b"),
        ("business", r"\b(business|company|office|firm)\b")]


def guess(question):
    """Keyword reading, for when the model cannot be reached."""
    topic = "car_purchase" if VEHICLE_WORDS.search(question) else "other"
    use = next((name for name, pattern in USES if re.search(pattern, question, re.I)), "unknown")
    return {"topic": topic, "use": use}


def understand(question):
    """Ask the model what the question means. Falls back to keywords."""
    try:
        return json.loads(llm.ask(PROMPT.format(question=question), schema=SCHEMA))
    except Exception as error:
        logging.warning("Model unavailable, using keywords: %s", error)
        return guess(question)
