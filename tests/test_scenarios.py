"""
Messy real-world scenarios: date formats, old and mixed-year records, every WhatsApp export style,
Roman Urdu / Urdu text, odd CSV layouts, different statement layouts, re-uploads.
Run from the repo root:  py -m unittest discover -s tests -v
"""
import json
import os
import sys
import unittest
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from logic.books.books import build_books  # noqa: E402
from logic.books.integrity import check_statement, combine_statements  # noqa: E402
from logic.parsers.parsers import (  # noqa: E402
    bank_rows_to_transactions, date_warnings, normalize_ai_items, parse_amount, parse_date,
    parse_khata_csv, parse_whatsapp,
)
from logic.score.score import score  # noqa: E402
import test_all  # noqa: E402  (fake AWS clients + the handler)

TODAY = date(2026, 12, 12)


def tuples(txns):
    return [(t["date"], t["amount"], t["direction"]) for t in txns]


class TestDates(unittest.TestCase):
    def test_formats(self):
        cases = {
            "03/11/2026": "2026-11-03", "3/11/26": "2026-11-03", "03-11-2026": "2026-11-03", "03.11.2026": "2026-11-03",
            "2026-11-03": "2026-11-03", "2026/11/03": "2026-11-03", "3 Nov 2026": "2026-11-03", "03-Nov-26": "2026-11-03",
            "Nov 3, 2026": "2026-11-03", "3rd Nov 2026": "2026-11-03", "3 November, 2026": "2026-11-03",
            "03/11/2026 14:22": "2026-11-03", "۰۳/۱۱/۲۰۲۶": "2026-11-03", "46329": "2026-11-03",
            "11/30/2026": "2026-11-30",  # can only be month/day
            "15/08/2021": "2021-08-15", "31/02/2026": None, "": None, "kal": None,
        }
        for raw, want in cases.items():
            self.assertEqual(parse_date(raw), want, raw)

    def test_month_first_file(self):
        self.assertEqual(parse_date("11/3/2026", "mdy"), "2026-11-03")


class TestAmounts(unittest.TestCase):
    def test_words_and_scripts(self):
        cases = {"Rs. 1,850.00": 1850, "1,85,000": 185000, "PKR 1850": 1850, "1.5 lakh": 150000, "2 hazar": 2000,
                 "12k": 12000, "2.5 lac": 250000, "1 crore": 10000000, "۱۸۵۰": 1850, "Rs 1850/-": 1850,
                 "(1,850)": 1850, "1,850.50 Cr": 1850.5, "15,000.00 Cr": 15000}
        for raw, want in cases.items():
            self.assertEqual(parse_amount(raw), want, raw)


class TestWhatsApp(unittest.TestCase):
    def wa(self, text, shop=("Al-Noor",)):
        return tuples(parse_whatsapp(text, shop_names=shop))

    def test_export_styles(self):
        android12 = "03/11/2026, 10:42 pm - Aslam: 5 kg cheeni\n03/11/2026, 10:45 pm - Al-Noor: ok 1850 rupay\n"
        ios = "[03/11/2026, 10:42:11 PM] Aslam: 5 kg cheeni\n[03/11/2026, 10:45:02 PM] Al-Noor: ok 1850 rupay\n"
        ios_nnbsp = "‎[03/11/2026, 10:42:11 PM] Aslam: cheeni\n‎[03/11/2026, 10:45:02 PM] Al-Noor: ok 1850 rupay\n"
        for text in (android12, ios, ios_nnbsp):
            self.assertEqual(self.wa(text), [("2026-11-03", 1850, "in")])

    def test_us_locale_export_dates(self):
        text = "11/3/26, 10:42 PM - Aslam: cheeni\n11/3/26, 10:45 PM - Al-Noor: ok 1850 rupay\n11/28/26, 9:00 AM - Al-Noor: total Rs 700\n"
        self.assertEqual(self.wa(text), [("2026-11-03", 1850, "in"), ("2026-11-28", 700, "in")])

    def test_roman_urdu_and_urdu_amounts(self):
        text = ("03/11/2026, 10:42 - Haji Sahib: pura maal chahiye\n03/11/2026, 10:45 - Al-Noor: total 1.5 lakh rupay\n"
                "04/11/2026, 10:45 - Al-Noor: 2 hazar rupay\n05/11/2026, 10:45 - Al-Noor: ٹھیک ہے 1850 روپے\n"
                "06/11/2026, 10:45 - Al-Noor: کل ۲۵۰۰ روپے\n07/11/2026, 10:45 - Al-Noor: ok 900\n")
        self.assertEqual(self.wa(text), [("2026-11-03", 150000, "in"), ("2026-11-04", 2000, "in"), ("2026-11-05", 1850, "in"),
                                         ("2026-11-06", 2500, "in"), ("2026-11-07", 900, "in")])

    def test_not_sales(self):
        text = ("03/11/2026, 10:40 - Messages and calls are end-to-end encrypted. No one outside of this chat can read them.\n"
                "03/11/2026, 10:42 - Aslam: <Media omitted>\n03/11/2026, 10:43 - Aslam: This message was deleted\n"
                "03/11/2026, 10:44 - Al-Noor: ghee 560 rs per kg hai\n03/11/2026, 10:45 - Al-Noor: 10 kg aata 1250 rs ka hai, lena hai?\n"
                "03/11/2026, 10:46 - Al-Noor: dukaan 8 baje khulti hai, 5 kg ka thaila\n"
                "03/11/2026, 10:47 - Al-Noor: 1850 rs udhaar mein likh diya\n03/11/2026, 10:48 - Al-Noor: ok 300 rupay\n")
        self.assertEqual(self.wa(text), [("2026-11-03", 300, "in")])

    def test_shop_pays_and_refunds_are_money_out(self):
        text = ("05/11/2026, 10:00 - Al-Noor: Yousaf bhai 38500 rs transfer kar diye maal ke\n"
                "06/11/2026, 10:00 - Al-Noor: aap ke 500 rs wapis kar diye, ghee kharab tha\n"
                "07/11/2026, 10:00 - Al-Noor: ok bhej diya 540 + 120 = 660/-\n")
        got = parse_whatsapp(text, shop_names=("Al-Noor",))
        self.assertEqual(tuples(got), [("2026-11-05", 38500, "out"), ("2026-11-06", 500, "out"), ("2026-11-07", 660, "in")])
        self.assertEqual(got[0]["category"], "stock_purchase")

    def test_no_double_count_when_shop_unknown(self):
        text = "12/11/2026, 19:05 - Aslam: 1850 rs jazzcash kar diya\n12/11/2026, 19:07 - Bilal Khan: mil gaya 1850 rs shukriya\n"
        self.assertEqual(self.wa(text, shop=("Al-Noor",)), [("2026-11-12", 1850, "in")])

    def test_mixed_years_out_of_order(self):
        text = "15/08/2021, 10:45 - Al-Noor: ok 500 rupay\n03/11/2026, 10:45 - Al-Noor: ok 1850 rupay\n02/01/2024, 10:45 - Al-Noor: ok 900 rs\n"
        self.assertEqual(sorted(self.wa(text)), [("2021-08-15", 500, "in"), ("2024-01-02", 900, "in"), ("2026-11-03", 1850, "in")])


