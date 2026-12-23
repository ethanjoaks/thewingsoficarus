"""Builds thewingsoficarus.com (Icarus Print Co.) from live Etsy listings.
Static site on GitHub Pages: home, 3 category pages, shop-all, story page, privacy, terms, sitemap, robots, JSON-LD.
usage: cd /root/icarus-site && /root/businesses/automated-etsy-business/etsy-factory/.venv/bin/python build.py [--fetch]
  --fetch  refresh listings + images from the Etsy API (needs etsy-factory env); otherwise uses data/listings.json
"""
import datetime as dt
import html
import io
import json
import re
import sys
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "listings.json"
PIMG = ROOT / "img" / "p"
SITE = "https://thewingsoficarus.com"
ETSY = "https://www.etsy.com/shop/IcarusPrintCo"
EMAIL = "ethan.j.oaks0@gmail.com"
BRAND = "Icarus Print Co."
TODAY = dt.date.today()
Image.MAX_IMAGE_PIXELS = None


# ---------------------------------------------------------------- data
def fetch():
    sys.path.insert(0, "/root/businesses/automated-etsy-business/etsy-factory")
    import os
    os.chdir("/root/businesses/automated-etsy-business/etsy-factory")
    from factory import etsy
    from factory.pipeline import load_env
    import concurrent.futures as cf
    load_env(); sid = etsy.shop_id(); out = []; off = 0
    while True:
        r = etsy._req("GET", f"/shops/{sid}/listings/active", params={"limit": 100, "offset": off}); out += r["results"]; off += 100
        if off >= r["count"]:
            break

    def imgs(l):
        try:
            im = sorted(etsy._req("GET", f"/listings/{l['listing_id']}/images")["results"], key=lambda x: x["rank"])
        except Exception:
            im = []
        return [{"u570": i["url_570xN"], "full": i["url_fullxfull"]} for i in im[:4]]
    with cf.ThreadPoolExecutor(6) as ex:
        ims = list(ex.map(imgs, out))
    data = [dict(id=l["listing_id"], title=html.unescape(l["title"]), url=f"https://www.etsy.com/listing/{l['listing_id']}",
                 price=l["price"]["amount"] / l["price"]["divisor"], views=l.get("views") or 0, favs=l.get("num_favorers") or 0,
                 created=l.get("original_creation_timestamp") or 0, images=im,
                 desc=html.unescape(l.get("description") or ""), tags=l.get("tags") or []) for l, im in zip(out, ims)]
    os.chdir(ROOT)
    DATA.parent.mkdir(exist_ok=True); DATA.write_text(json.dumps(data, indent=1))
    return data


def get(url):
    return urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read()


def local_images(p):
    """Download each listing's first two photos once as 720px webp; returns site paths."""
    PIMG.mkdir(parents=True, exist_ok=True); paths = []
    for i, im in enumerate(p["images"][:2]):
        f = PIMG / f"{p['id']}-{i}.webp"
        if not f.exists():
            try:
                pic = Image.open(io.BytesIO(get(im["u570"]))).convert("RGB")
                pic.thumbnail((720, 720)); pic.save(f, "WEBP", quality=80, method=6)
            except Exception as e:
                print("img fail", p["id"], e); continue
        paths.append(f"/img/p/{f.name}")
    return paths


KIND = [("calendars", lambda t: "calendar" in t),
        ("apparel", lambda t: any(w in t for w in ("sweatshirt", "t-shirt", "shirt", "crewneck"))),
        ("wall-art", lambda t: True)]


def enrich(p):
    t = p["title"].lower()
    p["cat"] = next(k for k, f in KIND if f(t))
    # washed streetwear line: titles never say "shirt", so detect the blank from the tags
    p["washed"] = "mineral wash tee" in [x.lower() for x in p.get("tags", [])]
    if p["washed"]:
        p["cat"] = "apparel"
    p["name"] = p["title"].split(" | ")[0].strip()
    parts = [s.strip() for s in p["title"].split(" | ")[1:]]
    p["sub"] = parts[0] if parts else ""
    if p["cat"] == "apparel":
        p["type"] = "Crewneck Sweatshirt" if "sweatshirt" in t else "T-Shirt"
    elif p["cat"] == "calendars":
        p["type"] = "2027 Wall Calendar"
    else:
        p["type"] = "Canvas" if "canvas" in t else "Digital Download" if ("printable" in t or "digital" in t) else "Art Print"
    p["name"] = re.sub(r"^2027\s+|\s+(Wall Calendar|Christmas Sweatshirt|Christmas T-Shirt|Sweatshirt|T-Shirt|Shirt|Art Print|Print|Canvas|Printable)$", "", p["name"]).strip() or p["name"]
    p["name"] = re.sub(r"^2027\s+", "", p["name"])
    p["seasonal"] = any(w in t for w in ("christmas", "yule", "krampus", "saturnalia"))
    # featured line: the minimalist "conquerors" tees (framed engraving, Next Level 3600)
    p["featured"] = p["cat"] == "apparel" and "minimalist" in t
    if p["featured"]:
        p["type"] = "Back Print Tee" if "back print" in t else "Chest Print Tee"
    if p["washed"]:
        p["type"] = "Washed Tee"
    p["design"] = p["name"].lower()
    # clothing line follows the model in the listing photos: washed + Conquerors are shot on him, everything else on her
    p["line"] = ("him" if p["washed"] or p["featured"] else "her") if p["cat"] == "apparel" else None
    p["from"] = p["cat"] == "wall-art" and p["type"] != "Digital Download" or p["cat"] == "apparel"
    p["imgs"] = local_images(p)
    return p


