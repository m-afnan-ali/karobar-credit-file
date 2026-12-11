"""
Parser tests on the real (fictional) demo files in demo-data/, checked against demo-data/truth/.
Run from the repo root:  py -m unittest discover -s tests -v
"""
import csv
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
DEMO = os.path.join(ROOT, "demo-data")

from logic.parsers.parsers import (  # noqa: E402
    CATEGORIES, bank_rows_to_transactions, parse_amount, parse_date, parse_khata_csv, parse_whatsapp,
)
from logic.books.books import build_books  # noqa: E402
from logic.books.integrity import check_statement  # noqa: E402
from logic.score.score import score  # noqa: E402

FIELDS = {"id", "date", "amount", "direction", "category", "counterparty", "description",
          "source", "source_file", "confidence", "verified", "status"}


def read(name):
    with open(os.path.join(DEMO, name), encoding="utf-8") as f:
        return f.read()


def truth(name):
    with open(os.path.join(DEMO, "truth", name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def key(t):
    return (t["date"], float(t["amount"]), t["direction"])


class TestHelpers(unittest.TestCase):
    def test_amounts(self):
        for text in ("1,850", "Rs 1850/-", "1850 rupay", "Rs. 1,850.00"):
            self.assertEqual(parse_amount(text), 1850, text)

    def test_dates_are_day_first(self):
        self.assertEqual(parse_date("03/11/2026"), "2026-11-03")  # 3 November, not March 11


class TestDemoFiles(unittest.TestCase):
    def check_fields(self, txns):
        for t in txns:
            self.assertTrue(FIELDS <= set(t), t)
            self.assertGreater(t["amount"], 0)
            self.assertIn(t["direction"], ("in", "out"))
            self.assertIn(t["category"], CATEGORIES)

    def test_khata_matches_truth(self):
        got = parse_khata_csv(read("khata.csv"))
        want = [t for t in truth("khata-truth.csv") if t["direction"] != "excluded"]
        self.check_fields(got)
        self.assertEqual(sorted(map(key, got)), sorted(map(key, want)))
        # udhaar given is credit, not cash: it never reaches the books
        self.assertFalse(any("udhaar given" in t["description"] for t in got))
        cats = {(t["date"], float(t["amount"])): t["category"] for t in got}
        wrong = [t for t in want if cats.get((t["date"], float(t["amount"]))) != t["category"]]
        self.assertEqual(wrong, [], "categories differ from truth")

    def test_whatsapp_matches_truth(self):
        got = parse_whatsapp(read("whatsapp-orders.txt"), shop_names=("Al-Noor",))
        self.check_fields(got)
        self.assertEqual(sorted(map(key, got)), sorted(map(key, truth("whatsapp-truth.csv"))))
        # chit-chat and the price quote ("560 rs per kg hai") are not sales
        self.assertNotIn(560, [t["amount"] for t in got])

    def test_bank_rows_match_truth_and_add_up(self):
        parsed = bank_rows_to_transactions(json.loads(read("truth/bank-rows.json")))
        got = parsed["transactions"]
        self.check_fields(got)
        self.assertEqual(sorted(map(key, got)), sorted(map(key, truth("bank-truth.csv"))))
        result = check_statement(parsed["opening_balance"], got, parsed["closing_balance"])
        self.assertTrue(result["passed"], result)
        self.assertTrue(all(t["verified"] for t in got))

    def test_tampered_statement_is_caught(self):
        parsed = bank_rows_to_transactions(json.loads(read("truth/bank-rows-tampered.json")))
        result = check_statement(parsed["opening_balance"], parsed["transactions"], parsed["closing_balance"])
        self.assertTrue(result["checked"])
        self.assertFalse(result["passed"])
        self.assertEqual(abs(result["difference"]), 30000)

    def test_six_months_score_lands_in_almost_ready(self):
        kh = parse_khata_csv(read("khata.csv"))
        wa = parse_whatsapp(read("whatsapp-orders.txt"), shop_names=("Al-Noor",))
        bk = bank_rows_to_transactions(json.loads(read("truth/bank-rows.json")))
        txns = kh + wa + bk["transactions"]
        for t in txns:
            t["status"] = "confirmed"
        books = build_books(txns, opening_balance=bk["opening_balance"], closing_balance=bk["closing_balance"])
        self.assertEqual(len(books["months"]), 6)  # Jun - Nov
        self.assertTrue(books["integrity"]["passed"])
        result = score(txns, books)
        self.assertGreaterEqual(result["score"], 50)
        self.assertLess(result["score"], 75)
        self.assertEqual(result["band"], "Almost ready")


if __name__ == "__main__":
    unittest.main()