class TestKhataCsv(unittest.TestCase):
    def kc(self, text):
        return [(t["date"], t["amount"], t["direction"], t["category"]) for t in parse_khata_csv(text)]

    def test_layouts(self):
        one = [("2026-11-03", 1850, "in", "sales")]
        self.assertEqual(self.kc("﻿date,customer,item,amount,type\r\n03/11/2026,Aslam,cheeni,1850,payment received\r\n"), one)
        self.assertEqual(self.kc("date;customer;item;amount;type\n03/11/2026;Aslam;cheeni;1850;payment received\n"), one)
        self.assertEqual(self.kc("Al-Noor Khata 2026,,,,\n,,,,\ndate,customer,item,amount,type\n03/11/2026,Aslam,cheeni,1850,sale\n"), one)
        self.assertEqual(self.kc("date\titem\tamount\n03/11/2026\tnaqad bikri\t1850\n"), one)

    def test_roman_urdu_headers_and_types(self):
        got = self.kc("Tareekh,Naam,Tafseel,Raqam,Qisam\n03/11/2026,Aslam,cheeni,\"1,850\",wasooli\n04/11/2026,Yousaf,maal,38500,khareed\n")
        self.assertEqual(got, [("2026-11-03", 1850, "in", "sales"), ("2026-11-04", 38500, "out", "stock_purchase")])

    def test_in_out_columns(self):
        want = [("2026-11-03", 14250, "in", "sales"), ("2026-11-04", 9860, "out", "utilities")]
        self.assertEqual(self.kc("Tareekh,Tafseel,Aamad,Kharch\n03/11/2026,Naqad bikri,14250,\n04/11/2026,Bijli ka bill,,9860\n"), want)
        self.assertEqual(self.kc("date,details,jama,naam\n03/11/2026,naqad bikri,14250,\n04/11/2026,bijli bill,,9860\n"), want)

    def test_no_type_column_and_signed_amounts(self):
        got = self.kc("date,item,amount\n03/11/2026,naqad bikri,14250\n04/11/2026,dukaan ka kiraya,25000\n05/11/2026,misc,-700\n")
        self.assertEqual(got, [("2026-11-03", 14250, "in", "sales"), ("2026-11-04", 25000, "out", "rent"),
                               ("2026-11-05", 700, "out", "other")])

    def test_dates_iso_excel_and_month_first_file(self):
        got = self.kc("date,item,amount,type\n2026-11-03,a,100,sale\n46330,b,200,sale\n")
        self.assertEqual([g[0] for g in got], ["2026-11-03", "2026-11-04"])
        got = self.kc("date,item,amount,type\n11/3/2026,a,100,sale\n11/28/2026,b,200,sale\n")
        self.assertEqual([g[0] for g in got], ["2026-11-03", "2026-11-28"])

    def test_udhaar_given_skipped_but_repayment_counts(self):
        got = self.kc("date,customer,item,amount,type\n01/11/2026,Naveed,aata,1550,udhaar given\n"
                      "09/11/2026,Naveed,udhaar wapsi,1550,payment received\n")
        self.assertEqual(got, [("2026-11-09", 1550, "in", "sales")])

    def test_total_and_label_rows_ignored(self):
        got = self.kc("date,item,amount\n03/11/2026,sale,100\n,KUL / TOTAL,100\nDEMO DATA - fictional,,\n")
        self.assertEqual(len(got), 1)

    def test_duplicate_rows_kept_but_flagged(self):
        got = parse_khata_csv("date,item,amount,type\n03/11/2019,a,100,sale\n03/11/2019,a,100,sale\n")
        self.assertEqual(len(got), 2)
        self.assertNotEqual(got[0]["id"], got[1]["id"])
        self.assertLessEqual(got[1]["confidence"], 0.6)


