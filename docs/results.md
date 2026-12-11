# Measured results

Measured on **11 Dec 2026** against the **live AWS deployment** (Lambda + Bedrock Nova 2 Lite, Sydney region) with `py tools/measure_accuracy.py <api-url>`. Inputs are the fictional demo files in `demo-data/`; the correct answers are in `demo-data/truth/`.

A line counts as **correct** when its date, amount and direction (in/out) all match the truth, **before** the owner reviews anything.

## Extraction accuracy (before owner review)
| File | Kind | Lines in truth | Correct | Category also right | Time |
|---|---|---|---|---|---|
| `khata.csv` (5 months) | khata CSV | 91 | **91** | 91 | 2 s |
| `whatsapp-orders.txt` (42 messages) | WhatsApp export | 9 | **9** | 9 | 1 s |
| `bank-statement.pdf` (1 page) | bank statement | 26 | **26** | 26 | 8–11 s |
| `khata-photo.jpg` (tilted photo) | khata photo | 14 | **14** | 14 | 6–7 s |
| **Total** | | **140** | **140 (100%)** | 140 | about 20 s |

The same result came out on **three separate runs** of the final version. (One earlier run scored 126/140 when the AI misread the photo's dates as month-first; we now take the date exactly as written and convert it ourselves, day-first.)

## Second test shop: Madina Mobile Zone (fictional, `demo-data/shop-2/`)
Different layouts on purpose: a khata CSV with Roman Urdu headers and separate Aamad / Kharch columns, an iPhone-format WhatsApp
export, a Withdrawal / Deposit bank statement, and a handwritten-style register photo. Measured live on 12 Dec 2026 with
`py tools/measure_accuracy.py <api-url> demo-data/shop-2`:

| File | Lines in truth | Correct |
|---|---|---|
| `khata.csv` | 52 | **52** |
| `whatsapp-orders.txt` | 8 | **8** |
| `bank-statement.pdf` | 14 | **14** (statement adds up) |
| `khata-photo.jpg` | 10 | **10** |
| **Total** | **84** | **84 (100%)** |

The first run found two gaps (a supplier payment written without "rs", and a chat whose shop name didn't match the saved
profile); both were fixed before the run above.

## Messy and edge-case inputs
`tests/test_scenarios.py` (67 automated tests in total, all passing) covers: 15+ date formats (ISO, `3rd Nov`, `Nov 3, 2026`, Excel serials, Urdu digits, US-format phone exports), lakh/hazar/k amounts, Android and iPhone WhatsApp exports, Roman Urdu and Urdu-script chats, Roman Urdu CSV headers, In/Out columns, 6 statement layouts (Debit/Credit, Withdrawal/Deposit, signed Amount, Dr/Cr, JazzCash-style wallet, repeated headers), re-uploading the same file (no double count), records from 2019/2021 mixed with 2026, and every keyword in UPPER/lower/MiXeD case.

Live checks on two extra fictional files: a **2-page statement in Dr/Cr layout** read 6/6 lines and passed the balance check; a **messy khata photo** mixing 2021, 2025 and 2026 dates, `1.5 lakh`, `9 hazar`, udhaar and udhaar-wapsi lines read 7/8 lines correctly, and the 8th (a date written in Urdu digits) came back with no date and was flagged for the owner to fill in.

**Integrity check:** the tampered copy of the statement (one deposit changed from 62,000 to 92,000) is caught: *"Statement does not add up by Rs 30,000"*, and its lines are not marked verified.

**Excluded correctly:** 50 udhaar-given lines (credit, not cash) and 33 WhatsApp chit-chat messages, including one price quote ("560 rs per kg hai"), produced no transactions.

## Be honest about these limits (say them if asked)
- These are **our own clean demo files**: typed text and a printed register. Real, messy documents will score lower, which is why the owner confirms every line.
- The first run, before fixes, was **136/140 (97.1%)**. The misses were a tilted photo whose "Out" amounts were read as separate rows. We fixed the prompt and added a repair step.
- **Older records** are kept in the books, but only the **last 12 months** count towards the score, as lenders look at recent activity.
- **Handwritten Urdu script** is not reliable with our AI model (an early test read about 1 of 7 lines). It's on the roadmap.
- The bank PDF was read by **Nova** (the backup path) rather than Textract on this account. Both paths feed the same integrity check.

## Readiness score for the demo shop
All four demo files together (Jun – 10 Dec 2026: khata, WhatsApp, bank statement, khata photo) give **60 / 100, "Almost ready"**: full marks for profitability, low marks for traceable income (most sales are cash), which is exactly the advice the app gives Al-Noor: *deposit daily cash sales in the bank.*

## Time saved: ESTIMATE (not a stopwatch measurement)
Task: **November's books** for the demo shop from the bank PDF (26 lines) and the WhatsApp chat (42 messages, 9 of them sales), i.e. 35 lines to list, total and check against the bank balance.

| Method | Estimated time | How we worked it out |
|---|---|---|
| By hand (Excel) | **about 30–40 min** | ~5 min reading the chat to find the real sales, ~45 s to type each of 35 lines (~26 min), ~5 min to total and check the balance |
| With the app | **about 3 min** | AI reading: ~11 s (measured live: bank 8–11 s, chat ~2 s); owner review at a few seconds per line (~2 min); confirm |

These are **estimates, not timed tests**. The AI reading time is measured; the rest is our assumption for an average person. Say "about 10x faster (our estimate)" in the pitch, never "measured".
