"""One conversation: collect the facts, ask for what is missing, then answer."""
import re
from datetime import date

from gst import web
from gst.facts import find_amount, read_explicit, understand
from gst.rules import car_category, car_credit, inr, lookup_rate, split_gst

QUESTIONS = {
    "price": "What was the price of the car?",
    "inclusive": "Does that price include GST? (yes / no / not sure)",
    "fuel": "What fuel is it: petrol, diesel, CNG, LPG or electric?",
    "engine_cc": "What is the engine size in cc? (or 'not sure')",
    "length_mm": "How long is the car in mm? (or 'not sure')",
}

VEHICLE = re.compile(r"\b(cars?|suv|sedan|hatchback|vehicle|taxi|cab|seater)\b|\d\s*-?\s*seater", re.I)
UNSURE = re.compile(r"not sure|don'?t know|no idea|\bskip\b|unknown")
OUT_OF_SCOPE = ("I can only work out GST on a new car, calculate GST at a rate you give (for example "
                "'18% GST on 2500'), or look up the GST rate or price of an item on the web.")
ASKS_RATE = re.compile(r"\b(gst|tax|hsn|rate)\b", re.I)
ASKS_PRICE = re.compile(r"\b(price|cost|costs|mrp)\b", re.I)

class Chat:
    def __init__(self, understand=understand, today=date.today, search=web.search, item_name=web.item_name, user=""):
        self.user = user     # confirmed web rates are kept per user
        self.search = search
        self.item_name = item_name
        self.offer = None     # a web rate waiting for the user to confirm it
        self.understand = understand
        self.today = today
        self.case = None      # facts about the car being discussed
        self.pending = None   # the fact we just asked for

    def reply(self, text):
        facts = read_explicit(text)

        if self.offer:
            if (answer := self._confirm(text)) is not None:
                return answer

        if self.pending and self._answer_pending(text, facts):
            return self._next_step()

        rate = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
        if rate and re.search(r"gst", text, re.I):
            rest = text[:rate.start()] + " " + text[rate.end():]
            amount = find_amount(rest, any_number=True)
            if amount is not None:
                return self._plain_calculation(amount, float(rate[1]), facts.get("inclusive", False))

        meaning = self.understand(text)
        # Mistral sometimes calls unrelated questions a car purchase, so ask for evidence too.
        is_car = meaning["topic"] == "car_purchase" and ("price" in facts or bool(VEHICLE.search(text)))
        # A follow-up such as "what if it is diesel?" changes the current car.
        follow_up = self.case is not None and facts and "price" not in facts

        if follow_up:
            self.case.update(facts)
        elif is_car:
            self.case = facts
        else:
            self.pending = None
            return self._lookup(text, facts)

        if meaning["use"] != "unknown":
            self.case["use"] = meaning["use"]
        return self._next_step()

    def _answer_pending(self, text, facts):
        """Try to read the message as the answer to our last question."""
        low = text.strip().lower()
        key = self.pending
        if UNSURE.search(low):
            self.case[key] = "unsure"
            return True
        bare = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(cc|mm|m)?", low.replace(",", ""))
        if key == "inclusive" and re.match(r"(yes|y|no|n)\b", low):
            facts.setdefault("inclusive", low.startswith("y"))
        elif key == "engine_cc" and bare:
            value = float(bare[1])
            facts = {"engine_cc": int(value * 1000 if value < 10 else value)}
        elif key == "length_mm" and bare:
            value = float(bare[1])
            facts = {"length_mm": int(value * 1000 if value < 10 else value)}
        elif key == "price" and bare:
            facts = {"price": float(bare[1])}
        if key not in facts:
            return False
        self.case.update(facts)
        return True

    def _next_step(self):
        case = self.case
        self.pending = None
        when = case.get("date", self.today())

        if case.get("used_car"):
            return "This looks like a used car. Used cars are taxed differently and I don't cover them yet."
        if case.get("seats", 0) >= 10:
            return "Vehicles for 10 or more people fall under a different heading that I don't cover yet."
        if lookup_rate("large_car", when) is None:
            return (f"I have no rate for {when:%d %b %Y}. My table starts on 22 Sep 2025; "
                    "earlier purchases used different rates and cess.")

        if case.get("price") in (None, "unsure"):
            return self._ask("price")
        if "inclusive" not in case:
            return self._ask("inclusive")

        fuel, cc, length = (case.get(k) for k in ("fuel", "engine_cc", "length_mm"))
        category, missing = car_category(*(None if v == "unsure" else v for v in (fuel, cc, length)))
        if category:
            return self._answer([category], when)
        if case.get(missing) != "unsure":
            return self._ask(missing)
        possible = ["small_car", "large_car"]
        if fuel == "unsure":
            possible.append("electric_car")
        return self._answer(possible, when)

    def _ask(self, key):
        self.pending = key
        return QUESTIONS[key]

    def _answer(self, categories, when):
        case = self.case
        inclusive = case["inclusive"]
        lines = []
        if len(categories) > 1:
            lines.append("I can't tell which rate applies without the missing detail. The possibilities:")
        modes = [True, False] if inclusive == "unsure" else [inclusive]

        for category in categories:
            entry = lookup_rate(category, when)
            for mode in modes:
                taxable, tax, total = split_gst(case["price"], entry["rate"], mode)
                lines += [
                    "",
                    f"{entry['label']}: {entry['rate']}% "
                    f"(if the price {'includes' if mode else 'excludes'} GST)",
                    f"  Taxable value  {inr(taxable)}",
                    f"  GST            {inr(tax)}",
                    f"  Total          {inr(total)}",
                    f"  Source: {entry['source']} (checked {entry['checked_on']}, {entry['checked_against']})",
                ]

        used = [f"{name}: {case[key]}" for key, name in
                (("fuel", "fuel"), ("engine_cc", "engine cc"), ("length_mm", "length mm"),
                 ("seats", "seats"), ("use", "use"))
                if case.get(key) not in (None, "unsure")]
        lines += [
            "",
            f"Input tax credit: {car_credit(case.get('seats'), case.get('use'))}",
            "",
            "Please check:",
            f"  - Facts used: {', '.join(used) or 'price only'}",
            f"  - Purchase date: {when:%d %b %Y}" + ("" if "date" in case else " (assumed today)"),
            "  - GST only: road tax, registration, insurance and TCS are not included.",
            "  - Same-state sale: half CGST, half SGST. Other state: all IGST.",
        ]
        return "\n".join(lines).strip()

    def _lookup(self, text, facts):
        """An item outside the car rules: saved rates first, then the web."""
        wants_price = ASKS_PRICE.search(text) and not ASKS_RATE.search(text)
        if not wants_price and not ASKS_RATE.search(text):
            return OUT_OF_SCOPE
        item = self.item_name(text)
        if not item:
            return OUT_OF_SCOPE

        if not wants_price:
            for row in web.saved_rates(self.user):
                if row["item"] == item:
                    note = f"Rate confirmed by you on {row['confirmed_on']} for '{item}'."
                    return self._with_rate(note, row["rate"], facts)

        query = f"{item} price India" if wants_price else f"GST rate on {item} India {self.today().year}"
        try:
            results = self.search(query)
        except Exception:
            return ("The web search returned nothing. The free search sometimes refuses repeated requests, "
                    "so try again in a few minutes. If you know the rate, type for example '18% GST on 2500'.")
        if not results:
            return f"The web search for '{query}' found nothing."

        lines = ["From the web, not verified.", f"Searched for: {query}", ""]
        for result in results[:4]:
            lines += [result["title"], result["snippet"][:200], result["url"], ""]
        if wants_price:
            lines.append("Prices differ by model and seller. Tell me what was paid and I can work out the GST.")
            return "\n".join(lines)

        rate = web.common_rate(item, results)
        self.offer = {"item": item, "rate": rate, "facts": facts, "sources": [r["url"] for r in results[:4]]}
        if rate is None:
            lines.append("The results don't clearly agree. After checking them, type the rate to use, such as 18%.")
        else:
            lines.append(f"Most results say {rate:g}% for '{item}'. Use {rate:g}%? (yes / no, or type another rate)")
        return "\n".join(lines)

    def _confirm(self, text):
        """Handle the reply to a web rate. None means it was about something else."""
        offer, self.offer = self.offer, None
        low = text.strip().lower()
        typed = re.fullmatch(r"(\d{1,2}(?:\.\d+)?)\s*%?", low)
        if typed:
            rate = float(typed[1])
        elif re.fullmatch(r"(yes|y|ok|okay)\W*", low) and offer["rate"] is not None:
            rate = offer["rate"]
        elif re.fullmatch(r"(no|n)\W*", low):
            return "Not saved. If you know the right rate, ask again and type it, such as 18%."
        else:
            return None
        web.save_rate(offer["item"], rate, offer["sources"], self.user)
        return self._with_rate(f"Saved {rate:g}% for '{offer['item']}'.", rate, offer["facts"])

    def _with_rate(self, note, rate, facts):
        if "price" not in facts:
            return f"{note} The rate is {rate:g}%. For the maths, type for example '{rate:g}% GST on 45000'."
        modes = [facts["inclusive"]] if "inclusive" in facts else [True, False]
        parts = [self._plain_calculation(facts["price"], rate, mode) for mode in modes]
        return "\n\n".join([note] + parts)

    def _plain_calculation(self, amount, rate, inclusive):
        self.pending = None
        taxable, tax, total = split_gst(amount, rate, inclusive)
        return (f"At {rate:g}%, the rate you gave, and a price that {'includes' if inclusive else 'excludes'} GST:\n"
                f"  Taxable value  {inr(taxable)}\n  GST            {inr(tax)}\n  Total          {inr(total)}")
