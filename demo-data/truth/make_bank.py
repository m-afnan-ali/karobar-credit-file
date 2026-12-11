# demo-data/truth/make_bank.py
# Makes the fictional Al-Noor bank statement (good + tampered) and the
# Textract-style rows used to test bank_rows_to_transactions().
# Run from repo root: python demo-data/truth/make_bank.py   (needs reportlab, local only)
import csv, json
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

OPENING = 186400
# (date, description, debit, credit, category)
LINES = [
    ("01/11/2026", "IBFT - Shop rent Nov - M. Rahim", 25000, 0, "rent"),
    ("02/11/2026", "Cash deposit - branch", 0, 52000, "sales"),
    ("02/11/2026", "IBFT - Yousaf Wholesale Traders", 38500, 0, "stock_purchase"),
    ("05/11/2026", "JazzCash merchant settlement", 0, 8450, "sales"),
    ("05/11/2026", "IBFT - Yousaf Wholesale Traders", 41000, 0, "stock_purchase"),
    ("06/11/2026", "Cash deposit - branch", 0, 55000, "sales"),
    ("09/11/2026", "IBFT - Yousaf Wholesale Traders", 36000, 0, "stock_purchase"),
    ("10/11/2026", "Bill payment - WAPDA electricity", 9860, 0, "utilities"),
    ("10/11/2026", "Cash deposit - branch", 0, 51500, "sales"),
    ("12/11/2026", "Easypaisa merchant settlement", 0, 6300, "sales"),
    ("12/11/2026", "IBFT - Yousaf Wholesale Traders", 43500, 0, "stock_purchase"),
    ("13/11/2026", "Cash deposit - branch", 0, 62000, "sales"),
    ("16/11/2026", "ATM cash withdrawal", 20000, 0, "owner_withdrawal"),
    ("16/11/2026", "IBFT - Yousaf Wholesale Traders", 34500, 0, "stock_purchase"),
    ("19/11/2026", "JazzCash merchant settlement", 0, 7900, "sales"),
    ("19/11/2026", "IBFT - Yousaf Wholesale Traders", 39000, 0, "stock_purchase"),
    ("20/11/2026", "Cash deposit - branch", 0, 58500, "sales"),
    ("23/11/2026", "SMS alert charges", 150, 0, "other"),
    ("23/11/2026", "IBFT - Yousaf Wholesale Traders", 37500, 0, "stock_purchase"),
    ("24/11/2026", "Easypaisa merchant settlement", 0, 9150, "sales"),
    ("24/11/2026", "Cash deposit - branch", 0, 57000, "sales"),
    ("26/11/2026", "IBFT - Yousaf Wholesale Traders", 42000, 0, "stock_purchase"),
    ("27/11/2026", "Cash deposit - branch", 0, 64000, "sales"),
    ("30/11/2026", "Cash deposit - branch", 0, 49500, "sales"),
    ("30/11/2026", "IBFT - Yousaf Wholesale Traders", 35000, 0, "stock_purchase"),
    ("30/11/2026", "IBFT - Salary Nov - helper", 30000, 0, "salary"),
]
TAMPER_DATE, TAMPER_NEW_CREDIT = "13/11/2026", 92000   # real value 62,000


def money(x):
    return f"{x:,.2f}" if x else ""


def build_rows(tampered):
    """Table rows exactly as text cells, like Textract returns them."""
    rows = [["Date", "Description", "Debit", "Credit", "Balance"],
            ["01/11/2026", "Opening Balance", "", "", money(OPENING)]]
    bal = OPENING
    for d, desc, dr, cr, _ in LINES:
        bal += cr - dr                      # balance column always uses the REAL figure
        shown_cr = TAMPER_NEW_CREDIT if (tampered and d == TAMPER_DATE) else cr
        rows.append([d, desc, money(dr), money(shown_cr), money(bal)])
    rows.append(["30/11/2026", "Closing Balance", "", "", money(bal)])
    return rows, bal


def make_pdf(path, rows, tampered):
    st = getSampleStyleSheet()
    doc = SimpleDocTemplate(path, pagesize=A4, topMargin=15*mm, bottomMargin=15*mm)
    head = [
        Paragraph("<b>DEMO BANK LTD (fictional)</b> - Swabi Main Branch", st["Title"]),
        Paragraph("Account statement: 01/11/2026 to 30/11/2026", st["Normal"]),
        Paragraph("Account title: AL-NOOR GENERAL STORE (Bilal Khan) &nbsp;&nbsp; "
                  "Account no: XXXX-XXXX-0001 (fictional)", st["Normal"]),
        Paragraph("Currency: PKR", st["Normal"]),
        Spacer(1, 6*mm),
    ]
    t = Table(rows, colWidths=[25*mm, 70*mm, 25*mm, 25*mm, 30*mm], repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    foot = [Spacer(1, 6*mm), Paragraph(
        "DEMO DOCUMENT - all names, numbers and records are fictional. Not a real bank statement.",
        st["Italic"])]
    doc.build(head + [t] + foot)


def main():
    good, closing = build_rows(False)
    bad, _ = build_rows(True)
    make_pdf("demo-data/bank-statement.pdf", good, False)
    make_pdf("demo-data/bank-statement-tampered.pdf", bad, True)
    json.dump(good, open("demo-data/truth/bank-rows.json", "w"), indent=1)
    json.dump(bad, open("demo-data/truth/bank-rows-tampered.json", "w"), indent=1)
    with open("demo-data/truth/bank-truth.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "date", "amount", "direction", "category", "counterparty", "description"])
        for i, (d, desc, dr, cr, cat) in enumerate(LINES, 1):
            dd, mm_, yy = d.split("/")
            w.writerow([f"bk-{i:04d}", f"{yy}-{mm_}-{dd}", dr or cr,
                        "out" if dr else "in", cat, "", desc])
    credits = sum(l[3] for l in LINES); debits = sum(l[2] for l in LINES)
    print(f"opening {OPENING} + credits {credits} - debits {debits} = {OPENING+credits-debits}; closing {closing}")
    print(f"tampered: credits {credits+TAMPER_NEW_CREDIT-62000} -> off by {TAMPER_NEW_CREDIT-62000}")


if __name__ == "__main__":
    main()
