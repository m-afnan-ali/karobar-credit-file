"""
Readiness Checklist Score (0-100): a checklist of what lenders look at, NOT a credit decision.

STARTER VERSION written with the backend. Owner: Teammate 4.
Fairness rule: never use gender, age, location, religion or family details.
Standard library only.
"""
from __future__ import annotations

import statistics
from datetime import date


def _band(total: int) -> str:
    if total >= 75:
        return "Ready to apply"
    if total >= 50:
        return "Almost ready"
    return "Build your record"


def _factor(name, points, max_points, reason, tip):
    return {
        "name": name,
        "points": round(max(0, min(points, max_points)), 1),
        "max": max_points,
        "reason": reason,
        "how_to_improve": tip,
    }


def _month_range(first: str, last: str) -> list[str]:
    y, m = int(first[:4]), int(first[5:7])
    out = []
    while f"{y:04d}-{m:02d}" <= last and len(out) < 240:
        out.append(f"{y:04d}-{m:02d}")
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def _months_back(today: date, n: int) -> str:
    y, m = today.year, today.month - n
    while m <= 0:
        m += 12
        y -= 1
    return f"{y:04d}-{m:02d}"


def score(transactions: list[dict], books: dict, today: date | None = None) -> dict:
    """
    Only the last 12 months count (that's what lenders look at); older months are listed but not scored.
    The current month is still running, so it is left out of the consistency check.
    """
    today = today or date.today()
    confirmed = [t for t in transactions if t.get("status") == "confirmed"]
    all_months = books.get("months", [])
    window_start, this_month = _months_back(today, 11), today.strftime("%Y-%m")
    recent = [m for m in all_months if window_start <= m["month"] <= this_month]
    old = [m for m in all_months if m["month"] < window_start]
    future = [m for m in all_months if m["month"] > this_month]
    months = recent or all_months  # if everything is old, still judge it, but record length gets no points
    if recent:
        keep = {m["month"] for m in recent}
        confirmed = [t for t in confirmed if (t.get("date") or "")[:7] in keep]
    n_months = len(recent)
    factors = []

    # 1. Record length (20): months with records in the last 12 months
    pts = 20 if n_months >= 12 else 16 if n_months >= 9 else 12 if n_months >= 6 else 6 if n_months >= 3 else 0
    reason = f"{n_months} month(s) of records in the last 12 months. Lenders like to see 12 months."
    if old:
        reason += f" {len(old)} older month(s) (from {old[0]['month']}) are kept but not counted."
    if future:
        reason += f" {len(future)} month(s) are dated in the future: check those dates."
    if recent:
        first = recent[0]["month"]
        span = [m for m in _month_range(first, recent[-1]["month"])]
        gaps = [m for m in span if m not in {r["month"] for r in recent}]
        if gaps:
            reason += f" No records for {', '.join(gaps[:4])}{'...' if len(gaps) > 4 else ''}."
        tip = "Full points at 12 months." if n_months >= 12 else f"Keep recording for {12 - n_months} more month(s)."
    else:
        newest = all_months[-1]["month"] if all_months else None
        tip = (f"Your newest record is from {newest}. Add records from the last 12 months."
               if newest else "Upload and confirm some records first.")
    factors.append(_factor("Record length", pts, 20, reason, tip))

    # 2. Traceable income (20)
    total_in = sum(float(t.get("amount") or 0) for t in confirmed if t.get("direction") == "in")
    traced = sum(float(t.get("amount") or 0) for t in confirmed
                 if t.get("direction") == "in" and t.get("source") in ("bank", "wallet"))
    share = traced / total_in if total_in else 0
    factors.append(_factor(
        "Traceable income", 20 * share, 20,
        f"{share:.0%} of money received shows up in a bank or wallet account.",
        "Ask customers to pay by JazzCash/Easypaisa/Raast or deposit cash sales weekly."
        if share < 0.8 else "Good: most income can be traced.",
    ))

    # 3. Consistency (15): complete months only (the current month is still running)
    incomes = [m["money_in"] for m in months if m.get("money_in") and m["month"] != this_month]
    if len(incomes) >= 2 and statistics.mean(incomes) > 0:
        cv = statistics.pstdev(incomes) / statistics.mean(incomes)
        pts = 15 if cv <= 0.2 else 10 if cv <= 0.4 else 5 if cv <= 0.6 else 0
        reason = f"Monthly income varies by about {cv:.0%} from the average."
        tip = "Steady months score best; note seasonal months (Eid, Ramzan) in the file." if pts < 15 else "Income is steady month to month."
    else:
        pts, reason, tip = 0, "Need at least 2 months of income to judge consistency.", "Add more months of records."
    factors.append(_factor("Consistency", pts, 15, reason, tip))

    # 4. Profitability (15)
    if n_months:
        profitable = sum(1 for m in months if (m.get("profit") or 0) > 0)
        pts = 15 * profitable / n_months
        reason = f"{profitable} of {n_months} month(s) made a profit."
        tip = "Record all expenses honestly; lenders trust real numbers over perfect ones." if profitable < n_months else "Every month was profitable."
    else:
        pts, reason, tip = 0, "No months to check yet.", "Confirm some transactions first."
    factors.append(_factor("Profitability", pts, 15, reason, tip))

    # 5. Cash buffer (10)
    balances = [m["closing_balance"] for m in months if m.get("closing_balance") is not None]
    outs = [m["money_out"] for m in months if m.get("money_out")]
    if balances and outs and statistics.mean(outs) > 0:
        ratio = statistics.mean(balances) / statistics.mean(outs)
        pts = 10 if ratio >= 1 else 5 if ratio >= 0.5 else 0
        reason = f"Average bank balance covers about {ratio:.1f} month(s) of spending."
        tip = "Keep at least one month of expenses in the account." if pts < 10 else "Healthy cash buffer."
    else:
        pts, reason, tip = 0, "No bank balance data, so the cash buffer can't be checked.", "Upload a bank or wallet statement."
    factors.append(_factor("Cash buffer", pts, 10, reason, tip))

    # 6. Documentation (10)
    sources = {t.get("source") for t in confirmed}
    kinds = [s for s in ("bank", "wallet", "khata", "whatsapp") if s in sources]
    factors.append(_factor(
        "Documentation", 2.5 * len(kinds), 10,
        f"Records from {len(kinds)} of 4 source types: {', '.join(kinds) or 'none'}.",
        "Add the missing record types (bank, wallet, khata, WhatsApp orders)." if len(kinds) < 4 else "All record types present.",
    ))

    # 7. Data quality (10)
    verified = sum(1 for t in confirmed if t.get("verified"))
    vshare = verified / len(confirmed) if confirmed else 0
    pts = 10 * vshare
    integrity = books.get("integrity") or {}
    reason = f"{vshare:.0%} of lines are bank-verified; the rest are owner-declared."
    if integrity.get("checked") and integrity.get("passed") is False:
        pts -= 5
        reason += " The bank statement does not add up (-5)."
    factors.append(_factor(
        "Data quality", pts, 10, reason,
        "Upload complete statements so more lines can be verified." if pts < 10 else "Records are well verified.",
    ))

    total = int(round(sum(f["points"] for f in factors)))
    notes = []
    if old and not recent:
        notes.append("All records are more than 12 months old. Lenders will want recent records.")
    elif old:
        notes.append(f"Records before {window_start} are shown in the books but not scored.")
    return {
        "score": total,
        "band": _band(total),
        "factors": factors,
        "notes": notes,
        "scored_from": window_start,
        "disclaimer": "This is a readiness checklist to help prepare a loan application, not a credit decision. The bank makes the decision.",
    }
