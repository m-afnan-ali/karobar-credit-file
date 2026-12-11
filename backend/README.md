# Backend: `karobar-api` (AWS Lambda)

One Python 3.13 Lambda behind a Function URL. The code is `api/handler.py`, plus the shared `logic/` package from the repo root.

## Build
```bash
python backend/build_zip.py        # -> dist/karobar-api.zip
python -m unittest discover -s tests -v   # 15 tests, no AWS needed
```

## Deploy (console)
1. Lambda → **Create function** → Author from scratch → name `karobar-api`, runtime **Python 3.13**, arm64.
2. **Code → Upload from → .zip file** → `dist/karobar-api.zip`.
   **Runtime settings → Handler** = `handler.lambda_handler`.
3. **Configuration → General:** timeout **1 min 30 s**, memory **1024 MB**.
4. **Configuration → Environment variables:**
   | Key | Value |
   |---|---|
   | `TABLE_NAME` | `karobar-credit-file` |
   | `BUCKET` | `karobar-credit-file-365330379323` |
   | `MODEL_ID` | Nova 2 Lite inference profile ID (Bedrock → Inference profiles) |
5. **Configuration → Permissions →** role → *Add permissions → Create inline policy → JSON* → paste `iam-policy.json`.
6. **Configuration → Function URL → Create:** auth **NONE**, **Configure CORS** on:
   origins `https://karobar-credit-file.amplify.app`, `http://localhost:5173`; methods `GET, POST`; headers `content-type`.
   (CORS is set here, not in code. Duplicated headers break browsers.)
7. S3 bucket → **Permissions → CORS** → paste `s3-cors.json`.
   **Management → Lifecycle rule:** prefix `uploads/`, expire after 7 days.

## Routes
| Route | Body / query | Returns |
|---|---|---|
| `GET /health` | | `{ok, model}` |
| `POST /upload-url` | `{business_id, filename, content_type}` | `{upload_url, key}`. Then `PUT` the file to `upload_url` with the **same** `content-type` header |
| `POST /extract` | `{business_id, key, kind}`, kind = `bank_pdf` / `whatsapp_txt` / `khata_csv` / `khata_photo` | `{transactions, warnings, count, integrity?}` (drafts, not saved) |
| `POST /confirm` | `{business_id, transactions}` | `{saved}`. Every line needs a date and an amount > 0 |
| `GET /transactions` | `?business_id=` | `{transactions}` |
| `GET /books` | `?business_id=` | books summary |
| `GET /score` | `?business_id=` | score with 7 factors |
| `POST /report` | `{business_id}` | `{download_url}` (HTML loan file, expires in 15 min) |
| `POST /profile` | `{business_id, profile:{shop_name, owner, city, business_type, phone, note}}` | `{saved, profile}` |
| `POST /reset` | `{business_id}` | `{deleted}` (clears saved records so the demo can be re-run) |

DynamoDB items: `pk = BIZ#<id>`, `sk = PROFILE | TXN#<txn id> | STMT#<s3 key>`.

## Notes
- Bank statements: Textract (tables) first; if Textract fails or finds no table, Nova 2 Lite reads the PDF instead.
- Khata photos: Nova 2 Lite. Keep photos under about 3.7 MB (the frontend should resize to ~1500 px). Handwritten Urdu is not reliable on Nova; use typed or printed pages in the demo.
- AI lines are capped at 0.85 confidence and are never saved until the owner confirms them.
- `logic/` files are **starter versions** by the backend. Teammates 3 and 4 own them; keep the function names and return shapes.