class TestStatements(unittest.TestCase):
    def bk(self, rows):
        r = bank_rows_to_transactions(rows)
        return tuples(r["transactions"]), r["opening_balance"], r["closing_balance"]

    def test_layouts(self):
        want = ([("2026-11-02", 5000, "in"), ("2026-11-03", 2000, "out")], 10000, 13000)
        layouts = [
            [["Txn Date", "Particulars", "Withdrawal", "Deposit", "Balance"], ["01-Nov-2026", "Opening Balance", "", "", "10,000.00"],
             ["02-Nov-2026", "Cash dep", "", "5,000.00", "15,000.00"], ["03-Nov-2026", "ATM", "2,000.00", "", "13,000.00"]],
            [["Date", "Description", "Amount", "Balance"], ["02/11/2026", "Cash dep", "5,000.00", "15,000.00"],
             ["03/11/2026", "ATM", "-2,000.00", "13,000.00"]],
            [["Date", "Narration", "Amount", "Dr/Cr", "Balance"], ["02/11/2026", "Cash dep", "5,000.00", "CR", "15,000.00"],
             ["03/11/2026", "ATM", "2,000.00", "DR", "13,000.00"]],
            [["Date", "Description", "Debit", "Credit", "Balance"], ["02/11/2026", "dep", "", "5,000.00", "15,000.00 Cr"],
             ["Date", "Description", "Debit", "Credit", "Balance"], ["03/11/2026", "ATM", "2,000.00", "", "13,000.00 Cr"]],
        ]
        for rows in layouts:
            self.assertEqual(self.bk(rows), want, rows[0])

    def test_wallet(self):
        got = self.bk([["Date & Time", "Transaction Type", "Amount Out", "Amount In", "Balance"],
                       ["02/11/2026 10:22", "Receive Money", "", "1,850", "3,850"], ["03/11/2026 11:00", "Bill Payment", "900", "", "2,950"]])
        self.assertEqual(got, ([("2026-11-02", 1850, "in"), ("2026-11-03", 900, "out")], 2000, 2950))

    def test_combine_statements(self):
        oct_ = {"opening_balance": 100, "closing_balance": 150, "period_start": "2026-10-01", "period_end": "2026-10-31"}
        nov = {"opening_balance": 150, "closing_balance": 120, "period_start": "2026-11-01", "period_end": "2026-11-30"}
        wallet = {"opening_balance": 10, "closing_balance": 30, "period_start": "2026-11-01", "period_end": "2026-11-30"}
        self.assertEqual(combine_statements([nov, oct_]), (100, 120))               # chained months
        self.assertEqual(combine_statements([oct_, nov, wallet]), (110, 150))       # plus a second account
        self.assertEqual(combine_statements([nov, dict(nov)]), (150, 120))          # same statement twice
        self.assertEqual(combine_statements([]), (None, None))


class TestOldAndMixedRecords(unittest.TestCase):
    def make(self, months_and_amounts):
        txns = []
        for m, amt in months_and_amounts:
            txns.append({"date": f"{m}-05", "amount": amt, "direction": "in", "category": "sales", "source": "khata", "status": "confirmed"})
            txns.append({"date": f"{m}-20", "amount": amt * 0.8, "direction": "out", "category": "stock_purchase", "source": "khata", "status": "confirmed"})
        return txns

    def test_only_last_12_months_count(self):
        old = self.make([(f"2019-{m:02d}", 1000) for m in range(1, 13)])
        s_old = score(old, build_books(old), today=TODAY)
        rec = [f for f in s_old["factors"] if f["name"] == "Record length"][0]
        self.assertEqual(rec["points"], 0)
        self.assertIn("2019-12", rec["how_to_improve"])
        self.assertTrue(s_old["notes"])

        recent = self.make([(f"2026-{m:02d}", 1000) for m in range(1, 13)])
        s_new = score(recent, build_books(recent), today=TODAY)
        self.assertEqual([f for f in s_new["factors"] if f["name"] == "Record length"][0]["points"], 20)  # Jan-Dec 2026 = 12 months
        self.assertGreater(s_new["score"], s_old["score"])

    def test_mixed_old_and_new(self):
        txns = self.make([("2021-03", 900), ("2021-04", 900)] + [(f"2026-{m:02d}", 1000) for m in range(6, 12)])
        s = score(txns, build_books(txns), today=TODAY)
        rec = [f for f in s["factors"] if f["name"] == "Record length"][0]
        self.assertEqual(rec["points"], 12)  # 6 recent months
        self.assertIn("older month", rec["reason"])

    def test_gaps_are_reported(self):
        txns = self.make([("2026-06", 1000), ("2026-07", 1000), ("2026-10", 1000), ("2026-11", 1000)])
        rec = [f for f in score(txns, build_books(txns), today=TODAY)["factors"] if f["name"] == "Record length"][0]
        self.assertIn("2026-08", rec["reason"])

    def test_date_warnings(self):
        txns = [{"date": "2019-01-01"}, {"date": "2031-01-01", "confidence": 0.9}, {"date": None}, {"date": "2026-11-01"}]
        w = " ".join(date_warnings(txns, today=TODAY))
        self.assertIn("future", w)
        self.assertIn("2 years old", w)
        self.assertIn("no readable date", w)
        self.assertEqual(txns[1]["confidence"], 0.5)


class TestAiOutput(unittest.TestCase):
    def test_messy_ai_rows(self):
        items = [
            {"date": "01/12/2026", "amount": "14,250", "direction": "in", "description": "Naqad bikri"},
            {"date": "2026-12-02", "amount": None, "direction": "out", "description": "Rickshaw kiraya"},
            {"date": None, "amount": 600, "direction": "out", "description": ""},
            {"date": "2026-12-03", "amount": 1550, "direction": "in", "description": "Naveed udhaar wapsi"},
            {"date": "2026-12-03", "amount": 900, "direction": "out", "description": "Tariq udhaar diya"},
            {"date": None, "amount": 15850, "direction": "in", "description": "KUL / TOTAL"},
            "garbage", {"date": "2026-12-04", "amount": "1.5 lakh", "direction": "sideways", "description": "maal"},
        ]
        got = normalize_ai_items(items)
        self.assertEqual(tuples(got), [("2026-12-01", 14250, "in"), ("2026-12-02", 600, "out"),
                                       ("2026-12-03", 1550, "in"), ("2026-12-04", 150000, "in")])
        self.assertEqual(got[1]["category"], "other")  # rickshaw fare is not shop rent


