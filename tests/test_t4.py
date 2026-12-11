"""
Teammate 4 tests: lakh format, month labels, Roman Urdu twins, loan-file look.
Run from the repo root:  py -m unittest discover -s tests -v
"""
import csv
import json
import os
import sys
import unittest
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DEMO = os.path.join(ROOT, "demo-data")

from logic.books.books import build_books  # noqa: E402
from logic.books.integrity import check_statement  # noqa: E402
from logic.parsers.parsers import bank_rows_to_transactions, parse_khata_csv, parse_whatsapp  # noqa: E402
from logic.report.report import PLAIN_NAMES, _lakh, _month_label, _rs, render_report  # noqa: E402
from logic.score.score import score  # noqa: E402

TODAY = date(2026, 12, 11)  # the demo day; keeps the 12-month window fixed
PROFILE = {"shop_name": "Al-Noor General Store", "owner": "Bilal Khan", "city": "Swabi",
           "business_type": "Kiryana (grocery) shop", "phone": "", "note": "Trading since Mar 2026"}


def read(name):
    with open(os.path.join(DEMO, name), encoding="utf-8") as f:
        return f.read()


def al_noor(bank_file="truth/bank-rows.json"):
    """All four demo files (khata CSV, WhatsApp, bank statement, khata photo), all confirmed."""
    kh = parse_khata_csv(read("khata.csv"))
    wa = parse_whatsapp(read("whatsapp-orders.txt"), shop_names=("Al-Noor",))
    bk = bank_rows_to_transactions(json.loads(read(bank_file)))
    # The photo is read by the AI on AWS; here we use its checked answer (the truth file).
    with open(os.path.join(DEMO, "truth", "khata-photo-truth.csv"), encoding="utf-8") as f:
        photo = [{"id": r["id"], "date": r["date"], "amount": float(r["amount"]), "direction": r["direction"],
                  "category": r["category"], "counterparty": r["counterparty"], "description": r["description"],
                  "source": "khata", "verified": False} for r in csv.DictReader(f)]
    txns = kh + wa + bk["transactions"] + photo
    for t in txns:
        t["status"] = "confirmed"
    books = build_books(txns, bk["opening_balance"], bk["closing_balance"])
    return txns, books, score(txns, books, today=TODAY)


def all_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from all_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from all_strings(v)


class TestLakh(unittest.TestCase):
    def test_lakh(self):
        cases = {2514000: "25,14,000", 999: "999", 1000: "1,000", 100000: "1,00,000",
                 12345678: "1,23,45,678", -37667: "-37,667", 0: "0", 1850.4: "1,850"}
        for n, want in cases.items():
            self.assertEqual(_lakh(n), want, n)

    def test_rs(self):
        self.assertEqual(_rs(2514000), "Rs 25,14,000")
        self.assertEqual(_rs(None), "-")
        self.assertEqual(_rs("abc"), "-")

    def test_month_label(self):
        self.assertEqual(_month_label("2026-09"), "Sep 2026")
        self.assertEqual(_month_label("2026-01"), "Jan 2026")
        for odd in ("bad", "2026-13", "", "2026-9"):
            self.assertEqual(_month_label(odd), odd)


