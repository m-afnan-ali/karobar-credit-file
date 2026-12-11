"""
Resets the PITCH shop (open https://karobar-credit-file.amplify.app/?shop=alnoor) and loads the 4 Al-Noor files (bank -> WhatsApp -> khata -> photo), ready to record.
No shop details are saved on the server: you type them in the app yourselves.

Run from the repo root:
    py tools/reset_demo.py            reset + load the 4 files (about 30 s)
    py tools/reset_demo.py --empty    reset only (completely empty shop)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import measure_accuracy as m  # noqa: E402

API = "https://spgkioujaha3novnkfwmd2xoge0hnjva.lambda-url.ap-southeast-2.on.aws"
BIZ = "alnoor"
DEMO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demo-data")
FILES = [("bank-statement.pdf", "application/pdf", "bank_pdf"), ("whatsapp-orders.txt", "text/plain", "whatsapp_txt"),
         ("khata.csv", "text/csv", "khata_csv"), ("khata-photo.jpg", "image/jpeg", "khata_photo")]

print("Resetting...", m.call(API, "POST", "/reset", {"business_id": BIZ}))
if "--empty" not in sys.argv:
    for name, ctype, kind in FILES:
        print(f"Loading {name}...", end=" ", flush=True)
        up = m.call(API, "POST", "/upload-url", {"business_id": BIZ, "filename": name, "content_type": ctype})
        m.put(up["upload_url"], os.path.join(DEMO, name), ctype)
        r = m.call(API, "POST", "/extract", {"business_id": BIZ, "key": up["key"], "kind": kind})
        print(m.call(API, "POST", "/confirm", {"business_id": BIZ, "transactions": r["transactions"]}))
files = m.call(API, "GET", f"/files?business_id={BIZ}")["files"]
print("Ready:", ", ".join(f"{f['name']} ({f['lines']})" for f in files) or "empty shop",
      "| score", m.call(API, "GET", f"/score?business_id={BIZ}").get("score"))
print("Now open https://karobar-credit-file.amplify.app/?shop=alnoor and press Ctrl + Shift + R.")
