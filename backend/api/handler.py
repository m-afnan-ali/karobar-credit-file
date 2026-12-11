"""
Karobar Credit File: backend API (one AWS Lambda behind a Function URL).

Routes (JSON in, JSON out):
  GET  /health
  POST /upload-url    {business_id, filename, content_type}         -> {upload_url, key}
  POST /extract       {business_id, key, kind}                        -> {transactions, warnings, integrity?}
  POST /confirm       {business_id, transactions:[...]}               -> {saved}
  GET  /transactions?business_id=alnoor                               -> {transactions}
  GET  /books?business_id=alnoor                                      -> books summary
  GET  /score?business_id=alnoor                                      -> score
  POST /report        {business_id}                                   -> {download_url, key}
  POST /profile       {business_id, profile:{...}}                    -> {saved}
  POST /reset         {business_id}                                   -> {deleted}   (demo reset)

kind = bank_pdf | whatsapp_txt | khata_csv | khata_photo

CORS is handled by the Function URL settings. Do NOT add CORS headers here:
duplicate Access-Control-* headers make browsers reject the response.

Environment variables: TABLE_NAME, BUCKET, MODEL_ID, (optional) AWS_REGION is set by Lambda.
"""
from __future__ import annotations

import base64
import io
import json
import logging
import os
import re
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from logic.books.books import build_books
from logic.books.duplicates import (bank_overlap_note, duplicate_warnings, flag_bank_duplicates, mark_repeats,
                                    repeat_warnings)
from logic.books.integrity import check_statement, combine_statements
from logic.parsers.parsers import (
    bank_rows_to_transactions,
    date_warnings,
    normalize_ai_items,
    parse_khata_csv,
    parse_whatsapp,
)
from logic.report.report import render_report
from logic.score.score import score as compute_score

log = logging.getLogger()
log.setLevel(logging.INFO)

REGION = os.environ.get("AWS_REGION", "ap-southeast-2")
TABLE_NAME = os.environ.get("TABLE_NAME", "karobar-credit-file")
BUCKET = os.environ.get("BUCKET", "karobar-credit-file-365330379323")
MODEL_ID = os.environ.get("MODEL_ID", "")

MAX_FILE_BYTES = 10 * 1024 * 1024        # 10 MB per upload
MAX_IMAGE_BYTES = 3_750_000               # keep photos small for Bedrock; resize in the browser
URL_EXPIRY_SECONDS = 900                  # 15 minutes
BIZ_RE = re.compile(r"^[a-z0-9-]{2,40}$")
KINDS = {"bank_pdf", "whatsapp_txt", "khata_csv", "khata_photo"}

DEFAULT_PROFILE = {
    "shop_name": "Al-Noor General Store",
    "owner": "Bilal Khan",
    "city": "Swabi",
    "business_type": "Kiryana (grocery) shop",
    "note": "Fictional demo business. All records are made up.",
}

# ---------------------------------------------------------------- AWS clients
# Created lazily so the module imports without boto3 (local tests swap these out).
_clients: dict = {}


def _client(name: str):
    if name not in _clients:
        import boto3
        from botocore.config import Config

        if name == "s3":
            _clients[name] = boto3.client(
                "s3",
                region_name=REGION,
                config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
            )
        elif name == "bedrock":
            _clients[name] = boto3.client(
                "bedrock-runtime", region_name=REGION, config=Config(read_timeout=75, retries={"max_attempts": 2})
            )
        elif name == "table":
            _clients[name] = boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
        else:
            _clients[name] = boto3.client(name, region_name=REGION)
    return _clients[name]


# ---------------------------------------------------------------- helpers
class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _json_default(o):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    raise TypeError(f"Not serialisable: {type(o)}")


def _resp(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body, default=_json_default, ensure_ascii=False),
    }


def _to_ddb(obj):
    """DynamoDB needs Decimal instead of float."""
    return json.loads(json.dumps(obj, default=_json_default), parse_float=Decimal)


def _from_ddb(obj):
    return json.loads(json.dumps(obj, default=_json_default))