class TestApiScenarios(test_all.TestHandler):
    """Through the real handler with fake AWS: re-uploads and the tampered statement."""

    def confirm_file(self, name, data, ctype, kind):
        key = self.upload(name, data, ctype)
        code, r = test_all.call("POST", "/extract", {"business_id": "alnoor", "key": key, "kind": kind})
        self.assertEqual(code, 200, r)
        return key, r

    def test_reupload_same_file_does_not_double(self):
        csv_text = "date,item,amount,type\n03/11/2026,naqad bikri,14250,payment received\n04/11/2026,kiraya,25000,expense\n"
        for _ in range(2):
            _, r = self.confirm_file("khata.csv", csv_text.encode(), "text/csv", "khata_csv")
            code, _ = test_all.call("POST", "/confirm", {"business_id": "alnoor", "transactions": r["transactions"]})
            self.assertEqual(code, 200)
        code, books = test_all.call("GET", "/books", query={"business_id": "alnoor"})
        self.assertEqual(books["totals"]["transactions"], 2)
        self.assertEqual(books["totals"]["money_in"], 14250)

    def test_tampered_statement_only_extracted_does_not_break_books(self):
        _, good = self.confirm_file("bank.pdf", b"%PDF-1.4 good", "application/pdf", "bank_pdf")
        test_all.call("POST", "/confirm", {"business_id": "alnoor", "transactions": good["transactions"]})
        original = list(test_all.BANK_ROWS)
        try:  # the tampered copy: one deposit changed, so it no longer adds up
            tampered = [list(r) for r in original]
            for r in tampered:
                if r[3] and r[3] not in ("Credit",):
                    r[3] = str(parse_amount(r[3]) + 30000)
                    break
            test_all.BANK_ROWS[:] = tampered
            _, bad = self.confirm_file("bank-tampered.pdf", b"%PDF-1.4 bad", "application/pdf", "bank_pdf")
        finally:
            test_all.BANK_ROWS[:] = original
        self.assertFalse(bad["integrity"]["passed"])
        code, books = test_all.call("GET", "/books", query={"business_id": "alnoor"})
        self.assertTrue(books["integrity"]["passed"], books["integrity"])  # not confirmed, so not used


if __name__ == "__main__":
    unittest.main()


class TestCaseInsensitive(unittest.TestCase):
    """Every keyword must work in UPPER, lower and mIxEd case (owners type however they like)."""

    VARIANTS = (str.upper, str.lower, str.swapcase, str.title)

    def same_for_all_cases(self, fn, text):
        base = fn(text)
        self.assertTrue(base, "baseline produced nothing")
        for v in self.VARIANTS:
            self.assertEqual(fn(v(text)), base, v.__name__)

    def test_whatsapp_keywords(self):
        text = ("03/11/2026, 10:42 - Aslam: 5 kg cheeni bhej do\n03/11/2026, 10:45 - Al-Noor: ok 1850 rupay\n"
                "04/11/2026, 10:45 - Al-Noor: total 1.5 lakh Rs\n05/11/2026, 10:45 - Al-Noor: 2 hazar rupees\n"
                "06/11/2026, 10:45 - Al-Noor: ghee 560 rs per kg hai\n07/11/2026, 10:45 - Al-Noor: 900 rs udhaar mein likh diya\n"
                "08/11/2026, 10:45 - Al-Noor: Yousaf bhai 38500 rs transfer kar diye maal ke\n"
                "09/11/2026, 10:45 - Al-Noor: aap ke 500 rs wapis kar diye\n10/11/2026, 10:45 - Aslam: <Media omitted>\n"
                "11/11/2026, 10:45 - Al-Noor: OK 700\n")
        fn = lambda t: [(x["date"], x["amount"], x["direction"], x["category"]) for x in parse_whatsapp(t, shop_names=("Al-Noor",))]
        self.same_for_all_cases(fn, text)
        self.assertEqual(len(fn(text)), 6)

    def test_khata_keywords_and_headers(self):
        text = ("Tareekh,Naam,Tafseel,Raqam,Qisam\n03/11/2026,Aslam,naqad bikri,1850,payment received\n"
                "04/11/2026,Yousaf,maal,38500,purchase\n05/11/2026,M. Rahim,dukaan ka kiraya,25000,expense\n"
                "06/11/2026,Naveed,aata,1550,udhaar given\n07/11/2026,Naveed,udhaar wapsi,1550,payment received\n"
                "08/11/2026,WAPDA,bijli ka bill,9000,\n09/11/2026,Helper,tankhwah,30000,\n10/11/2026,,Rickshaw kiraya,600,kharch\n"
                ",KUL / TOTAL,99999,\n")
        fn = lambda t: [(x["date"], x["amount"], x["direction"], x["category"]) for x in parse_khata_csv(t)]
        self.same_for_all_cases(fn, text)
        self.assertEqual(len(fn(text)), 7)

    def test_in_out_column_headers(self):
        text = "TAREEKH,TAFSEEL,AAMAD,KHARCH\n03/11/2026,Naqad Bikri,14250,\n04/11/2026,Bijli Ka Bill,,9860\n"
        fn = lambda t: [(x["date"], x["amount"], x["direction"], x["category"]) for x in parse_khata_csv(t)]
        self.same_for_all_cases(fn, text)

    def test_statement_headers_and_markers(self):
        rows = [["Date", "Narration", "Amount", "Dr/Cr", "Balance"], ["01-Nov-2026", "Opening Balance", "", "", "10,000.00"],
                ["02-Nov-2026", "Cash dep", "5,000.00", "Cr", "15,000.00"], ["03-Nov-2026", "ATM cash withdrawal", "2,000.00", "Dr", "13,000.00"],
                ["30-Nov-2026", "Closing Balance", "", "", "13,000.00"]]
        def fn(rs):
            r = bank_rows_to_transactions(rs)
            return [(x["date"], x["amount"], x["direction"], x["category"]) for x in r["transactions"]], r["opening_balance"], r["closing_balance"]
        base = fn(rows)
        self.assertEqual(base[1:], (10000, 13000))
        for v in self.VARIANTS:
            self.assertEqual(fn([[v(c) for c in r] for r in rows]), base, v.__name__)

    def test_dates_amounts_and_categories(self):
        for v in self.VARIANTS:
            self.assertEqual(parse_date(v("3rd Nov 2026")), "2026-11-03")
            self.assertEqual(parse_date(v("nov 3, 2026")), "2026-11-03")
            self.assertEqual(parse_amount(v("1.5 Lakh")), 150000)
            self.assertEqual(parse_amount(v("12K")), 12000)
            self.assertEqual(parse_amount(v("Rs 1850/-")), 1850)
        from logic.books.books import guess_category
        for word, cat in (("Dukaan Ka KIRAYA", "rent"), ("BIJLI bill", "utilities"), ("TANKHWAH", "salary"),
                          ("Yousaf WHOLESALE Traders", "stock_purchase"), ("Rickshaw KIRAYA", "other"), ("GHAR kharch", "owner_withdrawal")):
            self.assertEqual(guess_category(word, "out"), cat, word)

    def test_ai_output(self):
        items = [{"date": "01/12/2026", "amount": "14,250", "direction": "IN", "description": "Naqad Bikri"},
                 {"date": "02/12/2026", "amount": 600, "direction": "Out", "description": "RICKSHAW Kiraya"},
                 {"date": "03/12/2026", "amount": 1550, "direction": "in", "description": "Naveed UDHAAR Wapsi"},
                 {"date": "03/12/2026", "amount": 900, "direction": "OUT", "description": "Tariq Udhaar DIYA"}]
        got = [(t["direction"], t["category"]) for t in normalize_ai_items(items)]
        self.assertEqual(got, [("in", "sales"), ("out", "other"), ("in", "sales")])