# ---------------------------------------------------------------- copy (SEO)
CATS = {
    "apparel": dict(
        path="/greek-mythology-apparel/", nav="Apparel",
        title="Greek Mythology Apparel & Classic Literature Shirts | Icarus Print Co.",
        h1="Greek Mythology & Literary Apparel",
        desc="Greek mythology shirts and sweatshirts, classic literature tees and stoic philosophy crewnecks. Icarus, Medusa, Persephone, Poe and more, printed to order.",
        intro="Tees and crewneck sweatshirts for history, myth and book lovers: the washed black Alexander and Napoleon tees, the minimalist Conquerors tees (Alexander, Caesar, Napoleon, Genghis Khan and Icarus), Medusa and Persephone from Greek mythology, Poe, Sherlock Holmes and Frankenstein from the classics, and Marcus Aurelius for the stoics.",
        faq=[("What are the shirts printed on?", "The washed tees are mineral or garment washed Lane Seven cotton. The Conquerors tees are fitted Next Level 3600 cotton tees. Most other tees are Comfort Colors 1717 garment-dyed heavyweight cotton, and sweatshirts are Gildan 18000 heavy-blend crewnecks. Each listing names its blank and has a size chart."),
             ("How do they fit?", "Unisex sizing. The washed tees are a regular fit; Next Level 3600 tees are fitted; Comfort Colors tees run relaxed and slightly boxy. Size down for a closer fit or up for a looser look."),
             ("How long does shipping take?", "Each item is printed to order, usually in 2-5 business days, then shipped. Your Etsy checkout shows an estimated delivery date.")]),
    "wall-art": dict(
        path="/classical-wall-art/", nav="Wall Art",
        title="Classical Wall Art Prints, Greek Mythology Paintings & Canvas | Icarus Print Co.",
        h1="Classical Wall Art",
        desc="Restored public-domain masterpieces as art prints, canvases and digital downloads: Bruegel's Fall of Icarus, Turner, Waterhouse, Doré and more Greek mythology art.",
        intro="Old-master paintings and engravings, restored from museum scans and printed at sizes from 8x10 to 24x36: Bruegel's Landscape with the Fall of Icarus, Gowy's Flight of Icarus, Turner's Odyssey, Waterhouse, Burne-Jones and Doré. Every piece is genuine public-domain art, with the artist and year named on each listing.",
        faq=[("Is this real artwork or AI?", "Real. Every print reproduces a public-domain painting or engraving from a museum or library collection, restored for print. The artist and date are on every listing."),
             ("What sizes are available?", "Most prints come in eight sizes from 8x10 to 24x36 inches; canvases and instant digital downloads are also available on selected pieces."),
             ("Do prints come framed?", "Art prints ship unframed so you can choose your own frame. Canvases arrive ready to hang.")]),
    "calendars": dict(
        path="/2027-wall-calendars/", nav="Calendars",
        title="2027 Wall Calendars: Greek Mythology, Ancient Rome & Classic Art | Icarus Print Co.",
        h1="2027 Wall Calendars",
        desc="2027 wall calendars of classical art: Greek mythology, ancient Rome, Norse myths, Egyptian art, Sherlock Holmes, Dante, Poe and gothic literature. Real paintings, no AI.",
        intro="Twelve months of real art for 2027: Greek gods and myths, the Roman Empire, Norse and Egyptian mythology, Dante's Inferno with Gustave Doré, Edgar Allan Poe, Sherlock Holmes in Sidney Paget's original illustrations, and gothic literature. Each calendar uses genuine public-domain paintings and engravings, never AI art.",
        faq=[("What size are the calendars?", "10.8 x 8.4 inches closed, opening to a 10.8 x 16.8 inch hanging calendar, printed on semi-glossy paper with a hanging hole."),
             ("Does the art use AI?", "No. Every month is a real public-domain painting or engraving, credited with the artist and year."),
             ("When is the Christmas order deadline?", "Calendars are printed to order and shipped standard. Order by December 13 for the best chance of delivery before Christmas in the US.")]),
}


