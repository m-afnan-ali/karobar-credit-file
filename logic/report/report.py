"""
Loan file: an A4, print-friendly HTML page (owner opens it and uses Print -> Save as PDF).

Same structure as the app's preview: 1 Cover, 2 Books, 3 Score, 4 Sources.
Amounts in lakh format (Rs 25,14,000), months as "Sep 2026", app colours (ledger green, khata red margin).
The loan file stays in English: banks read English.

Owner: Teammate 4. Standard library only, inline CSS only.
"""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape

from logic.report.fmt import lakh as _lakh, month_label as _month_label, rs as _rs, plural

__all__ = ["render_report", "PLAIN_NAMES", "_lakh", "_rs", "_month_label"]

# Factor `name` (kept exactly, the frontend maps it) -> the plain English name the owner sees.
PLAIN_NAMES = {
    "Record length": "How many months of records",
    "Traceable income": "Income a bank can check",
    "Consistency": "Steady sales each month",
    "Profitability": "Profit",
    "Cash buffer": "Money left at month end",
    "Documentation": "Kinds of records added",
    "Data quality": "Lines backed by a bank record",
}

SOURCE_NAMES = {
    "bank": "Bank statement (verifiable)",
    "wallet": "JazzCash / Easypaisa wallet (verifiable)",
    "khata": "Khata (owner-declared)",
    "whatsapp": "WhatsApp orders (owner-declared)",
    "manual": "Typed in by owner (owner-declared)",
}

GREEN = "#1d5c46"
RED = "#c2413a"

_CSS = f"""
  @page {{ size: A4; margin: 14mm; }}
  * {{ box-sizing: border-box; }}
  html {{ background: #e9e6df; }}
  body {{ font-family: Arial, Helvetica, sans-serif; color: #1f2420; font-size: 10.5pt; line-height: 1.45;
         max-width: 820px; margin: 24px auto; padding: 22px 26px 22px 40px; background: #faf8f3;
         border-left: 1px solid {RED}; box-shadow: 0 1px 4px rgba(0,0,0,.12);
         -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  .muted {{ color: #6b6f69; }}
  .small {{ font-size: 8.5pt; }}
  .demo {{ background: #fff3f1; border: 1px solid {RED}; color: #7a2520; padding: 5px 10px; border-radius: 4px; font-size: 9pt; margin: 0 0 14px; }}
  h1 {{ font-size: 22pt; margin: 0 0 4px; color: {GREEN}; }}
  h2 {{ font-size: 12.5pt; margin: 22px 0 8px; color: {GREEN}; border-bottom: 2px solid {GREEN}; padding-bottom: 3px; }}
  h2 .num {{ display: inline-block; min-width: 22px; }}
  section {{ break-inside: avoid-page; }}
  .cover {{ display: flex; justify-content: space-between; gap: 18px; align-items: flex-start; }}
  .cover-text {{ flex: 1; }}
  .cover-text p {{ margin: 3px 0; }}
  .ring {{ width: 118px; height: 118px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center;
          background: conic-gradient({GREEN} calc(var(--pct) * 3.6deg), #dcd8cf 0); }}
  .ring-inner {{ width: 92px; height: 92px; border-radius: 50%; background: #faf8f3; text-align: center;
                display: flex; flex-direction: column; justify-content: center; }}
  .ring-score {{ font-size: 24pt; font-weight: bold; color: {GREEN}; line-height: 1; }}
  .ring-max {{ font-size: 8pt; color: #6b6f69; }}
  .band {{ text-align: center; font-weight: bold; color: {GREEN}; margin-top: 6px; font-size: 9.5pt; }}
  .note {{ font-size: 8.5pt; color: #6b6f69; text-align: center; max-width: 130px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 6px 0; }}
  th, td {{ border-bottom: 1px solid #ddd8cc; padding: 5px 6px; text-align: left; vertical-align: top; }}
  th {{ background: #eef2ef; color: {GREEN}; font-size: 9pt; }}
  td.n, th.n {{ text-align: right; white-space: nowrap; }}
  tr {{ break-inside: avoid; }}
  .neg {{ color: {RED}; }}
  .tech {{ display: block; font-size: 8pt; color: #8a8e88; font-style: italic; }}
  .ok {{ color: {GREEN}; }} .bad {{ color: {RED}; }}
  .check {{ padding: 6px 10px; border-radius: 4px; border: 1px solid #ddd8cc; }}
  .check.ok {{ background: #eef5f1; border-color: {GREEN}; }} .check.bad {{ background: #fdf0ee; border-color: {RED}; }}
  .docs {{ list-style: none; margin: 4px 0 10px; padding: 0; }}
  .docs li {{ display: flex; gap: 9px; padding: 4px 0; break-inside: avoid; }}
  .docs .box {{ flex: none; width: 14px; height: 14px; margin-top: 2px; border-radius: 3px; border: 1.5px solid #8a8e88; }}
  .docs .box.yes {{ background: {GREEN}; border-color: {GREEN};
                    box-shadow: inset 0 0 0 2px #faf8f3; }}
  .docs b {{ font-weight: bold; }}
  h3 {{ font-size: 10.5pt; margin: 12px 0 2px; color: #1f2420; }}
  footer {{ margin-top: 26px; font-size: 8.5pt; color: #6b6f69; border-top: 1px solid #ddd8cc; padding-top: 8px; }}
  @media print {{
    html {{ background: none; }}
    body {{ margin: 0; max-width: none; box-shadow: none; padding: 0 0 0 14px; }}
    .noprint {{ display: none; }}
  }}
"""