class TestApiCase(test_all.TestHandler):
    def test_kind_and_business_id_any_case(self):
        key = self.upload("KHATA.CSV", b"date,item,amount\n03/11/2026,naqad bikri,1850\n", "text/csv")
        code, r = test_all.call("POST", "/extract", {"business_id": "ALNOOR", "key": key, "kind": "Khata_CSV"})
        self.assertEqual(code, 200, r)
        self.assertEqual(r["count"], 1)


class TestAiDates(unittest.TestCase):
    def test_date_as_written_wins_over_ai_conversion(self):
        items = [{"date_text": "01/12/2026", "date": "2026-01-12", "amount": 100, "direction": "in", "description": "sale"},
                 {"date_text": "۰۶/۱۲/۲۰۲۶", "date": None, "amount": 200, "direction": "in", "description": "Counter sale"},
                 {"date": "2026-12-07", "amount": 300, "direction": "in", "description": "no date_text"}]
        self.assertEqual([t["date"] for t in normalize_ai_items(items)], ["2026-12-01", "2026-12-06", "2026-12-07"])


class TestAiTwoColumnForm(unittest.TestCase):
    def test_amount_in_and_out(self):
        items = [{"date_text": "01/12/2026", "description": "Naqad bikri", "amount_in": 14250, "amount_out": None, "confidence": 0.9},
                 {"date_text": "02/12/2026", "description": "Rickshaw kiraya", "amount_in": None, "amount_out": "600", "confidence": 0.9},
                 {"date_text": "04/12/2026", "description": "Ghar kharch - Bilal", "amount_in": None, "amount_out": "5,000"},
                 {"date_text": "05/12/2026", "description": "??", "amount_in": 100, "amount_out": 100}]
        got = normalize_ai_items(items)
        self.assertEqual([(t["date"], t["amount"], t["direction"], t["category"]) for t in got],
                         [("2026-12-01", 14250, "in", "sales"), ("2026-12-02", 600, "out", "other"),
                          ("2026-12-04", 5000, "out", "owner_withdrawal"), ("2026-12-05", 100, "in", "sales")])
        self.assertLessEqual(got[3]["confidence"], 0.5)
        # split rows still repaired in the two-column form
        split = [{"date_text": "02/12/2026", "description": "Rickshaw kiraya", "amount_in": None, "amount_out": None},
                 {"date_text": None, "description": "", "amount_out": 600}]
        self.assertEqual([(t["amount"], t["direction"]) for t in normalize_ai_items(split)], [(600, "out")])