FEAT = dict(
    path="/minimalist-history-shirts/", nav="Conquerors",
    title="Minimalist History Shirts: Alexander, Caesar, Napoleon & Genghis Khan Tees | Icarus Print Co.",
    h1="The Conquerors Collection",
    desc="Minimalist history t-shirts: Alexander the Great, Julius Caesar, Napoleon, Genghis Khan and Icarus as framed fine-line engravings, on the chest or large across the back.",
    intro="Alexander on Bucephalus, Caesar on his warhorse, Napoleon crossing the Alps, Genghis Khan at full gallop and Icarus falling from the sun. Each is a fine-line engraving in a thin frame with the name and dates set underneath, printed small on the chest or large across the back of a fitted Next Level 3600 tee in black or white.",
    faq=[("What is the difference between the two versions?", "The chest print has the framed design centred high on the chest, about 4 x 6.6 in. The back print puts the same design large across the back, about 12 x 16 in, with a small mark on the left chest."),
         ("What are the shirts printed on?", "Next Level 3600: a fitted crew neck tee in combed ring-spun cotton, lightweight 4.3 oz. Unisex sizing; each listing has a size chart."),
         ("How long does shipping take?", "Each shirt is printed to order in the USA, then shipped. Your Etsy checkout shows an estimated delivery date.")])


FIT_FAQ = ("Is the sizing men's or women's?", "Every piece is cut in unisex sizes, so anything in either section can be worn by anyone. Check the size chart on the listing before you order.")
SHIP_FAQ = ("How long does shipping take?", "Each item is printed to order, usually in 2-5 business days, then shipped. Your Etsy checkout shows an estimated delivery date.")
LINES = {
    "him": dict(
        path="/for-him/", nav="For Him",
        title="For Him: History Shirts, Washed Tees & Back Prints | Icarus Print Co.",
        h1="For Him",
        desc="Washed and fitted history tees for him: Alexander the Great, Napoleon, Julius Caesar, Genghis Khan and Icarus, on the chest or large across the back.",
        intro="Washed black tees with Alexander and Napoleon across the back, and the Conquerors: fitted black or white tees with Alexander, Caesar, Napoleon, Genghis Khan and Icarus in fine line.",
        faq=[("What are the shirts printed on?", "The washed tees are mineral or garment washed Lane Seven cotton. The Conquerors tees are Next Level 3600, a fitted lightweight cotton tee."), FIT_FAQ, SHIP_FAQ]),
    "her": dict(
        path="/for-her/", nav="For Her",
        title="For Her: Greek Mythology & Literary Shirts and Sweatshirts | Icarus Print Co.",
        h1="For Her",
        desc="Relaxed tees and crewneck sweatshirts for her: Medusa, Persephone, Icarus, Edgar Allan Poe, Frankenstein, Sherlock Holmes and more.",
        intro="Relaxed tees and soft crewnecks from the myths and the bookshelf: Medusa, Persephone, Icarus, Poe, Frankenstein, Sherlock Holmes and more.",
        faq=[("What are they printed on?", "Most tees are Comfort Colors 1717, a garment-dyed heavyweight cotton, and the sweatshirts are Gildan 18000 crewnecks. Each listing names its blank."), FIT_FAQ, SHIP_FAQ]),
}
NAV = {"him": LINES["him"], "her": LINES["her"], "wall-art": CATS["wall-art"], "calendars": CATS["calendars"]}


# ---------------------------------------------------------------- templates
def e(s):
    return html.escape(str(s), quote=True)


FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500&family=Jost:wght@400;500;600&display=swap" rel="stylesheet">')


def announce():
    if TODAY <= dt.date(TODAY.year, 12, 13):
        msg = 'Holiday sale on Etsy &middot; Order calendars by Dec 13 for Christmas delivery'
    else:
        return f'<div class="announce"><a href="/#washed">New: the washed tees</a></div>'
    return f'<div class="announce"><a href="{ETSY}">{msg}</a></div>'


def header(active=""):
    links = "".join(f'<a href="{c["path"]}"{" aria-current=page" if active == k else ""}>{c["nav"]}</a>' for k, c in NAV.items())
    return f'''{announce()}
<header class="hdr"><div class="hdr-in">
  <nav class="nav-l" aria-label="Shop">{links}</nav>
  <a class="logo" href="/" aria-label="{BRAND} home"><span class="logo-main">ICARUS</span><span class="logo-sub">PRINT CO.</span></a>
  <div class="nav-r"><a class="btn-sm" href="{ETSY}">Shop on Etsy</a></div>
  <button class="burger" aria-label="Menu" onclick="document.body.classList.toggle('menu')"><span></span><span></span></button>
</div>
<nav class="mnav" aria-label="Mobile">{links}<a href="/the-wings-of-icarus/">The Story</a><a href="/shop/">Shop all</a><a href="{ETSY}">Etsy shop</a></nav>
</header>'''


def footer():
    cats = "".join(f'<li><a href="{c["path"]}">{c["h1"]}</a></li>' for c in NAV.values())
    return f'''<footer class="ftr"><div class="wrap ftr-grid">
  <div class="ftr-brand"><a class="logo logo-lg" href="/"><span class="logo-main">ICARUS</span><span class="logo-sub">PRINT CO.</span></a>
    <p>The Wings of Icarus. Greek mythology apparel, classical art prints and 2027 calendars made from real masterpieces.</p></div>
  <div><h4>Shop</h4><ul>{cats}<li><a href="/shop/">Shop all</a></li></ul></div>
  <div><h4>Company</h4><ul><li><a href="/the-wings-of-icarus/">The story</a></li><li><a href="/privacy/">Privacy policy</a></li><li><a href="/terms/">Terms of use</a></li></ul></div>
  <div><h4>Contact</h4><ul><li><a href="{ETSY}">Etsy shop &amp; orders</a></li><li><a href="mailto:{EMAIL}">{EMAIL}</a></li></ul></div>
</div><div class="wrap ftr-base">&copy; {TODAY.year} {BRAND} All artwork reproduced is in the public domain; restorations and designs &copy; {BRAND}</div></footer>'''


