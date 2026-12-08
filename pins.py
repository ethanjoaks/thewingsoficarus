"""Pinterest bulk-upload pack for Icarus Print Co. (owner 2026-12-08; API app pending, so pins go in via Pinterest's
CSV bulk create). Makes 1000x1500 pin images, hosts them on thewingsoficarus.com/pins/, writes pins.csv scheduled
5/day. Voice: brand only, never we/our/I/me.
usage: cd /root/icarus-site && <etsy venv python> pins.py [--start YYYY-MM-DD]
"""
import csv
import datetime as dt
import html
import io
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "pins"; OUT.mkdir(exist_ok=True)
SITE = "https://thewingsoficarus.com"
FONTS = Path("/root/businesses/automated-etsy-business/etsy-factory/assets/fonts")
INK = (22, 20, 18); PAPER = (246, 240, 229); GOLD = (196, 160, 96); MUTED = (190, 178, 158)
W, H = 1000, 1500
SLOTS_UTC = ["14:00:00", "17:00:00", "20:00:00", "23:00:00", "02:00:00"]   # 9am, 12, 3, 6, 9pm ET
Image.MAX_IMAGE_PIXELS = None


def font(name, size, wght=None):
    f = ImageFont.truetype(str(FONTS / name), size)
    if wght:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


def fit(draw, text, name, wght, maxw, start, minsize):
    size = start
    while size > minsize:
        f = font(name, size, wght)
        if draw.textlength(text, font=f) <= maxw:
            return f
        size -= 2
    return font(name, minsize, wght)


def wrap(draw, text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    return lines


def tracked(draw, xy, text, f, fill, track, anchor_center=True):
    w = sum(draw.textlength(c, font=f) for c in text) + track * (len(text) - 1)
    x = xy[0] - w / 2 if anchor_center else xy[0]
    for c in text:
        draw.text((x, xy[1]), c, font=f, fill=fill, anchor="ls"); x += draw.textlength(c, font=f) + track


def get(url):
    return Image.open(io.BytesIO(urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=90).read())).convert("RGB")


def make_pin(photo, name, kicker, path):
    im = Image.new("RGB", (W, H), INK); d = ImageDraw.Draw(im)
    s = max(W / photo.width, 1000 / photo.height); p = photo.resize((round(photo.width * s), round(photo.height * s)), Image.LANCZOS)
    x = (p.width - W) // 2; y = (p.height - 1000) // 2; im.paste(p.crop((x, y, x + W, y + 1000)), (0, 0))
    d.line((0, 1000, W, 1000), fill=GOLD, width=3)
    tracked(d, (W / 2, 1080), kicker.upper(), font("JosefinSans[wght].ttf", 26, 600), GOLD, 7)
    f = fit(d, name, "CormorantGaramond[wght].ttf", 600, 860, 92, 60)
    lines = wrap(d, name, f, 860)[:2]
    y = 1190 if len(lines) == 1 else 1160
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=PAPER, anchor="ms"); y += int(f.size * 1.05)
    tracked(d, (W / 2, 1430), "ICARUS PRINT CO.", font("CormorantGaramond[wght].ttf", 34, 600), MUTED, 9)
    tracked(d, (W / 2, 1468), "THEWINGSOFICARUS.COM", font("JosefinSans[wght].ttf", 18, 500), (140, 130, 115), 6)
    im.save(path, "JPEG", quality=86, optimize=True, progressive=True)


def classify(title):
    t = title.lower()
    if "calendar" in t:
        return "calendar"
    if any(w in t for w in ("sweatshirt", "t-shirt", "shirt", "crewneck")):
        return "apparel"
    return "art"


def board(kind, t):
    t = t.lower()
    if kind == "calendar":
        return "2027 Art Calendars"
    if kind == "apparel":
        if any(w in t for w in ("poe", "sherlock", "frankenstein", "nevermore", "christmas carol", "marley", "literature")):
            return "Classic Literature Shirts & Book Lover Gifts"
        if any(w in t for w in ("stoic", "marcus", "memento")):
            return "Stoic Philosophy Shirts"
        return "Greek Mythology Shirts & Sweatshirts"
    if any(w in t for w in ("greek", "myth", "medusa", "icarus", "prometheus", "persephone", "pandora", "minotaur", "sisyphus", "achilles", "ulysses", "delphi", "cerberus")):
        return "Greek Mythology Wall Art"
    return "Classical Art Prints & Dark Academia Decor"


SEASONAL = ("christmas", "yule", "krampus", "saturnalia")


