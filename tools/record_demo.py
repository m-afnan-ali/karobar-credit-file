"""
Records the 70-75 s demo video of the LIVE app (no sound), following docs/Demo Recording Instructions:
1920x1080, 30 fps, Roman Urdu mode, 125% zoom, a visible cursor that moves like a person.
The recording uses its own shop id ("demovideo") so teammates using the app at the same time don't change it.
Run from the repo root:  py tools/record_demo.py      -> demo-video/demo.mp4
Needs: pip install playwright && playwright install chromium, and ffmpeg on PATH.
"""
import asyncio
import base64
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import measure_accuracy as api_tools  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, "demo-data")
OUT_DIR = os.path.join(ROOT, "demo-video")
FRAMES = os.path.join(OUT_DIR, "frames")
SITE = "https://karobar-credit-file.amplify.app/"
API = "https://spgkioujaha3novnkfwmd2xoge0hnjva.lambda-url.ap-southeast-2.on.aws"
BIZ = "demovideo"
PROFILE_UI = {"shop_name": "Al-Noor General Store", "owner_name": "Bilal Khan", "city": "Swabi",
              "business_type": "Kiryana (general store)", "started": "2024-03", "phone": ""}
R = random.Random(7)

CURSOR_JS = r"""
(() => {
  const add = () => {
    if (document.getElementById('__kc_cursor') || !document.body) return;
    const c = document.createElement('div');
    c.id = '__kc_cursor';
    c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2 L4 19 L8.6 14.9 L11.6 21.6 L14.4 20.4 L11.5 13.8 L17.8 13.8 Z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0', top:'0', zIndex:2147483647, pointerEvents:'none',
      transform:'translate(-200px,-200px)', filter:'drop-shadow(0 1px 1.5px rgba(0,0,0,.35))'});
    const ring = document.createElement('div');
    Object.assign(ring.style, {position:'fixed', left:'0', top:'0', width:'34px', height:'34px', marginLeft:'-17px', marginTop:'-17px',
      borderRadius:'50%', border:'2.5px solid rgba(29,92,70,.75)', zIndex:2147483646, pointerEvents:'none', opacity:'0',
      transform:'translate(-200px,-200px) scale(.4)'});
    document.body.append(ring, c);
    let x = -200, y = -200;
    addEventListener('mousemove', e => { x = e.clientX; y = e.clientY; c.style.transform = `translate(${x - 4}px,${y - 2}px)`; }, true);
    addEventListener('mousedown', () => {
      ring.style.transition = 'none'; ring.style.opacity = '1'; ring.style.transform = `translate(${x}px,${y}px) scale(.4)`;
      requestAnimationFrame(() => { ring.style.transition = 'transform .45s ease-out, opacity .45s ease-out';
        ring.style.transform = `translate(${x}px,${y}px) scale(1.25)`; ring.style.opacity = '0'; });
    }, true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
  new MutationObserver(add).observe(document.documentElement, {childList: true, subtree: true});
})();
"""

SETTINGS_JS = """
(() => { try {
  if (location.host.includes('amplify.app')) {
    localStorage.setItem('karobar.profile.v2', %s);
    localStorage.setItem('karobar.theme', 'light');
    localStorage.setItem('karobar.lang', 'ru');
  }
} catch (e) {} })();
""" % json.dumps(json.dumps(PROFILE_UI))


# ------------------------------------------------------------------ data setup (not recorded)
def setup_data():
    call = api_tools.call
    print("reset", call(API, "POST", "/reset", {"business_id": BIZ}))
    call(API, "POST", "/profile", {"business_id": BIZ, "profile": {"shop_name": "Al-Noor General Store", "owner": "Bilal Khan",
                                                                   "city": "Swabi", "business_type": "Kiryana (general store)"}})
    for name, ctype, kind in [("bank-statement.pdf", "application/pdf", "bank_pdf"), ("whatsapp-orders.txt", "text/plain", "whatsapp_txt"),
                              ("khata.csv", "text/csv", "khata_csv"), ("khata-photo.jpg", "image/jpeg", "khata_photo")]:
        up = call(API, "POST", "/upload-url", {"business_id": BIZ, "filename": name, "content_type": ctype})
        api_tools.put(up["upload_url"], os.path.join(DEMO, name), ctype)
        r = call(API, "POST", "/extract", {"business_id": BIZ, "key": up["key"], "kind": kind})
        print(name, call(API, "POST", "/confirm", {"business_id": BIZ, "transactions": r["transactions"]}))


