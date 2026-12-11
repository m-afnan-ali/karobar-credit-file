"""
Parsers: turn raw records into transactions (the shared format in docs/FRONTEND-API.md).

Owner: Teammate 3. Keep the function names and return shapes (the Lambda imports them).
Standard library only (this folder is copied into the Lambda zip).

Handles messy real-world input: day/month or month/day dates (decided per file), Urdu digits,
"1.5 lakh" / "2 hazar" / "12k", Excel date serials, semicolon CSVs, title rows above the header,
separate In/Out (Aamad/Kharch, Jama/Naam) columns, signed amounts, Dr/Cr columns, wallet statements,
WhatsApp exports from Android, iOS and US-locale phones, and Urdu-script chats.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import date, datetime, timedelta

from logic.books.books import guess_category

CATEGORIES = {
    "sales", "stock_purchase", "rent", "utilities", "salary",
    "owner_withdrawal", "loan_repayment", "transfer", "other",
}
OUT_CATEGORIES = {"stock_purchase", "rent", "utilities", "salary", "owner_withdrawal", "loan_repayment"}

_URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NUM = r"\d[\d,]*(?:\.\d+)?"
_MULT_RE = re.compile(r"^\s*(lakh|lakhs|lac|lacs|laakh|hazar|hazaar|hzar|thousand|k|crore|crores|karor|karod)\b", re.I)
_MULT = {"lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000, "laakh": 100000,
         "hazar": 1000, "hazaar": 1000, "hzar": 1000, "thousand": 1000, "k": 1000,
         "crore": 10000000, "crores": 10000000, "karor": 10000000, "karod": 10000000}


# ---------------------------------------------------------------- small helpers
def _clean_num(n: float):
    return int(n) if float(n).is_integer() else round(n, 2)


def parse_amount(value):
    """'Rs 1,850/-' -> 1850 ; '1.5 lakh' -> 150000 ; '2 hazar' -> 2000 ; '12k' -> 12000 ; '۱۸۵۰' -> 1850.
    Always positive: the direction (in/out) is decided separately. 'Cr'/'Dr' suffixes are ignored."""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return None if value != value else _clean_num(abs(float(value)))
    s = str(value).translate(_URDU_DIGITS)
    m = re.search(_NUM, s)
    if not m:
        return None
    try:
        num = float(m.group(0).replace(",", ""))
    except ValueError:
        return None
    mult = _MULT_RE.match(s[m.end():])
    if mult:
        num *= _MULT[mult.group(1).lower()]
    return _clean_num(num)


def amount_sign(value) -> int:
    """-1 for '-1,850', '(1,850)' or '1,850 Dr'; +1 otherwise."""
    s = str(value or "").strip().lower()
    if s.startswith("-") or s.startswith("(") or re.search(r"\bdr\.?$", s):
        return -1
    return 1


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def _ymd(y, mo, d):
    if y < 100:
        y += 2000
    try:
        return date(y, mo, d).strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse_date(value, order: str = "dmy"):
    """
    Returns 'YYYY-MM-DD' or None. Pakistan writes day/month/year, so 'dmy' is the default;
    pass order='mdy' for files that use month/day (use detect_date_order on the whole file).
    If a date can only be month/day (e.g. 11/30/2026) it is read that way even in 'dmy' mode.
    """
    if value is None:
        return None
    if isinstance(value, (date, datetime)):
        return value.strftime("%Y-%m-%d")
    s = str(value).translate(_URDU_DIGITS).strip()
    if not s:
        return None
    s = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", s, flags=re.I)
    if re.fullmatch(r"\d{5}(\.0+)?", s):                                  # Excel serial date
        n = int(float(s))
        if 30000 <= n <= 60000:
            return (date(1899, 12, 30) + timedelta(days=n)).strftime("%Y-%m-%d")
        return None
    m = re.match(r"^(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", s)             # 2026-11-03, 2026/11/03
    if m:
        return _ymd(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = re.match(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", s)            # 03/11/2026, 3-11-26
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if order == "mdy":
            a, b = b, a
        if b > 12 and a <= 12:                                              # only valid the other way round
            a, b = b, a
        return _ymd(y, b, a)
    m = re.match(r"^(\d{1,2})[\s\-/]*([A-Za-z]{3})[A-Za-z]*[\s\-/,]*(\d{2,4})", s)  # 03 Nov 2026, 03-Nov-26
    if m and m.group(2).lower() in _MONTHS:
        return _ymd(int(m.group(3)), _MONTHS[m.group(2).lower()], int(m.group(1)))
    m = re.match(r"^([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{1,2}),?\s+(\d{2,4})", s)  # Nov 3, 2026
    if m and m.group(1).lower() in _MONTHS:
        return _ymd(int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2)))
    return None


def detect_date_order(values) -> str:
    """Looks at every a/b/yyyy date in a file: if any second part is > 12 (and no first part is), the file is month/day."""
    dmy = mdy = 0
    for v in values:
        m = re.match(r"^\[?(\d{1,2})[/\-.](\d{1,2})[/\-.]\d{2,4}", str(v or "").translate(_URDU_DIGITS).strip())
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        if a > 12:
            dmy += 1
        elif b > 12:
            mdy += 1
    return "mdy" if mdy and not dmy else "dmy"


def make_txn(*, date_, amount, direction, description="", counterparty=None, source,
             source_file=None, confidence=0.9, category=None, verified=False):
    direction = direction if direction in ("in", "out") else "in"
    category = category if category in CATEGORIES else guess_category(description or "", direction)
    return {
        "id": "",  # set by assign_stable_ids
        "date": date_,
        "amount": amount,
        "direction": direction,
        "category": category,
        "counterparty": counterparty,
        "description": (description or "").strip()[:200],
        "source": source,
        "source_file": source_file,
        "confidence": round(float(confidence), 2),
        "verified": bool(verified),
        "status": "draft",
    }


def assign_stable_ids(txns: list[dict]) -> list[dict]:
    """
    The id depends only on what the line IS (source, date, amount, direction, and how many identical lines
    came before it), so uploading the same file twice, or two overlapping statements, overwrites instead of
    doubling the books. Two identical lines in one file keep separate ids, but the second is flagged.
    """
    seen: dict[tuple, int] = {}
    for t in txns:
        k = (t.get("source"), t.get("date"), t.get("amount"), t.get("direction"))
        n = seen.get(k, 0)
        seen[k] = n + 1
        h = hashlib.sha1(repr((*k, n)).encode()).hexdigest()[:12]
        t["id"] = f"{(t.get('source') or 'x')[:2]}-{h}"
        if n > 0:
            t["confidence"] = min(t.get("confidence") or 0.6, 0.6)  # possible duplicate: owner should look
    return txns


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z]", "", (h or "").lower())


def _is_udhaar_given(text: str) -> bool:
    """Credit given (no cash yet). A repayment ('udhaar wapsi') is real money in, so it is NOT skipped."""
    low = (text or "").lower()
    credit = any(w in low for w in ("udhaar", "udhar", "credit given", "qarz diya", "khate mein likh", "khaate mein likh"))
    repaid = any(w in low for w in ("wapsi", "wapas", "wapis", "paid back", "received", "wasool", "ada kar", "lauta"))
    return credit and not repaid


_IN_TYPE_WORDS = ("payment received", "received", "sale", "wasooli", "wasool", "jama", "bikri", "naqad", "aamad", "income", "wapsi")
_OUT_TYPE_WORDS = ("purchase", "khareed", "kharid", "expense", "kharcha", "kharch", "paid", "rent", "kiraya", "bill",
                   "salary", "tankhwah", "payment made", "diya")


def _direction_from_words(kind: str, desc: str):
    """Returns 'in' / 'out' from the type column, else from the description's category, else None."""
    k = (kind or "").lower()
    if any(w in k for w in _IN_TYPE_WORDS):
        return "in"
    if any(w in k for w in _OUT_TYPE_WORDS):
        return "out"
    if guess_category(f"{kind} {desc}", "out") in OUT_CATEGORIES:
        return "out"
    if any(w in f"{k} {(desc or '').lower()}" for w in ("rickshaw", "riksha", "bhara", "fare", "kharch", "kharcha", "chai paani", "shopper")):
        return "out"  # running costs with no type column
    return None