def copy(p, kind, n):
    parts = [html.unescape(x).strip() for x in p["title"].split("|")]
    name = parts[0]; extra = [x for x in parts[1:] if x]
    tags = [t for t in (p.get("tags") or [])]
    if kind == "calendar":
        title = f"{name} | Classical Art Calendar"
        desc = (f"{name} with twelve real public-domain masterpieces, one for every month, plus a cover. "
                f"{(extra[0] + '. ') if extra else ''}A thoughtful gift for art, history and book lovers. No AI art. "
                "Printed to order and shipped from the US.")
        kicker = "2027 wall calendar"
    elif kind == "apparel":
        noun = "Sweatshirt" if "sweatshirt" in p["title"].lower() else "T-Shirt"
        title = f"{name} | {extra[0] if extra else noun}"
        desc = (f"{name}. {('; '.join(extra[:2]) + '. ') if extra else ''}Vintage-style graphic {noun.lower()} for readers, "
                "myth lovers and dark academia style. Unisex fit, printed to order. Shop Icarus Print Co. on Etsy.")
        kicker = "Comfort Colors tee" if noun == "T-Shirt" else "Heavyweight crewneck"
    else:
        typ = "Canvas" if "canvas" in p["title"].lower() else "Digital Download" if "printable" in p["title"].lower() else "Art Print"
        title = f"{name} | {extra[0] if extra else 'Classical Wall Art'}"
        desc = (f"{name}. {('; '.join(extra[:2]) + '. ') if extra else ''}A real public-domain masterpiece, restored and printed "
                f"as {'a ' if typ != 'Art Print' else 'an '}{typ.lower()}. Classical and Greek mythology wall art for living rooms, "
                "studies and dark academia decor.")
        kicker = {"Canvas": "Gallery canvas", "Digital Download": "Instant download", "Art Print": "Museum art print"}[typ]
    if n == 2:
        title = title.replace(" | ", " – ", 1)
    return title[:100], desc[:500], kicker, ", ".join(tags[:8])


def main():
    start = dt.date.fromisoformat(sys.argv[sys.argv.index("--start") + 1]) if "--start" in sys.argv else dt.date.today() + dt.timedelta(days=1)
    full = {d["id"]: d for d in json.loads(Path("/root/icarus-site-data.json").read_text())}
    data = json.loads((ROOT / "data" / "listings.json").read_text())
    rows_by_kind = {"calendar": [], "apparel": [], "art": []}
    for p in sorted(data, key=lambda p: -((p.get("favs") or 0) * 5 + (p.get("views") or 0))):
        kind = classify(p["title"]); p["tags"] = full.get(p["id"], {}).get("tags", [])
        for n, img in enumerate(p["images"][:2], 1):
            if kind == "apparel" and n == 2:
                continue                     # 2nd apparel photo is a folded AI scene; one model pin per shirt
            title, desc, kicker, kw = copy(p, kind, n)
            name = html.unescape(p["title"].split("|")[0]).strip()
            f = OUT / f"{p['id']}-{n}.jpg"
            if not f.exists():
                make_pin(get(img["full"]), re.sub(r"^2027\s+", "", name), kicker, f)
            rows_by_kind[kind].append(dict(p=p, kind=kind, n=n, title=title, desc=desc, kw=kw, file=f.name,
                                           seasonal=any(w in p["title"].lower() for w in SEASONAL)))
    # interleave: calendars first while gift season is on, then mix art + apparel; seasonal apparel only before Dec 20
    cal, app, art = rows_by_kind["calendar"], rows_by_kind["apparel"], rows_by_kind["art"]
    order, i = [], 0
    cal1 = [r for r in cal if r["n"] == 1]; cal2 = [r for r in cal if r["n"] == 2]
    mix = []
    a, b = list(art), list(app)
    while a or b:
        if a: mix.append(a.pop(0))
        if a: mix.append(a.pop(0))
        if b: mix.append(b.pop(0))
    queue = cal1 + mix[:9] + cal2 + mix[9:]
    rows, day, slot = [], start, 0
    for r in queue:
        when = dt.datetime.combine(day if SLOTS_UTC[slot] != "02:00:00" else day + dt.timedelta(days=1), dt.time.fromisoformat(SLOTS_UTC[slot]))
        if r["seasonal"] and when.date() > dt.date(when.year, 12, 20):
            continue
        desc = r["desc"]
        if r["kind"] == "calendar" and when.date() <= dt.date(when.year, 12, 13):
            desc = (desc + " Order by Dec 13 for Christmas delivery.")[:500]
        rows.append({"Title": r["title"], "Media URL": f"{SITE}/pins/{r['file']}", "Pinterest board": board(r["kind"], r["p"]["title"]),
                     "Thumbnail": "", "Description": desc, "Link": r["p"]["url"], "Publish date": when.strftime("%Y-%m-%dT%H:%M:%S"),
                     "Keywords": r["kw"]})
        slot += 1
        if slot == len(SLOTS_UTC):
            slot = 0; day += dt.timedelta(days=1)
    rows = rows[:200]
    with open(ROOT / "pins" / "icarus-pins.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(len(rows), "pins", rows[0]["Publish date"], "->", rows[-1]["Publish date"])
    from collections import Counter
    print(Counter(r["Pinterest board"] for r in rows))


if __name__ == "__main__":
    main()
