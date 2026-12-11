"""
Second test shop: Madina Mobile Zone (FICTIONAL - every name, number and record is made up).
Builds every input file AND its answer key from the same records, so accuracy can be measured.
Deliberately different from Al-Noor, to test the app rather than repeat it:
  - khata CSV with Roman Urdu headers and separate Aamad / Kharch columns, a title row, month-total rows, mixed date styles
  - WhatsApp export in iPhone format ([dd/mm/yyyy, h:mm:ss PM]) with quotes, a refund, a supplier payment, an Easypaisa order
  - bank statement with Withdrawal / Deposit columns and dd-Mon-yyyy dates, plus a tampered copy
  - khata photo of a handwritten-style register with Aamad / Kharch columns
Run from the repo root:  py demo-data/shop-2/truth/make_shop2.py      (needs reportlab + Pillow, local only)
"""
import csv
import os
import random
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
R = random.Random(21)


def write_truth(name, rows):
    with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "date", "amount", "direction", "category", "counterparty", "description"])
        for i, r in enumerate(rows, 1):
            w.writerow([f"{name[:2]}-{i:04d}", r["date"].isoformat(), r["amount"], r["direction"], r["category"],
                        r.get("party", ""), r["desc"]])


# ------------------------------------------------------------------ khata CSV (Aug - Nov 2026)
def khata():
    rows = []
    for month in (8, 9, 10, 11):
        rows.append(dict(date=date(2026, month, 1), party="Plaza maalik (Haji Akbar)", desc="dukaan ka kiraya",
                         amount=35000, direction="out", category="rent"))
        for day in (3, 10, 17, 24):
            rows.append(dict(date=date(2026, month, day), party="", desc="Counter bikri (hafta)",
                             amount=R.randrange(28000, 46000, 50), direction="in", category="sales"))
        for day in (5, 19):
            rows.append(dict(date=date(2026, month, day), party="", desc="Repair kaam",
                             amount=R.randrange(6000, 12500, 50), direction="in", category="sales"))
        for day in (6, 13, 26):
            rows.append(dict(date=date(2026, month, day), party="Al-Hamd Electronics Wholesale",
                             desc="maal: chargers, covers, earbuds", amount=R.randrange(35000, 60000, 500),
                             direction="out", category="stock_purchase"))
        rows.append(dict(date=date(2026, month, 15), party="PESCO", desc="bijli ka bill",
                         amount=R.randrange(7000, 10000, 10), direction="out", category="utilities"))
        rows.append(dict(date=date(2026, month, 28), party="Helper (Zubair)", desc="tankhwah",
                         amount=25000, direction="out", category="salary"))
        rows.append(dict(date=date(2026, month, 20), party="Imran", desc="udhaar wapsi",
                         amount=2500, direction="in", category="sales"))
    rows.sort(key=lambda r: (r["date"], r["direction"]))

    def fmt_date(d, i):  # mostly dd/mm/yyyy, some written the other ways people type
        return d.strftime("%d-%b-%y") if i % 7 == 3 else d.strftime("%-d/%m/%Y") if False else d.strftime("%d/%m/%Y")

    def money(n):
        return f"{n:,}"

    lines = [["Madina Mobile Zone - Hisaab Kitaab 2026 (DEMO - fictional data)", "", "", "", ""], ["", "", "", "", ""],
             ["Tareekh", "Naam", "Tafseel", "Aamad", "Kharch"]]
    i = 0
    for month in (8, 9, 10, 11):
        mrows = [r for r in rows if r["date"].month == month]
        for r in mrows:
            lines.append([fmt_date(r["date"], i), r["party"], r["desc"],
                          money(r["amount"]) if r["direction"] == "in" else "",
                          money(r["amount"]) if r["direction"] == "out" else ""])
            i += 1
        lines.append(["", "", "KUL (mahina)", money(sum(r["amount"] for r in mrows if r["direction"] == "in")),
                      money(sum(r["amount"] for r in mrows if r["direction"] == "out"))])
    with open(os.path.join(OUT, "khata.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(lines)
    write_truth("khata-truth.csv", rows)
    return rows


# ------------------------------------------------------------------ WhatsApp (iPhone export, Oct - Nov 2026)
SHOP = "Madina Mobile Zone"
CHAT = [  # (dd/mm/yyyy, time, sender, text, truth or None)
    ("02/10/2026", "11:05:12 AM", "Kamran", "salam bhai, Samsung ka fast charger hai?", None),
    ("02/10/2026", "11:06:40 AM", SHOP, "ji hai, 2500 ka hai, chahiye?", None),
    ("02/10/2026", "11:10:02 AM", "Kamran", "haan bhej do", None),
    ("02/10/2026", "11:30:55 AM", SHOP, "bhej diya, total 2500 rupay", (2500, "in", "sales")),
    ("02/10/2026", "11:31:20 AM", "Kamran", "shukriya bhai", None),
    ("09/10/2026", "6:12:30 PM", "Sana", "earbuds aur 2 cover chahiye", None),
    ("09/10/2026", "6:13:05 PM", "Sana", "<Media omitted>", None),
    ("09/10/2026", "6:20:11 PM", SHOP, "ok total Rs 4,200", (4200, "in", "sales")),
    ("15/10/2026", "1:02:44 PM", "Usman", "screen protector lagwana hai aur charging port bhi kharab hai", None),
    ("15/10/2026", "1:10:09 PM", SHOP, "theek hai, dono kaam ho gaye, 1800 rupay", (1800, "in", "sales")),
    ("22/10/2026", "8:45:00 PM", SHOP, "Al-Hamd bhai 38000 transfer kar diye maal ke", (38000, "out", "stock_purchase")),
    ("29/10/2026", "3:33:21 PM", "Sana", "cover ka color ghalat aa gaya", None),
    ("29/10/2026", "3:40:10 PM", SHOP, "sorry, aap ke 600 rs wapis kar diye", (600, "out", "other")),
    ("05/11/2026", "10:15:00 AM", "Bilal", "power bank 10000 mAh kitne ka hai?", None),
    ("05/11/2026", "10:18:30 AM", SHOP, "3500 ka hai, lena hai?", None),
    ("05/11/2026", "10:25:00 AM", "Bilal", "ok bhej do", None),
    ("05/11/2026", "11:00:00 AM", SHOP, "bhej diya, 3500 rupay", (3500, "in", "sales")),
    ("14/11/2026", "7:05:00 PM", "Faisal", "2 mobile cover aur 1 charger bhej dein", None),
    ("14/11/2026", "7:10:00 PM", SHOP, "total 4500 rupay", (4500, "in", "sales")),
    ("14/11/2026", "7:30:00 PM", "Faisal", "Easypaisa kar diya hai", None),
    ("14/11/2026", "7:31:00 PM", SHOP, "mil gaya, shukriya", None),
    ("20/11/2026", "5:00:00 PM", SHOP, "Eid offer: sab covers par 20% off", None),
    ("25/11/2026", "12:00:00 PM", "Nadia", "phone ka software update karwana hai", None),
    ("25/11/2026", "12:40:00 PM", SHOP, "ho gaya baji, 1200 rupay", (1200, "in", "sales")),
    ("25/11/2026", "12:41:00 PM", "Nadia", "This message was deleted", None),
]


def whatsapp():
    lines = ["DEMO DATA - fictional WhatsApp chat for the fictional Madina Mobile Zone. All names and numbers are made up."]
    truth = []
    for d, t, who, text, ans in CHAT:
        lines.append(f"[{d}, {t}] {who}: {text}")
        if ans:
            dd, mm, yy = d.split("/")
            truth.append(dict(date=date(int(yy), int(mm), int(dd)), amount=ans[0], direction=ans[1], category=ans[2],
                              party=who, desc=text))
    with open(os.path.join(OUT, "whatsapp-orders.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    write_truth("whatsapp-truth.csv", truth)


# ------------------------------------------------------------------ bank statement (Nov 2026)
BANK = [  # (day, particulars, withdrawal, deposit, category)
    (1, "IBFT - Haji Akbar - shop rent Nov", 35000, 0, "rent"),
    (3, "Cash deposit", 0, 60000, "sales"),
    (6, "IBFT - Al-Hamd Electronics", 52000, 0, "stock_purchase"),
    (8, "Easypaisa merchant settlement", 0, 3750, "sales"),
    (10, "Cash deposit", 0, 55000, "sales"),
    (13, "PESCO bill payment", 8640, 0, "utilities"),
    (14, "Easypaisa merchant settlement", 0, 4500, "sales"),
    (17, "Cash deposit", 0, 48000, "sales"),
    (19, "ATM cash withdrawal", 20000, 0, "owner_withdrawal"),
    (21, "IBFT - Al-Hamd Electronics", 47500, 0, "stock_purchase"),
    (24, "Cash deposit", 0, 62000, "sales"),
    (26, "Raast P2M received", 0, 2800, "sales"),
    (28, "SMS alert charges", 150, 0, "other"),
    (30, "IBFT - Zubair - salary Nov", 25000, 0, "salary"),
]
OPENING = 120000


def bank_pdf(path, tampered):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    st = getSampleStyleSheet()
    rows = [["Txn Date", "Particulars", "Withdrawal", "Deposit", "Balance"],
            ["01-Nov-2026", "Opening Balance", "", "", f"{OPENING:,.2f}"]]
    bal = OPENING
    for day, part, wd, dep, _ in BANK:
        bal += dep - wd
        shown_dep = 92000 if (tampered and day == 24) else dep  # edited deposit, balances left as they were
        rows.append([date(2026, 11, day).strftime("%d-%b-%Y"), part, f"{wd:,.2f}" if wd else "",
                     f"{shown_dep:,.2f}" if dep else "", f"{bal:,.2f}"])
    rows.append(["30-Nov-2026", "Closing Balance", "", "", f"{bal:,.2f}"])
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm)
    t = Table(rows, colWidths=[26 * mm, 70 * mm, 28 * mm, 28 * mm, 30 * mm])
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef5"))]))
    doc.build([Paragraph("<b>SAMPLE BANK (fictional)</b> - Mardan Branch - DEMO DATA", st["Title"]),
               Paragraph("Statement of account: 01-Nov-2026 to 30-Nov-2026", st["Normal"]),
               Paragraph("Account title: MADINA MOBILE ZONE (Tariq Mehmood) &nbsp; A/C: XXXX-XXXX-0021 (fictional)", st["Normal"]),
               Spacer(1, 5 * mm), t, Spacer(1, 5 * mm),
               Paragraph("This is fictional demo data made for testing. Not a real bank statement.", st["Italic"])])
    return bal


def bank():
    closing = bank_pdf(os.path.join(OUT, "bank-statement.pdf"), tampered=False)
    bank_pdf(os.path.join(OUT, "bank-statement-tampered.pdf"), tampered=True)
    rows = [dict(date=date(2026, 11, d), amount=wd or dep, direction="out" if wd else "in", category=cat, desc=p)
            for d, p, wd, dep, cat in BANK]
    write_truth("bank-truth.csv", rows)
    return closing


# ------------------------------------------------------------------ khata photo (Dec 2026)
PHOTO = [  # (date written, tafseel, aamad, kharch, category)
    ("01/12/2026", "Counter bikri", 9800, 0, "sales"),
    ("01/12/2026", "Maal: chargers (Al-Hamd)", 0, 6500, "stock_purchase"),
    ("02/12/2026", "Repair kaam", 2400, 0, "sales"),
    ("03/12/2026", "Counter bikri", 11250, 0, "sales"),
    ("03/12/2026", "Chai paani", 0, 300, "other"),
    ("04/12/2026", "Imran - udhaar wapsi", 2500, 0, "sales"),
    ("04/12/2026", "Counter bikri", 8900, 0, "sales"),
    ("05/12/2026", "Rickshaw kiraya", 0, 500, "other"),
    ("05/12/2026", "Repair kaam", 3100, 0, "sales"),
    ("06/12/2026", "Counter bikri", 12600, 0, "sales"),
]


def photo():
    from PIL import Image, ImageDraw, ImageFont
    F = "C:/Windows/Fonts/"
    hand, bold, small = (ImageFont.truetype(F + "segoepr.ttf", 34), ImageFont.truetype(F + "segoeprb.ttf", 40),
                         ImageFont.truetype(F + "arialbd.ttf", 26))
    W, H = 1600, 2000
    img = Image.new("RGB", (W, H), "#f3ecd6")
    d = ImageDraw.Draw(img)
    ink = "#1b2756"
    d.text((90, 70), "Madina Mobile Zone - Rozana Hisaab", font=bold, fill=ink)
    d.text((90, 130), "DEMO - fictional data", font=small, fill="#8a2a2a")
    cols = [90, 380, 1010, 1300]
    y0 = 230
    for x, h in zip(cols, ["Tareekh", "Tafseel", "Aamad", "Kharch"]):
        d.text((x, y0), h, font=small, fill=ink)
    d.line([(70, y0 + 45), (1530, y0 + 45)], fill="#6d7fa8", width=3)
    for x in (360, 990, 1280):
        d.line([(x, y0 - 10), (x, 1800)], fill="#c9a0a0", width=2)
    y = y0 + 80
    tot_in = tot_out = 0
    for dt, desc, ain, aout, _ in PHOTO:
        jitter = R.randint(-4, 6)
        d.text((90, y + jitter), dt, font=hand, fill=ink)
        d.text((380, y + R.randint(-3, 5)), desc, font=hand, fill=ink)
        if ain:
            d.text((1010, y + R.randint(-3, 8)), f"{ain:,}", font=hand, fill=ink)
            tot_in += ain
        if aout:
            d.text((1300, y + R.randint(-3, 8)), f"{aout:,}", font=hand, fill=ink)
            tot_out += aout
        d.line([(70, y + 70), (1530, y + 70)], fill="#b9c8de", width=2)
        y += 125
    d.text((380, y + 20), "Kul", font=hand, fill=ink)
    d.text((1010, y + 20), f"{tot_in:,}", font=hand, fill=ink)
    d.text((1300, y + 20), f"{tot_out:,}", font=hand, fill=ink)
    img = img.rotate(1.2, expand=False, fillcolor="#d9d2bd")
    img.save(os.path.join(OUT, "khata-photo.jpg"), quality=86)
    rows = []
    for dt, desc, ain, aout, cat in PHOTO:
        dd, mm, yy = dt.split("/")
        rows.append(dict(date=date(int(yy), int(mm), int(dd)), amount=ain or aout, direction="in" if ain else "out",
                         category=cat, desc=desc))
    write_truth("khata-photo-truth.csv", rows)


if __name__ == "__main__":
    os.makedirs(HERE, exist_ok=True)
    k = khata()
    whatsapp()
    closing = bank()
    photo()
    print(f"khata {len(k)} lines, whatsapp {sum(1 for c in CHAT if c[4])}, bank {len(BANK)} (closing {closing:,}), photo {len(PHOTO)}")
