"""Web lookup for items that are not in the reviewed rate table.

The search engine is sent only the item name. Nothing found here is trusted until
the user confirms it.
"""
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

from gst import llm

SAVED = Path(__file__).with_name("saved_rates.json")
# Current slabs. 12% and 28% are left out so that old pages do not win.
SLABS = {0, 0.25, 1.5, 3, 5, 18, 40}
# Words that are never part of an item's name. Left in, they match almost any page.
FILLER = set("gst tax rate hsn price cost mrp of on for the a an is what wt in india".split())

ITEM_PROMPT = """Name the product or service this question is about, in at most 4 words.
Leave out people's names, company names, prices and quantities.
If there is no product or service, answer with an empty string.

Question: {question}"""


def item_name(question):
    """Ask Mistral what is being asked about. Returns '' if unsure."""
    schema = {"type": "object", "properties": {"item": {"type": "string"}}, "required": ["item"]}
    reply = llm.ask(ITEM_PROMPT.format(question=question), schema=schema)
    return clean_item(json.loads(reply)["item"], question)


def clean_item(item, question):
    """Keep only words the user actually typed, and no long numbers."""
    typed = set(re.findall(r"[a-z0-9]+", question.lower()))
    words = [w for w in re.findall(r"[a-z0-9]+", item.lower())
             if w in typed and w not in FILLER and not (w.isdigit() and len(w) > 3)]
    return " ".join(words[:4])


def search(query):
    """Return [{title, url, snippet}] from a free web search."""
    from ddgs import DDGS
    found = DDGS(timeout=15).text(query, region="in-en", max_results=8, backend="bing,yahoo")
    return [{"title": r["title"], "url": r["href"], "snippet": r["body"]}
            for r in found if r["href"].startswith(("https://", "http://"))]


def common_rate(item, results):
    """The rate most results agree on, or None if they do not clearly agree."""
    words = [w.rstrip("s") for w in item.split()]
    votes = Counter()
    for result in results:
        text = f"{result['title']} {result['snippet']}".lower()
        # "smartwatch" and "smart watch" should both match.
        if "gst" not in text or not any(w in text or w in text.replace(" ", "") for w in words):
            continue
        rates = {float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)} & SLABS
        if len(rates) <= 2:  # pages listing every slab say nothing about this item
            votes.update(rates)
    ranked = votes.most_common(2)
    if ranked and ranked[0][1] >= 2 and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
        return ranked[0][0]
    return None


def all_saved():
    try:
        return json.loads(SAVED.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def saved_rates(user=""):
    """Rates this user confirmed. Without sign-in everything is user ''."""
    return [r for r in all_saved() if r.get("user", "") == user]


def save_rate(item, rate, sources, user=""):
    rows = [r for r in all_saved() if (r["item"], r.get("user", "")) != (item, user)]
    rows.append({"item": item, "rate": rate, "confirmed_on": date.today().isoformat(),
                 "sources": sources, "user": user})
    SAVED.write_text(json.dumps(rows, indent=2), encoding="utf-8")