def _body(event: dict) -> dict:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded") and raw:
        raw = base64.b64decode(raw).decode("utf-8")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise ApiError(400, "Body must be valid JSON.")
    if not isinstance(data, dict):
        raise ApiError(400, "Body must be a JSON object.")
    return data


def _biz(value) -> str:
    biz = (value or "").strip().lower()
    if not BIZ_RE.match(biz):
        raise ApiError(400, "business_id must be 2-40 characters: a-z, 0-9 or '-'.")
    return biz


def _safe_filename(name: str) -> str:
    name = os.path.basename(name or "file")
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.")
    return (name or "file")[:80]


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _query_all(biz: str, prefix: str) -> list[dict]:
    table = _client("table")
    # DynamoDB rejects an empty begins_with value, so an empty prefix means "every item for this business".
    if prefix:
        kwargs = {
            "KeyConditionExpression": "pk = :pk AND begins_with(sk, :sk)",
            "ExpressionAttributeValues": {":pk": f"BIZ#{biz}", ":sk": prefix},
        }
    else:
        kwargs = {"KeyConditionExpression": "pk = :pk", "ExpressionAttributeValues": {":pk": f"BIZ#{biz}"}}
    items = []
    while True:
        page = table.query(**kwargs)
        items.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return items
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def _load_transactions(biz: str) -> list[dict]:
    txns = []
    for item in _query_all(biz, "TXN#"):
        item = _from_ddb(item)
        item.pop("pk", None)
        item.pop("sk", None)
        txns.append(item)
    txns.sort(key=lambda t: (t.get("date") or "", t.get("id") or ""))
    return txns


def _load_statement(biz: str, txns: list[dict]) -> tuple:
    """
    Opening/closing balances from the statements whose lines the owner actually confirmed.
    (A statement that was only extracted, e.g. the tampered one shown in the demo, is ignored.)
    """
    used = {t.get("source_file") for t in txns if t.get("source") in ("bank", "wallet")}
    stmts = [_from_ddb(i) for i in _query_all(biz, "STMT#")]
    stmts = [st for st in stmts if st.get("sk", "")[len("STMT#"):] in used]
    return combine_statements(stmts)


def _load_profile(biz: str) -> dict:
    item = _client("table").get_item(Key={"pk": f"BIZ#{biz}", "sk": "PROFILE"}).get("Item")
    if not item:
        return dict(DEFAULT_PROFILE)
    item = _from_ddb(item)
    item.pop("pk", None)
    item.pop("sk", None)
    return {**DEFAULT_PROFILE, **item}


# ---------------------------------------------------------------- AI + OCR
EXTRACT_PROMPT = (
    "You extract shop transactions from an image of a ledger (khata), register, receipt or statement "
    "from a small shop in Pakistan. Return ONLY a JSON array, no other text, with one item per ledger row: "
    '{"date_text": "the date exactly as written on that row, copied not converted", '
    '"description": "the row text", "counterparty": "a person or business name if written, else null", '
    '"amount_in": number or null, "amount_out": number or null, "confidence": number from 0 to 1}. '
    "amount_in = money the shop received (an In / Aamad / Jama column, or a sale or payment received). "
    "amount_out = money the shop paid (an Out / Kharch / Naam column, or a purchase, bill, rent, salary or expense). "
    "Every row has exactly one of amount_in or amount_out. Read the number from whichever column it is in, "
    "even if it sits a little lower because the photo is tilted. "
    "Write amounts as plain numbers without commas; lakh = 100000 and hazar = 1000 are part of the amount; "
    "convert Urdu digits (0-9 in Urdu script) to normal digits in amounts. "
    "If a value is unreadable use null and a confidence below 0.5. Never guess amounts. "
    "Skip total rows (Total, Kul, Jama total), headings and notes: they are not transactions."
)

BANK_PROMPT = (
    "This is a bank or mobile-wallet statement. Return ONLY a JSON object, no other text: "
    '{"opening_balance": number or null, "closing_balance": number or null, '
    '"rows": [{"date_text": the date EXACTLY as printed (copy it, do not convert it), '
    '"date": "YYYY-MM-DD", "description": string, "debit": number or null, '
    '"credit": number or null, "balance": number or null}]}. '
    "Copy every transaction row. Never invent numbers; use null if unreadable."
)


