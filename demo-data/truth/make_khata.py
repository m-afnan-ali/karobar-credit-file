# demo-data/truth/make_khata.py  -  fictional Al-Noor khata, 1 Jun - 31 Oct 2026 (ALL DATA FICTIONAL)
# Run from repo root: python demo-data/truth/make_khata.py   (stdlib only)
import csv, random, datetime as dt
from collections import Counter, defaultdict
r = random.Random(11)
WHOLESALER = "Yousaf Wholesale Traders"
CASH = "Naqad bikri (weekly total)"
customers = ["Aslam","Gul Zaman","Shah Wali","Naveed","Farooq","Ibrahim","Sajid","Tariq","Zarina Bibi","Murad"]
items = [("cheeni 5 kg",750),("ghee 2.5 kg",1400),("aata 20 kg",2400),("aata 10 kg",1250),("chai patti 950 g",1650),
         ("daal masoor 2 kg",640),("chawal 5 kg",1600),("sabun 6 pcs",540),("doodh pack 6",1500),("tel 5 litre",2700),
         ("cheeni 2 kg + ghee 1 kg",850),("aata 10 kg + cheeni 2 kg",1550),("biscuit + chai patti",450)]
purchase_items = ["maal: aata, cheeni, ghee","maal: chawal, daal, tel","maal: chai patti, sabun, biscuit",
                  "maal: aata, ghee, doodh","maal: cold drinks, chips, sabun"]
start, end = dt.date(2026,6,1), dt.date(2026,10,31)
days = [start + dt.timedelta(days=i) for i in range((end-start).days+1)]
rows = []                      # [date, who, item, amount, type]
week = 0
for d in days:
    if d.weekday() in (0, 3):                                   # Mon & Thu stock run
        rows.append([d, WHOLESALER, r.choice(purchase_items), r.randrange(30000, 45001, 500), "purchase"])
    week += r.randrange(12000, 18001, 50)                       # one day's cash sales
    if d.weekday() == 6 or d == end:                            # Sunday (or last day): write weekly total
        rows.append([d, CASH, "dukaan ki naqad bikri", week, "payment received"]); week = 0
owed = {c: 0 for c in customers}
for i in range(60):                                             # udhaar + repayments, spread evenly
    d = days[int(i * len(days) / 60)]; c = r.choice(customers)
    if owed[c] >= 1500 and r.random() < 0.45:
        amt = owed[c] if r.random() < 0.6 else max(500, (owed[c] // 2) // 100 * 100)
        owed[c] -= amt; rows.append([d, c, "udhaar wapsi", amt, "payment received"])
    else:
        it, p = r.choice(items); owed[c] += p; rows.append([d, c, it, p, "udhaar given"])
# Monthly running costs, paid in cash and written in the khata (own seed, so the rows above stay identical).
e = random.Random(7)
for mo in range(6, 11):
    rows.append([dt.date(2026, mo, 1), "Dukaan ka maalik (M. Rahim)", "dukaan ka kiraya (rent)", 25000, "expense"])
    rows.append([dt.date(2026, mo, e.randint(8, 12)), "WAPDA", "bijli ka bill", e.randrange(8500, 11001, 10), "expense"])
    last = (dt.date(2026, mo + 1, 1) - dt.timedelta(days=1)) if mo < 12 else dt.date(2026, 12, 31)
    rows.append([last, "Helper (Sameer)", "tankhwah (salary)", 30000, "expense"])
rows.sort(key=lambda x: x[0])
with open("demo-data/khata.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["date","customer_or_supplier","item","amount","type"])
    for d, c, it, a, t in rows: w.writerow([d.strftime("%d/%m/%Y"), c, it, a, t])
    w.writerow(["DEMO DATA - fictional shop Al-Noor General Store; all names and numbers are made up", "", "", "", ""])
# Udhaar given is credit, not cash: the app keeps it out of the books (cash basis), so truth marks it "excluded".
cat = {"purchase": ("out","stock_purchase"), "payment received": ("in","sales"), "udhaar given": ("excluded","udhaar"),
       "expense": ("out", None)}
EXP_CAT = {"dukaan ka kiraya (rent)": "rent", "bijli ka bill": "utilities", "tankhwah (salary)": "salary"}
with open("demo-data/truth/khata-truth.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["id","date","amount","direction","category","counterparty","description","type"])
    for i, (d, c, it, a, t) in enumerate(rows, 1):
        direction, category = cat[t]
        w.writerow([f"kh-{i:04d}", d.isoformat(), a, direction, category or EXP_CAT[it], c, it, t])
print(len(rows), "rows", Counter(x[4] for x in rows))
m = defaultdict(lambda: [0, 0])
for d, c, it, a, t in rows:
    if t == "payment received": m[d.strftime("%Y-%m")][0] += a
    if t in ("purchase", "expense"): m[d.strftime("%Y-%m")][1] += a
for k in sorted(m): print(k, "cash in", m[k][0], "money out", m[k][1], "gross", m[k][0]-m[k][1])