class TestPhotos(unittest.TestCase):
    """Phone photos: big, sideways, or Pillow missing."""

    def jpeg(self, w, h, noisy=True, orientation=None):
        import io as _io
        import random as _r
        from PIL import Image
        img = Image.new("RGB", (w, h), "white")
        if noisy:  # random noise doesn't compress, so the file comes out big like a real camera photo
            img = Image.frombytes("RGB", (w, h), _r.Random(1).randbytes(w * h * 3))
        out = _io.BytesIO()
        exif = Image.Exif()
        if orientation:
            exif[0x0112] = orientation
        img.save(out, "JPEG", quality=95, exif=exif.tobytes())
        return out.getvalue()

    def test_big_phone_photo_is_shrunk(self):
        from PIL import Image
        import io as _io
        big = self.jpeg(4000, 3000)
        self.assertGreater(len(big), test_all.handler.MAX_IMAGE_BYTES)
        data, fmt = test_all.handler._prepare_image(big, "jpeg")
        self.assertEqual(fmt, "jpeg")
        self.assertLessEqual(len(data), test_all.handler.MAX_IMAGE_BYTES)
        self.assertEqual(max(Image.open(_io.BytesIO(data)).size), 2000)

    def test_sideways_photo_is_turned_upright(self):
        from PIL import Image
        import io as _io
        data, _ = test_all.handler._prepare_image(self.jpeg(2000, 1000, noisy=False, orientation=6), "jpeg")
        w, h = Image.open(_io.BytesIO(data)).size
        self.assertGreater(h, w)

    def test_small_photo_sent_as_is(self):
        small = self.jpeg(800, 600, noisy=False)
        self.assertEqual(test_all.handler._prepare_image(small, "jpeg"), (small, "jpeg"))

    def test_without_pillow_big_photo_gets_413(self):
        import builtins
        real_import = builtins.__import__
        def no_pil(name, *a, **k):
            if name == "PIL" or name.startswith("PIL."):
                raise ImportError("no PIL")
            return real_import(name, *a, **k)
        builtins.__import__ = no_pil
        try:
            with self.assertRaises(test_all.handler.ApiError) as cm:
                test_all.handler._prepare_image(b"x" * (test_all.handler.MAX_IMAGE_BYTES + 1), "jpeg")
            self.assertEqual(cm.exception.status, 413)
            self.assertIn("too large", str(cm.exception.message))
            self.assertEqual(test_all.handler._prepare_image(b"tiny", "jpeg"), (b"tiny", "jpeg"))
        finally:
            builtins.__import__ = real_import


class TestBankBalanceMonths(unittest.TestCase):
    def test_balance_only_for_statement_months(self):
        txns = [{"date": "2026-06-05", "amount": 100, "direction": "in", "source": "khata", "status": "confirmed"},
                {"date": "2026-11-05", "amount": 50, "direction": "in", "source": "bank", "status": "confirmed"},
                {"date": "2026-12-05", "amount": 10, "direction": "in", "source": "khata", "status": "confirmed"}]
        months = {m["month"]: m["closing_balance"] for m in build_books(txns, 1000, 1050)["months"]}
        self.assertEqual(months, {"2026-06": None, "2026-11": 1050, "2026-12": None})


class TestCrossSourceDuplicates(unittest.TestCase):
    """A WhatsApp order paid online also appears on the bank statement: flag it, never delete it."""

    def bank(self, d, amt, direction="in", desc="Raast P2M received"):
        return {"date": d, "amount": amt, "direction": direction, "source": "bank", "status": "confirmed", "description": desc}

    def wa(self, d, amt, direction="in"):
        return {"date": d, "amount": amt, "direction": direction, "source": "whatsapp", "status": "draft", "confidence": 0.85}

    def test_rules(self):
        from logic.books.duplicates import flag_bank_duplicates
        confirmed = [self.bank("2026-11-12", 1850), self.bank("2026-11-20", 900, "out"), self.bank("2026-11-25", 3000)]
        new = [self.wa("2026-11-12", 1850),          # same day, same amount -> flagged
               self.wa("2026-11-21", 900),           # same amount but bank line is money OUT -> not flagged
               self.wa("2026-11-28", 3000),          # 3 days apart -> not flagged
               self.wa("2026-11-13", 1850),          # the one bank line is already used up -> not flagged
               self.wa("2026-11-12", 2000)]          # different amount -> not flagged
        matches = flag_bank_duplicates(new, confirmed)
        self.assertEqual([m["line"]["date"] for m in matches], ["2026-11-12"])
        self.assertEqual(new[0]["confidence"], 0.5)
        self.assertEqual([t["confidence"] for t in new[1:]], [0.85] * 4)
        self.assertEqual(len(new), 5)  # nothing deleted

    def test_closest_bank_line_wins_and_drafts_ignored(self):
        from logic.books.duplicates import flag_bank_duplicates
        confirmed = [self.bank("2026-11-10", 500), self.bank("2026-11-12", 500), dict(self.bank("2026-11-12", 700), status="draft")]
        new = [self.wa("2026-11-12", 500), self.wa("2026-11-11", 500), self.wa("2026-11-12", 700)]
        got = [(m["line"]["date"], m["bank"]["date"]) for m in flag_bank_duplicates(new, confirmed)]
        self.assertEqual(got, [("2026-11-12", "2026-11-12"), ("2026-11-11", "2026-11-10")])

    def test_messages(self):
        from logic.books.duplicates import duplicate_warnings, flag_bank_duplicates, bank_overlap_note
        new = [self.wa("2026-11-12", 1850)]
        w = duplicate_warnings(flag_bank_duplicates(new, [self.bank("2026-11-12", 1850)]))
        self.assertIn("1 line(s) may already be in your bank", w[0])
        self.assertIn("Rs 1,850 on 12 Nov", w[1])
        self.assertEqual(duplicate_warnings([]), [])
        note = bank_overlap_note([self.bank("2026-11-12", 1850)], [dict(self.wa("2026-11-12", 1850), status="confirmed")])
        self.assertIn("upload the bank statement first", note[0])


