#!/usr/bin/env python3
"""Keep It Local TN - static site generator (Python 3, stdlib only).

Reads data/businesses.json and assets/, writes the whole site to dist/.
Run: python3 build.py
No em dashes are used in any site copy, per the project style rule.
"""
import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "businesses.json"
ASSETS_DIR = ROOT / "assets"
DIST = ROOT / "dist"

SITE_NAME = "Keep It Local TN"
TAGLINE = "Middle Tennessee's local business guide."
# Working domain and claims inbox. Domain chosen 2026-12-15, purchase pending.
DOMAIN = "keepitlocaltn.com"
CLAIMS_EMAIL = "claims@keepitlocaltn.com"

CATEGORIES = [
    "Home Services",
    "Restaurants and Food",
    "Retail and Shops",
    "Health and Medical",
    "Beauty and Personal Care",
    "Auto",
    "Professional Services",
    "Churches and Nonprofits",
    "Community Resources",
]

CITIES = [
    "Lebanon",
    "Mt. Juliet",
    "Watertown",
    "Norene",
    "Statesville",
    "Gladeville",
    "Laguardo",
]


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "listing"


def esc(text):
    return html.escape(str(text or ""), quote=True)


def rel_prefix(depth):
    return "../" * depth


def header(prefix, title, description=""):
    desc = esc(description or TAGLINE)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{desc}">
<link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{prefix}">{esc(SITE_NAME.upper())}</a>
    <nav class="main-nav">
      <a href="{prefix}">Explore</a>
      <a href="{prefix}add-your-business/">Join free</a>
    </nav>
  </div>
</header>
"""


def footer(prefix):
    return f"""
<footer class="site-footer">
  <div class="wrap">
    <p>{SITE_NAME} is a free directory of locally owned businesses across Middle Tennessee.</p>
    <p>Run by <a href="https://daystardigital.co">Daystar Digital</a> in Lebanon, Tennessee. Listings are free, and business owners can <a href="{prefix}claim/">claim their listing</a> to fix details or add a website address at any time.</p>
    <p class="fine">National chains and franchise locations are not listed. If you spot a mistake, claim the listing and we will fix it the same day.</p>
  </div>
</footer>
<script src="{prefix}assets/app.js"></script>
</body>
</html>
"""


def business_card(b, prefix):
    badge = (
        '<span class="badge claimed">Claimed</span>'
        if b.get("claimed")
        else '<span class="badge unclaimed">Unclaimed</span>'
    )
    return f"""<a class="card" href="{prefix}business/{b['slug']}/">
  <h3>{esc(b['name'])} {badge}</h3>
  <p>{esc(b['category'])} - {esc(b['city'])}</p>
  <p>{esc(b['description'])}</p>
</a>"""


def write_page(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def home_page(businesses):
    prefix = rel_prefix(0)
    cat_cards = []
    for cat in CATEGORIES:
        n = sum(1 for b in businesses if b["category"] == cat)
        label = f"{n} listing" + ("s" if n != 1 else "")
        cat_cards.append(
            f'<a class="card" href="category/{slugify(cat)}/"><h3>{esc(cat)}</h3>'
            f'<p class="count">{label}</p></a>'
        )
    city_cards = []
    for city in ["Lebanon", "Mt. Juliet", "Watertown"]:
        n = sum(1 for b in businesses if b["city"] == city)
        label = f"{n} listing" + ("s" if n != 1 else "")
        city_cards.append(
            f'<a class="card" href="city/{slugify(city)}/"><h3>{esc(city)}</h3>'
            f'<p class="count">{label}</p></a>'
        )
    featured = businesses[:6]
    featured_html = "\n".join(business_card(b, prefix) for b in featured)
    return (
        header(prefix, f"{SITE_NAME} - {TAGLINE}")
        + f"""
<section class="hero">
  <div class="wrap">
    <p class="eyebrow">MIDDLE TENNESSEE'S LOCAL BUSINESS GUIDE</p>
    <h1>Find your next favorite local business.</h1>
    <p>Every listing is a real, locally owned Middle Tennessee business, not a national chain. Owners can claim their listing for free.</p>
    <form class="search-box" id="search-form" role="search">
      <input type="search" id="site-search" data-prefix="" placeholder="What are you looking for?" aria-label="Search businesses">
      <input type="text" id="site-town" placeholder="Town" aria-label="Town">
      <button type="submit">Search</button>
    </form>
    <div class="search-results" id="search-results" aria-live="polite"></div>
  </div>
</section>
<main>
  <div class="wrap">
    <h2 class="section-title">Browse by category</h2>
    <div class="grid">
{chr(10).join(cat_cards)}
    </div>
    <h2 class="section-title">Browse by town</h2>
    <div class="grid">
{chr(10).join(city_cards)}
    </div>
    <h2 class="section-title">Latest listings</h2>
    <div class="grid">
{featured_html}
    </div>
    <div class="callout">
      <p><strong>Own a business in Wilson County?</strong> Your listing is free. Claim it to fix your details and add your website address, or add a business we have missed.</p>
      <p><a class="btn secondary" href="claim/">Claim your listing</a> <a class="btn light" href="add-your-business/">Add your business</a></p>
    </div>
  </div>