# ------------------------------------------------------------------ recorder
class Recorder:
    """Takes full-resolution (1920x1080) snapshots of whichever page is on camera, as fast as it can."""
    def __init__(self, ctx):
        self.ctx, self.active, self.frames, self.on, self.t0 = ctx, None, [], False, None
        self.sessions, self.task = {}, None
        self.mouse, self.clicks = [], []      # (t, x, y) in page px; click times

    async def attach(self, page, tag):
        self.sessions[tag] = (page, await self.ctx.new_cdp_session(page))

    async def _loop(self):
        while self.on:
            tag = self.active
            page, cdp = self.sessions[tag]
            try:
                shot = await cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90, "optimizeForSpeed": True})
            except Exception:
                await asyncio.sleep(0.02)
                continue
            if self.on and tag == self.active:
                path = os.path.join(FRAMES, f"{len(self.frames):06d}.jpg")
                with open(path, "wb") as f:
                    f.write(base64.b64decode(shot["data"]))
                self.frames.append((self.now(), path))

    async def show(self, tag):
        self.active = tag
        await self.sessions[tag][0].bring_to_front()

    async def start(self):
        self.on, self.t0 = True, time.monotonic()
        self.task = asyncio.ensure_future(self._loop())

    async def stop(self):
        self.on = False
        await self.task

    def now(self):
        return time.monotonic() - self.t0 if self.t0 else 0.0

    async def until(self, t):
        d = t - self.now()
        if d > 0:
            await asyncio.sleep(d)


class Hand:
    """A cursor that moves like a person: curved paths, easing, small pauses, scrolls in small steps."""
    def __init__(self, rec=None):
        self.x, self.y = 980.0, 520.0
        self.rec = rec

    def log(self):
        if self.rec and self.rec.on:
            self.rec.mouse.append((self.rec.now(), self.x, self.y))

    async def move(self, page, x, y, dur=None):
        """Curved, eased path that always takes `dur` seconds of real time, however busy the browser is."""
        dist = math.hypot(x - self.x, y - self.y)
        dur = dur or min(1.0, 0.35 + dist / 1500)
        mx, my = (self.x + x) / 2, (self.y + y) / 2
        nx, ny = -(y - self.y), (x - self.x)
        norm = math.hypot(nx, ny) or 1
        bend = R.uniform(-0.16, 0.16) * dist
        cx, cy = mx + nx / norm * bend, my + ny / norm * bend
        sx, sy = self.x, self.y
        t0 = time.monotonic()
        while True:
            t = min(1.0, (time.monotonic() - t0) / dur)
            e = t * t * (3 - 2 * t)
            px = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e ** 2 * x
            py = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e ** 2 * y
            self.x, self.y = px, py
            self.log()
            await page.mouse.move(px, py)
            if t >= 1.0:
                break
            await asyncio.sleep(0.012)
        self.x, self.y = x, y
        self.log()

    async def to(self, page, locator, dur=None):
        await locator.scroll_into_view_if_needed()
        box = await locator.bounding_box()
        x = box["x"] + box["width"] * R.uniform(0.38, 0.62)
        y = box["y"] + box["height"] * R.uniform(0.4, 0.6)
        await self.move(page, x, y, dur)

    async def click(self, page, locator, pause=0.28):
        await self.to(page, locator)
        await asyncio.sleep(pause)
        if self.rec and self.rec.on:
            self.rec.clicks.append(self.rec.now())
        await page.mouse.down()
        await asyncio.sleep(0.07)
        await page.mouse.up()

    async def scroll(self, page, dy, dur):
        """Smooth scroll of dy px that takes `dur` seconds of real time (eased start and stop)."""
        t0, done = time.monotonic(), 0.0
        while True:
            t = min(1.0, (time.monotonic() - t0) / dur)
            e = t * t * (3 - 2 * t)
            step = dy * e - done
            if abs(step) >= 1 or t >= 1.0:
                await page.mouse.wheel(0, step)
                done += step
            if t >= 1.0:
                break
            await asyncio.sleep(0.02)

    async def scroll_to(self, page, locator, dur, offset=110):
        y = await locator.evaluate("(e, o) => e.getBoundingClientRect().top - o", offset)
        await self.scroll(page, y, dur)


async def use_demo_shop(page):
    """Send this browser's API calls to the private demo shop, so the recording can't clash with live testers."""
    async def handle(route):
        req = route.request
        url = req.url.replace("business_id=alnoor", f"business_id={BIZ}")
        body = req.post_data
        if body:
            body = body.replace('"business_id":"alnoor"', f'"business_id":"{BIZ}"').replace("uploads/alnoor/", f"uploads/{BIZ}/")
        await route.continue_(url=url, post_data=body)
    await page.route(re.compile(r"https://spgkioujaha3novnkfwmd2xoge0hnjva\.lambda-url\..*"), handle)