# ---------------------------------------------------------------- khata CSV
_HEADER_ALIASES = {
    "date": {"date", "tareekh", "tarikh", "day", "dated", "din", "datetime", "dateandtime", "txndate", "transactiondate"},
    "party": {"customerorsupplier", "customer", "supplier", "name", "party", "grahak", "customername", "partyname"},
    "item": {"item", "items", "description", "details", "detail", "saman", "cheez", "tafseel", "particulars", "narration", "remarks"},
    "amount": {"amount", "rupees", "rs", "raqam", "rakam", "total", "amountrs", "amountpkr", "rupay", "paise", "paisay"},
    "type": {"type", "entrytype", "kind", "nature", "qisam", "qism", "nauiyat", "entry", "transactiontype"},
    "in": {"in", "aamad", "amad", "jama", "received", "credit", "deposit", "wasooli", "moneyin", "cashin", "income", "amountin"},
    "out": {"out", "kharch", "kharcha", "paid", "debit", "withdrawal", "moneyout", "cashout", "expense", "expenses", "amountout"},
}


def _read_csv_rows(text: str) -> list[list[str]]:
    text = (text or "").lstrip("﻿")
    sample = "\n".join(text.splitlines()[:20])
    counts = {d: sample.count(d) for d in (",", ";", "\t", "|")}
    delim = max(counts, key=counts.get) if any(counts.values()) else ","
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]


