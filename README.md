# Karobar Credit File

**AWSome Build Hackathon 1.0 (GIKI), theme "Karobar, Redefined".**
Tracks: **Orders & Operations** (it keeps the books for the daily running of the shop) + **Growth** (it unlocks the loan the shop needs to grow).

> **All demo data in this repository is fictional.** "Al-Noor General Store" and its owner "Bilal Khan" do not exist. No real people's information is used.

## Who it's for
Owners of small Pakistani shops and businesses (kiryana stores, wholesalers, workshops) who sell mostly in cash, keep a paper khata, take orders on WhatsApp, and use one or two bank or mobile-wallet accounts.

## The problem
Only **2.1%** of Pakistani firms have a bank loan, and only **1.0%** of small firms (World Bank Enterprise Survey, Pakistan 2022). SMEs get **7.76%** of private-sector credit (SBP, June 2026). Many of these shops are profitable, but their records are spread across a khata, WhatsApp chats, cash and several accounts, so a bank officer can't see the cash flow. Since November 2026 every SME loan application goes through SBP's **SMEConnect** portal, and collateral-free loans of up to **Rs 50 million** are allowed **based on cash flow**, but only if the owner can prove that cash flow.

## What it does
1. The owner uploads what they already have: a **bank or wallet statement (PDF)**, a **khata** (CSV or a photo of the page), and a **WhatsApp chat export**.
2. AWS reads them (Textract for statement tables, Amazon Nova on Bedrock for photos and as a fallback) into draft transactions. Roman Urdu words like *naqad bikri, kiraya, bijli, udhaar* are understood.
3. **The owner reviews and confirms every line.** Nothing the AI reads is saved until a person approves it.
4. The app builds monthly **books** (money in, money out, profit), runs a **statement integrity check** (opening + in − out = closing; a tampered statement is caught), and marks each number as **bank-verified** or **owner-declared**.
5. It gives a **Readiness Checklist Score** (not a credit score) with plain-language "how to improve" tips.
6. It produces an **SMEConnect-ready loan file** (printable HTML) that the owner downloads and submits themselves.

## Architecture (AWS)
| Service | What it does here |
|---|---|
| **AWS Amplify** | Hosts the React web app |
| **AWS Lambda** (Python 3.13, Function URL) | The whole API: upload links, extraction, books, score, loan file |
| **Amazon S3** | Private storage for uploads (auto-deleted after 7 days) and generated loan files (15-minute download links) |
| **Amazon Textract** | Reads tables from bank statement PDFs |
| **Amazon Bedrock (Nova 2 Lite)** | Reads khata photos; fallback reader for statements |
| **Amazon DynamoDB** | Stores confirmed transactions and the shop profile |

```
Browser (Amplify) ──► Lambda Function URL ──► S3 presigned upload
                              │                Textract / Bedrock Nova (draft)
                              │                Owner confirms ──► DynamoDB
                              └──► books + integrity + score ──► loan file in S3
```

## Results
Measured on the live system with the fictional demo files: see [`docs/results.md`](docs/results.md). All research and sources (including why Roman Urdu): [`docs/RESEARCH.md`](docs/RESEARCH.md).

## Responsible design (hackathon rules)
- **Built during the hackathon** (11–12 Dec 2026). No code written before the event is reused. AI coding assistants were used while building.
- **A person approves anything risky:** AI-read lines are drafts until the owner confirms them; the score is a checklist, not a credit decision; the app never sends anything to a bank. The owner downloads the file and submits it.
- **Made-up, labelled data only:** every demo file says DEMO / fictional.
- **Privacy:** private S3 bucket, expiring links, uploads deleted after 7 days, a reset button that wipes a business's data.
- **Known limits:** handwritten Urdu script isn't read reliably yet; the score weights are a starting point to tune with real lender data.

## Repository layout
| Folder | Contents |
|---|---|
| `backend/` | Lambda handler, build script, IAM policy, S3 CORS config ([backend/README.md](backend/README.md)) |
| `logic/` | Parsers, books, integrity check, score, loan file report (standard-library Python) |
| `demo-data/` | Fictional demo files for Al-Noor General Store + `truth/` answer keys |
| `tests/` | Unit tests: `py -m unittest discover -s tests -v` |
| `tools/` | `measure_accuracy.py`: accuracy test against the live API |
| `docs/` | API contract for the frontend, research with sources, pitch notes and Q&A, measured results |
