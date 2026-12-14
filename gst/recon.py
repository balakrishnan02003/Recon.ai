"""Match a purchase register against GSTR-2B. No AI: same files, same result.

Covers B2B invoices only. Credit and debit notes, imports and amendments are
not handled; a warning is raised if they are spotted.
"""
import csv
import io
import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

TOLERANCE = Decimal("1.00")  # rupees, for rounding differences
AMOUNTS = ("taxable", "igst", "cgst", "sgst")

ALIASES = {
    "gstin": ["gstinofsupplier", "suppliergstin", "gstin", "gstinuin", "vendorgstin", "partygstin",
              "gstinuinofsupplier"],
    "supplier": ["tradelegalname", "suppliername", "tradename", "vendorname", "partyname", "supplier", "particulars"],
    "invoice": ["invoicenumber", "invoiceno", "billnumber", "billno", "documentnumber", "supplierinvoiceno"],
    "date": ["invoicedate", "billdate", "documentdate", "supplierinvoicedate"],
    "taxable": ["taxablevalue", "taxableamount", "taxable"],
    "igst": ["integratedtax", "igst", "igstamount"],
    "cgst": ["centraltax", "cgst", "cgstamount"],
    "sgst": ["stateuttax", "sgst", "sgstamount", "sgstutgst", "utgst", "statetax"],
    "itc": ["itcavailability", "itcavailable"],
}
COLUMN = {alias: field for field, names in ALIASES.items() for alias in names}

ACTIONS = {
    "Matched": "No action.",
    "Amount mismatch": "Compare with the invoice. Ask the supplier to amend their return if their figure is wrong.",
    "Date mismatch": "Check the invoice date and correct whichever side is wrong.",
    "Check invoice number": "Same supplier and amounts, different number. Confirm it is the same invoice.",
    "ITC not available": "GSTR-2B marks this credit as not available. Do not claim it without checking why.",
    "Not in GSTR-2B": "Do not claim yet: Section 16(2)(aa) needs it in GSTR-2B. Follow up with the supplier.",
    "Not in books": "Check whether the purchase is yours and was missed, or was billed to your GSTIN in error.",
    "Duplicate in books": "Entered more than once. Remove the extra entry before claiming.",
}


class FileError(ValueError):
    """A problem with an uploaded file, worded for the user."""


def clean(text):
    return re.sub(r"[^a-z0-9]", "", str(text or "").lower())


def amount(value):
    text = str(value if value is not None else "").replace(",", "").replace("₹", "").strip()
    if text in ("", "-"):
        return Decimal("0")
    number = Decimal(text)
    if not number.is_finite():
        raise InvalidOperation
    return number.quantize(Decimal("0.01"))