def page(path, title, desc, body, active="", ld=None, og_img="/img/og.jpg"):
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld or []))
    return f'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{BRAND}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{SITE}{path}"><meta property="og:image" content="{SITE}{og_img}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/img/favicon.png">
{FONTS}<link rel="stylesheet" href="/style.css?v={TODAY:%Y%m%d}">
{lds}
</head><body>
{header(active)}
<main>{body}</main>
{footer()}
</body></html>'''


def price(p):
    s = f"${p['price']:.2f}".replace(".00", "")
    return ("From " if p["from"] else "") + s


def purl(p):
    s = re.sub(r"[^a-z0-9]+", "-", f"{p['name']} {p['type']}".lower()).strip("-")
    return f"/p/{s}-{p['id']}/"


def blurb(p):
    """Etsy description, first paragraphs, cleaned for the site (no first-person lines, no shop boilerplate)."""
    raw = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", p.get("desc") or "")
    paras = [x.strip() for x in re.split(r"\n\s*\n", raw) if x.strip()]
    keep = []
    for x in paras:
        if re.search(r"\b(we|our|us|i|me|my)\b", x, re.I) and not re.search(r"\bUS\b", x):
            continue
        if re.search(r"(?i)^(shipping|returns|processing|care|please note|note:|© |copyright)", x):
            continue
        keep.append(x)
        if sum(len(k) for k in keep) > 700:
            break
    return keep


def card(p, lazy=True):
    im = p["imgs"]
    if not im:
        return ""
    alt = f"{p['name']} {p['type']}"
    hover = f'<img class="alt" src="{im[1]}" alt="" loading="lazy" width="720" height="720">' if len(im) > 1 else ""
    return f'''<a class="card" href="{purl(p)}">
  <div class="card-img"><img src="{im[0]}" alt="{e(alt)}" {'loading="lazy" ' if lazy else ''}width="720" height="720">{hover}</div>
  <div class="card-meta"><span class="card-type">{e(p['type'])}</span><h3>{e(p['name'])}</h3><span class="card-price">{price(p)}</span></div>
</a>'''


def product_ld(items):
    return {"@context": "https://schema.org", "@type": "ItemList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "item": {
            "@type": "Product", "name": f"{p['name']} {p['type']}", "image": SITE + p["imgs"][0] if p["imgs"] else None,
            "brand": {"@type": "Brand", "name": BRAND}, "url": p["url"],
            "offers": {"@type": "Offer", "price": f"{p['price']:.2f}", "priceCurrency": "USD", "availability": "https://schema.org/InStock", "url": p["url"]}}}
        for i, p in enumerate(items)]}


ORG = {"@context": "https://schema.org", "@type": "Organization", "name": BRAND, "alternateName": ["The Wings of Icarus", "Icarus Print Company"],
       "url": SITE, "logo": SITE + "/img/favicon.png", "email": EMAIL, "sameAs": [ETSY]}
WEBSITE = {"@context": "https://schema.org", "@type": "WebSite", "name": "The Wings of Icarus | Icarus Print Co.", "url": SITE}


def crumbs(name, path):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
        {"@type": "ListItem", "position": 2, "name": name, "item": SITE + path}]}


def rank(items):
    off_season = TODAY.month != 12 or TODAY.day > 25
    return sorted(items, key=lambda p: (not p.get("washed"), not p.get("featured"), p["seasonal"] and off_season, -(p["favs"] * 5 + p["views"]), -p["created"]))


def one_per_design(items):
    seen, out = set(), []
    for p in items:
        if p["design"] not in seen:
            seen.add(p["design"]); out.append(p)
    return out


# ---------------------------------------------------------------- pages
def build(data):
    prods = [enrich(p) for p in data]
    by = {k: rank([p for p in prods if p["cat"] == k]) for k in CATS}
    by |= {k: rank([p for p in prods if p["line"] == k]) for k in LINES}
    out = {}

    # home ------------------------------------------------------------
    tiles = [("him", "/img/washed-napoleon.webp", "Washed &amp; fitted tees"), ("her", "/img/tile-her.webp", "Tees &amp; crewnecks"), ("wall-art", "/img/tile-wallart.webp", "Prints, canvas &amp; downloads"),
             ("calendars", "/img/tile-calendars.webp", "Twelve masterpieces for 2027")]
    tiles_html = "".join(f'<a class="tile" href="{NAV[k]["path"]}"><div class="tile-im"><img src="{src}" alt="{e(NAV[k]["h1"])}" loading="lazy" width="900" height="1125"></div>'
                         f'<div class="tile-txt"><span>{sub}</span><h3>{NAV[k]["nav"]}</h3></div></a>' for k, src, sub in tiles)

    def row(k, n, label):
        return f'''<section class="wrap shelf"><div class="shelf-h"><h2>{label}</h2><a class="more" href="{CATS[k]["path"]}">View all {CATS[k]["nav"].lower()} &rarr;</a></div>
