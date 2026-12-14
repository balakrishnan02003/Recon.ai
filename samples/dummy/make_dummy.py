"""Makes made-up GSTR-2B and purchase register files with known errors, then checks the results.

Run from the project folder:  python -m samples.dummy.make_dummy
"""
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

from gst import recon

HERE = Path(__file__).parent
SUPPLIERS = [(f"{state}AAAAA{n:04d}A1Z{n % 10}", f"Dummy Supplier {n}")
             for n, state in enumerate(["29", "33", "27", "07", "36", "32"] * 4, start=1)]


def invoices():
    random.seed(7)
    made = []
    for n in range(1, 251):
        gstin, name = random.choice(SUPPLIERS)
        taxable = random.randrange(1000, 500000) + random.choice([0, 0.5, 0.75])
        rate = random.choice([5, 18, 40])
        inter = not gstin.startswith("29")
        tax = round(taxable * rate / 100, 2)
        made.append({"gstin": gstin, "name": name, "number": f"DS/26-27/{n:04d}",
                     "date": datetime(2026, 11, 1) + timedelta(days=random.randrange(28)),
                     "taxable": taxable, "igst": tax if inter else 0,
                     "cgst": 0 if inter else round(tax / 2, 2), "sgst": 0 if inter else round(tax / 2, 2),
                     "itc": "Yes"})
    return made


def build():
    books, portal, expected = [], [], Counter()
    for i, inv in enumerate(invoices()):
        book, seen = dict(inv), dict(inv)
        tax_field = "igst" if inv["igst"] else "cgst"
        if i < 6:                       # supplier has not filed
            books.append(book); expected["Not in GSTR-2B"] += 1; continue
        if i < 11:                      # missed in the books
            portal.append(seen); expected["Not in books"] += 1; continue
        status = "Matched"
        if i < 16:
            seen[tax_field] += 250; status = "Amount mismatch"
        elif i < 19:
            seen["date"] += timedelta(days=1); status = "Date mismatch"
        elif i < 23:
            book["number"] = f"BILL-{i}"; status = "Check invoice number"
        elif i < 25:
            seen["itc"] = "No"; status = "ITC not available"
        elif i < 45:                    # same invoice, typed differently
            book["number"] = inv["number"].replace("/", "-").replace("-0", "-")
        elif i < 55:                    # rounding
            book[tax_field] += 0.4
        books.append(book); portal.append(seen); expected[status] += 1
        if i in (60, 61):               # entered twice
            books.append(dict(book)); expected["Duplicate in books"] += 1
        if i == 70:                     # one invoice on two lines in the books
            half = {k: book[k] / 2 for k in ("taxable", "igst", "cgst", "sgst")}
            books[-1] = dict(book, **half)
            books.append(dict(book, **{k: book[k] - v for k, v in half.items()}))
    return books, portal, expected


def write_portal(rows):
    book = Workbook()
    book.active.title = "Read me"
    sheet = book.create_sheet("B2B")
    sheet.append(["Goods and Services Tax - GSTR-2B (DUMMY DATA)"])
    sheet.append([])
    sheet.append(["Taxable inward supplies received from registered persons"])
    sheet.append([])
    sheet.append(["GSTIN of supplier", "Trade/Legal name", "Invoice Details", None, None, None, "Place of supply",
                  "Supply Attract Reverse Charge", "Taxable Value (₹)", "Tax Amount", None, None, None,
                  "ITC Availability", "Reason"])
    sheet.append([None, None, "Invoice number", "Invoice type", "Invoice Date", "Invoice Value(₹)", None, None, None,
                  "Integrated Tax(₹)", "Central Tax(₹)", "State/UT Tax(₹)", "Cess(₹)", None, None])
    for r in rows:
        total = r["taxable"] + r["igst"] + r["cgst"] + r["sgst"]
        sheet.append([r["gstin"], r["name"], r["number"], "Regular", r["date"].strftime("%d/%m/%Y"), total,
                      "Karnataka", "No", r["taxable"], r["igst"], r["cgst"], r["sgst"], 0, r["itc"], ""])
    book.create_sheet("B2B-CDNR").append(["Credit and debit notes (none in this dummy)"])
    book.save(HERE / "dummy_gstr2b.xlsx")


def write_register(rows):
    book = Workbook()
    sheet = book.active
    sheet.title = "Purchase Register"
    sheet.append(["Dummy Company Pvt Ltd"])
    sheet.append(["Purchase Register: 1-Nov-26 to 30-Nov-26"])
    sheet.append([])
    sheet.append(["Date", "Particulars", "Voucher Type", "Supplier Invoice No.", "Supplier Invoice Date",
                  "GSTIN/UIN", "Taxable Value", "IGST", "CGST", "SGST", "Gross Total"])
    for r in rows:
        total = r["taxable"] + r["igst"] + r["cgst"] + r["sgst"]
        sheet.append([r["date"] + timedelta(days=2), r["name"], "Purchase", r["number"], r["date"], r["gstin"],
                      r["taxable"], r["igst"], r["cgst"], r["sgst"], total])
    # Things real registers contain: a purchase without GSTIN, and a totals row.
    sheet.append([datetime(2026, 11, 30), "Local tea shop", "Purchase", "C-19", datetime(2026, 11, 30), None, 500, 0, 0, 0, 500])
    sheet.append([None, "Grand Total", None, None, None, None, sum(r["taxable"] for r in rows)])
    book.save(HERE / "dummy_purchase_register.xlsx")


def main():
    books, portal, expected = build()
    random.shuffle(books)
    write_register(books)
    write_portal(portal)
    warnings = []
    loaded = [recon.load(name, (HERE / name).read_bytes(), warnings)
              for name in ("dummy_purchase_register.xlsx", "dummy_gstr2b.xlsx")]
    result = recon.reconcile(*loaded)
    found = Counter({s["status"]: s["count"] for s in result["summary"]})
    print(f"rows read: books {len(loaded[0])} of {len(books)}, 2B {len(loaded[1])} of {len(portal)}")
    for status in sorted(expected | found):
        mark = "ok " if expected[status] == found[status] else "BAD"
        print(f"  {mark} {status:22} planted {expected[status]:3}  found {found[status]:3}")
    print("rows with no supplier name:", sum(not r["supplier"] for r in result["rows"]))
    print("warnings:", warnings)


if __name__ == "__main__":
    main()