def _parse_json_reply(text: str):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for open_c, close_c in (("[", "]"), ("{", "}")):
        start, end = text.find(open_c), text.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("Model reply was not valid JSON.")


def _nova(content_block: dict, prompt: str):
    if not MODEL_ID:
        raise ApiError(500, "MODEL_ID environment variable is not set on the Lambda.")
    last_error = None
    for _ in range(2):  # one retry if the reply is not JSON
        resp = _client("bedrock").converse(
            modelId=MODEL_ID,
            messages=[{"role": "user", "content": [content_block, {"text": prompt}]}],
            inferenceConfig={"maxTokens": 6000, "temperature": 0},
        )
        parts = resp.get("output", {}).get("message", {}).get("content", [])
        text = "".join(p.get("text", "") for p in parts if "text" in p)
        try:
            return _parse_json_reply(text)
        except ValueError as e:
            last_error = e
            log.warning("Non-JSON model reply: %s", text[:500])
    raise ApiError(502, f"The AI model did not return readable data ({last_error}). Try a clearer image.")


TOO_BIG_PHOTO = "Photo is too large. Take it again a little further away, or send a smaller photo."
IMAGE_MAX_SIDE = 2000   # our demo khata photo is 1600x2000 and reads 14/14; same limit as the browser-side resize


def _prepare_image(data: bytes, fmt: str) -> tuple[bytes, str]:
    """
    Phone photos are often 3-6 MB and sideways. Turn them upright and shrink them to IMAGE_MAX_SIDE as JPEG.
    If Pillow is missing or the image can't be opened, send small images as they are and refuse big ones (413).
    """
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(data))
        sideways = img.getexif().get(0x0112, 1) not in (0, 1)   # phone saved it rotated, with a "turn me" flag
        img = ImageOps.exif_transpose(img)
        if sideways or max(img.size) > IMAGE_MAX_SIDE or len(data) > MAX_IMAGE_BYTES or fmt not in ("jpeg", "png"):
            img = img.convert("RGB")
            img.thumbnail((IMAGE_MAX_SIDE, IMAGE_MAX_SIDE))
            for quality in (85, 75, 60):
                out = io.BytesIO()
                img.save(out, "JPEG", quality=quality, optimize=True)
                if out.tell() <= MAX_IMAGE_BYTES:
                    return out.getvalue(), "jpeg"
            raise ApiError(413, TOO_BIG_PHOTO)
        return data, fmt
    except ApiError:
        raise
    except Exception as e:  # no Pillow, or an image Pillow can't read
        log.warning("Image not resized: %s", e)
        if len(data) > MAX_IMAGE_BYTES:
            raise ApiError(413, TOO_BIG_PHOTO)
        return data, fmt