<div class="grid g4">{"".join(card(p) for p in one_per_design(by[k])[:n])}</div></section>'''

    feat = [p for p in by["apparel"] if p.get("featured")]
    order = ["alexander", "caesar", "napoleon", "genghis", "icarus"]
    pos = lambda p: next((i for i, w in enumerate(order) if w in p["design"]), 99)
    feat_back = sorted([p for p in feat if p["type"] == "Back Print Tee"], key=pos)
    others = [p for p in by["apparel"] if not p.get("featured") and not p.get("washed")]
    washed = sorted([p for p in by["apparel"] if p["washed"]], key=lambda p: -p["created"])
    band = f'''<section class="feat-band"><div class="wrap">
  <div class="shelf-h"><div><p class="kicker">The minimalist line</p><h2>The Conquerors</h2></div><a class="more" href="{FEAT['path']}">Shop the collection &rarr;</a></div>
  <p class="feat-intro">Five figures who flew too high or conquered too far, as framed fine-line engravings on a fitted tee. Large across the back, or small on the chest.</p>
  <div class="grid g5">{"".join(card(p, lazy=False) for p in feat_back)}</div>
</div></section>''' if feat_back else ""

    # hero: the washed tees come first; falls back to the painting hero if none are live
    def drop_card(p):
        shot = next((w for w in ("napoleon", "alexander") if w in p["design"]), None)
        im = (f'<img src="/img/washed-{shot}.webp" srcset="/img/washed-{shot}-640.webp 640w, /img/washed-{shot}.webp 1200w" sizes="(max-width:900px) 50vw, 38vw" '
              if shot else f'<img src="{p["imgs"][0]}" ')
        return (f'<a class="drop-card" href="{purl(p)}"><div class="drop-im">{im}alt="{e(p["name"])} washed tee, back print" width="1200" height="1500" fetchpriority="high"></div>'
                f'<div class="drop-meta"><h2>{e(p["name"])}</h2><span>{price(p)}</span></div></a>')
    if washed:
        hero = f'''<section class="drop" id="washed">
  <div class="drop-shots">{"".join(drop_card(p) for p in washed[:2])}</div>
  <div class="drop-txt">
    <p class="kicker">New</p>
    <h1>The washed tees.</h1>
    <p>Alexander split by lightning. Napoleon under his star. A small mark on the front, the whole thing on the back.</p>
    <div class="drop-cta"><a class="btn btn-dark" href="{LINES['him']['path']}">Shop for him</a><a class="btn btn-ghost-dark" href="{LINES['her']['path']}">Shop for her</a></div>
  </div>
</section>'''
    else:
        hero = f'''<section class="hero">
  <img class="hero-img" src="/img/hero.webp" alt="Landscape with the Fall of Icarus, after Pieter Bruegel the Elder" width="2400" height="1300" fetchpriority="high">
  <div class="hero-txt wrap">
    <p class="kicker">The Wings of Icarus</p>
    <h1>History and myth you can wear.</h1>
    <p class="hero-sub">Minimalist tees of Alexander, Caesar, Napoleon, Genghis Khan and Icarus, plus art prints and 2027 calendars made from real masterpieces.</p>
    <div class="hero-cta"><a class="btn" href="{FEAT['path']}">Shop the Conquerors</a><a class="btn btn-ghost" href="{CATS['apparel']['path']}">All apparel</a></div>
  </div>
</section>'''

    home = f'''{hero}
{band}
<section class="wrap tiles">{tiles_html}</section>
<section class="wrap shelf"><div class="shelf-h"><h2>For her</h2><a class="more" href="{LINES['her']['path']}">Shop for her &rarr;</a></div>
<div class="grid g4">{"".join(card(p) for p in one_per_design(others)[:8])}</div></section>
{row("calendars", 4, "Best-selling 2027 calendars")}
<section class="story-band"><div class="wrap story-grid">
  <img src="/img/gowy.webp" alt="The Flight of Icarus by Jacob Peter Gowy, 1636" loading="lazy" width="1000" height="1080">
  <div><p class="kicker">The story</p><h2>Why the wings of Icarus?</h2>
  <p>Daedalus built his son wings of feathers and wax and warned him to fly the middle course: not so low that the sea soaks the feathers, not so high that the sun melts the wax. Icarus flew too high anyway.</p>
  <p>The shop carries his name because the myth is about ambition, and about building something beautiful enough to be worth the risk. Every design starts from that kind of art.</p>
  <a class="btn btn-dark" href="/the-wings-of-icarus/">Read the story</a></div>
</div></section>
{row("wall-art", 8, "Wall art")}
<section class="wrap pillars">
  <div><h3>Real art, never AI</h3><p>The prints and calendars reproduce genuine public-domain paintings and engravings, restored from museum scans and credited to the artist.</p></div>
  <div><h3>Printed to order</h3><p>Every piece is made when you order it by US print partners, then shipped to your door, so nothing sits in a warehouse.</p></div>
  <div><h3>Bought safely on Etsy</h3><p>Checkout, payment and buyer protection run through Etsy. Returns are accepted within 30 days on eligible items.</p></div>
