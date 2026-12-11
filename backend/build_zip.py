"""Builds dist/karobar-api.zip for Lambda (handler.py at the root + the logic/ package).
Run from the repo root:  python backend/build_zip.py
Lambda handler setting:  handler.lambda_handler
"""
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "dist", "karobar-api.zip")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(ROOT, "backend", "api", "handler.py"), "handler.py")
    for folder, _, files in os.walk(os.path.join(ROOT, "logic")):
        if "__pycache__" in folder:
            continue
        for f in files:
            if f.endswith(".py"):
                full = os.path.join(folder, f)
                z.write(full, os.path.relpath(full, ROOT).replace(os.sep, "/"))

with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
print(f"Built {OUT} ({os.path.getsize(OUT)} bytes, {len(names)} files)")
for n in names:
    print("  ", n)