def _map_header(row: list[str], body: list[list[str]]) -> dict:
    heads = [_norm_header(h) for h in row]
    col = {}
    for field, aliases in _HEADER_ALIASES.items():
        for i, h in enumerate(heads):
            if h in aliases and field not in col and i not in col.values():
                col[field] = i
    # "naam" is a name column in normal use but the debit column in Urdu bookkeeping (jama / naam):
    # decide from the cells under it.
    for i, h in enumerate(heads):
        if h == "naam" and i not in col.values():
            cells = [r[i] for r in body[:30] if i < len(r) and r[i].strip()]
            numeric = sum(1 for c in cells if parse_amount(c) is not None and not re.search(r"[A-Za-z]{3}", c))
            if cells and numeric / len(cells) >= 0.6:
                col.setdefault("out", i)
            else:
                col.setdefault("party", i)
    return col


def parse_khata_csv(text: str, source_file=None) -> list[dict]:
    """
    Any column order, English or Roman Urdu headers, comma / semicolon / tab separated, title rows allowed.
    Money columns: one 'amount' column (+ optional type, or a sign), or separate In / Out columns.
    'udhaar given' is credit (no cash moved yet) -> skipped; 'udhaar wapsi' (repayment) counts as money in.
    """
    rows = _read_csv_rows(text)
    if not rows:
        return []
    header_at, col = None, {}
    for i, row in enumerate(rows[:15]):  # the header may sit under a title row
        c = _map_header(row, rows[i + 1:])
        if "date" in c and ("amount" in c or "in" in c or "out" in c):
            header_at, col = i, c
            break
    if header_at is None:
        return []
    body = rows[header_at + 1:]
    order = detect_date_order(r[col["date"]] for r in body if col["date"] < len(r))

    def cell(row, field):
        i = col.get(field)
        return row[i].strip() if i is not None and i < len(row) else ""

    txns = []
    for row in body:
        kind, item, party = cell(row, "type"), cell(row, "item"), cell(row, "party") or None
        desc = " - ".join(x for x in (party, item, kind) if x)
        if _is_udhaar_given(f"{kind} {item}"):
            continue  # goods given on credit: the cash comes later as a repayment
        raw_in, raw_out, raw_amt = cell(row, "in"), cell(row, "out"), cell(row, "amount")
        if parse_amount(raw_in):
            amount, direction = parse_amount(raw_in), "in"
        elif parse_amount(raw_out):
            amount, direction = parse_amount(raw_out), "out"
        else:
            amount = parse_amount(raw_amt)
            if not amount:
                continue
            if amount_sign(raw_amt) < 0:
                direction = "out"
            else:
                direction = _direction_from_words(kind, f"{item} {party or ''}") or "in"
        raw_date = cell(row, "date")
        d = parse_date(raw_date, order)
        if not d and not raw_date and not parse_amount(raw_in or raw_out or raw_amt):
            continue
        if not d and re.search(r"(total|kul|demo|grand)", " ".join(row), re.I):
            continue  # total rows and label lines
        txns.append(make_txn(
            date_=d, amount=amount, direction=direction, description=desc, counterparty=party,
            category=guess_category(desc, direction),
            source="khata", source_file=source_file, confidence=0.95 if d else 0.5,
        ))
    return assign_stable_ids(txns)