def read_date(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for pattern in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y", "%d-%b-%y", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            pass
    return None


def cell(value):
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def find_header(rows):
    """Return (column positions, first data row). Handles one or two header rows."""
    for i, row in enumerate(rows[:20]):
        for depth in (1, 2):
            columns = {}
            for header_row in rows[i:i + depth]:
                for position, value in enumerate(header_row):
                    if field := COLUMN.get(clean(value)):
                        columns.setdefault(field, position)
            if {"gstin", "invoice"} <= columns.keys() and columns.keys() & {"igst", "cgst", "sgst"}:
                return columns, i + depth
    raise FileError("could not find the column headings. It needs GSTIN, invoice number and "
                    "IGST / CGST / SGST columns.")


def records_from_rows(rows, warnings=None):
    columns, start = find_header(rows)
    records, skipped = [], []
    for number, row in enumerate(rows[start:], start=start + 1):
        get = lambda field: row[columns[field]] if field in columns and columns[field] < len(row) else None
        gstin, invoice = cell(get("gstin")).upper().replace(" ", ""), cell(get("invoice"))
        if not re.fullmatch(r"\d{2}[A-Z0-9]{13}", gstin) or not invoice:
            if invoice or re.fullmatch(r"\d{2}[A-Z0-9]{13}", gstin):
                skipped.append(number)
            continue  # blank and total rows
        record = {"gstin": gstin, "invoice": invoice, "supplier": cell(get("supplier")),
                  "date": read_date(get("date")), "itc": cell(get("itc"))}
        for field in AMOUNTS:
            try:
                record[field] = amount(get(field))
            except InvalidOperation:
                raise FileError(f"row {number}: '{cell(get(field))[:30]}' in {field} is not a number.") from None
        records.append(record)
    if not records:
        raise FileError("no invoices found below the column headings.")
    if skipped and warnings is not None:
        listed = ", ".join(map(str, skipped[:10])) + (" and more" if len(skipped) > 10 else "")
        warnings.append(f"{len(skipped)} row(s) not reconciled, because the GSTIN or invoice number "
                        f"is missing or invalid: row {listed}.")
    return records


def records_from_2b_json(data, warnings):
    """The JSON downloaded from the GST portal."""
    try:
        docs = data.get("data", data)["docdata"]
    except (KeyError, TypeError, AttributeError):
        raise FileError("this JSON does not look like a GSTR-2B download.") from None
    if extra := sorted(k for k, v in docs.items() if k != "b2b" and v):
        warnings.append(f"Not reconciled from GSTR-2B: {', '.join(extra)}.")
    rows = [["gstin", "supplier name", "invoice number", "invoice date", "taxable value",
             "igst", "cgst", "sgst", "itc availability"]]
    for supplier in docs.get("b2b", []):
        for invoice in supplier.get("inv", []):
            items = invoice.get("items") or [invoice]
            total = lambda key: sum((amount(item.get(key)) for item in items), Decimal("0"))
            rows.append([supplier.get("ctin"), supplier.get("trdnm"), invoice.get("inum"), invoice.get("dt"),
                         total("txval"), total("igst"), total("cgst"), total("sgst"),
                         "No" if invoice.get("itcavl") == "N" else "Yes"])
    return records_from_rows(rows, warnings)


def load(name, content, warnings):
    """Read a CSV, XLSX or GSTR-2B JSON file into invoice records."""
    kind = name.lower().rsplit(".", 1)[-1]
    try:
        if kind == "json":
            return records_from_2b_json(json.loads(content.decode("utf-8-sig")), warnings)
        if kind == "csv":
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("cp1252")
            return records_from_rows(list(csv.reader(io.StringIO(text))), warnings)
        if kind == "xlsx":
            from openpyxl import load_workbook
            book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            sheet = book["B2B"] if "B2B" in book.sheetnames else book.worksheets[0]
            rows = [list(row) for row in sheet.iter_rows(values_only=True)]
            if len(book.sheetnames) > 1:
                warnings.append(f"{name}: only the '{sheet.title}' sheet was read.")
            return records_from_rows(rows, warnings)
    except FileError as error:
        raise FileError(f"{name}: {error}") from None
    except Exception:
        raise FileError(f"{name}: could not be read. Is it a valid {kind.upper()} file?") from None
    raise FileError(f"{name}: use a .csv, .xlsx or (for GSTR-2B) .json file.")


def invoice_key(record):
    # "INV/007", "inv-7" and "INV 007" are the same invoice.
    number = re.sub(r"[^A-Z0-9]", " ", record["invoice"].upper())
    number = re.sub(r"\d+", lambda m: str(int(m[0])), number)
    return record["gstin"], number.replace(" ", "")


def group(records):
    """Lines belonging to each invoice."""
    invoices = {}
    for record in records:
        invoices.setdefault(invoice_key(record), []).append(record)
    return invoices


def add_up(lines):
    total = dict(lines[0])
    for field in AMOUNTS:
        total[field] = sum((line[field] for line in lines), Decimal("0"))
    return total


def split_repeats(lines):
    """(lines without exact repeats, the repeats)"""
    unique, repeats, seen = [], [], set()
    for line in lines:
        fingerprint = (line["date"], *(line[f] for f in AMOUNTS))
        (repeats if fingerprint in seen else unique).append(line)
        seen.add(fingerprint)
    return unique, repeats


def resolve(lines, portal=None):
    """One record for the invoice, plus any lines that look entered twice.

    Identical lines can be two real items on one bill. They are added together
    when that total agrees with GSTR-2B, and treated as duplicates otherwise.
    """
    unique, repeats = split_repeats(lines)
    if repeats and portal:
        everything = add_up(lines)
        if all(close(everything[f], portal[f]) for f in AMOUNTS):
            return everything, []
    return add_up(unique), repeats


def tax(record):
    return record["igst"] + record["cgst"] + record["sgst"]


def close(a, b):
    return abs(a - b) <= TOLERANCE


def result(status, books, portal, note=""):
    one = books or portal
    return {
        "status": status,
        "gstin": one["gstin"],
        "supplier": one["supplier"] or (portal or {}).get("supplier", ""),
        "invoice": one["invoice"],
        "date": one["date"].strftime("%d-%m-%Y") if one["date"] else "",
        "books_tax": f"{tax(books):.2f}" if books else "",
        "portal_tax": f"{tax(portal):.2f}" if portal else "",
        "note": note,
        "action": ACTIONS[status],
    }


def compare(books, portal):
    differences = [f"{f}: books {books[f]}, 2B {portal[f]}" for f in AMOUNTS if not close(books[f], portal[f])]
    if portal["itc"].lower().startswith("n"):
        return result("ITC not available", books, portal, "; ".join(differences))
    if differences:
        return result("Amount mismatch", books, portal, "; ".join(differences))
    if books["date"] and portal["date"] and books["date"] != portal["date"]:
        return result("Date mismatch", books, portal, f"2B date {portal['date']:%d-%m-%Y}")
    return result("Matched", books, portal)


def reconcile(register, statement):
    portal = {key: resolve(lines)[0] for key, lines in group(statement).items()}
    books, book_duplicates = {}, []
    for key, lines in group(register).items():
        books[key], repeats = resolve(lines, portal.get(key))
        book_duplicates += repeats
    rows = [compare(books[key], portal[key]) for key in books if key in portal]

    only_books = [r for key, r in books.items() if key not in portal]
    only_portal = [r for key, r in portal.items() if key not in books]
    for record in only_books:
        similar = [p for p in only_portal if p["gstin"] == record["gstin"]
                   and close(p["taxable"], record["taxable"]) and close(tax(p), tax(record))]
        if len(similar) == 1:
            only_portal.remove(similar[0])
            rows.append(result("Check invoice number", record, similar[0], f"2B number {similar[0]['invoice']}"))
        else:
            rows.append(result("Not in GSTR-2B", record, None))
    rows += [result("Not in books", None, record) for record in only_portal]
    rows += [result("Duplicate in books", record, None) for record in book_duplicates]

    order = list(ACTIONS)[::-1]
    rows.sort(key=lambda r: (r["status"] == "Matched", order.index(r["status"]), r["gstin"], r["invoice"]))

    summary = []
    for status in ACTIONS:
        found = [r for r in rows if r["status"] == status]
        if found:
            summary.append({
                "status": status, "count": len(found),
                "books_tax": f"{sum((Decimal(r['books_tax'] or 0) for r in found), Decimal('0')):.2f}",
                "portal_tax": f"{sum((Decimal(r['portal_tax'] or 0) for r in found), Decimal('0')):.2f}",
            })
    return {"summary": summary, "rows": rows}