def _money_cell(n) -> str:
    try:
        cls = "n neg" if float(n) < 0 else "n"
    except (TypeError, ValueError):
        cls = "n"
    return f"<td class='{cls}'>{_rs(n)}</td>"


def _points(p) -> str:
    try:
        return f"{float(p):g}"
    except (TypeError, ValueError):
        return "0"


def render_report(profile: dict, books: dict, score: dict, transactions: list[dict] | None = None) -> str:
    profile = profile or {}
    books = books or {}
    score = score or {}
    p = {k: escape(str(v)) for k, v in profile.items() if v is not None}
    months = books.get("months", [])
    period = f"{_month_label(months[0]['month'])} to {_month_label(months[-1]['month'])}" if months else "-"
    totals = books.get("totals", {})
    integ = books.get("integrity") or {}
    txns = [t for t in (transactions or []) if t.get("status") == "confirmed"]
    verified = sum(1 for t in txns if t.get("verified"))
    generated = datetime.now(timezone.utc).strftime("%d %b %Y")
    total_score = score.get("score", 0)
    try:
        pct = max(0, min(100, float(total_score)))
    except (TypeError, ValueError):
        pct = 0

    # ---- 1. Cover
    sub = " &middot; ".join(x for x in (p.get("owner"), p.get("city"), p.get("business_type")) if x)
    note = f"<p>{p['note']}</p>" if p.get("note") else ""
    phone = f"<p>Phone: {p['phone']}</p>" if p.get("phone", "").strip() else ""
    cover = f"""
<section>
<h2><span class="num">1.</span> Cover</h2>
<div class="cover">
  <div class="cover-text">
    <h1>{p.get('shop_name') or 'Business'}</h1>
    <p>{sub or '-'}</p>
    {note}{phone}
    <p class="muted">Period covered: {escape(period)}</p>
    <p class="muted">Generated {generated} &middot; Prepared with Karobar Credit File</p>
  </div>
  <div>
    <div class="ring" style="--pct:{pct:g}"><div class="ring-inner">
      <div class="ring-score">{escape(str(total_score))}</div><div class="ring-max">out of 100</div>
    </div></div>
    <div class="band">{escape(score.get('band', ''))}</div>
    <div class="note">Readiness checklist, not a credit decision</div>
  </div>
</div>
</section>"""

    # ---- 2. Books
    month_rows = "".join(
        f"<tr><td>{escape(_month_label(m.get('month')))}</td>{_money_cell(m.get('money_in'))}{_money_cell(m.get('money_out'))}"
        f"{_money_cell(m.get('profit'))}"
        f"{_money_cell(m['closing_balance']) if m.get('closing_balance') is not None else '<td class=n>-</td>'}</tr>"
        for m in months
    ) or "<tr><td colspan=5 class=muted>No confirmed transactions yet.</td></tr>"
    books_html = f"""
<section>
<h2><span class="num">2.</span> Books</h2>
<table>
<tr><td>Total money in</td>{_money_cell(totals.get('money_in'))}</tr>
<tr><td>Total money out</td>{_money_cell(totals.get('money_out'))}</tr>
<tr><td>Average monthly profit</td>{_money_cell(totals.get('avg_monthly_profit'))}</tr>
<tr><td>Confirmed lines</td><td class=n>{_lakh(totals.get('transactions', 0) or 0)}</td></tr>
</table>
<table>
<tr><th>Month</th><th class=n>Money in</th><th class=n>Money out</th><th class=n>Profit</th><th class=n>Bank balance</th></tr>
{month_rows}
</table>
</section>"""

    # ---- 3. Score
    factor_rows = "".join(
        f"<tr><td>{escape(PLAIN_NAMES.get(f.get('name', ''), f.get('name', '')))}"
        f"<span class='tech'>{escape(f.get('name', ''))}</span></td>"
        f"<td class=n>{_points(f.get('points'))} / {escape(str(f.get('max', '')))}</td>"
        f"<td>{escape(f.get('reason', ''))}</td><td>{escape(f.get('how_to_improve', ''))}</td></tr>"
        for f in score.get("factors", [])
    )
    notes = "".join(f"<p class='muted small'>{escape(n)}</p>" for n in score.get("notes", []))
    score_html = f"""
<section>
<h2><span class="num">3.</span> Score</h2>
<p><b>{escape(str(total_score))} / 100 &middot; {escape(score.get('band', ''))}.</b>
<span class="muted">Each factor below is a fixed, explainable rule. It shows how ready the records are, not whether a loan should be given.</span></p>
<table>
<tr><th style="width:24%">Factor</th><th class=n style="width:10%">Points</th><th>Why</th><th style="width:30%">How to improve</th></tr>
{factor_rows}
</table>
{notes}
</section>"""

    # ---- 4. Sources
    source_rows = "".join(
        f"<tr><td>{escape(SOURCE_NAMES.get(k, str(k)))}</td>{_money_cell(v)}</tr>"
        for k, v in books.get("income_by_source", {}).items()
    ) or "<tr><td colspan=2 class=muted>No income recorded yet.</td></tr>"
    integ_class = "ok" if integ.get("passed") else ("bad" if integ.get("passed") is False else "")
    sources_html = f"""
<section>
<h2><span class="num">4.</span> Sources</h2>
<table><tr><th>Income source</th><th class=n>Amount</th></tr>{source_rows}</table>
<p>{verified} of {plural(len(txns), 'line')} {'is' if len(txns) == 1 else 'are'} bank-verified; the rest are owner-declared and were checked by the owner line by line.</p>
<p class="check {integ_class}"><b>Statement check:</b> {escape(integ.get('message', 'Not checked.'))}</p>
</section>"""

    # ---- 5. Documents checklist (what this file covers, what the owner still takes to the bank)
    has_bank = any(t.get("source") in ("bank", "wallet") for t in txns)
    n_months = len(months)
    def item(done: bool, title: str, detail: str = "") -> str:
        extra = f" <span class='muted'>{detail}</span>" if detail else ""
        return f"<li><span class='box {'yes' if done else ''}'></span><span><b>{title}</b>{extra}</span></li>"
    covered = "".join([
        item(bool(months), "Monthly income and expenses",
             f"{plural(n_months, 'month')}, {escape(period)} (section 2)." if months else "No confirmed records yet."),
        item(bool(txns), "Where the income comes from", "Bank, wallet, khata and WhatsApp, with totals (section 4)."),
        item(has_bank, "Bank or wallet statement summary and balance check",
             "Opening + money in - money out = closing (section 4)." if has_bank
             else "Not added yet: upload a bank or wallet statement so lines can be verified."),
        item(bool(score.get("factors")), "Readiness checklist with next steps", "Section 3."),
        item(bool(txns), "Owner review of every line", "Each line was checked and confirmed by the owner."),
    ])
    months_note = ("" if n_months >= 6 else
                   f"<p class='muted small'>Banks often ask for 6 to 12 months of records; this file covers {plural(n_months, 'month')}. "
                   "Keep recording and make a new file later.</p>")
    bring = "".join([
        item(False, "The bank's own SME loan application form"),
        item(False, "CNIC copy of the owner", "(and of partners, if any)"),
        item(False, "Original bank statements", "usually the last 6 to 12 months, from the bank itself"),
        item(False, "Proof of the business, if any", "e.g. NTN, registration, or membership of a chamber or trade body"),
        item(False, "A recent utility bill for the shop"),
        item(False, "Projected cash flow", "only if the bank asks (usually for longer-term finance)"),
    ])
    docs_html = f"""
<section>
<h2><span class="num">5.</span> Documents checklist for your bank</h2>
<h3>Covered by this file</h3>
<ul class="docs">{covered}</ul>
{months_note}
<h3>Still to take with you</h3>
<ul class="docs">{bring}</ul>
<p class="muted small">Each bank sets its own list. Confirm with the bank's SME desk; the SMEDA SME Financing Portal shows each
bank's requirements. Under SBP's SME Asaan Finance scheme (SAAF), participating banks can lend to small businesses against a
personal guarantee instead of collateral.</p>
</section>"""

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Loan readiness file - {p.get('shop_name', '')}</title>
<style>{_CSS}</style></head><body>
<p class="noprint muted small">To save as PDF: press Ctrl+P and choose "Save as PDF".</p>
<p class="demo"><b>DEMO:</b> this file uses a fictional business and made-up records.</p>
{cover}
{books_html}
{score_html}
{sources_html}
{docs_html}
<footer>{escape(score.get('disclaimer', ''))}<br>
Prepared by the business owner using Karobar Credit File. Every line was reviewed and confirmed by the owner before inclusion.<br>
Demo: fictional data. No real business or person.</footer>
</body></html>"""