# ---------------------------------------------------------------- WhatsApp export
# Android: "03/11/2026, 10:42 - Aslam: message"   iOS: "[03/11/2026, 10:42:11 PM] Aslam: message"
_WA_LINE = re.compile(
    r"^\[?(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}),?\s+(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:\s?[APap]\.?[Mm]\.?)?)\]?\s*(?:-\s*)?([^:]{1,60}):\s(.*)$"
)
_CUR = r"(?:(?<![A-Za-z])rs\.?|(?<![A-Za-z])pkr|rupees?|rupay[ea]?|rupaye|ruppees|روپے|روپیہ|روپئے|روپیے|روپیا)"
_MULTW = r"(?:\s*(?:lakh|lakhs|lac|lacs|laakh|hazar|hazaar|hzar|thousand|k|crore|karor|karod)\b)?"
_WA_MONEY = re.compile(rf"{_CUR}\s*({_NUM}{_MULTW})|({_NUM}{_MULTW})\s*(?:/-|{_CUR})", re.IGNORECASE)
_WA_MULT_ONLY = re.compile(rf"({_NUM}\s*(?:lakh|lakhs|lac|lacs|laakh|hazar|hazaar|crore|karor|karod)\b)", re.IGNORECASE)
_UNIT_AFTER = re.compile(r"^\s*(kg|kgs|g|gm|gms|gram|grams|kilo|ltr|litre|liter|l|ml|pack|packs|packet|pcs|pc|piece|pieces|"
                         r"bori|bag|bags|dozen|darjan|tin|tins|carton|cartons|bottle|bottles|%|baje|min|minute|am|pm|wala|wale|"
                         r"din|month|mahine|saal|number|no)\b", re.I)
_SALE_CUES = ("ok", "total", "bill", "hisaab", "hisab", "kul", "bas", "theek", "mil gaya", "rupay", "ٹھیک", "کل")
_SYSTEM = ("end-to-end encrypted", "message was deleted", "media omitted", "<media omitted>", "missed voice call",
           "missed video call", "changed the subject", "changed this group", "joined using this group", "security code changed",
           "you deleted this message", "image omitted", "sticker omitted", "audio omitted", "video omitted", "document omitted")
_WA_STAMP = re.compile(r"^\[?\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4},?\s+\d{1,2}[:.]\d{2}")
_OUT_WORDS = ("kiraya", "rent", "bijli", "bill jama", "salary", "tankhwah", "supplier", "maal liya", "maal ke",
              "purchase", "khareeda", "wholesale", "stock liya")
_SHOP_PAID_WORDS = ("transfer kar", "paise bhej", "payment kar", "ada kar", "jama kara", "de diye", "de diya",
                    "wapis kar", "wapas kar", "refund", "return kiy", "lauta")