def _image_format(key: str) -> str:
    ext = key.rsplit(".", 1)[-1].lower() if "." in key else ""
    return {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp", "gif": "gif"}.get(ext, "")


def _textract_rows(key: str) -> list[list[str]]:
    """Table rows (lists of cell text) from a statement in S3. Sync for 1 page, async otherwise."""
    tx = _client("textract")
    doc = {"S3Object": {"Bucket": BUCKET, "Name": key}}
    try:
        blocks = tx.analyze_document(Document=doc, FeatureTypes=["TABLES"])["Blocks"]
    except Exception as e:  # multi-page PDFs need the async API
        if "UnsupportedDocument" not in type(e).__name__ and "UnsupportedDocument" not in str(e):
            raise
        job = tx.start_document_analysis(DocumentLocation=doc, FeatureTypes=["TABLES"])["JobId"]
        blocks, deadline, token = [], time.time() + 70, None
        while True:
            kwargs = {"JobId": job}
            if token:
                kwargs["NextToken"] = token
            page = tx.get_document_analysis(**kwargs)
            status = page["JobStatus"]
            if status == "IN_PROGRESS":
                if time.time() > deadline:
                    raise ApiError(504, "Statement is taking too long to read. Try a shorter statement.")
                time.sleep(2)
                continue
            if status != "SUCCEEDED":
                raise ApiError(502, f"Textract could not read the statement ({status}).")
            blocks.extend(page["Blocks"])
            token = page.get("NextToken")
            if not token:
                break

    by_id = {b["Id"]: b for b in blocks}

    def text_of(block):
        words = []
        for rel in block.get("Relationships", []):
            if rel["Type"] == "CHILD":
                for cid in rel["Ids"]:
                    child = by_id.get(cid, {})
                    if child.get("BlockType") == "WORD":
                        words.append(child.get("Text", ""))
                    elif child.get("BlockType") == "SELECTION_ELEMENT":
                        pass
        return " ".join(words).strip()

    rows: list[list[str]] = []
    for block in blocks:
        if block.get("BlockType") != "TABLE":
            continue
        cells = {}
        for rel in block.get("Relationships", []):
            if rel["Type"] != "CHILD":
                continue
            for cid in rel["Ids"]:
                cell = by_id.get(cid, {})
                if cell.get("BlockType") == "CELL":
                    cells[(cell["RowIndex"], cell["ColumnIndex"])] = text_of(cell)
        if not cells:
            continue
        n_rows = max(r for r, _ in cells)
        n_cols = max(c for _, c in cells)
        for r in range(1, n_rows + 1):
            rows.append([cells.get((r, c), "") for c in range(1, n_cols + 1)])
    return rows


# ---------------------------------------------------------------- routes
def route_upload_url(body: dict, _q: dict) -> dict:
    biz = _biz(body.get("business_id"))
    content_type = (body.get("content_type") or "application/octet-stream").strip()[:100]
    key = f"uploads/{biz}/{uuid.uuid4().hex[:10]}-{_safe_filename(body.get('filename'))}"
    url = _client("s3").generate_presigned_url(
        "put_object",
        Params={"Bucket": BUCKET, "Key": key, "ContentType": content_type},
        ExpiresIn=URL_EXPIRY_SECONDS,
    )
    return {"upload_url": url, "key": key, "content_type": content_type, "expires_in": URL_EXPIRY_SECONDS}


def route_extract(body: dict, _q: dict) -> dict:
    biz = _biz(body.get("business_id"))
    key = (body.get("key") or "").strip()
    kind = (body.get("kind") or "").strip().lower().replace("-", "_").replace(" ", "_")
    if kind not in KINDS:
        raise ApiError(400, f"kind must be one of: {', '.join(sorted(KINDS))}.")
    if not key.startswith(f"uploads/{biz}/"):
        raise ApiError(403, "That file does not belong to this business.")

    s3 = _client("s3")
    try:
        head = s3.head_object(Bucket=BUCKET, Key=key)
    except Exception:
        raise ApiError(404, "File not found. Upload it first.")
    if head.get("ContentLength", 0) > MAX_FILE_BYTES:
        raise ApiError(413, "File is larger than 10 MB.")

    warnings: list[str] = []
    result: dict = {}

    if kind in ("khata_csv", "whatsapp_txt"):
        raw = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        text = raw.decode("utf-8-sig", errors="replace")
        if kind == "khata_csv":
            txns = parse_khata_csv(text, source_file=key)
        else:
            profile = _load_profile(biz)
            txns = parse_whatsapp(text, shop_names=(profile.get("shop_name", ""), "al-noor", "alnoor"), source_file=key)

    elif kind == "khata_photo":
        fmt = _image_format(key)
        if not fmt:
            raise ApiError(400, "Photo must be .jpg, .png, .webp or .gif.")
        data, fmt = _prepare_image(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read(), fmt)
        items = _nova({"image": {"format": fmt, "source": {"bytes": data}}}, EXTRACT_PROMPT)
        if isinstance(items, dict):
            items = items.get("transactions") or items.get("rows") or []
        txns = normalize_ai_items(items if isinstance(items, list) else [], source="khata", source_file=key)
        warnings.append("Read by AI from a photo: please check every line before confirming.")

    else:  # bank_pdf
        parsed = None
        try:
            rows = _textract_rows(key)
            if rows:
                parsed = bank_rows_to_transactions(rows, source_file=key)
        except ApiError:
            raise
        except Exception as e:  # e.g. Textract unavailable: fall back to Nova reading the PDF
            log.warning("Textract failed, falling back to Nova: %s", e)
            warnings.append("Statement read by AI instead of Textract: please double-check the amounts.")
        if not parsed or not parsed["transactions"]:
            data = s3.get_object(Bucket=BUCKET, Key=key)["Body"].read()
            is_pdf = key.lower().endswith(".pdf")
            if not is_pdf:
                data, img_fmt = _prepare_image(data, _image_format(key) or "png")
            block = (
                {"document": {"format": "pdf", "name": "statement", "source": {"bytes": data}}}
                if is_pdf
                else {"image": {"format": img_fmt, "source": {"bytes": data}}}
            )
            obj = _nova(block, BANK_PROMPT)
            if not isinstance(obj, dict):
                obj = {"rows": obj if isinstance(obj, list) else []}
            rows = [["Date", "Description", "Debit", "Credit", "Balance"]] + [
                [r.get("date_text") or r.get("date") or "", r.get("description") or "", r.get("debit") or "", r.get("credit") or "", r.get("balance") or ""]
                for r in obj.get("rows", [])
                if isinstance(r, dict)
            ]
            parsed = bank_rows_to_transactions(rows, source_file=key)
            parsed["opening_balance"] = parsed.get("opening_balance") or obj.get("opening_balance")
            parsed["closing_balance"] = parsed.get("closing_balance") or obj.get("closing_balance")
        txns = parsed["transactions"]
        integrity = check_statement(parsed.get("opening_balance"), txns, parsed.get("closing_balance"))
        result["integrity"] = integrity
        if integrity.get("checked") and not integrity.get("passed"):
            warnings.append(integrity["message"])
        # Remember the statement balances for the books (not owner data, just two numbers).
        _client("table").put_item(Item=_to_ddb({
            "pk": f"BIZ#{biz}",
            "sk": f"STMT#{key}",
            "opening_balance": parsed.get("opening_balance"),
            "closing_balance": parsed.get("closing_balance"),
            "period_start": min((t["date"] for t in txns if t.get("date")), default=None),
            "period_end": max((t["date"] for t in txns if t.get("date")), default=None),
            "created_at": _now_iso(),
        }))

    if not txns:
        warnings.append("No transactions found in this file.")
    # Same payment in WhatsApp/khata AND on the bank statement: flag it, never delete it.
    try:
        confirmed = _load_transactions(biz)
        if kind == "bank_pdf":
            warnings.extend(bank_overlap_note(txns, confirmed))
        else:
            # 1) the same entry already confirmed from this file or another khata/WhatsApp file
            same, other = mark_repeats(txns, confirmed, key)
            warnings.extend(repeat_warnings(same, other, key))
            # 2) the same payment already on a confirmed bank/wallet statement
            warnings.extend(duplicate_warnings(flag_bank_duplicates([t for t in txns if t not in [m["line"] for m in other]], confirmed)))
    except Exception as e:  # a failed check must never block reading the file
        log.warning("Duplicate check skipped: %s", e)
    warnings.extend(date_warnings(txns))
    low = sum(1 for t in txns if (t.get("confidence") or 0) < 0.7 or t.get("amount") is None or t.get("date") is None)
    if low:
        warnings.append(f"{low} line(s) need checking (highlighted).")
    result.update({"transactions": txns, "warnings": warnings, "count": len(txns)})
    return result


ALLOWED_FIELDS = {
    "id", "date", "amount", "direction", "category", "counterparty", "description",
    "source", "source_file", "confidence", "verified", "status",
}


def route_confirm(body: dict, _q: dict) -> dict:
    biz = _biz(body.get("business_id"))
    txns = body.get("transactions")
    if not isinstance(txns, list) or not txns:
        raise ApiError(400, "transactions must be a non-empty list.")
    if len(txns) > 2000:
        raise ApiError(400, "Too many transactions in one request (max 2000).")

    cleaned = []
    for i, t in enumerate(txns):
        if not isinstance(t, dict):
            raise ApiError(400, f"Transaction {i} is not an object.")
        t = {k: v for k, v in t.items() if k in ALLOWED_FIELDS}
        if t.get("direction") not in ("in", "out"):
            raise ApiError(400, f"Transaction {i}: direction must be 'in' or 'out'.")
        try:
            amount = float(t.get("amount"))
        except (TypeError, ValueError):
            raise ApiError(400, f"Transaction {i}: amount is missing. Fix it before confirming.")
        if amount <= 0:
            raise ApiError(400, f"Transaction {i}: amount must be more than 0.")
        if not t.get("date") or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(t["date"])):
            raise ApiError(400, f"Transaction {i}: date must be YYYY-MM-DD. Fix it before confirming.")
        t["amount"] = int(amount) if amount.is_integer() else round(amount, 2)
        t["id"] = re.sub(r"[^A-Za-z0-9_-]", "", str(t.get("id") or uuid.uuid4().hex[:12]))[:40]
        t["status"] = "confirmed"
        t["confirmed_at"] = _now_iso()
        cleaned.append(t)

    table = _client("table")
    with table.batch_writer(overwrite_by_pkeys=["pk", "sk"]) as batch:
        for t in cleaned:
            batch.put_item(Item=_to_ddb({"pk": f"BIZ#{biz}", "sk": f"TXN#{t['id']}", **t}))
    return {"saved": len(cleaned)}


