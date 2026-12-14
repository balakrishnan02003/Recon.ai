"""Run:  python -m unittest tests.test_recon"""
import json
import unittest
from pathlib import Path

from gst import recon
from gst.law import split_pages, wanted_refs

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def sample(name):
    return recon.load(name, (SAMPLES / name).read_bytes(), [])


class Reconcile(unittest.TestCase):
    def test_samples(self):
        found = recon.reconcile(sample("purchase_register.csv"), sample("gstr2b.csv"))
        status = {(r["invoice"], r["status"]) for r in found["rows"]}
        self.assertEqual(status, {
            ("INV/001", "Matched"), ("INV/002", "Amount mismatch"), ("DS-107", "Check invoice number"),
            ("DS-110", "Not in GSTR-2B"), ("EX/44", "Matched"), ("EX/44", "Duplicate in books"),
            ("EX/51", "Not in books")})

    def test_portal_json_and_blocked_credit(self):
        data = {"data": {"docdata": {"b2b": [{"ctin": "29ABCDE1234F1Z5", "trdnm": "S", "inv": [
            {"inum": "1", "dt": "05-11-2026", "txval": 100, "cgst": 9, "sgst": 9, "itcavl": "N"}]}]}}}
        portal = recon.load("2b.json", json.dumps(data).encode(), [])
        books = recon.load("p.csv", b"GSTIN,Invoice No,Taxable Value,CGST,SGST\n29ABCDE1234F1Z5,001,100,9,9\n", [])
        self.assertEqual(recon.reconcile(books, portal)["rows"][0]["status"], "ITC not available")

    def test_identical_lines_that_add_up_are_not_duplicates(self):
        header = b"GSTIN,Invoice No,Taxable Value,CGST,SGST\n"
        line = b"29ABCDE1234F1Z5,1,50,4.5,4.5\n"
        books = recon.load("p.csv", header + line + line, [])
        portal = recon.load("2b.csv", header + b"29ABCDE1234F1Z5,1,100,9,9\n", [])
        self.assertEqual([r["status"] for r in recon.reconcile(books, portal)["rows"]], ["Matched"])

    def test_skipped_rows_are_reported(self):
        warnings = []
        recon.load("p.csv", b"GSTIN,Invoice No,CGST\n29ABCDE1234F1Z5,1,9\n,C-19,0\nUnregistered,C-20,0\n", warnings)
        self.assertIn("2 row(s) not reconciled", warnings[0])

    def test_two_header_rows(self):
        rows = [["GSTR-2B"], ["GSTIN of supplier", "Invoice details", "", "Tax Amount", ""],
                ["", "Invoice number", "Invoice Date", "Central Tax(\u20b9)", "State/UT Tax(\u20b9)"],
                ["29ABCDE1234F1Z5", "A1", "01-11-2026", "9", "9"]]
        self.assertEqual(recon.records_from_rows(rows)[0]["invoice"], "A1")

    def test_bad_files_are_explained(self):
        for name, content in [("a.csv", b"x,y\n1,2\n"), ("a.pdf", b""), ("a.xlsx", b"no"),
                              ("a.csv", b"GSTIN,Invoice No,CGST\n29ABCDE1234F1Z5,1,abc\n")]:
            with self.assertRaises(recon.FileError):
                recon.load(name, content, [])


class LawSplitting(unittest.TestCase):
    def test_sections_keep_page_and_document(self):
        pages = ["The Central Goods and Services Tax Act, 2017",
                 "Ch-V : Input Tax Credit\nSection 17. Blocked credits.- \n" + "credit shall not be available " * 5]
        chunk = split_pages(pages, "file")[0]
        self.assertEqual((chunk["doc"], chunk["ref"], chunk["title"], chunk["page"]),
                         ("The Central Goods and Services Tax Act, 2017", "Section 17", "Blocked credits", 2))

    def test_rule_headings_are_not_mistaken_for_page_headers(self):
        pages = ["Ch-V : Input Tax Credit\nRules 36-45\nRule 37. Reversal of credit.- \n" + "the recipient shall pay " * 6]
        self.assertEqual(split_pages(pages, "file")[0]["ref"], "Rule 37")

    def test_refs_in_question(self):
        self.assertEqual(wanted_refs("what does section 17(5) and rule 36 say"), ["Section 17", "Rule 36"])


if __name__ == "__main__":
    unittest.main()
