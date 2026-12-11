"""
Books engine: confirmed transactions -> monthly books summary (docs/WORKFLOW.md, A4).

STARTER VERSION written with the backend so the API works end to end.
Owner: Teammate 4. Improve freely, but keep the function names and return shapes.
Standard library only.
"""
from __future__ import annotations

from collections import defaultdict

from logic.books.integrity import check_statement

_RULES = [
    ("rent", ("rent", "kiraya", "kiraaya")),
    ("utilities", ("bijli", "wapda", "lesco", "pesco", "iesco", "kesc", "k-electric", "electric", "sui gas", "gas bill", "ptcl", "internet", "water")),
    ("salary", ("salary", "tankhwah", "tankha", "wages", "helper")),
    ("loan_repayment", ("loan", "installment", "qist", "emi")),
    ("owner_withdrawal", ("ghar", "home expense", "personal", "owner withdrawal", "drawing", "atm cash withdrawal", "atm withdrawal")),
    ("transfer", ("own account", "self transfer", "ibft self", "to self")),
    ("stock_purchase", ("wholesale", "wholesaler", "supplier", "distributor", "stock", "maal", "purchase", "khareed", "kharid", "agency", "traders")),
]

_OUT_ONLY = {"rent", "utilities", "salary", "stock_purchase", "owner_withdrawal", "loan_repayment"}
_FARE_WORDS = ("rickshaw", "riksha", "qingqi", "bhara", "fare", "gaari ka", "taxi")


def guess_category(description: str, direction: str = "in") -> str:
    """Simple keyword rules. The owner can change the category on the review screen."""
    text = (description or "").lower()
    # "kiraya" also means a fare ("rickshaw kiraya"), which is a running cost, not shop rent.
    if any(w in text for w in _FARE_WORDS):
        return "other"
    for category, words in _RULES:
        if any(w in text for w in words):
            if direction == "in" and category in _OUT_ONLY:
                # money coming IN can't be rent, a bill or a stock purchase: a "wholesale order" paid to us is a sale
                return "sales" if category == "stock_purchase" else "other"
            return category
    return "sales" if direction == "in" else "other"


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _clean(n: float):
    n = round(n, 2)
    return int(n) if float(n).is_integer() else n


def build_books(transactions: list[dict], opening_balance=None, closing_balance=None) -> dict:
    confirmed = [t for t in transactions if t.get("status") == "confirmed" and t.get("date")]

    months = defaultdict(lambda: {"money_in": 0.0, "money_out": 0.0})
    by_category = defaultdict(float)
    by_source = defaultdict(float)
    for t in confirmed:
        amt = _num(t.get("amount"))
        key = "money_in" if t.get("direction") == "in" else "money_out"
        months[t["date"][:7]][key] += amt
        by_category[t.get("category") or "other"] += amt if t.get("direction") == "in" else -amt
        if t.get("direction") == "in":
            by_source[t.get("source") or "manual"] += amt

    # Running balance follows the bank account only (cash in the drawer is not on the statement).
    balance = _num(opening_balance) if opening_balance is not None else None
    bank_by_month = defaultdict(float)
    for t in confirmed:
        if t.get("source") in ("bank", "wallet"):
            sign = 1 if t.get("direction") == "in" else -1
            bank_by_month[t["date"][:7]] += sign * _num(t.get("amount"))

    # Only months the statement covers get a balance: before or after it, the bank balance is unknown.
    covered = (min(bank_by_month), max(bank_by_month)) if bank_by_month else None
    month_rows = []
    for m in sorted(months):
        mi, mo = months[m]["money_in"], months[m]["money_out"]
        known = balance is not None and covered and covered[0] <= m <= covered[1]
        if known:
            balance += bank_by_month.get(m, 0.0)
        month_rows.append({
            "month": m,
            "money_in": _clean(mi),
            "money_out": _clean(mo),
            "profit": _clean(mi - mo),
            "closing_balance": _clean(balance) if known else None,
        })

    total_in = sum(r["money_in"] for r in month_rows)
    total_out = sum(r["money_out"] for r in month_rows)
    bank_lines = [t for t in confirmed if t.get("source") in ("bank", "wallet")]
    integrity = check_statement(opening_balance, bank_lines, closing_balance) if bank_lines else {
        "checked": False, "passed": None, "difference": None,
        "message": "No bank or wallet statement uploaded yet.",
        "message_ru": "Abhi tak koi bank ya wallet statement upload nahi hui.",
    }

    return {
        "months": month_rows,
        "totals": {
            "money_in": _clean(total_in),
            "money_out": _clean(total_out),
            "profit": _clean(total_in - total_out),
            "avg_monthly_profit": _clean((total_in - total_out) / len(month_rows)) if month_rows else 0,
            "transactions": len(confirmed),
        },
        "by_category": {k: _clean(v) for k, v in sorted(by_category.items())},
        "income_by_source": {k: _clean(v) for k, v in sorted(by_source.items())},
        "opening_balance": opening_balance,
        "closing_balance": closing_balance,
        "integrity": integrity,
    }