async def upload_file(page, hand, path):
    async with page.expect_file_chooser() as fc:
        await hand.click(page, page.locator("main label >> visible=true").first)
    await (await fc.value).set_files(path)


async def main():
    shutil.rmtree(FRAMES, ignore_errors=True)
    os.makedirs(FRAMES, exist_ok=True)
    setup_data()
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(viewport={"width": 1536, "height": 864}, device_scale_factor=1.25)
        await ctx.add_init_script(SETTINGS_JS)
        rec = Recorder(ctx)
        hand = Hand(rec)

        # tab 2: the tampered statement, read and waiting on the review screen (not confirmed)
        t2 = await ctx.new_page()
        await use_demo_shop(t2)
        await t2.goto(SITE + "#/upload", wait_until="networkidle")
        await upload_file(t2, hand, os.path.join(DEMO, "bank-statement-tampered.pdf"))
        await t2.get_by_role("button", name="Yeh file parhein").click()
        await t2.get_by_text(re.compile("Statement check|nahi milta|does not add up")).first.wait_for(timeout=90000)
        await t2.evaluate("window.scrollTo(0,0)")
        await rec.attach(t2, "tamper")

        # tab 1: the app on Add records, with the 4 files in the books
        t1 = await ctx.new_page()
        await use_demo_shop(t1)
        await t1.goto(SITE + "#/upload", wait_until="networkidle")
        await t1.locator(".kc-files li").first.wait_for(timeout=30000)
        await t1.evaluate("window.scrollTo(0,0)")
        await t1.mouse.move(hand.x, hand.y)
        await rec.attach(t1, "main")
        rec.active = "main"
        await t1.bring_to_front()
        await asyncio.sleep(1.0)

        # ---------------- recording
        await rec.start()
        hand.log()
        # 0-8 s: the 4 files in the books
        await asyncio.sleep(1.0)
        await hand.move(t1, 760, 330)
        await hand.scroll_to(t1, t1.locator(".kc-files"), 2.2, offset=140)
        await hand.to(t1, t1.locator(".kc-files li").nth(1), 0.8)
        await rec.until(6.4)
        await hand.scroll(t1, -3000, 1.2)
        await rec.until(8.0)

        # 8-20 s: the yellow line (same payment already in the bank statement): leave it out, confirm the rest
        await hand.click(t1, t1.locator("button.kind").nth(1))
        await asyncio.sleep(0.4)
        await upload_file(t1, hand, os.path.join(DEMO, "whatsapp-paid-online.txt"))
        await asyncio.sleep(0.5)
        await hand.click(t1, t1.get_by_role("button", name="Yeh file parhein"))
        await t1.get_by_role("button", name=re.compile("Line 2: sahi hai")).wait_for(timeout=30000)
        await asyncio.sleep(0.8)
        await hand.to(t1, t1.get_by_text(re.compile("7,900 on 19 Nov looks like")).first, 0.7)
        await asyncio.sleep(1.6)
        await hand.to(t1, t1.get_by_role("button", name=re.compile("Line 1: sahi hai")), 0.6)
        await asyncio.sleep(1.0)
        await hand.click(t1, t1.get_by_role("button", name=re.compile("Line 2: sahi hai")))
        await asyncio.sleep(0.7)
        await hand.click(t1, t1.get_by_role("button", name=re.compile("confirm karein")))
        await t1.get_by_text(re.compile("save ho gayin|saved to your books")).first.wait_for(timeout=20000)
        await rec.until(20.0)

        # 20-30 s: monthly books
        await hand.click(t1, t1.locator('nav a[href="#/books"]').first)
        await t1.locator("main table").first.wait_for(timeout=20000)
        await asyncio.sleep(1.2)
        await hand.move(t1, 900, 520)
        await hand.scroll_to(t1, t1.locator("main table").last, 5.0, offset=90)
        await rec.until(30.0)

        # 30-48 s: score, then the Roman Urdu tip under "income a bank can check"
        await hand.click(t1, t1.locator('nav a[href="#/score"]').first)
        await t1.locator(".score-hero").wait_for(timeout=20000)
        await hand.move(t1, 520, 330, 0.9)
        await rec.until(36.5)
        card = t1.get_by_text(re.compile("Aamdani jo bank check kar sake")).first
        await hand.scroll_to(t1, card, 2.4, offset=150)
        await asyncio.sleep(0.5)
        await hand.to(t1, t1.get_by_text(re.compile("Customers se JazzCash")).first, 0.8)
        await rec.until(48.0)

        # 48-60 s: the tampered statement, red warning
        await t2.mouse.move(hand.x, hand.y)
        await rec.show("tamper")
        await asyncio.sleep(0.6)
        await hand.to(t2, t2.get_by_text(re.compile("nahi milta|does not add up")).locator("visible=true").first, 0.9)
        await rec.until(57.0)
        await hand.move(t2, 900, 560, 0.8)
        await rec.until(60.0)

        # 60-75 s: loan file, ending on the documents checklist
        await t1.mouse.move(hand.x, hand.y)
        await rec.show("main")
        await hand.click(t1, t1.locator('nav a[href="#/loan"]').first)
        make = t1.get_by_role("button", name=re.compile("loan file", re.I)).last
        await make.wait_for(timeout=20000)
        await asyncio.sleep(0.6)
        async with t1.expect_popup() as pop:
            await hand.click(t1, make)
        rpt = await pop.value
        await rpt.set_viewport_size({"width": 1536, "height": 864})
        await rpt.wait_for_load_state("load")
        await rpt.get_by_text("Documents checklist").first.wait_for(timeout=30000)
        await rpt.evaluate("window.scrollTo(0,0)")
        await rpt.mouse.move(hand.x, hand.y)
        await rec.attach(rpt, "loan")
        await rec.show("loan")
        await asyncio.sleep(0.8)
        await hand.move(rpt, 1080, 470, 0.7)
        total = await rpt.evaluate("document.documentElement.scrollHeight - innerHeight")
        await hand.scroll(rpt, total, 9.0)
        await hand.to(rpt, rpt.get_by_text("Still to take with you").first, 0.8)
        await rec.until(73.5)
        end = rec.now()
        await rec.stop()
        await browser.close()

    build_video(rec, end)
    api_tools.call(API, "POST", "/reset", {"business_id": BIZ})