# A price quote ("560 rs per kg hai", "1250 rs ka hai, lena hai?") is not a sale.
_QUOTE_WORDS = ("per kg", "per litre", "per liter", "per piece", "per dozen", "/kg", "rate kya", "ka rate", "rate hai",
                "lena hai", "chahiye?", "kitne ka", "kitne ki")
_PAYMENT_WORDS = ("jazzcash", "easypaisa", "raast", "bhej di", "bhej diye", "transfer", "paid", "payment", "ada kar", "mil gaya")


def _find_money(text: str, shop_msg: bool):
    """(amount, confidence) from one message, or (None, 0)."""
    t = text.translate(_URDU_DIGITS)
    m = _WA_MONEY.search(t)
    if m:
        return parse_amount(m.group(1) or m.group(2)), 0.8
    m = _WA_MULT_ONLY.search(t)
    if m:
        return parse_amount(m.group(1)), 0.75
    if not shop_msg:
        return None, 0
    # bare number from the shop ("ok 1850"): only with a sale cue, one plausible number, no unit after it
    low = t.lower()
    if not any(c in low for c in _SALE_CUES + _SHOP_PAID_WORDS + ("bhej diye", "bhej di", "transfer")):
        return None, 0
    nums = []
    for n in re.finditer(_NUM, t):
        if _UNIT_AFTER.match(t[n.end():]) or re.match(r"^\s*[:.]\d", t[n.end():]):
            continue
        v = parse_amount(n.group(0))
        if v and 50 <= v <= 10_000_000 and len(n.group(0).replace(",", "")) <= 8:
            nums.append(v)
    if len(nums) == 1:
        return nums[0], 0.6
    return None, 0


def parse_whatsapp(text: str, shop_names=("al-noor", "alnoor"), source_file=None) -> list[dict]:
    """
    One transaction per message that states a sale or payment.
    If the shop's own messages are found (sender matches shop_names), only those count,
    so a customer's 'bhej diye 1850' and the shop's 'ok 1850 rupay' are not double counted.
    Works for Android / iOS / US-locale exports (date order decided from the whole file).
    """
    raw = []
    for line in (text or "").lstrip("﻿").splitlines():
        line = (line.replace("‎", "").replace("‏", "").replace(" ", " ")
                .replace("\xa0", " ").strip())
        m = _WA_LINE.match(line.translate(_URDU_DIGITS))
        if m:
            raw.append({"rawdate": m.group(1), "sender": m.group(3).strip(), "text": m.group(4).strip()})
        elif _WA_STAMP.match(line.translate(_URDU_DIGITS)):
            raw.append({"rawdate": "", "sender": "", "text": "end-to-end encrypted"})  # system line: no sender
        elif raw and line:
            raw[-1]["text"] += " " + line  # continuation of a multi-line message
    order = detect_date_order(r["rawdate"] for r in raw)
    msgs = [{**r, "date": parse_date(r["rawdate"], order)} for r in raw
            if r["sender"] and not any(s in r["text"].lower() for s in _SYSTEM)]

    names = [n.lower() for n in shop_names if n]
    is_shop = lambda s: any(n and n in s.lower() for n in names)
    if not any(is_shop(m["sender"]) for m in msgs):
        # The saved shop name isn't in this chat (e.g. the profile wasn't filled in yet).
        # The shop is the person who states prices and totals: most of the money messages come from one sender.
        money_by = {}
        for m in msgs:
            if _find_money(m["text"], True)[0]:
                money_by[m["sender"]] = money_by.get(m["sender"], 0) + 1
        senders = {m["sender"] for m in msgs}
        if len(senders) >= 2 and money_by:
            top, n = max(money_by.items(), key=lambda kv: kv[1])
            if n >= 2 and n >= 0.6 * sum(money_by.values()):
                names = [top.lower()]
    shop_has_amounts = any(is_shop(m["sender"]) and _find_money(m["text"], True)[0] for m in msgs)

    txns, last_customer, last_order, counted = [], None, "", set()
    for m in msgs:
        shop_msg = is_shop(m["sender"])
        if not shop_msg:
            last_customer = m["sender"]
            if not _find_money(m["text"], False)[0] and len(m["text"]) > 12:
                last_order = m["text"]  # the customer's order, e.g. "bhai 5 kg cheeni aur 2 ghee bhej do"
        if shop_has_amounts and not shop_msg:
            continue
        amount, conf = _find_money(m["text"], shop_msg or not shop_has_amounts)
        if not amount:
            continue
        low = m["text"].lower()
        if any(w in low for w in _QUOTE_WORDS) or (shop_msg and low.rstrip().endswith("?")):
            continue
        if _is_udhaar_given(low):
            continue  # "udhaar mein likh diya": no cash yet
        if not shop_has_amounts:  # nobody identified as the shop: count each (day, amount) once
            if (m["date"], amount) in counted:
                continue
            counted.add((m["date"], amount))
        if shop_msg and any(w in low for w in _SHOP_PAID_WORDS + _OUT_WORDS):
            direction = "out"
        elif not shop_msg and any(w in low for w in _OUT_WORDS):
            direction = "out"
        else:
            direction = "in"
        refund = any(w in low for w in ("wapis kar", "wapas kar", "refund", "return kiy", "lauta"))
        counterparty = last_customer if shop_msg else m["sender"]
        if not shop_msg:
            conf = min(conf, 0.6)
        if any(w in low for w in _PAYMENT_WORDS):
            conf += 0.05
        if not m["date"]:
            conf = min(conf, 0.5)
        desc = f"{last_order} | {m['text']}" if shop_msg and last_order and direction == "in" else m["text"]
        txns.append(make_txn(
            date_=m["date"], amount=amount, direction=direction, description=desc,
            counterparty=counterparty, category="other" if refund else None,
            source="whatsapp", source_file=source_file, confidence=min(conf, 0.9),
        ))
        if shop_msg:
            last_order = ""
    return assign_stable_ids(txns)


