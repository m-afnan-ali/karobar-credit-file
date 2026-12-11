# Karobar Credit File: backend API for the frontend

The backend is **live and tested**. Build the React (Vite) frontend against it.

**Base URL:** `https://spgkioujaha3novnkfwmd2xoge0hnjva.lambda-url.ap-southeast-2.on.aws`

## Rules
- JSON in, JSON out. Send `content-type: application/json` on POSTs.
- CORS only allows `https://karobar-credit-file.amplify.app` and `http://localhost:5173`, so run Vite on port **5173** (the default). Other ports are blocked by the browser.
- Do **not** send extra headers (no auth, no custom headers): only `content-type` is allowed.
- Errors come back as `{"error": "message"}` with status 400/403/404/413/500. Show the message to the user.
- Demo business id: **`alnoor`** (fictional shop "Al-Noor General Store", owner "Bilal Khan", Swabi). All data is made up.
- Keep the base URL in one place, e.g. `const API = import.meta.env.VITE_API_URL`.

## Routes
| Method | Path | Body / query | Returns |
|---|---|---|---|
| GET | `/health` | | `{ok, time, model}` |
| POST | `/upload-url` | `{business_id, filename, content_type}` | `{upload_url, key, content_type, expires_in}` |
| POST | `/extract` | `{business_id, key, kind}` | `{transactions:[...], warnings:[...], count, integrity?}` |
| POST | `/confirm` | `{business_id, transactions:[...]}` | `{saved: n}` |
| GET | `/transactions?business_id=alnoor` | | `{transactions:[...]}` |
| GET | `/books?business_id=alnoor` | | books summary (below) |
| GET | `/score?business_id=alnoor` | | score (below) |
| POST | `/report` | `{business_id}` | `{download_url, key, expires_in}` (HTML loan file, link valid 15 min) |
| POST | `/profile` | `{business_id, profile:{shop_name, owner, city, business_type, phone, note}}` | `{saved, profile}` |
| POST | `/reset` | `{business_id}` | `{deleted: n}` (wipes demo data so the demo can be re-run) |

`kind` is one of: `bank_pdf` (PDF or image of a bank/wallet statement), `khata_csv`, `whatsapp_txt` (exported WhatsApp chat), `khata_photo` (.jpg/.png/.webp photo of a khata page, under about 1500 px).

## Upload flow (the main screen)
1. `POST /upload-url` with the file's name and `file.type`.
2. `PUT` the raw file to `upload_url` with header `content-type` **exactly equal** to the `content_type` you sent in step 1. No other headers, no FormData: `fetch(upload_url, {method:"PUT", headers:{"content-type": file.type}, body: file})`.
3. `POST /extract` with the returned `key` and the `kind`. Takes 1 to 10 s for PDFs and photos (AI reading), so show a loading state.
4. Show the returned transactions in an **editable review table**. The owner can fix date/amount/direction/category or delete rows. Highlight rows with `confidence < 0.7` and show every string in `warnings`. If `integrity` exists, show its `message` (green if `passed`, red if not).
5. `POST /confirm` with the edited rows. Only confirmed rows count in books, score and report. This is the "a person approves" step required by the hackathon rules.

## Transaction object
```json
{"id":"kh-7579d08faa","date":"2026-09-01","amount":1850,"direction":"in","category":"sales",
 "counterparty":"Aslam","description":"...","source":"khata","source_file":"uploads/alnoor/...",
 "confidence":0.95,"verified":false,"status":"draft"}
```
- `direction`: `"in"` or `"out"`. `amount` > 0. `date`: `YYYY-MM-DD`.
- `source`: `bank` | `wallet` | `khata` | `whatsapp`. `verified: true` means the bank statement's balances add up.
- Categories (use these exact values in the category dropdown): `sales`, `stock_purchase`, `rent`, `utilities`, `salary`, `loan_repayment`, `owner_withdrawal`, `transfer`, `other`.

## Books (`/books`)
`{months:[{month, money_in, money_out, profit, closing_balance}], totals:{money_in, money_out, profit, avg_monthly_profit, transactions}, by_category:{...}, income_by_source:{...}, opening_balance, closing_balance, integrity:{checked, passed, difference, message}}`

`months[].closing_balance` is **null** for months the bank statement doesn't cover (we don't know the balance then). Show "—" for those, not 0.

**Photos:** the API now straightens and shrinks big phone photos itself (to 2000 px JPEG), so a raw camera photo works. A photo it still can't use returns **413** with a plain message to show the owner.

## Score (`/score`)
`{score (0-100), band ("Ready to apply" | "Almost ready" | "Build your record"), factors:[{name, points, max, reason, how_to_improve}], notes:[...], scored_from: "YYYY-MM", disclaimer}`. Only months from `scored_from` onward count; show any `notes` (e.g. "All records are more than 12 months old") under the score.

**Ids:** transaction ids are stable hashes of (source, date, amount, direction), so re-uploading the same file updates rows instead of adding duplicates. Always send back the `id` you received.

**Warnings** from `/extract` now include date problems (no readable date, dates in the future, lines older than 2 years). Show them all; rows with `date: null` must be filled in before confirming.
Always show the disclaimer: this is a readiness checklist, not a credit decision.

## Suggested screens
1. Home / shop profile  2. Upload + review + confirm  3. Books (monthly table + chart)  4. Readiness score (factors with "how to improve")  5. Loan file (button calls `/report`, opens `download_url` in a new tab).

## Deploy
`npm run build`, zip the **contents** of `dist/` (index.html at the zip root), send the zip to Afnan, who uploads it to Amplify.
