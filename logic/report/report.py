"""
Loan file: an A4, print-friendly HTML page (owner opens it and uses Print -> Save as PDF).

STARTER VERSION. Owner: Teammate 4. Standard library only.
"""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape


def _rs(n) -> str:
    try:
        return f"Rs {float(n):,.0f}"
    except (TypeError, ValueError):
        return "-"


def render_report(profile: dict, books: dict, score: dict, transactions: list[dict] | None = None) -> str:
    p = {k: escape(str(v)) for k, v in (profile or {}).items()}
    months = books.get("months", [])
    period = f"{months[0]['month']} to {months[-1]['month']}" if months else "-"
    totals = books.get("totals", {})
    integ = books.get("integrity", {})
    txns = [t for t in (transactions or []) if t.get("status") == "confirmed"]
    verified = sum(1 for t in txns if t.get("verified"))
    generated = datetime.now(timezone.utc).strftime("%d %b %Y")

    month_rows = "".join(
        f"<tr><td>{escape(m['month'])}</td><td class=n>{_rs(m['money_in'])}</td><td class=n>{_rs(m['money_out'])}</td>"
        f"<td class=n>{_rs(m['profit'])}</td><td class=n>{_rs(m['closing_balance']) if m.get('closing_balance') is not None else '-'}</td></tr>"
        for m in months
    )
    factor_rows = "".join(
        f"<tr><td>{escape(f['name'])}</td><td class=n>{f['points']:g} / {f['max']}</td><td>{escape(f['reason'])}</td></tr>"
        for f in score.get("factors", [])
    )
    source_rows = "".join(
        f"<tr><td>{escape(k)}</td><td class=n>{_rs(v)}</td></tr>" for k, v in books.get("income_by_source", {}).items()
    )
    integ_text = escape(integ.get("message", "Not checked."))
    integ_class = "ok" if integ.get("passed") else ("bad" if integ.get("passed") is False else "")

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Loan readiness file - {p.get('shop_name', '')}</title>
<style>
  @page {{ size: A4; margin: 16mm; }}
  body {{ font-family: Arial, Helvetica, sans-serif; color: #1b1b1b; font-size: 11pt; line-height: 1.45; max-width: 820px; margin: 24px auto; padding: 0 16px; }}
  h1 {{ font-size: 20pt; margin: 0 0 4px; }} h2 {{ font-size: 13pt; margin: 22px 0 8px; border-bottom: 2px solid #e8870e; padding-bottom: 4px; }}
  .muted {{ color: #666; }} .demo {{ background: #fff4e0; border: 1px solid #e8870e; padding: 6px 10px; border-radius: 4px; font-size: 9.5pt; }}
  table {{ width: 100%; border-collapse: collapse; margin: 6px 0; }} th, td {{ border-bottom: 1px solid #ddd; padding: 5px 6px; text-align: left; vertical-align: top; }}
  th {{ background: #f6f6f6; font-size: 9.5pt; }} td.n {{ text-align: right; white-space: nowrap; }}
  .score {{ display: flex; gap: 24px; align-items: center; }} .big {{ font-size: 34pt; font-weight: bold; color: #e8870e; }}
  .ok {{ color: #1d7a35; }} .bad {{ color: #b3261e; }}
  footer {{ margin-top: 28px; font-size: 9pt; color: #666; border-top: 1px solid #ddd; padding-top: 8px; }}
  @media print {{ .noprint {{ display: none; }} body {{ margin: 0; }} }}
</style></head><body>
<p class="noprint muted">To save as PDF: press Ctrl+P and choose "Save as PDF".</p>
<p class="demo">DEMO: this file uses a fictional business and made-up records.</p>
<h1>{p.get('shop_name', 'Business')}</h1>
<div class="muted">Owner: {p.get('owner', '-')} &middot; {p.get('business_type', '')} &middot; {p.get('city', '')}<br>
Period covered: {escape(period)} &middot; Generated {generated} with Karobar Credit File</div>

<h2>1. Summary</h2>
<div class="score"><div class="big">{score.get('score', 0)}</div>
<div><b>{escape(score.get('band', ''))}</b><br>Readiness Checklist Score out of 100</div></div>
<table>
<tr><td>Total money in</td><td class=n>{_rs(totals.get('money_in'))}</td></tr>
<tr><td>Total money out</td><td class=n>{_rs(totals.get('money_out'))}</td></tr>
<tr><td>Average monthly profit</td><td class=n>{_rs(totals.get('avg_monthly_profit'))}</td></tr>
<tr><td>Confirmed transactions</td><td class=n>{totals.get('transactions', 0)}</td></tr>
</table>

<h2>2. Monthly books</h2>
<table><tr><th>Month</th><th>Money in</th><th>Money out</th><th>Profit</th><th>Bank balance</th></tr>{month_rows}</table>

<h2>3. Readiness checklist</h2>
<table><tr><th>Factor</th><th>Points</th><th>Why</th></tr>{factor_rows}</table>

<h2>4. Data sources and verification</h2>
<table><tr><th>Income source</th><th>Amount</th></tr>{source_rows}</table>
<p>{verified} of {len(txns)} lines are bank-verified; the rest are declared by the owner and were checked by them line by line.</p>
<p class="{integ_class}"><b>Statement check:</b> {integ_text}</p>

<footer>{escape(score.get('disclaimer', ''))}<br>
Prepared by the business owner using Karobar Credit File. Every line was reviewed and confirmed by the owner before inclusion.</footer>
</body></html>"""