class TestScoreRomanUrdu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.txns, cls.books, cls.s = al_noor()

    def test_al_noor_still_60(self):
        self.assertEqual(self.s["score"], 60)
        self.assertEqual(self.s["band"], "Almost ready")

    def test_factor_names_unchanged(self):
        self.assertEqual([f["name"] for f in self.s["factors"]], list(PLAIN_NAMES))

    def test_every_factor_has_roman_urdu(self):
        for f in self.s["factors"]:
            self.assertTrue(f["reason_ru"].strip(), f["name"])
            self.assertTrue(f["how_to_improve_ru"].strip(), f["name"])

    def test_notes_and_disclaimer(self):
        self.assertEqual(len(self.s["notes_ru"]), len(self.s["notes"]))
        self.assertTrue(self.s["disclaimer_ru"].strip())
        # with old records there is a note, and it has a twin
        old = [{"date": f"2021-{m:02d}-05", "amount": 1000, "direction": "in", "source": "khata", "status": "confirmed"}
               for m in range(1, 4)]
        recent = [{"date": f"2026-{m:02d}-05", "amount": 1000, "direction": "in", "source": "khata", "status": "confirmed"}
                  for m in range(6, 12)]
        for txns in (old, old + recent):
            s = score(txns, build_books(txns), today=TODAY)
            self.assertTrue(s["notes"])
            self.assertEqual(len(s["notes_ru"]), len(s["notes"]))

    def test_twins_on_every_path(self):
        cases = [
            [],  # nothing at all
            [{"date": "2019-03-01", "amount": 500, "direction": "in", "source": "khata", "status": "confirmed"}],  # all old
            [{"date": "2027-03-01", "amount": 500, "direction": "in", "source": "bank", "status": "confirmed"}],  # future
        ]
        for txns in cases:
            s = score(txns, build_books(txns), today=TODAY)
            for f in s["factors"]:
                self.assertTrue(f["reason_ru"].strip() and f["how_to_improve_ru"].strip(), (txns, f["name"]))
            self.assertEqual(len(s["notes_ru"]), len(s["notes"]))

    def test_tampered_statement_text(self):
        _, _, s = al_noor("truth/bank-rows-tampered.json")
        dq = [f for f in s["factors"] if f["name"] == "Data quality"][0]
        self.assertIn("(-5)", dq["reason"])
        self.assertIn("(-5)", dq["reason_ru"])

    def test_never_rejected_and_no_month_s(self):
        for txns in (self.txns, []):
            s = score(txns, build_books(txns), today=TODAY)
            for text in all_strings(s):
                self.assertNotIn("reject", text.lower())
                self.assertNotIn("month(s)", text)


class TestIntegrityRomanUrdu(unittest.TestCase):
    def line(self, amount, direction):
        return {"amount": amount, "direction": direction, "source": "bank"}

    def test_message_ru_on_every_path(self):
        passed = check_statement(100, [self.line(50, "in")], 150)
        failed = check_statement(100, [self.line(50, "in")], 3000150)
        missing = check_statement(None, [self.line(50, "in")], 150)
        self.assertTrue(passed["passed"])
        self.assertFalse(failed["passed"])
        for r in (passed, failed, missing):
            self.assertTrue(r["message_ru"].strip())
        self.assertIn("Rs 30,00,000", failed["message_ru"])   # lakh format
        self.assertIn("Rs 3,000,000", failed["message"])      # English message unchanged (pitch shows it)
        self.assertTrue(build_books([])["integrity"]["message_ru"].strip())


class TestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.txns, cls.books, cls.s = al_noor()
        cls.html = render_report(PROFILE, cls.books, cls.s, cls.txns)

    def test_lakh_amounts_and_months(self):
        self.assertIn(_rs(self.books["totals"]["money_in"]), self.html)
        self.assertRegex(self.html, r"Rs \d{1,2},\d{2},\d{3}")   # e.g. Rs 4,22,050
        self.assertIn("Sep 2026", self.html)
        self.assertNotIn("2026-09", self.html)

    def test_look_and_labels(self):
        self.assertNotIn("#e8870e", self.html)
        self.assertIn("#1d5c46", self.html)
        self.assertIn("#c2413a", self.html)
        self.assertIn("DEMO", self.html)
        self.assertIn("Demo: fictional data", self.html)
        self.assertIn("not a credit decision", self.html)
        self.assertNotIn("reject", self.html.lower())

    def test_four_sections_and_plain_names(self):
        for heading in ("1.</span> Cover", "2.</span> Books", "3.</span> Score", "4.</span> Sources"):
            self.assertIn(heading, self.html)
        for tech, plain in PLAIN_NAMES.items():
            self.assertIn(plain, self.html)
            self.assertIn(tech, self.html)
        self.assertIn("How to improve", self.html)

    def test_profile_note_and_phone(self):
        self.assertIn("Trading since Mar 2026", self.html)
        self.assertNotIn("Phone:", self.html)  # empty phone is hidden
        html = render_report({**PROFILE, "phone": "0300-0000000 <x>"}, self.books, self.s, self.txns)
        self.assertIn("Phone: 0300-0000000 &lt;x&gt;", html)

    def test_empty_report_does_not_crash(self):
        html = render_report({}, build_books([]), score([], build_books([]), today=TODAY), [])
        self.assertIn("No confirmed transactions yet", html)


if __name__ == "__main__":
    unittest.main()