def cursor_sprite(scale=1.25):
    from PIL import Image, ImageDraw, ImageFilter
    pts = [(4, 2), (4, 19), (8.6, 14.9), (11.6, 21.6), (14.4, 20.4), (11.5, 13.8), (17.8, 13.8)]
    k = 1.45 * scale * 4  # draw big, then shrink for smooth edges
    W = int(26 * k)
    big = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    poly = [(x * k, y * k) for x, y in pts]
    d.polygon(poly, fill=(17, 17, 17, 255), outline=(255, 255, 255, 255), width=int(1.7 * k))
    shadow = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon([(x + k * .6, y + k * 1.1) for x, y in poly], fill=(0, 0, 0, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(k * .8))
    out = Image.alpha_composite(shadow, big)
    return out.resize((W // 4, W // 4), Image.LANCZOS), (4 * k / 4, 2 * k / 4)


def build_video(rec, end, fps=30, scale=1.25):
    from PIL import Image, ImageDraw
    sprite, (hx, hy) = cursor_sprite(scale)
    frames, mouse, clicks = rec.frames, rec.mouse, rec.clicks
    out = os.path.join(OUT_DIR, "demo.mp4")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080",
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "16", "-preset", "slow",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    fi = mi = 0
    cache = {}
    n = int(end * fps)
    for k in range(n):
        t = k / fps
        while fi + 1 < len(frames) and frames[fi + 1][0] <= t:
            fi += 1
        while mi + 1 < len(mouse) and mouse[mi + 1][0] <= t:
            mi += 1
        path = frames[fi][1]
        if path not in cache:
            cache.clear()
            im = Image.open(path).convert("RGB")
            cache[path] = im if im.size == (1920, 1080) else im.resize((1920, 1080), Image.LANCZOS)
        img = cache[path].copy().convert("RGBA")
        if mouse:
            x, y = mouse[mi][1] * scale, mouse[mi][2] * scale
            for c in clicks:  # click pulse: a ring that grows and fades over 0.45 s
                a = (t - c) / 0.45
                if 0 <= a <= 1:
                    r = 8 + 22 * a
                    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
                    ImageDraw.Draw(ov).ellipse([x - r, y - r, x + r, y + r], outline=(29, 92, 70, int(200 * (1 - a))), width=4)
                    img = Image.alpha_composite(img, ov)
            img.alpha_composite(sprite, (int(x - hx), int(y - hy)))
        ff.stdin.write(img.convert("RGB").tobytes())
    ff.stdin.close()
    ff.wait()
    print(f"{len(frames)} snapshots ({len(frames) / end:.1f}/s), {n} frames, {end:.1f} s -> {out}")


if __name__ == "__main__":
    asyncio.run(main())
