"""
Statement integrity check: opening + money in - money out must equal closing.

STARTER VERSION. Owner: Teammate 4. Standard library only.
"""
from __future__ import annotations

from logic.report.fmt import lakh


def check_statement(opening, transactions: list[dict], closing) -> dict:
    """
    Uses only bank/wallet lines. If the statement adds up, those lines are marked verified=True
    (the list is updated in place). Khata / WhatsApp / manual lines stay owner-declared.
    """
    lines = [t for t in transactions if t.get("source") in ("bank", "wallet")]
    if opening is None or closing is None:
        return {
            "checked": False, "passed": None, "difference": None,
            "message": "Statement balances not found, so the statement could not be checked.",
            "message_ru": "Statement mein balance nahi mila, is liye hisaab check nahi ho saka.",
        }
    total_in = sum(float(t.get("amount") or 0) for t in lines if t.get("direction") == "in")
    total_out = sum(float(t.get("amount") or 0) for t in lines if t.get("direction") == "out")
    difference = round(float(opening) + total_in - total_out - float(closing), 2)
    passed = abs(difference) < 1
    for t in lines:
        t["verified"] = passed
    if passed:
        message = "Statement adds up: opening + money in - money out = closing. Bank lines verified."
        message_ru = ("Bank statement ka hisaab theek hai: shuru ka balance + aaya paisa - gaya paisa = aakhri balance. "
                      "Bank lines confirm ho gayin.")
    else:
        message = (
            f"Statement does not add up by Rs {abs(difference):,.0f}. "
            "Check for missing pages or edited lines. Bank lines are not marked verified."
        )
        message_ru = (f"Bank statement ka hisaab Rs {lakh(abs(difference))} se nahi milta. "
                      "Check karein koi page reh to nahi gaya, ya koi line badli to nahi.")
    return {
        "checked": True,
        "passed": passed,
        "difference": int(difference) if float(difference).is_integer() else difference,
        "message": message,
        "message_ru": message_ru,
    }


def combine_statements(statements: list[dict]):
    """
    Several statements -> one (opening, closing) pair for check_statement.
    Each statement: {"opening_balance", "closing_balance", "period_start", "period_end"}.
    - The same statement uploaded twice counts once.
    - Consecutive statements of one account (next opening == previous closing) are chained:
      first opening ... last closing.
    - Separate accounts (e.g. a bank account and a JazzCash wallet) are added together,
      because the check runs on all their lines at once.
    Returns (None, None) if any balance is missing.
    """
    uniq, seen = [], set()
    for st in statements:
        k = (st.get("opening_balance"), st.get("closing_balance"), st.get("period_start"), st.get("period_end"))
        if k not in seen:
            seen.add(k)
            uniq.append(st)
    if not uniq or any(st.get("opening_balance") is None or st.get("closing_balance") is None for st in uniq):
        return None, None
    uniq.sort(key=lambda st: (st.get("period_start") or "", st.get("period_end") or ""))
    chains: list[list[dict]] = []
    for st in uniq:
        for ch in chains:
            last = ch[-1]
            follows = (st.get("period_start") or "") >= (last.get("period_end") or "")
            if follows and abs(float(st["opening_balance"]) - float(last["closing_balance"])) < 0.01:
                ch.append(st)
                break
        else:
            chains.append([st])
    opening = sum(float(ch[0]["opening_balance"]) for ch in chains)
    closing = sum(float(ch[-1]["closing_balance"]) for ch in chains)
    return round(opening, 2), round(closing, 2)
