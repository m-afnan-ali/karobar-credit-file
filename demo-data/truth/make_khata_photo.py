# demo-data/truth/make_khata_photo.py
# Makes a photo-like image of a TYPED khata page (fictional) + its truth sheet.
# Run from repo root: python demo-data/truth/make_khata_photo.py   (needs Pillow, local only)
import csv, random
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter

# (date, details, in, out, category)
ROWS = [
    ("01/12/2026", "Naqad bikri (cash sales)", 14250, 0, "sales"),
    ("02/12/2026", "Naqad bikri (cash sales)", 16800, 0, "sales"),
    ("02/12/2026", "Rickshaw kiraya - maal laana", 0, 600, "other"),
    ("03/12/2026", "Naqad bikri (cash sales)", 12900, 0, "sales"),
    ("04/12/2026", "Naqad bikri (cash sales)", 17350, 0, "sales"),
    ("04/12/2026", "Ghar kharch - Bilal", 0, 5000, "owner_withdrawal"),
    ("05/12/2026", "Naqad bikri (cash sales)", 15100, 0, "sales"),
    ("06/12/2026", "Naqad bikri (cash sales)", 13650, 0, "sales"),
    ("06/12/2026", "Shopper bags", 0, 1200, "other"),
    ("07/12/2026", "Naqad bikri (cash sales)", 18000, 0, "sales"),
    ("08/12/2026", "Naqad bikri (cash sales)", 14700, 0, "sales"),
    ("09/12/2026", "Naqad bikri (cash sales)", 12450, 0, "sales"),
    ("09/12/2026", "Chai paani", 0, 350, "other"),
    ("10/12/2026", "Naqad bikri (cash sales)", 16200, 0, "sales"),
]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


def money(x):
    return f"{x:,}" if x else ""


def draw_page():
    W, H = 1240, 1754                      # A4 at 150 dpi
    page = Image.new("RGB", (W, H), (246, 242, 230))
    d = ImageDraw.Draw(page)
    f, fb, ft = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONT_B, 26), ImageFont.truetype(FONT_B, 40)
    d.text((W // 2, 110), "AL-NOOR GENERAL STORE", font=ft, fill=(25, 25, 30), anchor="mm")
    d.text((W // 2, 165), "Rozana Hisaab / Daily Register - December 2026", font=f, fill=(25, 25, 30), anchor="mm")
    d.text((W // 2, 205), "Swabi  |  Prop: Bilal Khan  |  DEMO - fictional", font=f, fill=(70, 70, 75), anchor="mm")

    x = [55, 245, 715, 945, 1185]           # column borders
    heads = ["Tareekh", "Tafseel (details)", "Aamad (In)", "Kharch (Out)"]
    top, rh = 260, 62
    lines = [heads] + [[r[0], r[1], money(r[2]), money(r[3])] for r in ROWS]
    tin, tout = sum(r[2] for r in ROWS), sum(r[3] for r in ROWS)
    lines.append(["", "KUL / TOTAL", money(tin), money(tout)])
    for i, row in enumerate(lines):
        y = top + i * rh
        bold = i == 0 or i == len(lines) - 1
        if i == 0:
            d.rectangle([x[0], y, x[-1], y + rh], fill=(222, 216, 200))
        for c, txt in enumerate(row):
            font = fb if bold else f
            if c >= 2:
                d.text((x[c + 1] - 16, y + rh // 2), txt, font=font, fill=(20, 20, 40), anchor="rm")
            else:
                d.text((x[c] + 14, y + rh // 2), txt, font=font, fill=(20, 20, 40), anchor="lm")
    bottom = top + len(lines) * rh
    for i in range(len(lines) + 1):
        d.line([x[0], top + i * rh, x[-1], top + i * rh], fill=(120, 110, 140), width=2)
    for xx in x:
        d.line([xx, top, xx, bottom], fill=(120, 110, 140), width=2)
    d.text((x[0], bottom + 50), "Note: udhaar alag register mein hai.", font=f, fill=(60, 60, 65))
    return page, tin, tout


def photograph(page, seed=3):
    """Fake a phone photo: desk, rotation, uneven light, blur, noise, JPEG."""
    r = random.Random(seed)
    W, H = 1600, 2000
    desk = Image.new("RGB", (W, H), (96, 68, 46))
    dd = ImageDraw.Draw(desk)
    for yy in range(0, H, 6):                              # wood grain
        c = 80 + r.randint(0, 28)
        dd.line([0, yy, W, yy + r.randint(-20, 20)], fill=(c + 18, c - 8, c - 30), width=3)
    rot = page.rotate(-2.3, expand=True, resample=Image.BICUBIC, fillcolor=(0, 0, 0))
    mask = Image.new("L", page.size, 255).rotate(-2.3, expand=True, fillcolor=0)
    ox, oy = (W - rot.width) // 2 + 15, (H - rot.height) // 2 + 20
    sh = mask.filter(ImageFilter.GaussianBlur(18))
    desk.paste((40, 28, 20), (ox + 14, oy + 18), sh)       # soft shadow
    desk.paste(rot, (ox, oy), mask)
    # uneven light: brighter top-left, darker bottom-right
    gv = Image.linear_gradient("L").resize((W, H))                 # dark towards bottom
    gh = Image.linear_gradient("L").rotate(90).resize((W, H))      # dark towards right
    grad = ImageChops.add(gv, gh, scale=2.0)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    desk = Image.composite(desk, dark, grad.point(lambda v: int(255 - v * 0.28)))
    desk = desk.filter(ImageFilter.GaussianBlur(0.8))
    noise = Image.effect_noise((W, H), 14).convert("RGB")
    desk = Image.blend(desk, noise, 0.04)
    return desk


def main():
    page, tin, tout = draw_page()
    photograph(page).save("demo-data/khata-photo.jpg", quality=82)
    with open("demo-data/truth/khata-photo-truth.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "date", "amount", "direction", "category", "counterparty", "description"])
        for i, (dt_, desc, a_in, a_out, cat) in enumerate(ROWS, 1):
            dd, mm, yy = dt_.split("/")
            w.writerow([f"ph-{i:04d}", f"{yy}-{mm}-{dd}", a_in or a_out,
                        "in" if a_in else "out", cat, "", desc])
    print(f"{len(ROWS)} rows, in {tin}, out {tout} (TOTAL row is NOT a transaction)")


if __name__ == "__main__":
    main()