# ---------------------------------------------------------------- bank / wallet statement rows
def _bank_header(heads: list[str]):
    """Maps a statement header row, or returns None if this row is not a header."""
    idx = {"date": None, "desc": None, "debit": None, "credit": None, "amount": None, "drcr": None, "balance": None}
    for i, h in enumerate(heads):
        if not h:
            continue
        if idx["date"] is None and ("date" in h or h in ("tareekh", "valuedate", "postingdate")):
            idx["date"] = i
        elif idx["balance"] is None and ("balance" in h or h == "bal"):
            idx["balance"] = i
        elif idx["drcr"] is None and h in ("drcr", "crdr", "dc", "cd", "debitcredit", "creditdebit", "type", "txntype"):
            idx["drcr"] = i
        elif idx["debit"] is None and (h in ("debit", "debits", "dr", "withdrawal", "withdrawals", "amountout", "moneyout",
                                             "paid", "sent", "out", "paidout") or h.startswith("debit") or h.startswith("withdraw")):
            idx["debit"] = i
        elif idx["credit"] is None and (h in ("credit", "credits", "cr", "deposit", "deposits", "amountin", "moneyin",
                                              "received", "in", "paidin") or h.startswith("credit") or h.startswith("deposit")):
            idx["credit"] = i
        elif idx["amount"] is None and h in ("amount", "amountpkr", "amountrs", "transactionamount", "txnamount"):
            idx["amount"] = i
        elif idx["desc"] is None and any(k in h for k in ("desc", "particular", "detail", "narration", "remark",
                                                         "transactiontype", "transaction", "reference")):
            idx["desc"] = i
    has_money = idx["debit"] is not None or idx["credit"] is not None or idx["amount"] is not None
    return idx if idx["date"] is not None and has_money else None