</section>'''
    out["/"] = page("/", "Icarus Print Co. | The Wings of Icarus: Greek Mythology Apparel, Art Prints & Calendars",
                    "Icarus Print Co. (The Wings of Icarus) makes Greek mythology apparel, classical wall art and 2027 calendars from real public-domain masterpieces. Shop on Etsy.",
                    home, ld=[ORG, WEBSITE, product_ld(washed + feat_back + one_per_design(others)[:8] + by["calendars"][:4] + by["wall-art"][:8])])

    # featured collection page -------------------------------------------
    if feat:
        fitems = sorted(feat, key=lambda p: (pos(p), p["type"] != "Back Print Tee"))
        fchips = "".join(f'<button class="chip" data-f="{t}">{t}</button>' for t in ("Back Print Tee", "Chest Print Tee"))
        fgrid = "".join(card(p, lazy=i > 5).replace('<a class="card"', f'<a class="card" data-t="{e(p["type"])}"', 1) for i, p in enumerate(fitems))
        ffaq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in FEAT["faq"])
        fbody = f'''<section class="wrap cat-head"><nav class="bc"><a href="/">Home</a> / {FEAT["nav"]}</nav><p class="kicker">Minimalist history tees</p><h1>{FEAT["h1"]}</h1><p>{FEAT["intro"]}</p></section>
<section class="wrap"><div class="chips"><button class="chip on" data-f="">All ({len(fitems)})</button>{fchips}</div>
<div class="grid g4" id="grid">{fgrid}</div></section>
<section class="wrap shelf"><div class="shelf-h"><h2>For her</h2><a class="more" href="{LINES['her']['path']}">Shop for her &rarr;</a></div>
<div class="grid g4">{"".join(card(p) for p in one_per_design(others)[:4])}</div></section>
<section class="wrap faq"><h2>Questions</h2>{ffaq}</section>
<script>document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>{{document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===b));const f=b.dataset.f;document.querySelectorAll('#grid .card').forEach(a=>a.hidden=!!f&&a.dataset.t!==f)}})</script>'''
        ffaq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FEAT["faq"]]}
        out[FEAT["path"]] = page(FEAT["path"], FEAT["title"], FEAT["desc"], fbody, active="him",
                                 ld=[ORG, crumbs(FEAT["h1"], FEAT["path"]), product_ld(fitems), ffaq_ld], og_img=feat_back[0]["imgs"][0] if feat_back else "/img/og.jpg")

    # category pages --------------------------------------------------
    for k, c in (CATS | LINES).items():     # the old all-apparel URL stays live for search and Pinterest links
        items = by[k]; types = []
        for p in items:
            if p["type"] not in types:
                types.append(p["type"])
        chips = "".join(f'<button class="chip" data-f="{e(t)}">{e(t)}</button>' for t in types) if len(types) > 1 else ""
        faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in c["faq"])
        grid = "".join(card(p, lazy=i > 7).replace('<a class="card"', f'<a class="card" data-t="{e(p["type"])}"', 1) for i, p in enumerate(items))
        body = f'''<section class="wrap cat-head"><nav class="bc"><a href="/">Home</a> / {c["nav"]}</nav><h1>{c["h1"]}</h1><p>{c["intro"]}</p></section>
<section class="wrap">{f'<div class="chips"><button class="chip on" data-f="">All ({len(items)})</button>{chips}</div>' if chips else ''}
<div class="grid g4" id="grid">{grid}</div></section>
<section class="wrap faq"><h2>Questions</h2>{faq}</section>
<script>document.querySelectorAll('.chip').forEach(b=>b.onclick=()=>{{document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===b));const f=b.dataset.f;document.querySelectorAll('#grid .card').forEach(a=>a.hidden=!!f&&a.dataset.t!==f)}})</script>'''
        faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in c["faq"]]}
        out[c["path"]] = page(c["path"], c["title"], c["desc"], body, active=k, ld=[ORG, crumbs(c["h1"], c["path"]), product_ld(items), faq_ld])

    # shop all ---------------------------------------------------------
    allb = "".join(f'''<section class="wrap shelf"><div class="shelf-h"><h2>{c["h1"]}</h2><a class="more" href="{c["path"]}">Open {c["nav"].lower()} &rarr;</a></div>
<div class="grid g4">{"".join(card(p) for p in by[k])}</div></section>''' for k, c in NAV.items())
    out["/shop/"] = page("/shop/", "Shop All | Icarus Print Co.", "Every Icarus Print Co. design: Greek mythology apparel, classical wall art prints and 2027 art calendars.",
                         f'<section class="wrap cat-head"><nav class="bc"><a href="/">Home</a> / Shop all</nav><h1>Shop all</h1><p>The full collection. Every product opens on the Icarus Print Co. Etsy shop, where checkout, shipping and returns are handled.</p></section>{allb}',
                         ld=[ORG, crumbs("Shop all", "/shop/")])

    # story -----------------------------------------------------------
    story = f'''<article class="story">