def route_transactions(_b: dict, q: dict) -> dict:
    biz = _biz(q.get("business_id"))
    return {"transactions": _load_transactions(biz)}


def _books_for(biz: str):
    txns = _load_transactions(biz)
    opening, closing = _load_statement(biz, txns)
    return txns, build_books(txns, opening_balance=opening, closing_balance=closing)


def route_books(_b: dict, q: dict) -> dict:
    _, books = _books_for(_biz(q.get("business_id")))
    return books


def route_score(_b: dict, q: dict) -> dict:
    txns, books = _books_for(_biz(q.get("business_id")))
    return compute_score(txns, books)


def route_report(body: dict, _q: dict) -> dict:
    biz = _biz(body.get("business_id"))
    txns, books = _books_for(biz)
    if not txns:
        raise ApiError(400, "No confirmed transactions yet. Upload and confirm records first.")
    html = render_report(_load_profile(biz), books, compute_score(txns, books), txns)
    key = f"outputs/{biz}/loan-file-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.html"
    s3 = _client("s3")
    s3.put_object(Bucket=BUCKET, Key=key, Body=html.encode("utf-8"), ContentType="text/html; charset=utf-8")
    url = s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": key}, ExpiresIn=URL_EXPIRY_SECONDS
    )
    return {"download_url": url, "key": key, "expires_in": URL_EXPIRY_SECONDS}