def bank_rows_to_transactions(rows: list[list[str]], source_file=None, source="bank") -> dict:
    """
    rows: table rows as lists of cell text (from Textract or the AI fallback). Any column order.
    Supports Debit/Credit, Withdrawal/Deposit, Amount Out/In (wallets), one signed Amount column,
    or Amount + a Dr/Cr column. Repeated headers (multi-page statements) are fine.
    Returns {"transactions": [...], "opening_balance": x|None, "closing_balance": y|None}
    """
    idx = None
    txns, opening, closing = [], None, None
    first_balance_info = None  # (balance, credit, debit) of first dated row
    last_balance = None
    dated_cells = []

    # first pass: decide the date order for the whole statement
    for row in rows:
        dated_cells.extend(str(c or "") for c in row[:3])
    order = detect_date_order(dated_cells)

    for row in rows:
        cells = [str(c or "").strip() for c in row]
        header = _bank_header([_norm_header(c) for c in cells])
        if header:
            idx = header
            continue
        if idx is None:
            continue

        get = lambda k: cells[idx[k]] if idx.get(k) is not None and idx[k] < len(cells) else ""
        desc = get("desc")
        balance = parse_amount(get("balance"))
        low = " ".join(cells).lower()
        if "opening balance" in low or "balance b/f" in low or "brought forward" in low or "previous balance" in low:
            opening = balance if balance is not None else parse_amount(get("credit") or get("debit") or get("amount"))
            continue
        if "closing balance" in low or "balance c/f" in low or "carried forward" in low:
            closing = balance if balance is not None else parse_amount(get("credit") or get("debit") or get("amount"))
            continue

        d = parse_date(get("date"), order)
        debit, credit = parse_amount(get("debit")), parse_amount(get("credit"))
        if not debit and not credit and get("amount"):
            amt = parse_amount(get("amount"))
            marker = get("drcr").lower()
            if marker.startswith("d") or "debit" in marker or "withdraw" in marker or "sent" in marker or "paid" in marker:
                debit = amt
            elif marker.startswith("c") or "credit" in marker or "deposit" in marker or "receiv" in marker:
                credit = amt
            elif amount_sign(get("amount")) < 0:
                debit = amt
            else:
                credit = amt
        if not d or not (debit or credit):
            continue
        if balance is not None:
            if first_balance_info is None:
                first_balance_info = (balance, credit or 0, debit or 0)
            last_balance = balance
        direction, amount = ("out", debit) if debit else ("in", credit)
        txns.append(make_txn(
            date_=d, amount=amount, direction=direction, description=desc,
            source=source, source_file=source_file, confidence=0.95,
        ))

    if opening is None and first_balance_info:
        bal, cr, dr = first_balance_info
        opening = round(bal - cr + dr, 2)
    if closing is None:
        closing = last_balance
    return {"transactions": assign_stable_ids(txns), "opening_balance": opening, "closing_balance": closing}


# ---------------------------------------------------------------- AI output -> transactions
def _one_amount(it: dict) -> dict:
    """{amount_in: 600} -> {amount: 600, direction: 'in'}; keeps {amount, direction} items as they are."""
    if parse_amount(it.get("amount")) is not None:
        return it
    a_in, a_out = parse_amount(it.get("amount_in")), parse_amount(it.get("amount_out"))
    if a_out and not a_in:
        return {**it, "amount": a_out, "direction": "out"}
    if a_in and not a_out:
        return {**it, "amount": a_in, "direction": "in"}
    if a_in and a_out:  # both filled: unclear, let the owner decide
        return {**it, "amount": a_in, "direction": "in", "confidence": min(float(it.get("confidence") or 0.5), 0.5)}
    return it


