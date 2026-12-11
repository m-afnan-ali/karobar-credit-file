"""
Measures extraction accuracy on the LIVE API: uploads every demo file, runs /extract,
and compares the draft transactions (before owner review) with demo-data/truth/.

Run from the repo root (standard library only):
    py tools/measure_accuracy.py https://<function-url>
Uses business_id "accuracytest" and wipes it afterwards, so the "alnoor" demo data is untouched.
"""
import csv
import json
import os
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo-data")
BIZ = "accuracytest"

FILES = [  # file, content type, kind, truth file
    ("khata.csv", "text/csv", "khata_csv", "khata-truth.csv"),
    ("whatsapp-orders.txt", "text/plain", "whatsapp_txt", "whatsapp-truth.csv"),
    ("bank-statement.pdf", "application/pdf", "bank_pdf", "bank-truth.csv"),
    ("khata-photo.jpg", "image/jpeg", "khata_photo", "khata-photo-truth.csv"),
]


def call(api, method, path, body=None, timeout=100):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(api + path, data=data, method=method, headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}") | {"_status": e.code}


def put(url, path, ctype):
    with open(path, "rb") as f:
        req = urllib.request.Request(url, data=f.read(), method="PUT", headers={"content-type": ctype})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status


def key(t):
    return (t["date"], round(float(t["amount"]), 2), t["direction"])


def measure(api, name, ctype, kind, truth_name, data=DEMO):
    with open(os.path.join(data, "truth", truth_name), encoding="utf-8") as f:
        want = [t for t in csv.DictReader(f) if t["direction"] != "excluded"]  # udhaar given stays out
    up = call(api, "POST", "/upload-url", {"business_id": BIZ, "filename": name, "content_type": ctype})
    put(up["upload_url"], os.path.join(data, name), ctype)
    t0 = time.time()
    res = call(api, "POST", "/extract", {"business_id": BIZ, "key": up["key"], "kind": kind})
    secs = time.time() - t0
    if "transactions" not in res:
        return {"file": name, "error": res}
    got = res["transactions"]
    left = [key(t) for t in want]
    correct = 0
    for t in got:
        if t.get("date") and t.get("amount") is not None and key(t) in left:
            left.remove(key(t))
            correct += 1
    cat_ok = sum(
        1 for t in got for w in want
        if t.get("date") == w["date"] and t.get("amount") is not None
        and round(float(t["amount"]), 2) == round(float(w["amount"]), 2) and t.get("category") == w["category"]
    )
    return {
        "file": name, "kind": kind, "truth_lines": len(want), "extracted": len(got), "correct": correct,
        "extra": len(got) - correct, "missed": len(left), "category_match": cat_ok, "seconds": round(secs, 1),
        "warnings": res.get("warnings", []), "integrity": (res.get("integrity") or {}).get("message"),
    }


def main():
    api = (sys.argv[1] if len(sys.argv) > 1 else os.environ.get("KAROBAR_API", "")).rstrip("/")
    if not api:
        sys.exit("usage: py tools/measure_accuracy.py https://<function-url> [data folder, default demo-data]")
    data = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else DEMO
    results = [measure(api, *f, data=data) for f in FILES]
    call(api, "POST", "/reset", {"business_id": BIZ})
    total = sum(r.get("truth_lines", 0) for r in results)
    correct = sum(r.get("correct", 0) for r in results)
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    print(f"OVERALL: {correct}/{total} lines correct (date + amount + in/out) = {100 * correct / total:.1f}%")


if __name__ == "__main__":
    main()
