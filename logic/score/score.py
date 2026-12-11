"""
Readiness Checklist Score (0-100): a checklist of what lenders look at, NOT a credit decision.

Owner: Teammate 4.
Fairness rule: never use gender, age, location, religion or family details.
Every factor has English text (reason, how_to_improve) and Roman Urdu twins (reason_ru, how_to_improve_ru).
The frontend falls back to English when a _ru field is missing. The scoring maths is fixed: wording only.
Standard library only.
"""
from __future__ import annotations

import statistics
from datetime import date

from logic.report.fmt import month_label, plural

DISCLAIMER = ("This is a readiness checklist to help prepare a loan application, not a credit decision. "
              "The bank makes the decision.")
DISCLAIMER_RU = "Yeh sirf loan ki tayyari ki checklist hai, loan ka faisla nahi. Faisla bank karta hai."


def _band(total: int) -> str:
    if total >= 75:
        return "Ready to apply"
    if total >= 50:
        return "Almost ready"
    return "Build your record"


def _factor(name, points, max_points, reason, tip, reason_ru, tip_ru):
    return {
        "name": name,
        "points": round(max(0, min(points, max_points)), 1),
        "max": max_points,
        "reason": reason,
        "how_to_improve": tip,
        "reason_ru": reason_ru,
        "how_to_improve_ru": tip_ru,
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


def _months_word(x: float) -> str:
    """0.6 -> '0.6 months', 1.0 -> '1.0 month'."""
    return f"{x:.1f} {'month' if round(x, 1) == 1.0 else 'months'}"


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
    reason = f"{plural(n_months, 'month')} of records in the last 12 months. Lenders like to see 12 months."
    reason_ru = f"Pichle 12 mahine mein aap ka {n_months} mahine ka record hai. Bank 12 mahine ka record dekhna pasand karte hain."
    if old:
        reason += f" {plural(len(old), 'older month')} (from {month_label(old[0]['month'])}) are kept but not counted."
        reason_ru += (f" {len(old)} purane mahine ({month_label(old[0]['month'])} se) ka record bhi hai, "
                      "lekin woh score mein nahi gina.")
    if future:
        reason += (f" {plural(len(future), 'month')} {'is' if len(future) == 1 else 'are'} dated in the future: "
                   "check those dates.")
        reason_ru += f" {len(future)} mahine ki tareekh aage ki likhi hai, yeh tareekhein check karein."
    if recent:
        first = recent[0]["month"]
        span = [m for m in _month_range(first, recent[-1]["month"])]
        gaps = [m for m in span if m not in {r["month"] for r in recent}]
        if gaps:
            # English keeps YYYY-MM here (tests/test_scenarios.py checks it); Roman Urdu shows "Aug 2026".
            more = '...' if len(gaps) > 4 else ''
            reason += f" No records for {', '.join(gaps[:4])}{more}."
            reason_ru += f" {', '.join(month_label(g) for g in gaps[:4])}{more} ka record nahi hai."
        if n_months >= 12:
            tip, tip_ru = "Full points at 12 months.", "12 mahine ka record hai, poore number."
        else:
            tip = f"Keep recording for {plural(12 - n_months, 'more month')}."
            tip_ru = f"{12 - n_months} mahine aur record rakhein."
    else:
        newest = all_months[-1]["month"] if all_months else None
        if newest:
            # English keeps YYYY-MM here (tests/test_scenarios.py checks it).
            tip = f"Your newest record is from {newest}. Add records from the last 12 months."
            tip_ru = f"Aap ka sab se naya record {month_label(newest)} ka hai. Pichle 12 mahine ka record daalein."
        else:
            tip = "Upload and confirm some records first."
            tip_ru = "Pehle apna record upload karein aur check karke confirm karein."
    factors.append(_factor("Record length", pts, 20, reason, tip, reason_ru, tip_ru))

    # 2. Traceable income (20)
    total_in = sum(float(t.get("amount") or 0) for t in confirmed if t.get("direction") == "in")
    traced = sum(float(t.get("amount") or 0) for t in confirmed
                 if t.get("direction") == "in" and t.get("source") in ("bank", "wallet"))
    share = traced / total_in if total_in else 0
    good = share >= 0.8
    factors.append(_factor(
        "Traceable income", 20 * share, 20,
        f"{share:.0%} of money received shows up in a bank or wallet account.",
        "Good: most income can be traced." if good else
        "Ask customers to pay by JazzCash/Easypaisa/Raast or deposit cash sales weekly.",
        f"Aap ki aamdani ka {share:.0%} bank ya wallet mein nazar aata hai.",
        "Bohat achha: zyada tar aamdani bank mein nazar aati hai." if good else
        "Customers se JazzCash, Easypaisa ya Raast se payment lein, ya cash bikri har hafte bank mein jama karwayein.",
    ))

    # 3. Consistency (15): complete months only (the current month is still running)
    incomes = [m["money_in"] for m in months if m.get("money_in") and m["month"] != this_month]
    if len(incomes) >= 2 and statistics.mean(incomes) > 0:
        cv = statistics.pstdev(incomes) / statistics.mean(incomes)
        pts = 15 if cv <= 0.2 else 10 if cv <= 0.4 else 5 if cv <= 0.6 else 0
        reason = f"Monthly income varies by about {cv:.0%} from the average."
        reason_ru = f"Aap ki har mahine ki aamdani average se taqreeban {cv:.0%} kam ya zyada hoti hai."
        if pts < 15:
            tip = "Steady months score best; note seasonal months (Eid, Ramzan) in the file."
            tip_ru = "Har mahine barabar bikri sab se achhi hai. Eid ya Ramzan jaise mahino ka zikr file mein kar dein."
        else:
            tip, tip_ru = "Income is steady month to month.", "Aap ki aamdani har mahine barabar hai."
    else:
        pts = 0
        reason, tip = "Need at least 2 months of income to judge consistency.", "Add more months of records."
        reason_ru = "Yeh dekhne ke liye kam az kam 2 mahine ki aamdani chahiye."
        tip_ru = "Aur mahino ka record daalein."
    factors.append(_factor("Consistency", pts, 15, reason, tip, reason_ru, tip_ru))

    # 4. Profitability (15)
    if n_months:
        profitable = sum(1 for m in months if (m.get("profit") or 0) > 0)
        pts = 15 * profitable / n_months
        reason = f"{profitable} of {plural(n_months, 'month')} made a profit."
        reason_ru = f"{n_months} mein se {profitable} mahine munafa hua."
        if profitable < n_months:
            tip = "Record all expenses honestly; lenders trust real numbers over perfect ones."
            tip_ru = "Saare kharche sahi sahi likhein. Bank asli hisaab par zyada bharosa karta hai."
        else:
            tip, tip_ru = "Every month was profitable.", "Har mahine munafa hua."
    else:
        pts = 0
        reason, tip = "No months to check yet.", "Confirm some transactions first."
        reason_ru, tip_ru = "Abhi check karne ke liye koi mahina nahi hai.", "Pehle kuch lines confirm karein."
    factors.append(_factor("Profitability", pts, 15, reason, tip, reason_ru, tip_ru))

    # 5. Cash buffer (10)
    balances = [m["closing_balance"] for m in months if m.get("closing_balance") is not None]
    outs = [m["money_out"] for m in months if m.get("money_out")]
    if balances and outs and statistics.mean(outs) > 0:
        ratio = statistics.mean(balances) / statistics.mean(outs)
        pts = 10 if ratio >= 1 else 5 if ratio >= 0.5 else 0
        reason = f"Average bank balance covers about {_months_word(ratio)} of spending."
        reason_ru = f"Aap ka bank balance taqreeban {ratio:.1f} mahine ka kharcha chala sakta hai."
        if pts < 10:
            tip, tip_ru = "Keep at least one month of expenses in the account.", "Bank mein kam az kam ek mahine ka kharcha rakhein."
        else:
            tip, tip_ru = "Healthy cash buffer.", "Bank mein achha paisa bacha hai."
    else:
        pts = 0
        reason, tip = "No bank balance data, so the cash buffer can't be checked.", "Upload a bank or wallet statement."
        reason_ru = "Bank balance nahi mila, is liye yeh check nahi ho saka."
        tip_ru = "Bank ya wallet statement upload karein."
    factors.append(_factor("Cash buffer", pts, 10, reason, tip, reason_ru, tip_ru))

    # 6. Documentation (10)
    sources = {t.get("source") for t in confirmed}
    kinds = [s for s in ("bank", "wallet", "khata", "whatsapp") if s in sources]
    all_kinds = len(kinds) == 4
    factors.append(_factor(
        "Documentation", 2.5 * len(kinds), 10,
        f"Records from {len(kinds)} of 4 source types: {', '.join(kinds) or 'none'}.",
        "All record types present." if all_kinds else "Add the missing record types (bank, wallet, khata, WhatsApp orders).",
        f"4 mein se {len(kinds)} qisam ka record hai: {', '.join(kinds) or 'koi nahi'}.",
        "Har qisam ka record maujood hai." if all_kinds else "Jo record reh gaya hai woh bhi daalein (bank, wallet, khata, WhatsApp orders).",
    ))

    # 7. Data quality (10)
    verified = sum(1 for t in confirmed if t.get("verified"))
    vshare = verified / len(confirmed) if confirmed else 0
    pts = 10 * vshare
    integrity = books.get("integrity") or {}
    reason = f"{vshare:.0%} of lines are bank-verified; the rest are owner-declared."
    reason_ru = f"{vshare:.0%} lines bank record se confirm hain; baqi aap ki apni likhi hui hain."
    if integrity.get("checked") and integrity.get("passed") is False:
        pts -= 5
        reason += " The bank statement does not add up (-5)."
        reason_ru += " Bank statement ka hisaab nahi milta (-5)."
    if pts < 10:
        tip = "Upload complete statements so more lines can be verified."
        tip_ru = "Poori bank statement upload karein, taake zyada lines confirm ho sakein."
    else:
        tip, tip_ru = "Records are well verified.", "Aap ka record bank se achhi tarah confirm hai."
    factors.append(_factor("Data quality", pts, 10, reason, tip, reason_ru, tip_ru))

    total = int(round(sum(f["points"] for f in factors)))
    notes, notes_ru = [], []
    if old and not recent:
        notes.append("All records are more than 12 months old. Lenders will want recent records.")
        notes_ru.append("Aap ka saara record 12 mahine se purana hai. Bank naya record dekhna chahega.")
    elif old:
        notes.append(f"Records before {month_label(window_start)} are shown in the books but not scored.")
        notes_ru.append(f"{month_label(window_start)} se pehle ka record hisaab mein dikhaya gaya hai, lekin score mein nahi gina.")
    return {
        "score": total,
        "band": _band(total),
        "factors": factors,
        "notes": notes,
        "notes_ru": notes_ru,
        "scored_from": window_start,
        "disclaimer": DISCLAIMER,
        "disclaimer_ru": DISCLAIMER_RU,
    }