def _rejoin_split_rows(items: list) -> list:
    """
    On tilted photos the AI sometimes returns one ledger row as two items: date + description with no amount,
    and later an amount with no date or description. When the counts match, pair them back up in order.
    """
    has_amount = lambda it: parse_amount(it.get("amount")) is not None
    dated = lambda it: it.get("date") or it.get("date_text")
    heads = [i for i, it in enumerate(items) if not has_amount(it) and dated(it) and (it.get("description") or "").strip()]
    tails = [i for i, it in enumerate(items) if has_amount(it) and not dated(it) and not (it.get("description") or "").strip()]
    if not heads or len(heads) != len(tails) or any(t < h for h, t in zip(heads, tails)):
        return items
    merged = [dict(it) for it in items]
    for h, t in zip(heads, tails):
        merged[h]["amount"] = items[t]["amount"]
        merged[h]["direction"] = items[t].get("direction") or merged[h].get("direction")
        merged[h]["confidence"] = min(float(items[h].get("confidence") or 0.6), 0.7)  # repaired: owner should look
    drop = set(tails)
    return [it for i, it in enumerate(merged) if i not in drop]


def normalize_ai_items(items: list, source="khata", source_file=None) -> list[dict]:
    """Clean whatever the AI returned into draft transactions. Never trust it blindly.
    Accepts either {amount, direction} or the two-column form {amount_in, amount_out}."""
    items = _rejoin_split_rows([_one_amount(it) for it in items if isinstance(it, dict)])
    # Prefer the date exactly as written (date_text) and convert it ourselves with the Pakistani day-first rule:
    # the AI's own conversion is the part most likely to go wrong (e.g. 01/12 read as January 12).
    raw_dates = [str(it.get("date_text") or it.get("date") or "") for it in items]
    order = detect_date_order(raw_dates)
    txns = []
    for it in items:
        amount = parse_amount(it.get("amount"))
        desc = str(it.get("description") or it.get("item") or "").strip()
        if amount is None and not desc:
            continue
        if re.fullmatch(r"(kul|total|grand total|jama|kul jama)[\s/:a-z]*", desc.lower()) and not (it.get("date") or it.get("date_text")):
            continue  # a total row slipped through
        try:
            conf = float(it.get("confidence", 0.5))
        except (TypeError, ValueError):
            conf = 0.5
        conf = max(0.0, min(conf, 0.85))  # AI lines are never 'certain' until the owner confirms
        d = parse_date(it.get("date_text"), order) or parse_date(it.get("date"), order)
        if amount is None or not d:
            conf = min(conf, 0.5)
        counterparty = (str(it["counterparty"]).strip() or None) if it.get("counterparty") else None
        # Same cash-basis rule as the CSV parser: udhaar given stays out; udhaar repaid is money in.
        if _is_udhaar_given(f"{desc} {it.get('type') or ''}"):
            continue
        direction = str(it.get("direction") or "in").lower()
        direction = direction if direction in ("in", "out") else "in"
        txns.append(make_txn(
            date_=d, amount=amount, direction=direction, description=desc, counterparty=counterparty,
            # The AI often splits the name out ("Shaheen Traders"), so look at both for the category.
            category=guess_category(f"{desc} {counterparty or ''}", direction),
            source=source, source_file=source_file, confidence=conf,
        ))
    return assign_stable_ids(txns)


# ---------------------------------------------------------------- checks shown to the owner
def date_warnings(txns: list[dict], today: date | None = None) -> list[str]:
    """Plain-language warnings about dates: missing, in the future, or too old to help a loan application."""
    today = today or date.today()
    missing = sum(1 for t in txns if not t.get("date"))
    future = old = 0
    years = set()
    for t in txns:
        if not t.get("date"):
            continue
        d = date.fromisoformat(t["date"])
        years.add(d.year)
        if d > today + timedelta(days=1):
            future += 1
            t["confidence"] = min(t.get("confidence") or 0.5, 0.5)
        elif (today - d).days > 2 * 365:
            old += 1
    out = []
    if missing:
        out.append(f"{missing} line(s) have no readable date: please add it.")
    if future:
        out.append(f"{future} line(s) have a date in the future: check the year.")
    if old:
        out.append(f"{old} line(s) are more than 2 years old. Lenders mostly look at the last 12 months.")
    if len(years) > 1 and max(years) - min(years) > 2:
        out.append(f"This file spans {min(years)} to {max(years)}: check the dates are right.")
    return out