<section class="wrap cat-head"><nav class="bc"><a href="/">Home</a> / The story</nav><p class="kicker">The story</p><h1>The Wings of Icarus</h1>
<p>The myth behind the name, and why a small shop of mythology apparel and classical art is called Icarus.</p></section>
<figure class="wrap wide"><img src="/img/hero.webp" alt="Landscape with the Fall of Icarus, after Pieter Bruegel the Elder" width="2400" height="1300" loading="lazy">
<figcaption>Landscape with the Fall of Icarus, after Pieter Bruegel the Elder (c. 1560). Icarus is the pair of legs in the sea, bottom right.</figcaption></figure>
<div class="prose">
<h2>The myth of Icarus</h2>
<p>In Greek mythology, Daedalus was the greatest craftsman of his age. He built the Labyrinth for King Minos of Crete to hold the Minotaur, and when he fell out of favour, Minos imprisoned him on the island together with his son, Icarus.</p>
<p>Unable to escape by land or sea, Daedalus escaped by air. He gathered feathers, bound them with thread and wax, and built two pairs of wings. Before they flew, he gave his son one instruction: fly the middle course. Too low, and the sea spray would weigh down the feathers. Too high, and the sun would melt the wax.</p>
<p>They rose together over the Aegean. But Icarus, thrilled by flight, climbed higher and higher toward the sun. The wax softened, the feathers slipped away, and he fell into the sea that still bears his name, the Icarian Sea, near the island of Ikaria.</p>
<h2>What the wings of Icarus mean</h2>
<p>The story is usually told as a warning against hubris, the pride that ignores limits. Ovid told it that way in the <em>Metamorphoses</em>, and "flying too close to the sun" became shorthand for overreaching.</p>
<p>But artists have always read it two ways. Bruegel painted the fall as a tiny splash nobody notices, while the ploughman keeps ploughing. Jacob Peter Gowy painted it as pure drama, the boy tumbling headfirst past his father. Herbert Draper painted the lament. For many people the wings are also a symbol of ambition, imagination and the courage to attempt something beautiful, even at a risk.</p>
<h2>Why the shop is named after him</h2>
<p>Icarus Print Co. started as one person's attempt to build something from nothing. The name is a reminder of both halves of the myth: aim high, and remember the craft that keeps you in the air.</p>
<p>That is why every Icarus Print Co. product begins with real craft. The wall art and calendars reproduce genuine public-domain masterpieces by Bruegel, Gowy, Turner, Waterhouse, Doré and others, restored from museum scans and credited to the artist. The apparel brings the same myths and books, from Icarus and Medusa to Poe and Marcus Aurelius, into clothes you can wear every day.</p>
<p class="cta-row"><a class="btn btn-dark" href="{CATS['apparel']['path']}">Shop Greek mythology apparel</a> <a class="btn btn-ghost-dark" href="{CATS['wall-art']['path']}">Shop Icarus art prints</a></p>
</div>
<section class="wrap shelf"><div class="shelf-h"><h2>Icarus in the collection</h2></div>
<div class="grid g4">{"".join(card(p) for p in prods if "icarus" in p["title"].lower())}</div></section>
</article>'''
    art_ld = {"@context": "https://schema.org", "@type": "Article", "headline": "The Wings of Icarus: the myth and the meaning",
              "author": {"@type": "Organization", "name": BRAND}, "publisher": {"@type": "Organization", "name": BRAND, "logo": {"@type": "ImageObject", "url": SITE + "/img/favicon.png"}},
              "image": SITE + "/img/hero.webp", "datePublished": "2026-12-08", "dateModified": TODAY.isoformat(), "mainEntityOfPage": SITE + "/the-wings-of-icarus/"}
    out["/the-wings-of-icarus/"] = page("/the-wings-of-icarus/", "The Wings of Icarus: The Myth, Its Meaning & the Story Behind Icarus Print Co.",
                                        "The myth of Icarus and Daedalus, what the wings of Icarus mean, how Bruegel and Gowy painted the fall, and why Icarus Print Co. is named after him.",
                                        story, active="story", ld=[ORG, crumbs("The Wings of Icarus", "/the-wings-of-icarus/"), art_ld])

    # legal pages: keep the reviewed text, re-skin into the new layout
    for slug in ("privacy", "terms"):
        src = (ROOT / "legal" / f"{slug}.html").read_text()
        t, d, b = re.search(r"<title>(.*?)</title>", src).group(1), re.search(r'name="description" content="(.*?)"', src).group(1), re.search(r"<main[^>]*>(.*)</main>", src, re.S).group(1)
        out[f"/{slug}/"] = page(f"/{slug}/", html.unescape(t), html.unescape(d), f'<div class="doc">{b}</div>', ld=[ORG])

    # product pages (one per listing; Pinterest catalog links here) ----
    for p in prods:
        if not p["imgs"]:
            continue
        group = p["line"] or p["cat"]; c = (CATS | LINES)[group]
        big = [im["u570"].replace("il_570xN", "il_1140xN") for im in p["images"]]
        gal = "".join(f'<img src="{u}" alt="{e(p["name"])} {e(p["type"])}, photo {i + 1}" width="1140" height="1140"{" loading=lazy" if i else " fetchpriority=high"}>' for i, u in enumerate(big))
        text = "".join(f"<p>{e(x).replace(chr(10), '<br>')}</p>" for x in blurb(p))
        rel = [q for q in one_per_design(by[group]) if q["id"] != p["id"] and q["design"] != p["design"]][:4]
        body = f'''<section class="wrap pdp">