PROFILE_FIELDS = {"shop_name", "owner", "city", "business_type", "phone", "note"}


def route_profile(body: dict, _q: dict) -> dict:
    biz = _biz(body.get("business_id"))
    profile = body.get("profile") or {}
    if not isinstance(profile, dict):
        raise ApiError(400, "profile must be an object.")
    item = {k: str(v)[:120] for k, v in profile.items() if k in PROFILE_FIELDS}
    _client("table").put_item(Item={"pk": f"BIZ#{biz}", "sk": "PROFILE", **item})
    return {"saved": True, "profile": {**DEFAULT_PROFILE, **item}}


def route_reset(body: dict, _q: dict) -> dict:
    """Deletes this business's saved records so the demo can be re-run. Uploaded files expire after 7 days."""
    biz = _biz(body.get("business_id"))
    items = _query_all(biz, "")
    table = _client("table")
    with table.batch_writer() as batch:
        for it in items:
            batch.delete_item(Key={"pk": it["pk"], "sk": it["sk"]})
    return {"deleted": len(items)}


def _file_label(key: str) -> str:
    """uploads/alnoor/70c621f8b7-khata.csv -> khata.csv"""
    base = key.rsplit("/", 1)[-1]
    head, _, rest = base.partition("-")
    return rest if rest and len(head) >= 8 else base


