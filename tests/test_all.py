"""
Run from the repo root:   python -m unittest discover -s tests -v
No AWS account or pip packages needed: AWS services are replaced by small fakes.
"""
import base64
import io
import json
import os
import sys
import unittest
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend", "api"))
FIX = os.path.join(ROOT, "tests", "fixtures")

os.environ.setdefault("MODEL_ID", "test-model")

from logic.books.books import build_books, guess_category  # noqa: E402
from logic.books.integrity import check_statement  # noqa: E402
from logic.parsers.parsers import (  # noqa: E402
    bank_rows_to_transactions, normalize_ai_items, parse_amount, parse_date,
    parse_khata_csv, parse_whatsapp,
)
from logic.report.report import render_report  # noqa: E402
from logic.score.score import score  # noqa: E402

import handler  # noqa: E402

REQUIRED = {"id", "date", "amount", "direction", "category", "counterparty", "description",
            "source", "source_file", "confidence", "verified", "status"}

BANK_ROWS = [
    ["Meezan Bank (FICTIONAL DEMO)", "", "", "", ""],
    ["Date", "Description", "Debit", "Credit", "Balance"],
    ["", "Opening Balance", "", "", "50,000"],
    ["01/09/2026", "Cash deposit - sales", "", "40,000", "90,000"],
    ["03/09/2026", "IBFT to Shaheen Traders", "30,000", "", "60,000"],
    ["10/09/2026", "LESCO bill", "4,500", "", "55,500"],
    ["02/10/2026", "JazzCash receipts", "", "12,000", "67,500"],
    ["", "Closing Balance", "", "", "67,500"],
]