<div class="pdp-gal">{gal}</div>
<div class="pdp-info"><nav class="bc"><a href="/">Home</a> / <a href="{c['path']}">{c['nav']}</a></nav>
<p class="kicker">{e(p['type'])}</p><h1>{e(p['name'])}</h1>{f'<p class="pdp-sub">{e(p["sub"])}</p>' if p['sub'] else ''}
<p class="pdp-price">{price(p)}</p>
<a class="btn btn-dark pdp-buy" href="{p['url']}" rel="noopener">Buy on Etsy</a>
<p class="pdp-note">Secure checkout, sizes and options on Etsy. Printed to order and shipped from the US.</p>
<div class="pdp-desc">{text}</div></div></section>
{f'<section class="wrap shelf"><div class="shelf-h"><h2>More {c["nav"].lower()}</h2><a class="more" href="{c["path"]}">View all &rarr;</a></div><div class="grid g4">{"".join(card(q) for q in rel)}</div></section>' if rel else ''}'''
        pld = {"@context": "https://schema.org", "@type": "Product", "name": f"{p['name']} {p['type']}", "image": big, "sku": str(p["id"]),
               "description": " ".join(blurb(p))[:500] or p["title"], "brand": {"@type": "Brand", "name": BRAND},
               "offers": {"@type": "Offer", "price": f"{p['price']:.2f}", "priceCurrency": "USD", "availability": "https://schema.org/InStock", "url": SITE + purl(p)}}
        out[purl(p)] = page(purl(p), f"{p['name']} {p['type']} | {BRAND}"[:70], (f"{p['name']} {p['type']}. " + " ".join(blurb(p)))[:155],
                            body, active=group, ld=[ORG, crumbs(c["h1"], c["path"]), pld], og_img=big[0])
        if p["washed"]:   # was filed as an art print until 2026-12-22; keep the old links working
            old = purl(dict(p, type="Art Print"))
            out[old + "index.html"] = f'<!doctype html><meta charset="utf-8"><title>Moved</title><link rel="canonical" href="{SITE}{purl(p)}"><meta http-equiv="refresh" content="0;url={purl(p)}"><a href="{purl(p)}">{e(p["name"])}</a>'
    catalog(prods)

    out["/404.html"] = page("/404.html", f"Page not found | {BRAND}", "Page not found.",
                            f'<section class="wrap cat-head"><h1>Lost at sea.</h1><p>That page flew too close to the sun. Try the <a href="/shop/">full collection</a> or the <a href="{ETSY}">Etsy shop</a>.</p></section>')

    for path, doc in out.items():
        f = ROOT / (path.strip("/") or "index.html") if path.endswith(".html") else ROOT / path.strip("/") / "index.html"
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(doc)
    urls = [p for p in out if not p.endswith(".html")]
    pri = {"/": "1.0", "/the-wings-of-icarus/": "0.8", FEAT["path"]: "1.0"}
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
        f"  <url><loc>{SITE}{u}</loc><lastmod>{TODAY.isoformat()}</lastmod><priority>{pri.get(u, '0.6' if u in ('/privacy/', '/terms/') else '0.9')}</priority></url>\n" for u in urls) + "</urlset>\n")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    print("built", len(out), "pages;", {k: len(v) for k, v in by.items()})


GPC = {"apparel": "Apparel & Accessories > Clothing > Shirts & Tops", "calendars": "Office Supplies > General Office Supplies > Calendars, Organizers & Planners",
       "wall-art": "Home & Garden > Decor > Artwork > Posters, Prints, & Visual Artwork"}


def catalog(prods):
    """Pinterest catalog feed (catalog.csv on the site); links point at the product pages on this domain."""
    import csv
    rows = []
    for p in prods:
        if not p["imgs"]:
            continue
        d = " ".join(blurb(p)) or p["title"]
        rows.append({"id": str(p["id"]), "title": f"{p['name']} {p['type']}"[:150], "description": d[:9999],
                     "link": SITE + purl(p), "image_link": p["images"][0]["full"],
                     "additional_image_link": ",".join(im["full"] for im in p["images"][1:4]),
                     "price": f"{p['price']:.2f} USD", "availability": "in stock", "condition": "new", "brand": BRAND,
                     "google_product_category": GPC[p["cat"]], "product_type": f"{CATS[p['cat']]['h1']} > {p['type']}"})
    with open(ROOT / "catalog.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("catalog rows", len(rows))


if __name__ == "__main__":
    data = fetch() if "--fetch" in sys.argv else json.loads(DATA.read_text())
    build(data)