def route_files(_b: dict, q: dict) -> dict:
    """The files whose lines are in the books, so the owner can see and remove one."""
    biz = _biz(q.get("business_id"))
    files = {}
    for t in _load_transactions(biz):
        if t.get("status") != "confirmed":
            continue
        key = t.get("source_file") or ""
        f = files.setdefault(key, {"source_file": key, "name": _file_label(key) if key else "Added by hand",
                                   "source": t.get("source"), "lines": 0, "money_in": 0.0, "money_out": 0.0,
                                   "first_date": None, "last_date": None})
        f["lines"] += 1
        amt = float(t.get("amount") or 0)
        f["money_in" if t.get("direction") == "in" else "money_out"] += amt
        d = t.get("date")
        if d:
            f["first_date"] = min(f["first_date"] or d, d)
            f["last_date"] = max(f["last_date"] or d, d)
    out = sorted(files.values(), key=lambda f: (f["first_date"] or "", f["name"]))
    for f in out:
        f["money_in"], f["money_out"] = round(f["money_in"], 2), round(f["money_out"], 2)
    return {"files": out}


def route_remove_file(body: dict, _q: dict) -> dict:
    """Takes one uploaded file's lines (and its statement balances) out of the books. Nothing else changes."""
    biz = _biz(body.get("business_id"))
    key = (body.get("source_file") or "").strip()
    if not key.startswith(f"uploads/{biz}/"):
        raise ApiError(403, "That file does not belong to this business.")
    items = [it for it in _query_all(biz, "TXN#") if _from_ddb(it).get("source_file") == key]
    items += [it for it in _query_all(biz, "STMT#") if it.get("sk") == f"STMT#{key}"]
    if not items:
        raise ApiError(404, "That file has no lines in your books.")
    table = _client("table")
    with table.batch_writer() as batch:
        for it in items:
            batch.delete_item(Key={"pk": it["pk"], "sk": it["sk"]})
    try:  # the upload itself too (it would expire after 7 days anyway)
        _client("s3").delete_object(Bucket=BUCKET, Key=key)
    except Exception as e:
        log.warning("Could not delete %s from S3: %s", key, e)
    lines = sum(1 for it in items if str(it.get("sk", "")).startswith("TXN#"))
    return {"removed": lines, "name": _file_label(key)}


ROUTES = {
    ("GET", "/health"): lambda b, q: {"ok": True, "time": _now_iso(), "model": bool(MODEL_ID)},
    ("POST", "/upload-url"): route_upload_url,
    ("POST", "/extract"): route_extract,
    ("POST", "/confirm"): route_confirm,
    ("GET", "/transactions"): route_transactions,
    ("GET", "/books"): route_books,
    ("GET", "/score"): route_score,
    ("POST", "/report"): route_report,
    ("POST", "/profile"): route_profile,
    ("POST", "/reset"): route_reset,
    ("GET", "/files"): route_files,
    ("POST", "/remove-file"): route_remove_file,
}


def lambda_handler(event, context):
    method = (event.get("requestContext", {}).get("http", {}).get("method") or event.get("httpMethod") or "GET").upper()
    path = (event.get("rawPath") or event.get("path") or "/").rstrip("/") or "/"
    try:
        if method == "OPTIONS":
            return {"statusCode": 204, "body": ""}
        handler = ROUTES.get((method, path))
        if handler is None:
            known = sorted({p for _, p in ROUTES})
            raise ApiError(404, f"No route for {method} {path}. Routes: {', '.join(known)}")
        body = _body(event) if method == "POST" else {}
        query = event.get("queryStringParameters") or {}
        return _resp(200, handler(body, query))
    except ApiError as e:
        return _resp(e.status, {"error": e.message})
    except Exception as e:  # never leak a stack trace to the browser
        log.exception("Unhandled error on %s %s", method, path)
        name = type(e).__name__
        hint = ""
        if "AccessDenied" in name or "AccessDenied" in str(e):
            hint = " (AWS permission missing: check the Lambda role's inline policy)"
        return _resp(500, {"error": f"Server error: {name}{hint}."})