def read(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


def confirm_all(txns):
    for t in txns:
        t["status"] = "confirmed"
    return txns


# ------------------------------------------------------------------ logic
class TestParsers(unittest.TestCase):
    def test_amounts(self):
        for s in ("1,850", "Rs 1850/-", "1850 rupay", "PKR 1,850"):
            self.assertEqual(parse_amount(s), 1850)
        self.assertIsNone(parse_amount("salam"))

    def test_dates_are_day_first(self):
        self.assertEqual(parse_date("03/11/2026"), "2026-11-03")
        self.assertEqual(parse_date("3-11-26"), "2026-11-03")
        self.assertEqual(parse_date("03 Nov 2026"), "2026-11-03")
        self.assertIsNone(parse_date("31/02/2026"))

    def test_khata_csv(self):
        txns = parse_khata_csv(read("khata.csv"))
        self.assertEqual(len(txns), 4)  # udhaar row skipped (no cash moved)
        self.assertEqual([t["direction"] for t in txns], ["in", "out", "out", "in"])
        self.assertEqual(txns[1]["category"], "stock_purchase")
        self.assertEqual(txns[2]["category"], "rent")
        for t in txns:
            self.assertEqual(set(t), REQUIRED)
            self.assertGreater(t["amount"], 0)

    def test_whatsapp_no_double_count(self):
        txns = parse_whatsapp(read("whatsapp.txt"), shop_names=("al-noor",))
        self.assertEqual([t["amount"] for t in txns], [1850, 560])
        self.assertEqual(txns[0]["counterparty"], "Aslam")
        self.assertEqual(txns[1]["counterparty"], "Nadia")
        self.assertEqual(txns[0]["date"], "2026-11-03")

    def test_bank_rows(self):
        out = bank_rows_to_transactions(BANK_ROWS)
        self.assertEqual(out["opening_balance"], 50000)
        self.assertEqual(out["closing_balance"], 67500)
        self.assertEqual(len(out["transactions"]), 4)
        self.assertEqual(out["transactions"][2]["category"], "utilities")

    def test_ai_items_are_cleaned(self):
        txns = normalize_ai_items([
            {"date": "2026-11-03", "amount": "200", "direction": "in", "description": "Bread", "confidence": 0.99},
            {"date": None, "amount": None, "description": "unclear line", "confidence": 0.9},
            "garbage",
        ])
        self.assertEqual(len(txns), 2)
        self.assertLessEqual(txns[0]["confidence"], 0.85)  # never 'certain' before owner review
        self.assertLessEqual(txns[1]["confidence"], 0.5)


class TestBooksScoreReport(unittest.TestCase):
    def test_integrity_pass_and_fail(self):
        good = bank_rows_to_transactions(BANK_ROWS)
        r = check_statement(good["opening_balance"], good["transactions"], good["closing_balance"])
        self.assertTrue(r["passed"])
        self.assertTrue(all(t["verified"] for t in good["transactions"]))
        tampered = [row[:] for row in BANK_ROWS]
        tampered[4][2] = "20,000"  # someone edited a debit
        bad = bank_rows_to_transactions(tampered)
        r = check_statement(bad["opening_balance"], bad["transactions"], 67500)
        self.assertFalse(r["passed"])
        self.assertIn("does not add up", r["message"])

    def test_books_ignore_drafts(self):
        txns = parse_khata_csv(read("khata.csv"))
        self.assertEqual(build_books(txns)["totals"]["transactions"], 0)
        books = build_books(confirm_all(txns))
        sep = books["months"][0]
        self.assertEqual(sep["month"], "2026-09")
        self.assertEqual(sep["money_in"], 1850)
        self.assertEqual(sep["money_out"], 49000)

    def test_score_empty_does_not_crash(self):
        s = score([], build_books([]))
        self.assertEqual(s["score"], 0)
        self.assertEqual(s["band"], "Build your record")
        self.assertEqual(len(s["factors"]), 7)

    def test_score_and_report_full(self):
        bank = bank_rows_to_transactions(BANK_ROWS)
        txns = confirm_all(bank["transactions"] + parse_khata_csv(read("khata.csv")))
        books = build_books(txns, bank["opening_balance"], bank["closing_balance"])
        self.assertTrue(books["integrity"]["passed"])
        s = score(txns, books)
        self.assertTrue(0 <= s["score"] <= 100)
        self.assertEqual(sum(f["max"] for f in s["factors"]), 100)
        html = render_report({"shop_name": "Al-Noor <General> Store"}, books, s, txns)
        self.assertIn("Al-Noor &lt;General&gt; Store", html)  # escaped
        self.assertIn("not a credit decision", html)

    def test_guess_category(self):
        self.assertEqual(guess_category("WAPDA bijli bill", "out"), "utilities")
        self.assertEqual(guess_category("Aslam cheeni", "in"), "sales")


# ------------------------------------------------------------------ handler with fake AWS
class FakeBody:
    def __init__(self, data): self._d = data
    def read(self): return self._d


class FakeS3:
    def __init__(self): self.objects = {}
    def generate_presigned_url(self, op, Params, ExpiresIn):
        return f"https://fake-s3/{op}/{Params['Key']}?exp={ExpiresIn}"
    def head_object(self, Bucket, Key):
        if Key not in self.objects:
            raise Exception("404")
        return {"ContentLength": len(self.objects[Key])}
    def get_object(self, Bucket, Key): return {"Body": FakeBody(self.objects[Key])}
    def put_object(self, Bucket, Key, Body, ContentType=None): self.objects[Key] = Body


class FakeBatch:
    def __init__(self, table): self.t = table
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def put_item(self, Item): self.t.put_item(Item=Item)
    def delete_item(self, Key): self.t.items.pop((Key["pk"], Key["sk"]), None)


class FakeTable:
    def __init__(self): self.items = {}
    def put_item(self, Item):
        for v in Item.values():
            assert not isinstance(v, float), "floats must be Decimal for DynamoDB"
        self.items[(Item["pk"], Item["sk"])] = dict(Item)
    def get_item(self, Key):
        it = self.items.get((Key["pk"], Key["sk"]))
        return {"Item": it} if it else {}
    def query(self, KeyConditionExpression, ExpressionAttributeValues, ExclusiveStartKey=None):
        pk, sk = ExpressionAttributeValues[":pk"], ExpressionAttributeValues.get(":sk", "")
        if ":sk" in ExpressionAttributeValues and not sk:
            raise ValueError("ValidationException: begins_with value must not be empty (real DynamoDB rule)")
        return {"Items": [v for (p, s), v in sorted(self.items.items()) if p == pk and s.startswith(sk)]}
    def batch_writer(self, overwrite_by_pkeys=None): return FakeBatch(self)


class FakeTextract:
    def analyze_document(self, Document, FeatureTypes):
        blocks, cell_ids = [], []
        for r, row in enumerate(BANK_ROWS, start=1):
            for c, text in enumerate(row, start=1):
                cid, wid = f"c{r}-{c}", f"w{r}-{c}"
                rel = [{"Type": "CHILD", "Ids": [wid]}] if text else []
                blocks.append({"Id": cid, "BlockType": "CELL", "RowIndex": r, "ColumnIndex": c, "Relationships": rel})
                if text:
                    blocks.append({"Id": wid, "BlockType": "WORD", "Text": text})
                cell_ids.append(cid)
        blocks.append({"Id": "t1", "BlockType": "TABLE", "Relationships": [{"Type": "CHILD", "Ids": cell_ids}]})
        return {"Blocks": blocks}


class FakeBedrock:
    reply = '```json\n[{"date":"2026-11-03","amount":200,"direction":"in","description":"Bread","confidence":0.9},' \
            '{"date":null,"amount":null,"description":"anday?","confidence":0.3}]\n```'
    def converse(self, **kw):
        self.last = kw
        return {"output": {"message": {"content": [{"reasoningContent": {}}, {"text": self.reply}]}}}


def call(method, path, body=None, query=None, b64=False):
    raw = json.dumps(body) if body is not None else None
    if raw and b64:
        raw = base64.b64encode(raw.encode()).decode()
    ev = {"rawPath": path, "requestContext": {"http": {"method": method}},
          "queryStringParameters": query, "body": raw, "isBase64Encoded": b64}
    r = handler.lambda_handler(ev, None)
    return r["statusCode"], json.loads(r["body"]) if r.get("body") else {}


class TestHandler(unittest.TestCase):
    def setUp(self):
        self.s3, self.table, self.bedrock = FakeS3(), FakeTable(), FakeBedrock()
        handler.MODEL_ID = "test-model"
        handler._clients.clear()
        handler._clients.update({"s3": self.s3, "table": self.table, "textract": FakeTextract(), "bedrock": self.bedrock})

    def upload(self, filename, data, ctype):
        code, r = call("POST", "/upload-url", {"business_id": "alnoor", "filename": filename, "content_type": ctype})
        self.assertEqual(code, 200)
        self.assertTrue(r["key"].startswith("uploads/alnoor/"))
        self.s3.objects[r["key"]] = data
        return r["key"]

    def test_health_and_unknown(self):
        self.assertEqual(call("GET", "/health")[0], 200)
        self.assertEqual(call("GET", "/nope")[0], 404)

    def test_bad_input(self):
        self.assertEqual(call("POST", "/upload-url", {"business_id": "Bad Id!"})[0], 400)
        ev = {"rawPath": "/confirm", "requestContext": {"http": {"method": "POST"}}, "body": "{not json"}
        self.assertEqual(handler.lambda_handler(ev, None)["statusCode"], 400)
        self.assertEqual(call("POST", "/extract", {"business_id": "alnoor", "key": "uploads/other/x.csv", "kind": "khata_csv"})[0], 403)
        self.assertEqual(call("POST", "/extract", {"business_id": "alnoor", "key": "uploads/alnoor/missing.csv", "kind": "khata_csv"})[0], 404)
        self.assertEqual(call("POST", "/extract", {"business_id": "alnoor", "key": "uploads/alnoor/a.csv", "kind": "pdf"})[0], 400)

    def test_full_flow(self):
        # 1. extract three kinds of files
        k1 = self.upload("khata.csv", read("khata.csv").encode(), "text/csv")
        code, r = call("POST", "/extract", {"business_id": "alnoor", "key": k1, "kind": "khata_csv"})
        self.assertEqual((code, r["count"]), (200, 4))
        drafts = r["transactions"]

        k2 = self.upload("chat.txt", read("whatsapp.txt").encode(), "text/plain")
        code, r = call("POST", "/extract", {"business_id": "alnoor", "key": k2, "kind": "whatsapp_txt"}, b64=True)
        self.assertEqual((code, r["count"]), (200, 2))
        drafts += r["transactions"]

        k3 = self.upload("statement.pdf", b"%PDF-fake", "application/pdf")
        code, r = call("POST", "/extract", {"business_id": "alnoor", "key": k3, "kind": "bank_pdf"})
        self.assertEqual(code, 200)
        self.assertTrue(r["integrity"]["passed"])
        drafts += r["transactions"]

        k4 = self.upload("page.jpg", b"\xff\xd8fakejpeg", "image/jpeg")
        code, r = call("POST", "/extract", {"business_id": "alnoor", "key": k4, "kind": "khata_photo"})
        self.assertEqual((code, r["count"]), (200, 2))
        self.assertTrue(any("need checking" in w for w in r["warnings"]))
        self.assertIn("image", self.bedrock.last["messages"][0]["content"][0])

        # 2. confirm: a line with a missing amount must be fixed first
        code, r = call("POST", "/confirm", {"business_id": "alnoor", "transactions": drafts + r["transactions"]})
        self.assertEqual(code, 400)
        code, r = call("POST", "/confirm", {"business_id": "alnoor", "transactions": drafts})
        self.assertEqual((code, r["saved"]), (200, len(drafts)))
        # re-confirming the same lines must not duplicate them
        call("POST", "/confirm", {"business_id": "alnoor", "transactions": drafts})
        code, r = call("GET", "/transactions", query={"business_id": "alnoor"})
        self.assertEqual(len(r["transactions"]), len(drafts))

        # 3. books, score, report
        code, books = call("GET", "/books", query={"business_id": "alnoor"})
        self.assertEqual(code, 200)
        self.assertTrue(books["integrity"]["passed"])
        self.assertEqual(books["opening_balance"], 50000)
        code, s = call("GET", "/score", query={"business_id": "alnoor"})
        self.assertEqual(code, 200)
        self.assertEqual(len(s["factors"]), 7)
        code, r = call("POST", "/report", {"business_id": "alnoor"})
        self.assertEqual(code, 200)
        self.assertIn(r["key"], self.s3.objects)
        self.assertIn(b"Readiness checklist", self.s3.objects[r["key"]])

        # 4. profile + reset
        self.assertEqual(call("POST", "/profile", {"business_id": "alnoor", "profile": {"shop_name": "Al-Noor"}})[0], 200)
        code, r = call("POST", "/reset", {"business_id": "alnoor"})
        self.assertEqual(code, 200)
        self.assertEqual(call("GET", "/transactions", query={"business_id": "alnoor"})[1]["transactions"], [])

    def test_report_needs_data(self):
        self.assertEqual(call("POST", "/report", {"business_id": "alnoor"})[0], 400)


if __name__ == "__main__":
    unittest.main()