</main>
"""
        + footer(prefix)
    )


def category_page(cat, businesses):
    prefix = rel_prefix(2)
    in_cat = [b for b in businesses if b["category"] == cat]
    if in_cat:
        listing = '<div class="grid">\n' + "\n".join(
            business_card(b, prefix) for b in in_cat
        ) + "\n</div>"
    else:
        listing = (
            '<div class="empty"><p>Listings for this category are being added now. '
            'If you own a business in this category anywhere in Wilson County, '
            '<a href="' + prefix + 'add-your-business/">add it free</a>.</p></div>'
        )
    return (
        header(prefix, f"{cat} in Wilson County - {SITE_NAME}",
               f"Locally owned {cat.lower()} businesses in Wilson County, Tennessee.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Categories / {esc(cat)}</p>
    <div class="page-head">
      <h1>{esc(cat)}</h1>
      <p>Locally owned {esc(cat.lower())} businesses across Wilson County, Tennessee.</p>
    </div>
{listing}
  </div>
</main>
"""
        + footer(prefix)
    )


def city_page(city, businesses):
    prefix = rel_prefix(2)
    in_city = [b for b in businesses if b["city"] == city]
    if in_city:
        listing = '<div class="grid">\n' + "\n".join(
            business_card(b, prefix) for b in in_city
        ) + "\n</div>"
    else:
        listing = (
            '<div class="empty"><p>Listings for ' + esc(city) + ' are being added now. '
            'If you own a business in ' + esc(city) + ', '
            '<a href="' + prefix + 'add-your-business/">add it free</a>.</p></div>'
        )
    return (
        header(prefix, f"Businesses in {city}, TN - {SITE_NAME}",
               f"Locally owned businesses in {city}, Wilson County, Tennessee.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Towns / {esc(city)}</p>
    <div class="page-head">
      <h1>Businesses in {esc(city)}</h1>
      <p>Locally owned businesses in {esc(city)}, Wilson County, Tennessee.</p>
    </div>
{listing}
  </div>
</main>
"""
        + footer(prefix)
    )


def business_page(b):
    prefix = rel_prefix(2)
    badge = (
        '<span class="badge claimed">Claimed by the owner</span>'
        if b.get("claimed")
        else '<span class="badge unclaimed">Unclaimed listing</span>'
    )
    rows = []
    rows.append(f'<p><span class="label">Category</span> <a href="{prefix}category/{slugify(b["category"])}/">{esc(b["category"])}</a></p>')
    rows.append(f'<p><span class="label">Town</span> <a href="{prefix}city/{slugify(b["city"])}/">{esc(b["city"])}</a></p>')
    if b.get("address"):
        rows.append(f'<p><span class="label">Address</span> {esc(b["address"])}</p>')
    if b.get("phone"):
        tel = re.sub(r"[^0-9+]", "", b["phone"])
        rows.append(f'<p><span class="label">Phone</span> <a href="tel:{tel}">{esc(b["phone"])}</a></p>')
    if b.get("website"):
        rows.append(f'<p><span class="label">Website</span> <a href="{esc(b["website"])}" rel="noopener">{esc(b["website"])}</a></p>')
    if b.get("hours"):
        rows.append(f'<p><span class="label">Hours</span> {esc(b["hours"])}</p>')
    claim_cta = ""
    if not b.get("claimed"):
        claim_cta = f"""
    <div class="callout">
      <p><strong>Is this your business?</strong> This listing was added from public information and has not been claimed yet. Claim it free to fix any detail and add your website address.</p>
      <p><a class="btn secondary" href="{prefix}claim/?business={esc(b['name'])}">Claim this listing</a></p>
    </div>"""
    return (
        header(prefix, f"{b['name']} - {b['city']}, TN - {SITE_NAME}", b["description"])
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / <a href="{prefix}category/{slugify(b['category'])}/">{esc(b['category'])}</a> / {esc(b['name'])}</p>
    <div class="page-head">
      <h1>{esc(b['name'])} {badge}</h1>
      <p>{esc(b['description'])}</p>
    </div>
    <div class="detail-list">
{chr(10).join(rows)}
    </div>
{claim_cta}
  </div>
</main>
"""
        + footer(prefix)
    )


def claim_page():
    prefix = rel_prefix(1)
    return (
        header(prefix, f"Claim Your Listing - {SITE_NAME}",
               "Claim a Keep It Local TN listing to fix details and add a website address.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Claim Your Listing</p>
    <div class="page-head">
      <h1>Claim your listing</h1>
      <p>Free, and it takes about a minute. Claiming lets you fix your details and add your website address so customers land on your site, not just a phone number.</p>
    </div>
    <ol class="steps">
      <li>Fill in the short form below and press Send claim.</li>
      <li>Your email app opens with the claim already written. Just press send there.</li>
      <li>We check it against the listing, mark it claimed, and fix anything you flagged, usually the same day.</li>
    </ol>
    <form class="claim" id="claim-form">
      <label for="claim-business">Business name</label>
      <input id="claim-business" name="business_name" type="text" required>
      <label for="claim-owner">Your name</label>
      <input id="claim-owner" name="owner_name" type="text" required>
      <label for="claim-email">Your email</label>
      <input id="claim-email" name="email" type="email" required>
      <label for="claim-phone">Business phone</label>
      <input id="claim-phone" name="phone" type="tel" required>
      <label for="claim-corrections">Corrections, or your website address</label>
      <textarea id="claim-corrections" name="corrections" placeholder="Example: our website is yoursite.com, and Saturday hours are 9 to 2."></textarea>
      <button class="btn" type="submit">Send claim</button>
    </form>
    <p class="form-note" id="claim-sent-note" hidden>Your email app should have opened with the claim addressed to {CLAIMS_EMAIL}. If it did not, email that address directly with your business name and corrections.</p>
    <p class="form-note">Why email? This directory has no account system and collects nothing in the background. The form simply writes the email for you. If you would rather skip the form, email <a href="mailto:{CLAIMS_EMAIL}">{CLAIMS_EMAIL}</a> with your business name.</p>
  </div>
</main>
"""
        + footer(prefix)
    )


def claim_thanks_page():
    prefix = rel_prefix(2)
    return (
        header(prefix, f"Claim Received - {SITE_NAME}")
        + f"""
<main>
  <div class="wrap">
    <div class="page-head">
      <h1>Thanks, your claim is on its way.</h1>
      <p>We will check it against the listing, mark it claimed, and fix anything you flagged, usually the same day.</p>
    </div>
    <p><a class="btn secondary" href="{prefix}">Back to the directory</a></p>
  </div>
</main>
"""
        + footer(prefix)
    )


def add_page():
    prefix = rel_prefix(1)
    return (
        header(prefix, f"Add Your Business - {SITE_NAME}",
               "Add a locally owned Wilson County business to the directory, free.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Add Your Business</p>
    <div class="page-head">
      <h1>Add your business</h1>
      <p>Listings are free for locally owned businesses in Wilson County, Tennessee. National chains and franchise locations are not listed.</p>
    </div>
    <ol class="steps">
      <li>Use the claim form and put your business name, phone, town, and category in the corrections box.</li>
      <li>Add your website address if you have one, and your hours if you want them shown.</li>
      <li>We review it, add the listing, and mark it claimed by you from day one.</li>
    </ol>
    <p><a class="btn" href="{prefix}claim/">Go to the form</a></p>
    <p class="form-note">Prefer plain email? Send the same details to <a href="mailto:{CLAIMS_EMAIL}">{CLAIMS_EMAIL}</a>.</p>
  </div>
</main>
"""
        + footer(prefix)
    )


def main():
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    businesses = data["businesses"]

    # Unique slugs per business.
    seen = {}
    for b in businesses:
        base = slugify(b["name"])
        slug = base
        n = 2
        while slug in seen:
            slug = f"{base}-{n}"
            n += 1
        seen[slug] = True
        b["slug"] = slug

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    # Static assets.
    shutil.copytree(ASSETS_DIR, DIST / "assets")

    # Home.
    write_page(DIST / "index.html", home_page(businesses))

    # Category pages: every launch category, plus any category in the data.
    cats = list(CATEGORIES)
    for b in businesses:
        if b["category"] not in cats:
            cats.append(b["category"])
    for cat in cats:
        write_page(DIST / "category" / slugify(cat) / "index.html",
                   category_page(cat, businesses))

    # City pages: every launch city, plus any city in the data.
    cities = list(CITIES)
    for b in businesses:
        if b["city"] not in cities:
            cities.append(b["city"])
    for city in cities:
        write_page(DIST / "city" / slugify(city) / "index.html",
                   city_page(city, businesses))

    # Business pages.
    for b in businesses:
        write_page(DIST / "business" / b["slug"] / "index.html", business_page(b))

    # Claim and add pages.
    write_page(DIST / "claim" / "index.html", claim_page())
    write_page(DIST / "claim" / "thanks" / "index.html", claim_thanks_page())
    write_page(DIST / "add-your-business" / "index.html", add_page())

    # Client side search index.
    index = [
        {
            "name": b["name"],
            "category": b["category"],
            "city": b["city"],
            "description": b["description"],
            "slug": b["slug"],
        }
        for b in businesses
    ]
    (DIST / "search-index.json").write_text(
        json.dumps(index, indent=2), encoding="utf-8"
    )

    # robots and sitemap on the site domain.
    (DIST / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: https://{DOMAIN}/sitemap.xml\n",
        encoding="utf-8",
    )
    urls = ["/", "/claim/", "/add-your-business/"]
    urls += [f"/category/{slugify(c)}/" for c in cats]
    urls += [f"/city/{slugify(c)}/" for c in cities]
    urls += [f"/business/{b['slug']}/" for b in businesses]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"<url><loc>https://{DOMAIN}{u}</loc></url>" for u in urls]
    sitemap.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")

    print(f"Built {len(urls)} pages for {len(businesses)} businesses into dist/")


if __name__ == "__main__":
    main()
