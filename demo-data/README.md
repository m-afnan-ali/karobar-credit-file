All names, numbers and records are fictional.

# Demo shop: Al-Noor General Store (fictional)

| | |
|---|---|
| Shop | Al-Noor General Store, a kiryana (general grocery) shop in Swabi, KP |
| Owner | Bilal Khan (fictional) |
| Trading | Opened March 2026, so about 9 months of trading by December 2026 |
| Daily sales | About Rs 12,000–18,000 a day, mostly cash |
| Stock | Bought twice a week (Monday and Thursday) from **Yousaf Wholesale Traders** (fictional), about Rs 30,000–45,000 per trip. Paid in cash until October (in the khata), by bank transfer from November |
| Rent | Rs 25,000 a month, paid at the start of the month |
| Electricity | Monthly WAPDA bill |
| Staff | One helper on a Rs 30,000 monthly salary |
| Digital payments | Some customers pay by JazzCash or Easypaisa |
| Credit (udhaar) | Regular customers take goods on credit and pay back later. This is recorded in the khata |

## Regular customers (fictional)
Aslam, Gul Zaman, Shah Wali, Naveed, Farooq, Ibrahim, Sajid, Tariq, Zarina Bibi, Murad.

## Files (together they cover Jun - 10 Dec 2026, with no overlap)
| File | Period | What it shows |
|---|---|---|
| `khata.csv` | 1 Jun – 31 Oct 2026 | 141 rows: wholesale purchases, weekly cash-sales totals, udhaar given, udhaar paid back, and monthly rent, WAPDA bill and helper salary (paid in cash until November) |
| `bank-statement.pdf` | Nov 2026 | One page: cash deposits, JazzCash/Easypaisa settlements, wholesaler transfers, rent, WAPDA bill, salary. Opening + credits − debits = closing |
| `bank-statement-tampered.pdf` | Nov 2026 | Same statement with one deposit changed (62,000 → 92,000), so it is off by Rs 30,000 |
| `whatsapp-orders.txt` | Nov 2026 | 42 messages, 9 confirmed sales, the rest chit-chat |
| `khata-photo.jpg` | 1–10 Dec 2026 | Typed daily register (cash sales + small expenses), photo-style image. December is a partial month |

`truth/` holds the correct transaction list for each file. We use it to measure extraction accuracy (`py tools/measure_accuracy.py <api-url>`, results in `docs/results.md`).

**Udhaar given** rows are marked `excluded` in the truth file: goods given on credit are not cash yet, so the app keeps them out of the books (cash basis). The repayment (`udhaar wapsi`) counts as money in.

Dates are day/month/year (Pakistani format): `03/11/2026` means 3 November 2026.

No real people, shops, phone numbers or account numbers are used anywhere.

## Extra: same payment in two places (`whatsapp-paid-online.txt`)
Upload it **after** `bank-statement.pdf` is confirmed. Haji Rafiq's Rs 7,900 order was paid by JazzCash, so it is also the
"JazzCash merchant settlement" line on 19 Nov in the statement. The app keeps the line but highlights it and says it may
already be in the bank statement; delete it in the review. Saima's Rs 1,250 cash order is not on the statement and stays.
(Not part of the 140-line accuracy measurement.)