class TestCrossSourceApi(test_all.TestHandler):
    def test_whatsapp_after_bank_is_flagged(self):
        k = self.upload("bank.pdf", b"%PDF-1.4", "application/pdf")
        _, bank = test_all.call("POST", "/extract", {"business_id": "alnoor", "key": k, "kind": "bank_pdf"})
        test_all.call("POST", "/confirm", {"business_id": "alnoor", "transactions": bank["transactions"]})
        dep = next(t for t in bank["transactions"] if t["direction"] == "in")
        d = dep["date"]; chat_date = f"{d[8:10]}/{d[5:7]}/{d[:4]}"
        chat = f"{chat_date}, 10:00 - Aslam: order bhej do\n{chat_date}, 10:05 - Al-Noor: ok {int(dep['amount'])} rupay\n"
        k2 = self.upload("chat.txt", chat.encode(), "text/plain")
        code, r = test_all.call("POST", "/extract", {"business_id": "alnoor", "key": k2, "kind": "whatsapp_txt"})
        self.assertEqual(code, 200)
        self.assertEqual(r["count"], 1)                         # still there, owner decides
        self.assertLess(r["transactions"][0]["confidence"], 0.7)  # highlighted
        self.assertTrue(any("may already be in your bank" in w for w in r["warnings"]), r["warnings"])

    def test_check_failure_never_blocks_reading(self):
        orig = test_all.handler._load_transactions
        test_all.handler._load_transactions = lambda biz: (_ for _ in ()).throw(RuntimeError("db down"))
        try:
            k = self.upload("k.csv", b"date,item,amount\n03/11/2026,naqad bikri,1850\n", "text/csv")
            code, r = test_all.call("POST", "/extract", {"business_id": "alnoor", "key": k, "kind": "khata_csv"})
            self.assertEqual((code, r["count"]), (200, 1))
        finally:
            test_all.handler._load_transactions = orig


class TestShopTwo(unittest.TestCase):
    """Second fictional shop (demo-data/shop-2): different layouts, checked against its answer key."""
    D = os.path.join(ROOT, "demo-data", "shop-2")

    def truth(self, name):
        import csv
        with open(os.path.join(self.D, "truth", name), encoding="utf-8") as f:
            return sorted((r["date"], float(r["amount"]), r["direction"]) for r in csv.DictReader(f))

    def read(self, name):
        with open(os.path.join(self.D, name), encoding="utf-8") as f:
            return f.read()

    def test_khata_aamad_kharch_columns(self):
        got = sorted((t["date"], float(t["amount"]), t["direction"]) for t in parse_khata_csv(self.read("khata.csv")))
        self.assertEqual(got, self.truth("khata-truth.csv"))

    def test_iphone_chat_with_or_without_shop_name(self):
        for names in (("Madina Mobile Zone",), ("Al-Noor General Store", "al-noor", "alnoor")):
            got = sorted((t["date"], float(t["amount"]), t["direction"]) for t in parse_whatsapp(self.read("whatsapp-orders.txt"), shop_names=names))
            self.assertEqual(got, self.truth("whatsapp-truth.csv"), names)


class TestWhatsAppShopDetection(unittest.TestCase):
    def test_bare_amount_with_payment_words(self):
        got = tuples(parse_whatsapp("22/10/2026, 20:45 - Al-Noor: Yousaf bhai 38000 transfer kar diye maal ke\n", shop_names=("Al-Noor",)))
        self.assertEqual(got, [("2026-10-22", 38000, "out")])

    def test_shop_found_when_name_not_saved(self):
        chat = ("05/11/2026, 10:00 - Kamran: charger chahiye\n05/11/2026, 10:01 - Zaib Mobiles: 2500 ka hai, chahiye?\n"
                "05/11/2026, 10:05 - Kamran: haan\n05/11/2026, 10:20 - Zaib Mobiles: bhej diya, total 2500 rupay\n"
                "06/11/2026, 10:00 - Zaib Mobiles: aap ke 600 rs wapis kar diye\n")
        self.assertEqual(tuples(parse_whatsapp(chat, shop_names=("Al-Noor",))), [("2026-11-05", 2500, "in"), ("2026-11-06", 600, "out")])


class TestRemoveFile(test_all.TestHandler):
    def add(self, name, data, ctype, kind):
        k = self.upload(name, data, ctype)
        _, r = test_all.call("POST", "/extract", {"business_id": "alnoor", "key": k, "kind": kind})
        test_all.call("POST", "/confirm", {"business_id": "alnoor", "transactions": r["transactions"]})
        return k, r

    def test_list_and_remove_one_file(self):
        bank_key, bank = self.add("bank-statement.pdf", b"%PDF-1.4", "application/pdf", "bank_pdf")
        khata_key, _ = self.add("khata.csv", b"date,item,amount\n03/11/2026,naqad bikri,1850\n04/11/2026,bijli bill,900\n", "text/csv", "khata_csv")
        code, f = test_all.call("GET", "/files", query={"business_id": "alnoor"})
        self.assertEqual(code, 200)
        by_name = {x["name"]: x for x in f["files"]}
        self.assertEqual(set(by_name), {"bank-statement.pdf", "khata.csv"})
        self.assertEqual(by_name["khata.csv"]["lines"], 2)
        self.assertEqual(by_name["bank-statement.pdf"]["lines"], len(bank["transactions"]))

        code, r = test_all.call("POST", "/remove-file", {"business_id": "alnoor", "source_file": bank_key})
        self.assertEqual((code, r["removed"], r["name"]), (200, len(bank["transactions"]), "bank-statement.pdf"))
        _, books = test_all.call("GET", "/books", query={"business_id": "alnoor"})
        self.assertEqual(books["totals"]["transactions"], 2)                     # khata untouched
        self.assertFalse(books["integrity"]["checked"])                         # statement balances gone too
        _, f = test_all.call("GET", "/files", query={"business_id": "alnoor"})
        self.assertEqual([x["name"] for x in f["files"]], ["khata.csv"])

    def test_remove_guards(self):
        self.assertEqual(test_all.call("POST", "/remove-file", {"business_id": "alnoor", "source_file": "uploads/other/x.csv"})[0], 403)
        self.assertEqual(test_all.call("POST", "/remove-file", {"business_id": "alnoor", "source_file": "uploads/alnoor/nothing.csv"})[0], 404)


