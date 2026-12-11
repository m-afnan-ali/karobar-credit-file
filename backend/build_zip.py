"""Builds dist/karobar-api.zip for Lambda (handler.py at the root + the logic/ package).
Run from the repo root:  python backend/build_zip.py
Lambda handler setting:  handler.lambda_handler
"""
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "dist", "karobar-api.zip")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

import glob
import subprocess
import sys

# Pillow (to shrink and straighten phone photos) for Lambda: Python 3.13 on arm64 Linux. Downloaded once into dist/wheels.
WHEELS = os.path.join(ROOT, "dist", "wheels")
if not glob.glob(os.path.join(WHEELS, "pillow-*.whl")):
    subprocess.check_call([sys.executable, "-m", "pip", "download", "pillow", "--only-binary=:all:",
                           "--python-version", "3.13", "--implementation", "cp", "--abi", "cp313",
                           "--platform", "manylinux_2_28_aarch64", "--platform", "manylinux2014_aarch64",
                           "--no-deps", "-q", "-d", WHEELS])

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for whl in glob.glob(os.path.join(WHEELS, "*.whl")):
        with zipfile.ZipFile(whl) as w:
            for info in w.infolist():
                if not info.is_dir():
                    z.writestr(info, w.read(info.filename))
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
print(f"Built {OUT} ({os.path.getsize(OUT) / 1e6:.1f} MB, {len(names)} files)")
for n in names:
    if not n.startswith(("PIL/", "pillow")):
        print("  ", n)
print("   + Pillow (PIL/)" if any(n.startswith("PIL/") for n in names) else "   WARNING: Pillow missing")
