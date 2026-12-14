"""Run:  python -m unittest tests.test_gst   (no model needed)"""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from gst import web
from gst.chat import Chat
from gst.facts import find_amount, read_explicit
from gst.rules import car_category, inr, split_gst


def fake(topic="car_purchase", use="unknown"):
    return lambda text: {"topic": topic, "use": use}


def new_chat(**kwargs):
    return Chat(understand=fake(**kwargs), today=lambda: date(2026, 12, 14))


class Reading(unittest.TestCase):
    def test_amounts(self):
        for text, expected in [("bought a car for 50L", 5_000_000), ("price is 8 lakh", 800_000),
                               ("₹1.2 cr", 12_000_000), ("for 8,00,000", 800_000), ("a car for 50L, 8 seater", 5_000_000),
                               ("Rs 2500", 2500), ("for ₹5L", 500_000), ("at 8 lakhs.", 800_000)]:
            self.assertEqual(find_amount(text), expected, text)

    def test_not_amounts(self):
        for text in ["1.2L petrol engine", "1199 cc", "3995 mm", "8 seater", "in March 2026"]:
            self.assertIsNone(find_amount(text), text)

    def test_facts(self):
        facts = read_explicit("8-seater 2.0 litre diesel, 4.7 m long, plus GST")
        self.assertEqual((facts["seats"], facts["engine_cc"], facts["fuel"], facts["length_mm"], facts["inclusive"]),
                         (8, 2000, "diesel", 4700, False))


class Rules(unittest.TestCase):
    def test_category_limits(self):
        self.assertEqual(car_category("petrol", 1200, 4000)[0], "small_car")
        self.assertEqual(car_category("petrol", 1201, None)[0], "large_car")
        self.assertEqual(car_category("diesel", 1500, 4001)[0], "large_car")
        self.assertEqual(car_category("petrol", 1000, None), (None, "length_mm"))

    def test_maths(self):
        taxable, tax, total = split_gst(5_000_000, 40, inclusive=True)
        self.assertEqual((str(taxable), str(tax), str(total)), ("3571428.57", "1428571.43", "5000000.00"))
        self.assertEqual(inr(5_000_000), "₹50,00,000.00")


def page(text):
    return {"title": text, "url": "https://example.com/a", "snippet": text}


class WebLookup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = mock.patch.object(web, "SAVED", Path(folder.name) / "saved.json")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.queries = []

    def chat(self, results):
        def search(query):
            self.queries.append(query)
            return results
        return Chat(understand=fake(topic="other"), today=lambda: date(2026, 12, 14),
                    search=search, item_name=lambda q: "smartwatch")

    def test_confirm_then_reuse(self):
        results = [page("Smartwatch GST 18%"), page("GST on smart watch: 18%, earlier 28%")]
        chat = self.chat(results)
        self.assertIn("Use 18%?", chat.reply("GST on a smartwatch for 11800 including GST"))
        self.assertEqual(web.saved_rates(), [])  # nothing is saved before "yes"
        self.assertIn("1,800.00", chat.reply("yes"))
        self.assertIn("confirmed by you", self.chat([]).reply("GST rate on smartwatch"))
        self.assertEqual(len(self.queries), 1)

    def test_disagreement_is_not_guessed(self):
        results = [page("smartwatch GST 18%"), page("smartwatch GST 5%")]
        self.assertIn("don't clearly agree", self.chat(results).reply("GST on smartwatch"))

    def test_slab_lists_are_ignored(self):
        results = [page("smartwatch GST 18%"), page("smartwatch GST 18%"),
                   page("watch out: GST slabs 0%, 5%, 18% and 40%"), page("watch GST 5%, 18%, 40%")]
        self.assertEqual(web.common_rate("smartwatch", results), 18)

    def test_price_shows_links_only(self):
        answer = self.chat([page("Watch price")]).reply("Wt is the price of apple watch")
        self.assertIn("not verified", answer)
        self.assertEqual(self.queries, ["smartwatch price India"])

    def test_filler_words_are_dropped(self):
        self.assertEqual(web.clean_item("gst on apple watch", "What is the GST on an apple watch?"), "apple watch")

    def test_names_are_not_searched(self):
        self.assertEqual(web.clean_item("Rahul laptop 250000 dell", "a laptop for 250000"), "laptop")


class Conversation(unittest.TestCase):
    def test_asks_then_answers(self):
        chat = new_chat()
        self.assertIn("include GST", chat.reply("Rahul bought a car for 50L, 8 seater"))
        self.assertIn("fuel", chat.reply("yes"))
        self.assertIn("engine", chat.reply("diesel"))
        answer = chat.reply("2400")
        self.assertIn("40%", answer)
        self.assertIn("₹14,28,571.43", answer)
        self.assertIn("Blocked", answer)

    def test_follow_up_changes_same_car(self):
        chat = new_chat()
        chat.reply("car for 8 lakh ex-showroom, petrol 1197cc 3995mm")
        answer = chat.reply("what if it is electric?")
        self.assertIn("Electric car: 5%", answer)

    def test_not_sure_shows_both(self):
        chat = new_chat()
        chat.reply("car for 10L including GST, petrol")
        answer = chat.reply("not sure")
        self.assertIn("18%", answer)
        self.assertIn("40%", answer)

    def test_taxi_gets_credit(self):
        answer = new_chat(use="passenger_transport").reply("taxi for 9L incl GST, electric")
        self.assertIn("Allowed", answer)

    def test_old_date_is_refused(self):
        self.assertIn("no rate", new_chat().reply("car bought for 5 lakh in March 2024"))

    def test_plain_calculation(self):
        self.assertIn("₹450.00", new_chat().reply("18% GST on 2500"))

    def test_wrong_model_guess_is_caught(self):
        self.assertIn("I can only", new_chat().reply("how do I file GSTR-1?"))

    def test_other_topics_are_refused(self):
        self.assertIn("I can only", new_chat(topic="other").reply("how do I file GSTR-1?"))


if __name__ == "__main__":
    unittest.main()