class TestLoanFileChecklist(unittest.TestCase):
    def render(self, txns):
        from logic.report.report import render_report
        for t in txns:
            t["status"] = "confirmed"
        b = build_books(txns)
        return render_report({"shop_name": "Test Shop"}, b, score(txns, b, today=TODAY), txns)

    def test_checklist_follows_the_data(self):
        k = parse_khata_csv("date,item,amount\n03/11/2026,naqad bikri,1850\n04/11/2026,bijli bill,900\n")
        html = self.render(k)
        self.assertIn("5.</span> Documents checklist for your bank", html)
        self.assertIn("CNIC copy of the owner", html)
        self.assertIn("Not added yet: upload a bank or wallet statement", html)   # no bank yet -> not ticked
        self.assertIn("Banks often ask for 6 to 12 months", html)                 # only 1 month
        bank = [{"date": "2026-11-05", "amount": 500, "direction": "in", "source": "bank", "verified": True}]
        html = self.render(k + bank)
        self.assertNotIn("Not added yet", html)
        self.assertIn("Opening + money in - money out = closing", html)


class TestKhataRepeats(test_all.TestHandler):
    """Catch 1: re-upload is not silent. Catch 2: a matching line from another file is the owner's call."""

    def read_file(self, name, text):
        k = self.upload(name, text.encode(), "text/csv")
        code, r = test_all.call("POST", "/extract", {"business_id": "alnoor", "key": k, "kind": "khata_csv"})
        self.assertEqual(code, 200, r)
        return r

    def confirm(self, txns):
        test_all.call("POST", "/confirm", {"business_id": "alnoor", "transactions": txns})
        return test_all.call("GET", "/books", query={"business_id": "alnoor"})[1]["totals"]

    CSV = "date,item,amount,type\n03/12/2026,Counter bikri,1500,sale\n04/12/2026,Counter bikri,2000,sale\n"

    def test_same_file_again_is_told_and_not_doubled(self):
        self.confirm(self.read_file("khata.csv", self.CSV)["transactions"])
        r = self.read_file("khata.csv", self.CSV)
        self.assertTrue(any("already in your books from an earlier upload of khata.csv" in w for w in r["warnings"]), r["warnings"])
        totals = self.confirm(r["transactions"])
        self.assertEqual((totals["transactions"], totals["money_in"]), (2, 3500))

    def test_matching_line_from_another_file_is_flagged_and_kept_separate(self):
        self.confirm(self.read_file("khata.csv", self.CSV)["transactions"])
        # the evening page: one real second sale of Rs 1,500 on 3 Dec, plus a new line
        r = self.read_file("khata-photo-page.csv", "date,item,amount,type\n03/12/2026,Counter bikri,1500,sale\n05/12/2026,Repair,800,sale\n")
        flagged = [t for t in r["transactions"] if t["amount"] == 1500]
        self.assertEqual(len(flagged), 1)
        self.assertLess(flagged[0]["confidence"], 0.7)
        self.assertTrue(any("already in khata.csv" in w for w in r["warnings"]), r["warnings"])
        # owner says "separate sale" -> both Rs 1,500 lines count
        totals = self.confirm(r["transactions"])
        self.assertEqual((totals["transactions"], totals["money_in"]), (4, 1500 + 2000 + 1500 + 800))

    def test_owner_says_same_entry(self):
        self.confirm(self.read_file("khata.csv", self.CSV)["transactions"])
        r = self.read_file("khata-photo-page.csv", "date,item,amount,type\n03/12/2026,Counter bikri,1500,sale\n05/12/2026,Repair,800,sale\n")
        keep = [t for t in r["transactions"] if t["confidence"] >= 0.7]    # owner unticks the flagged line
        totals = self.confirm(keep)
        self.assertEqual((totals["transactions"], totals["money_in"]), (3, 4300))

    def test_photo_reupload_of_second_file_keeps_its_ids(self):
        self.confirm(self.read_file("khata.csv", self.CSV)["transactions"])
        a = self.read_file("page.csv", "date,item,amount,type\n03/12/2026,Counter bikri,1500,sale\n")
        self.confirm(a["transactions"])
        b = self.read_file("page.csv", "date,item,amount,type\n03/12/2026,Counter bikri,1500,sale\n")
        self.assertEqual(a["transactions"][0]["id"], b["transactions"][0]["id"])
        totals = self.confirm(b["transactions"])
        self.assertEqual(totals["transactions"], 3)                     # page.csv re-upload didn't add a 4th line

    def test_overlapping_bank_statements_still_merge(self):
        from logic.books.duplicates import mark_repeats
        old = [{"id": "ba-1", "source": "bank", "status": "confirmed", "source_file": "uploads/alnoor/aaaaaaaaaa-oct.pdf"}]
        new = [{"id": "ba-1", "source": "bank", "amount": 5, "date": "2026-11-01"}]
        self.assertEqual(mark_repeats(new, old, "uploads/alnoor/bbbbbbbbbb-nov.pdf"), (0, []))
        self.assertEqual(new[0]["id"], "ba-1")
