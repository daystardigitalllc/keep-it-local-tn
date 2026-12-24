#!/usr/bin/env python3
"""Keep It Local TN - static site generator (Python 3, stdlib only).

Reads data/businesses.json and assets/, writes the whole site to dist/.
Run: python3 build.py
No em dashes are used in any site copy, per the project style rule.
"""
import html
import json
from urllib.parse import quote_plus
import os
import re
import shutil
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "businesses.json"
COUNTIES_FILE = ROOT / "data" / "tn_counties.json"
ASSETS_DIR = ROOT / "assets"
DIST = ROOT / "dist"
# Public origin of the admin sign-in Worker (cms-auth/). CMS_AUTH_URL overrides it.
CMS_AUTH_DEFAULT = "https://kilt-cms-auth.daystardigitalllc.workers.dev"

SITE_NAME = "Keep It Local TN"
TAGLINE = "Tennessee's local business directory."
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

# Full category and city lists (launch lists plus anything found in the
# data). Filled in by main() before any page is written; the footer uses
# them for its Explore and Towns link columns.
BUSINESS_COUNT = 0
PAGE_CATS = list(CATEGORIES)
PAGE_CITIES = list(CITIES)
# Listing count per city, filled in by main(); the footer shows only
# the biggest towns so it stays the same height as towns are added.
CITY_COUNTS = {}

# County map rollout. Boundary paths live in data/tn_counties.json
# (US Census Bureau TIGER/Line boundaries via us-atlas counties-10m;
# public domain. Simplified and projected by a one-off converter, the
# build only reads the JSON.) Any county with at least one business in
# the data is live: it gets a county page and a working state-map link.
# The coming-soon counties render muted until their first listing
# lands, then they turn live automatically. Both lists are filled in
# by main() before any page is written.
LIVE_COUNTIES = []
COMING_SOON_COUNTIES = ["Sumner", "Rutherford", "Davidson"]
MAIN_TOWNS = ["Lebanon", "Mt. Juliet", "Watertown"]

# City name -> county name, filled in by main() from the data (launch
# towns default to Wilson). Used for city page copy.
CITY_COUNTY = {}

# Towns seeded per county beyond what the data shows. Wilson keeps its
# full launch town list so its county page is unchanged; other counties
# list only the towns their listings are in.
COUNTY_TOWN_SEED = {"Wilson": list(CITIES)}

COORDS_FILE = ROOT / "data" / "city_coords.json"
_COORDS_CACHE = None


def city_coords():
    """{city: (lat, lng)} from data/city_coords.json, keyed by city
    name. Seeded with the Wilson towns (geocoded 2026-12-15, verified
    inside the county boundary); add an entry when a new town needs a
    county page pin. Towns without an entry get tiles but no pin;
    coordinates are never guessed."""
    global _COORDS_CACHE
    if _COORDS_CACHE is None:
        try:
            raw = json.loads(COORDS_FILE.read_text(encoding="utf-8"))
            _COORDS_CACHE = {
                k: (v["lat"], v["lng"])
                for k, v in raw.items()
                if not k.startswith("_")
            }
        except (OSError, ValueError):
            _COORDS_CACHE = {}
    return _COORDS_CACHE


def soon_county_names():
    """Coming-soon counties that have no listings yet."""
    return [c for c in COMING_SOON_COUNTIES if c not in LIVE_COUNTIES]


def county_towns(county, businesses):
    """Towns to show for a county: the seeded launch towns (Wilson),
    then every city the county's listings are in, in data order."""
    towns = list(COUNTY_TOWN_SEED.get(county, []))
    for b in businesses:
        if (b.get("county") or "Wilson") == county and b["city"] not in towns:
            towns.append(b["city"])
    return towns


def join_names(names):
    """"A", "A and B", or "A, B and C" (no Oxford comma)."""
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + " and " + names[-1]

_MAP_CACHE = None


def map_data():
    """(meta, {county_name: {path, bbox}}) from data/tn_counties.json."""
    global _MAP_CACHE
    if _MAP_CACHE is None:
        raw = json.loads(COUNTIES_FILE.read_text(encoding="utf-8"))
        meta = raw.get("_meta", {})
        counties = {k: v for k, v in raw.items() if not k.startswith("_")}
        _MAP_CACHE = (meta, counties)
    return _MAP_CACHE


def project(lat, lng):
    """Project lat/lng into state-map SVG coordinates (same transform
    the boundary converter used, parameters stored in the JSON meta)."""
    meta, _ = map_data()
    p = meta["proj"]
    return ((lng - p["lng_min"]) * p["kx"] * p["scale"],
            (p["lat_max"] - lat) * p["scale"])


# Specific trade categories offered as suggestions on the add form.
# Filled in by main() from the data; Web Design is excluded on purpose
# (directory rule, 2026-12-15: no other web designers are listed).
FORM_CATS = []

# Panel tones for the photo-free card visual area, keyed by category.
# Tennessee tristar family: deep navy, steel blue, muted red, slate, warm
# gray. Pairs are (panel background, initials ink); initials are always
# white letters on the colored panel.
CAT_COLORS = {
    "HVAC": ("#3d5a80", "#ffffff"),
    "Plumbing": ("#002d62", "#ffffff"),
    "Electrical": ("#54687f", "#ffffff"),
    "Roofing": ("#a6192e", "#ffffff"),
    "Landscaping and Lawn Care": ("#51606f", "#ffffff"),
    "Cleaning Services": ("#6e7f96", "#ffffff"),
    "Handyman": ("#6b6259", "#ffffff"),
    "Pest Control": ("#59636e", "#ffffff"),
    "Painting": ("#8a5560", "#ffffff"),
    "Pressure Washing": ("#2f4d76", "#ffffff"),
    "Concrete": ("#5f6368", "#ffffff"),
    "Tree Service": ("#4a5560", "#ffffff"),
    "Fencing": ("#71624f", "#ffffff"),
    "Garage Doors": ("#63454e", "#ffffff"),
}
DEFAULT_PANEL = ("#33475b", "#ffffff")

# Simple stroke icons (24x24) for the browse tiles.
ICON_PATHS = {
    "home": '<path d="M3 9.5 12 3l9 6.5V20a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22v-8h6v8"/>',
    "coffee": '<path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4z"/><path d="M6 1v3M10 1v3M14 1v3"/>',
    "bag": '<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>',
    "medical": '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M12 8v8M8 12h8"/>',
    "scissors": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.12 15.88"/><path d="M14.47 14.48 20 20"/><path d="M8.12 8.12 12 12"/>',
    "tool": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "heart": '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "pin": '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.35-4.35"/>',
    "tag": '<path d="M12.6 2.6 21.4 11.4a2 2 0 0 1 0 2.8l-7.2 7.2a2 2 0 0 1-2.8 0L2.6 12.6A2 2 0 0 1 2 11.2V4a2 2 0 0 1 2-2h7.2a2 2 0 0 1 1.4.6z"/><circle cx="7.5" cy="7.5" r="1.4"/>',
}
CATEGORY_ICONS = {
    "Home Services": "home",
    "Restaurants and Food": "coffee",
    "Retail and Shops": "bag",
    "Health and Medical": "medical",
    "Beauty and Personal Care": "scissors",
    "Auto": "tool",
    "Professional Services": "briefcase",
    "Churches and Nonprofits": "heart",
    "Community Resources": "users",
}


def icon(name):
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        + ICON_PATHS.get(name, ICON_PATHS["pin"])
        + "</svg>"
    )


def panel_colors(category):
    return CAT_COLORS.get(category, DEFAULT_PANEL)


def initials(name):
    words = [w for w in re.split(r"[^A-Za-z0-9]+", str(name or "")) if w]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[1][0]).upper()


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "listing"


def esc(text):
    return html.escape(str(text or ""), quote=True)


def rel_prefix(depth):
    return "../" * depth


def header(prefix, title, description="", *, path="/", image=None):
    desc = esc(description or TAGLINE)
    img = f"https://{DOMAIN}/{image or 'assets/og-image-v2.png'}"
    kind, wide, high = ("image/jpeg", 1080, 1080) if image else ("image/png", 1200, 630)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="https://{DOMAIN}{esc(path)}">
<meta property="og:image" content="{img}">
<meta property="og:image:type" content="{kind}">
<meta property="og:image:width" content="{wide}">
<meta property="og:image:height" content="{high}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{img}">
<link rel="icon" type="image/png" sizes="512x512" href="{prefix}assets/kilt-icon-512.png">
<link rel="icon" type="image/png" sizes="32x32" href="{prefix}assets/favicon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="{prefix}assets/apple-touch-icon.png">
<link rel="stylesheet" href="{prefix}assets/style.css?v=nav-cta-1">
</head>
<body>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{prefix}"><img class="brand-logo-img" src="{prefix}assets/logo.png" alt="{esc(SITE_NAME)}"></a>
    <nav class="main-nav" aria-label="Main navigation">
      <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="nav-links" hidden>Menu</button>
      <div class="nav-links" id="nav-links">
        <a href="{prefix}find-a-business/"{(' aria-current="page"' if path == "/find-a-business/" else "")}>Find a Business</a>
        <a href="{prefix}categories/">Browse by Category</a>
        <details class="nav-menu">
          <summary>Browse by Location</summary>
          <div class="nav-panel">
            <a href="{prefix}towns/">Cities and towns</a>
            <a href="{prefix}#search-by-county">County map</a>
          </div>
        </details>
        <details class="nav-menu">
          <summary>For Business Owners</summary>
          <div class="nav-panel">
            <a href="{prefix}add-your-business/">Add your business</a>
            <a href="{prefix}claim/">Claim your listing</a>
          </div>
        </details>
      </div>
      <a class="nav-cta" href="{prefix}get-spotlighted/"{(' aria-current="page"' if path == "/get-spotlighted/" else "")}>Get Featured Free</a>
    </nav>
  </div>
</header>
"""


def footer(prefix):
    explore = "\n".join(
        f'          <li><a href="{prefix}category/{slugify(c)}/">{esc(c)}</a></li>'
        for c in PAGE_CATS[:5]
    )
    top_towns = sorted(
        PAGE_CITIES, key=lambda c: (-CITY_COUNTS.get(c, 0), c)
    )[:8]
    towns = "\n".join(
        f'          <li><a href="{prefix}city/{slugify(c)}/">{esc(c)}</a></li>'
        for c in top_towns
    )
    towns += (
        f'\n          <li><a href="{prefix}towns/">See all towns</a></li>'
    )
    return f"""
<footer class="site-footer">
  <div class="wrap">
    <div class="footer-main">
      <div class="footer-intro">
        <a class="footer-brand" href="{prefix}"><img class="footer-logo" src="{prefix}assets/logo.png" alt="{esc(SITE_NAME)}"></a>
        <p class="footer-tag">Tennessee's local business guide. Every listing is a locally owned business, and owners can claim and correct their listing free. The one thing we do not list is web design and marketing agencies, because that is Daystar Digital's own business.</p>
      </div>
      <nav class="footer-col" aria-label="Explore categories">
        <h3>Explore</h3>
        <ul>
{explore}
          <li><a href="{prefix}find-a-business/">Find a Business</a></li>
          <li><a href="{prefix}#search-by-county">Browse by county</a></li>
        </ul>
      </nav>
      <nav class="footer-col" aria-label="Browse towns">
        <h3>Towns</h3>
        <ul>
{towns}
        </ul>
      </nav>
      <nav class="footer-col" aria-label="For businesses">
        <h3>For Businesses</h3>
        <ul>
          <li><a href="{prefix}claim/">Claim your listing</a></li>
          <li><a href="{prefix}add-your-business/">Add your business</a></li>
          <li><a href="{prefix}get-spotlighted/">Get spotlighted</a></li>
        </ul>
      </nav>
    </div>
    <div class="footer-bottom">
      <span>&copy; 2026 {SITE_NAME}</span>
      <span>Run by <a href="https://daystardigital.co">Daystar Digital</a> in Lebanon, Tennessee</span>
    </div>
  </div>
</footer>
<script src="{prefix}assets/app.js?v=spotlight-1"></script>
</body>
</html>
"""


def badge_html(b):
    if b.get("claimed"):
        return '<span class="badge claimed"><span class="dot"></span>Owner verified</span>'
    return '<span class="badge unclaimed"><span class="dot"></span>Unclaimed</span>'


def business_card(b, prefix):
    bg, ink = panel_colors(b["category"])
    if b.get("phone"):
        tel = re.sub(r"[^0-9+]", "", b["phone"])
        phone = f'<a class="biz-phone" href="tel:{tel}">{esc(b["phone"])}</a>'
    else:
        phone = '<span class="biz-phone"></span>'
    if b.get("photo"):
        visual = (
            f'<div class="biz-visual biz-photo"><img src="{prefix}{esc(b["photo"])}" '
            f'alt="{esc(b["name"])}" loading="lazy"></div>'
        )
    elif b.get("logo"):
        visual = (
            f'<div class="biz-visual biz-logo"><img class="biz-logo-img" src="{prefix}{esc(b["logo"])}" '
            f'alt="{esc(b["name"])} logo" loading="lazy"></div>'
        )
    else:
        visual = (
            f'<div class="biz-visual" style="--panel:{bg};--panel-ink:{ink}">'
            f'<span class="biz-initials">{esc(initials(b["name"]))}</span></div>'
        )
    return f"""<article class="biz-card">
  {visual}
  <div class="biz-body">
    <h3>{esc(b['name'])}</h3>
    <p class="biz-meta">{esc(b['category'])} · {esc(b['city'])}</p>
    {badge_html(b)}
  </div>
  <div class="biz-foot">
    {phone}
    <a class="biz-view" href="{prefix}business/{b['slug']}/">View</a>
  </div>
</article>"""


def write_page(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _label_size(name, bbox_w, sizes):
    """First font size whose estimated label width fits the county's
    bounding box, or None when even the smallest size would spill
    into neighbouring counties. Counties without an inline label are
    still named by the map readout line under the map."""
    for size, cls in sizes:
        if len(name) * size * 0.58 <= bbox_w:
            return cls
    return None


def state_map_svg(counts=None):
    """Inline SVG of all 95 Tennessee counties for the homepage.
    Live counties link to their county page, coming-soon counties are
    muted with a tooltip, the rest are quiet background. A county
    only gets an inline name label when the name fits inside its own
    borders; every county carries data-name so the readout line under
    the map can name it on hover or tap."""
    counts = counts or {}
    meta, counties = map_data()
    soon = soon_county_names()
    parts = [
        f'<svg class="tn-map" viewBox="{meta["viewBox"]}" role="img" '
        'aria-label="Map of Tennessee counties">'
    ]
    live_parts = []
    for name in sorted(counties):
        d = counties[name]["path"]
        if name in LIVE_COUNTIES:
            b = counties[name]["bbox"]
            cx = (b[0] + b[2]) / 2
            cy = (b[1] + b[3]) / 2
            cls = _label_size(name, b[2] - b[0],
                              [(13, ""), (11, " small"), (9.5, " tiny")])
            label = ""
            if cls is not None:
                label = (
                    f'<text class="map-label live{cls}" x="{cx:.1f}" '
                    f'y="{cy:.1f}">{esc(name)}</text>'
                )
            live_parts.append(
                f'<a href="county/{slugify(name)}/" class="county-link" '
                f'data-name="{esc(name)}" data-count="{counts.get(name, 0)}">'
                f'<g class="cty-live">'
                f'<path class="county county-live" d="{d}">'
                f"<title>{esc(name)} County: live now, browse listings</title>"
                "</path>"
                f"{label}"
                "</g></a>"
            )
        elif name in soon:
            parts.append(
                f'<path class="county county-soon" d="{d}" '
                f'data-name="{esc(name)}" data-soon="1">'
                f"<title>{esc(name)} County - coming soon</title></path>"
            )
        else:
            parts.append(
                f'<path class="county" d="{d}" data-name="{esc(name)}">'
                f"<title>{esc(name)} County</title></path>"
            )
    # Live counties (path + label grouped) paint last so the label is
    # never covered by a neighbouring county.
    parts.extend(live_parts)
    for name in soon:
        b = counties[name]["bbox"]
        cx = (b[0] + b[2]) / 2
        cy = (b[1] + b[3]) / 2
        if _label_size(name, b[2] - b[0], [(10.5, "")]) is not None:
            parts.append(
                f'<text class="map-label soon" x="{cx:.1f}" y="{cy:.1f}">'
                f"{esc(name)}</text>"
            )
    parts.append("</svg>")
    return "".join(parts)


def town_tiles(towns, businesses, prefix):
    """Tile links for the given towns, with listing counts counted
    within the given businesses (already filtered to one county)."""
    tiles = []
    for city in towns:
        n = sum(1 for b in businesses if b["city"] == city)
        label = (f"{n} listing" + ("s" if n != 1 else "")) if n else "Coming soon"
        tiles.append(
            f'<a class="tile" href="{prefix}city/{slugify(city)}/">'
            f'<span class="tile-icon">{icon("pin")}</span>'
            f'<span class="tile-text"><span class="tile-name">{esc(city)}</span>'
            f'<span class="count">{label}</span></span></a>'
        )
    return tiles


def county_page(county, businesses):
    prefix = rel_prefix(2)
    _, counties = map_data()
    info = counties[county]
    x0, y0, x1, y1 = info["bbox"]
    pad_x = (x1 - x0) * 0.18
    pad_y = (y1 - y0) * 0.18
    viewbox = (f"{x0 - pad_x:.1f} {y0 - pad_y:.1f} "
               f"{(x1 - x0) + 2 * pad_x:.1f} {(y1 - y0) + 2 * pad_y:.1f}")
    mid_x = (x0 + x1) / 2
    in_county = [b for b in businesses
                 if (b.get("county") or "Wilson") == county]
    towns = county_towns(county, businesses)
    coords = city_coords()
    pins = []
    pin_no = 0
    for city in towns:
        if city not in coords:
            continue
        n = sum(1 for b in in_county if b["city"] == city)
        if n == 0 and city not in MAIN_TOWNS:
            continue
        pin_no += 1
        lat, lng = coords[city]
        x, y = project(lat, lng)
        label = (f"{n} listing" + ("s" if n != 1 else "")) if n else "Coming soon"
        if x > mid_x + (x1 - x0) * 0.18:
            anchor, tx = "end", x - 1.2
        else:
            anchor, tx = "start", x + 1.2
        pins.append(
            f'<a href="{prefix}city/{slugify(city)}/" class="pin-link">'
            f'<g class="pin">'
            f'<circle class="pin-dot" cx="{x:.1f}" cy="{y:.1f}" r="0.62"/>'
            f'<text class="pin-num" text-anchor="middle" x="{x:.1f}" '
            f'y="{y + 0.32:.1f}">{pin_no}</text>'
            f'<text class="pin-name" text-anchor="{anchor}" x="{tx:.1f}" '
            f'y="{y + 0.1:.1f}">{esc(city)}</text>'
            f'<text class="pin-count" text-anchor="{anchor}" x="{tx:.1f}" '
            f'y="{y + 1.5:.1f}">{label}</text>'
            "</g></a>"
        )
    total = len(in_county)
    tiles_html = "\n".join(town_tiles(towns, in_county, prefix))
    return (
        header(prefix, f"{county} County, TN - {SITE_NAME}",
               f"Locally owned businesses in {county} County, Tennessee, by town.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Counties / {esc(county)} County</p>
    <div class="page-head">
      <h1>{esc(county)} County</h1>
      <p>{total} locally owned businesses listed so far, all in {esc(county)} County. Pick a town on the map to browse its listings.</p>
    </div>
    <div class="county-map-card">
      <svg class="county-map" viewBox="{viewbox}" role="img" aria-label="Map of {esc(county)} County with town pins">
        <path class="county-outline" d="{info['path']}"/>
{chr(10).join(pins)}
      </svg>
    </div>
    <h2 class="section-title">Towns in {esc(county)} County</h2>
    <div class="grid tiles">
{tiles_html}
    </div>
    <div class="callout">
      <p><strong>Own a business in {esc(county)} County?</strong> Your listing is free. Claim it to fix your details and add your website address, or add a business we have missed.</p>
      <p><a class="btn secondary" href="{prefix}claim/">Claim your listing</a> <a class="btn light" href="{prefix}add-your-business/">Add your business</a></p>
    </div>
  </div>
</main>
"""
        + footer(prefix)
    )


def verified_first(items):
    """Owner-verified listings first; otherwise keep the order given."""
    return sorted(items, key=lambda b: not b.get("claimed"))


def nearby_index(businesses):
    """dist/nearby.json: what the homepage needs to swap its first row
    for listings near the visitor (see assets/app.js)."""
    coords = city_coords()
    items = [{
        "city": b["city"],
        "county": b.get("county") or "Wilson",
        "claimed": bool(b.get("claimed")),
        "service": b["category"] in CAT_COLORS,
        "html": business_card(b, ""),
    } for b in businesses]
    used = {b["city"] for b in businesses}
    return {
        "cities": {c: list(ll) for c, ll in coords.items() if c in used},
        "businesses": items,
    }


def search_suggestions(businesses):
    terms = {b[field] for b in businesses for field in ("name", "category")}
    return "".join(f'<option value="{esc(term)}"></option>' for term in sorted(terms, key=str.casefold))


def home_page(businesses):
    prefix = rel_prefix(0)
    cat_cards = []
    present = Counter(b["category"] for b in businesses)
    for cat, n in sorted(present.items(), key=lambda kv: (-kv[1], kv[0])):
        label = f"{n} listing" + ("s" if n != 1 else "")
        cat_cards.append(
            f'<a class="tile" href="category/{slugify(cat)}/">'
            f'<span class="tile-icon">{icon(CATEGORY_ICONS.get(cat, "pin"))}</span>'
            f'<span class="tile-text"><span class="tile-name">{esc(cat)}</span>'
            f'<span class="count">{label}</span></span></a>'
        )
    # County section copy is generated from the data: whichever
    # counties have listings are live, the rest of the rollout is
    # coming soon.
    if len(LIVE_COUNTIES) == 1:
        live_sentence = (
            f"{esc(LIVE_COUNTIES[0])} County is live now. Click it to "
            "open the county map and pick a town."
        )
    else:
        live_sentence = (
            f"{esc(join_names(LIVE_COUNTIES))} Counties are live now. "
            "Click a live county to open its county map and pick a "
            "town."
        )
    county_counts = Counter((b.get("county") or "Wilson") for b in businesses)
    county_map = state_map_svg(county_counts)
    showcase = verified_first(
        [b for b in businesses if b["city"] == "Lebanon" and b["category"] in CAT_COLORS]
    )[:12]
    showcase_html = "\n".join(business_card(b, prefix) for b in showcase)
    short_labels = {"Landscaping and Lawn Care": "Lawn Care", "Cleaning Services": "Cleaning"}
    top_cats = [c for c, _ in Counter(b["category"] for b in businesses).most_common(6)]
    chips_html = "\n        ".join(
        f'<a class="pop-chip" href="find-a-business/?{esc(urlencode({"category": c}))}">{esc(short_labels.get(c, c))}</a>'
        for c in top_cats
    )
    search_icon = icon("search")
    pin_icon = icon("pin")
    home_icon = icon("home")
    users_icon = icon("users")
    tag_icon = icon("tag")
    featured = verified_first(businesses)[:6]
    featured_html = "\n".join(business_card(b, prefix) for b in featured)
    return (
        header(prefix, f"{SITE_NAME} - {TAGLINE}")
        + f"""
<section class="hero">
  <video class="hero-video" autoplay muted loop playsinline preload="metadata" poster="assets/hero-poster.jpg" aria-hidden="true">
    <source src="assets/hero.mp4" type="video/mp4">
  </video>
  <div class="hero-shade"></div>
  <div class="wrap hero-inner">
    <img class="hero-logo" src="assets/kilt-badge.png" alt="Keep It Local TN">
    <h1>Find your next favorite local business.</h1>
    <p>Tennessee’s directory of locally owned businesses, not national chains. Owners can <a href="{prefix}claim/">claim their listing for free</a>.</p>
    <form class="search-card" action="find-a-business/" method="get" role="search">
      <div class="field field-service">
        <span class="field-icon">{search_icon}</span>
        <input type="search" name="q" list="home-search-suggestions" placeholder="What service do you need?" aria-label="Service or business" autocomplete="off">
      </div>
      <div class="field field-city">
        <span class="field-icon">{pin_icon}</span>
        <input type="text" name="place" placeholder="City or ZIP" aria-label="City or ZIP code">
      </div>
      <button class="find-btn" type="submit">Find local</button>
    </form>
    <datalist id="home-search-suggestions">{search_suggestions(businesses)}</datalist>
    <div class="popular">
      <span class="pop-label">Popular:</span>
        {chips_html}
    </div>
  </div>
</section>
<section class="trust-strip">
  <div class="wrap trust-inner">
    <span class="trust-item">{home_icon} {BUSINESS_COUNT:,} businesses listed</span>
    <span class="trust-item">{users_icon} Rooted in Tennessee communities</span>
    <span class="trust-item">{tag_icon} Free listings for business owners</span>
  </div>
</section>
<main class="home">
  <section class="section">
    <div class="wrap">
      <h2 class="section-title" id="near-title">Lebanon home services</h2>
      <div class="scroller" id="near-list">
{showcase_html}
      </div>
    </div>
  </section>
  <section class="section white">
    <div class="wrap">
      <h2 class="section-title">Browse by category</h2>
      <div class="scroller cat-scroller">
{chr(10).join(cat_cards)}
      </div>
      <p class="cat-all"><a href="categories/">See all {len(cat_cards)} categories A-Z</a></p>
    </div>
  </section>
  <section class="section county-search" id="search-by-county">
    <div class="wrap">
      <h2 class="section-title">Search by county</h2>
      {county_map}
      <p class="map-readout" id="map-readout">White counties are live now. Hover or tap any county to see its name.</p>
      <script>
      (function () {{
        var readout = document.getElementById('map-readout');
        if (!readout) return;
        var home = readout.textContent;
        function describe(el) {{
          var name = el.getAttribute('data-name');
          if (!name) return home;
          if (el.classList.contains('county-link')) {{
            var n = parseInt(el.getAttribute('data-count') || '0', 10);
            return '<strong>' + name + ' County</strong> &middot; ' + n +
              ' listing' + (n === 1 ? '' : 's') + ' &middot; Click to browse its towns';
          }}
          if (el.getAttribute('data-soon')) {{
            return '<strong>' + name + ' County</strong> &middot; Coming soon';
          }}
          return '<strong>' + name + ' County</strong> &middot; Not live yet';
        }}
        document.querySelectorAll('.tn-map [data-name]').forEach(function (el) {{
          el.addEventListener('mouseenter', function () {{ readout.innerHTML = describe(el); }});
          el.addEventListener('mouseleave', function () {{ readout.textContent = home; }});
          el.addEventListener('focus', function () {{ readout.innerHTML = describe(el); }});
          el.addEventListener('blur', function () {{ readout.textContent = home; }});
        }});
      }})();
      </script>
    </div>
  </section>
  <section class="section white">
    <div class="wrap">
      <h2 class="section-title">Latest listings</h2>
      <div class="grid cards">
{featured_html}
      </div>
      <div class="callout">
        <p><strong>Own a business in Wilson County?</strong> Your listing is free. Claim it to fix your details and add your website address, or add a business we have missed.</p>
        <p><a class="btn secondary" href="claim/">Claim your listing</a> <a class="btn light" href="add-your-business/">Add your business</a></p>
      </div>
    </div>
  </section>
</main>
"""
        + footer(prefix)
    )


def find_business_page(businesses):
    prefix = rel_prefix(1)
    options = {
        field: "".join(f'<option value="{esc(value)}">{esc(value)}</option>'
                       for value in sorted(values, key=str.casefold))
        for field, values in {
            "category": {b["category"] for b in businesses},
            "city": {b["city"] for b in businesses},
            "county": {b.get("county") or "Wilson" for b in businesses},
        }.items()
    }
    return (
        header(prefix, f"Find a Business - {SITE_NAME}",
               "Search locally owned Tennessee businesses by service, city, county or ZIP code.",
               path="/find-a-business/")
        + f"""
<main class="wrap directory-page">
  <div class="page-head directory-heading">
    <h1>Find a Business</h1>
    <p>Search locally owned Tennessee businesses by name or service.</p>
  </div>
  <form class="directory-form" id="directory-form" role="search" method="get">
    <div class="directory-query">
      <label>Business or service
        <input type="search" name="q" list="directory-suggestions" placeholder="Plumber, HVAC, coffee…" autocomplete="off">
      </label>
      <button class="directory-submit" type="submit">Search</button>
    </div>
    <datalist id="directory-suggestions">{search_suggestions(businesses)}</datalist>
    <datalist id="directory-cities">{options["city"]}</datalist>
    <div class="directory-filters">
      <label>Category <select name="category"><option value="">All categories</option>{options["category"]}</select></label>
      <label>City <input type="text" name="city" list="directory-cities" placeholder="Any city" autocomplete="off"></label>
      <label>County <select name="county"><option value="">All counties</option>{options["county"]}</select></label>
      <label>ZIP code <input type="text" name="zip" inputmode="numeric" maxlength="5" pattern="[0-9]{{5}}" placeholder="Any ZIP"></label>
    </div>
    <div class="directory-location" hidden>
      <button type="button" class="directory-secondary" id="use-location">Use my location</button>
      <button type="button" class="directory-secondary" id="clear-location" hidden>Turn off nearby sorting</button>
      <a class="directory-clear" href="./" id="clear-filters">Clear filters</a>
      <p id="directory-location-status" role="status"></p>
    </div>
  </form>
  <noscript><p>Search needs JavaScript. Browse <a href="{prefix}categories/">categories</a>,
    <a href="{prefix}towns/">cities</a>, or the <a href="{prefix}#search-by-county">county map</a>.</p></noscript>
  <section class="directory-results" aria-labelledby="directory-results-title">
    <h2 id="directory-results-title">Businesses</h2>
    <p id="directory-results-status" role="status"></p>
    <ul class="directory-results-list" id="directory-results"></ul>
    <button type="button" class="directory-secondary" id="more-results" hidden>Show more businesses</button>
  </section>
</main>
<script src="{prefix}assets/directory-search.js?v=1" defer></script>
"""
        + footer(prefix)
    )


def category_page(cat, businesses):
    prefix = rel_prefix(2)
    in_cat = verified_first(b for b in businesses if b["category"] == cat)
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


def categories_page(businesses):
    prefix = rel_prefix(1)
    present = Counter(b["category"] for b in businesses)
    rows = "\n".join(
        f'      <li><a href="{prefix}category/{slugify(cat)}/">'
        f'<span>{esc(cat)}</span>'
        f'<span class="count">{n} listing{"s" if n != 1 else ""}</span></a></li>'
        for cat, n in sorted(present.items())
    )
    return (
        header(prefix, f"All categories - {SITE_NAME}",
               "Every category of locally owned business listed on Keep It Local TN, A to Z.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Categories</p>
    <div class="page-head">
      <h1>All categories</h1>
      <p>Every kind of locally owned business in the directory, A to Z.</p>
    </div>
    <ul class="cat-index">
{rows}
    </ul>
  </div>
</main>
"""
        + footer(prefix)
    )


def towns_page(businesses):
    prefix = rel_prefix(1)
    present = Counter(b["city"] for b in businesses)

    def label(city):
        n = present.get(city, 0)
        if n:
            return f'{n} listing{"s" if n != 1 else ""} · {esc(CITY_COUNTY.get(city, "Wilson"))} County'
        return f'Listings coming soon · {esc(CITY_COUNTY.get(city, "Wilson"))} County'

    rows = "\n".join(
        f'      <li><a href="{prefix}city/{slugify(city)}/">'
        f'<span>{esc(city)}</span>'
        f'<span class="count">{label(city)}</span></a></li>'
        for city in sorted(PAGE_CITIES)
    )
    return (
        header(prefix, f"All towns - {SITE_NAME}",
               "Every town with locally owned businesses listed on Keep It Local TN, A to Z.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Towns</p>
    <div class="page-head">
      <h1>All towns</h1>
      <p>Every town in the directory, A to Z. We are adding new towns county by county across Tennessee.</p>
    </div>
    <ul class="cat-index">
{rows}
    </ul>
  </div>
</main>
"""
        + footer(prefix)
    )


def city_page(city, businesses):
    prefix = rel_prefix(2)
    in_city = verified_first(b for b in businesses if b["city"] == city)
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
    county = CITY_COUNTY.get(city, "Wilson")
    return (
        header(prefix, f"Businesses in {city}, TN - {SITE_NAME}",
               f"Locally owned businesses in {city}, {county} County, Tennessee.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Towns / {esc(city)}</p>
    <div class="page-head">
      <h1>Businesses in {esc(city)}</h1>
      <p>Locally owned businesses in {esc(city)}, {esc(county)} County, Tennessee.</p>
    </div>
{listing}
  </div>
</main>
"""
        + footer(prefix)
    )


def business_page(b):
    prefix = rel_prefix(2)
    badge = badge_html(b)
    bg, ink = panel_colors(b["category"])
    if b.get("photo"):
        panel = (
            f'<div class="biz-hero biz-photo"><img src="{prefix}{esc(b["photo"])}" '
            f'alt="{esc(b["name"])}"></div>'
        )
    elif b.get("logo"):
        panel = (
            f'<div class="biz-hero biz-logo"><img class="biz-logo-img" src="{prefix}{esc(b["logo"])}" '
            f'alt="{esc(b["name"])} logo"></div>'
        )
    else:
        panel = (
            f'<div class="biz-hero" style="--panel:{bg};--panel-ink:{ink}">'
            f'<span class="biz-initials">{esc(initials(b["name"]))}</span></div>'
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
        header(prefix, f"{b['name']} - {b['city']}, TN - {SITE_NAME}", b["description"],
               path=f"/business/{b['slug']}/",
               image=f"assets/spotlight/{b['slug']}.jpg" if (ASSETS_DIR / "spotlight" / f"{b['slug']}.jpg").exists() else None)
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / <a href="{prefix}category/{slugify(b['category'])}/">{esc(b['category'])}</a> / {esc(b['name'])}</p>
{panel}
    <div class="page-head">
      <h1>{esc(b['name'])} {badge}</h1>
      <p>{esc(b['description'])}</p>
    </div>
    <div class="detail-list">
{chr(10).join(rows)}
    </div>
{claim_cta}
    <p><a class="btn secondary" href="{prefix}get-spotlighted/?business={quote_plus(b['name'])}">Own this business? Get spotlighted free</a></p>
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
      <li>It comes straight to us through the site, no email app needed.</li>
      <li>We check it against the listing, mark it claimed, and fix anything you flagged, usually the same day.</li>
    </ol>
    <form class="claim" id="claim-form">
      <div aria-hidden="true" style="position:absolute;left:-9999px"><input type="text" name="website" tabindex="-1" autocomplete="off"></div>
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
      <label for="claim-logo">Your logo (optional)</label>
      <input id="claim-logo" name="logo" type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml">
      <p class="form-note">PNG or JPG works best. If your logo is white or light colored, a version on a dark background shows up best in the directory.</p>
      <button class="btn" type="submit">Send claim</button>
      <p style="font-size:0.85em;opacity:0.85;margin-top:10px">By sending this form, you agree that Keep It Local TN and its owner, DayStar Digital, may email or call you about your listing and about services that may help your business. You can opt out at any time.</p>
    </form>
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
    _, all_counties = map_data()
    county_options = "\n".join(
        f'        <option value="{esc(c)}">{esc(c)} County</option>'
        for c in sorted(all_counties))
    cat_options = "\n".join(
        f'        <option value="{esc(c)}">' for c in FORM_CATS)
    return (
        header(prefix, f"Add Your Business - {SITE_NAME}",
               "Add a locally owned Tennessee business to the directory, free.")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Add Your Business</p>
    <div class="page-head">
      <h1>Add your business</h1>
      <p>Listings are free for locally owned businesses anywhere in Tennessee. National chains and franchise locations are not listed. One more exception: we do not list web design, AI, or marketing agencies. Keep It Local TN is built and run by Daystar Digital, and that is our own business, so listing our direct competition would not make much sense. Every other locally owned business is welcome.</p>
    </div>
    <ol class="steps">
      <li>Fill in the form below and press Send. It comes straight to us through the site, no email app needed.</li>
      <li>We check that the business is locally owned, add the listing, and mark it claimed by you from day one.</li>
      <li>Your listing goes live with the Owner Verified badge, usually the same day.</li>
    </ol>
    <form class="claim" id="add-form">
      <div aria-hidden="true" style="position:absolute;left:-9999px"><input type="text" name="website" tabindex="-1" autocomplete="off"></div>
      <label for="add-business">Business name</label>
      <input id="add-business" name="business_name" type="text" required>
      <label for="add-owner">Your name</label>
      <input id="add-owner" name="owner_name" type="text" required>
      <label for="add-email">Your email</label>
      <input id="add-email" name="email" type="email" required>
      <label for="add-phone">Business phone</label>
      <input id="add-phone" name="phone" type="tel" required>
      <label for="add-address">Street address</label>
      <input id="add-address" name="address" type="text">
      <label for="add-city">City</label>
      <input id="add-city" name="city" type="text" required>
      <label for="add-county">County</label>
      <select id="add-county" name="county" required>
        <option value="" disabled selected>Choose your county</option>
{county_options}
      </select>
      <label for="add-category">Category</label>
      <input id="add-category" name="category" type="text" list="add-cat-list" placeholder="Example: Bakery, Barber Shop, Roofing" required>
      <datalist id="add-cat-list">
{cat_options}
      </datalist>
      <label for="add-website">Website address, if you have one</label>
      <input id="add-website" name="business_website" type="text" placeholder="Example: yoursite.com">
      <label for="add-hours">Hours, if you want them shown</label>
      <input id="add-hours" name="hours" type="text" placeholder="Example: Mon-Fri 8 to 5, Sat 9 to 2">
      <label for="add-description">Anything else we should know</label>
      <textarea id="add-description" name="description" placeholder="A sentence about what your business does."></textarea>
      <label for="add-logo">Your logo (optional)</label>
      <input id="add-logo" name="logo" type="file" accept="image/png,image/jpeg,image/webp,image/svg+xml">
      <p class="form-note">PNG or JPG works best. If your logo is white or light colored, a version on a dark background shows up best in the directory.</p>
      <button class="btn" type="submit">Send</button>
      <p style="font-size:0.85em;opacity:0.85;margin-top:10px">By sending this form, you agree that Keep It Local TN and its owner, DayStar Digital, may email or call you about your listing and about services that may help your business. You can opt out at any time.</p>
    </form>
  </div>
</main>
"""
        + footer(prefix)
    )


def spotlight_page():
    prefix = rel_prefix(1)
    return (
        header(prefix, f"Get Spotlighted - {SITE_NAME}",
               "Ask for a free Local TN Business Spotlight on our Facebook page.", path="/get-spotlighted/")
        + f"""
<main>
  <div class="wrap">
    <p class="crumb"><a href="{prefix}">Home</a> / Get Spotlighted</p>
    <div class="page-head">
      <h1>Get your business spotlighted</h1>
      <p>We feature locally owned Tennessee businesses on our Facebook page, free. Tell us about yours and we will put the post together.</p>
    </div>
    <form class="claim" id="spotlight-form">
      <div aria-hidden="true" style="position:absolute;left:-9999px"><input type="text" name="website" tabindex="-1" autocomplete="off"></div>
      <label for="spot-business">Business name</label>
      <input id="spot-business" name="business_name" type="text" required>
      <label for="spot-owner">Your name</label>
      <input id="spot-owner" name="owner_name" type="text" required>
      <label for="spot-email">Your email</label>
      <input id="spot-email" name="email" type="email" required>
      <label for="spot-phone">Business phone</label>
      <input id="spot-phone" name="phone" type="tel" required>
      <label for="spot-city">City</label>
      <input id="spot-city" name="city" type="text" required>
      <label for="spot-facebook">Your Facebook page, so we can tag you</label>
      <input id="spot-facebook" name="facebook" type="text" placeholder="facebook.com/yourbusiness">
      <label for="spot-about">What should we highlight?</label>
      <textarea id="spot-about" name="highlight" placeholder="What you do, the areas you serve, anything you are proud of."></textarea>
      <button class="btn" type="submit">Send</button>
      <p style="font-size:0.85em;opacity:0.85;margin-top:10px">By sending this form, you agree that Keep It Local TN and its owner, DayStar Digital, may email or call you about your listing and about services that may help your business. You can opt out at any time.</p>
    </form>
  </div>
</main>
"""
        + footer(prefix)
    )


def spotlight_thanks_page():
    prefix = rel_prefix(2)
    return (
        header(prefix, f"Request Received - {SITE_NAME}")
        + f"""
<main>
  <div class="wrap">
    <div class="page-head">
      <h1>Thanks, we have your request.</h1>
      <p>We will be in touch and get your spotlight together.</p>
    </div>
    <p><a class="btn secondary" href="{prefix}">Back to the directory</a></p>
  </div>
</main>
"""
        + footer(prefix)
    )


def add_thanks_page():
    prefix = rel_prefix(2)
    return (
        header(prefix, f"Business Received - {SITE_NAME}")
        + f"""
<main>
  <div class="wrap">
    <div class="page-head">
      <h1>Thanks, your business is on its way in.</h1>
      <p>We will check that it is locally owned, add the listing, and mark it claimed by you, usually the same day.</p>
    </div>
    <p><a class="btn secondary" href="{prefix}">Back to the directory</a></p>
  </div>
</main>
"""
        + footer(prefix)
    )


def get_cms_auth_url():
    value = (os.environ.get("CMS_AUTH_URL", "").strip() or CMS_AUTH_DEFAULT).rstrip("/")
    if not value:
        return ""
    parsed = urlsplit(value)
    if (not re.fullmatch(r"https://[a-zA-Z0-9.-]+", value)
            or not parsed.hostname or "." not in parsed.hostname):
        raise SystemExit("CMS_AUTH_URL must be the HTTPS origin of the deployed OAuth Worker.")
    return value


def write_admin(auth_url):
    admin_dir = ROOT / "admin"
    page = (admin_dir / "index.html").read_text(encoding="utf-8")
    if auth_url:
        config = (admin_dir / "config.yml").read_text(encoding="utf-8")
        config = config.replace("__CMS_AUTH_URL__", auth_url)
        config = config.replace("__CMS_COUNTIES__", json.dumps(sorted(map_data()[1])))
        write_page(DIST / "admin" / "config.yml", config)
        content = (
            '<script src="https://unpkg.com/decap-cms@3.19.0/dist/decap-cms.js" '
            'integrity="sha384-MAdObDadoqoePDQvPhzv1agDE3KloGTIeks4xnidQUtcLLejonvqG0S6cAMuNa2D" '
            'crossorigin="anonymous"></script>'
        )
    else:
        content = """<main>
  <h1>Keep It Local TN Admin</h1>
  <p>GitHub sign-in is pending configuration. Contact the site administrator for help editing a listing.</p>
  <p><a href="/">Return to the directory</a></p>
</main>"""
    write_page(DIST / "admin" / "index.html", page.replace("<!-- CMS_CONTENT -->", content))


def not_found_page():
    # Served for every unknown URL. Without a 404.html, Cloudflare Pages answers
    # any made-up path with the homepage, whose relative links then spawn endless
    # new URLs for crawlers. Links here are root-relative on purpose.
    prefix = "/"
    return (
        header(prefix, f"Page not found - {SITE_NAME}")
        + """
<main>
  <div class="wrap">
    <div class="page-head">
      <h1>That page isn't here.</h1>
      <p>The link may be old or mistyped.</p>
    </div>
    <p><a class="btn secondary" href="/">Back to the directory</a></p>
  </div>
</main>
"""
        + footer(prefix)
    ).replace("</head>", '<meta name="robots" content="noindex">\n</head>', 1)


def main():
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    businesses = data["businesses"]
    global BUSINESS_COUNT
    BUSINESS_COUNT = len(businesses)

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
        for field in ("photo", "logo"):
            if b.get(field):
                b[field] = b[field].lstrip("/")

    cms_auth_url = get_cms_auth_url()

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    # Static assets.
    shutil.copytree(ASSETS_DIR, DIST / "assets")

    write_admin(cms_auth_url)

    # One-time form-endpoint activation page (removed after use).
    act = ROOT / "activate.html"
    if act.exists():
        shutil.copy(act, DIST / "activate.html")

    # Full category and city lists: every launch entry, plus any found in
    # the data. Computed before pages are written because the footer
    # links to them.
    cats = list(CATEGORIES)
    for b in businesses:
        if b["category"] not in cats:
            cats.append(b["category"])
    cities = list(CITIES)
    for b in businesses:
        if b["city"] not in cities:
            cities.append(b["city"])
    global PAGE_CATS, PAGE_CITIES, FORM_CATS, LIVE_COUNTIES, CITY_COUNTY, CITY_COUNTS
    PAGE_CATS = cats
    PAGE_CITIES = cities
    CITY_COUNTS = dict(Counter(b["city"] for b in businesses))
    FORM_CATS = sorted({b["category"] for b in businesses} - {"Web Design"})

    # Live counties: every county with at least one business (and a
    # boundary on the map). They get county pages, state-map links,
    # and sitemap entries; a coming-soon county turns live the moment
    # its first listing is added.
    _, map_counties = map_data()
    LIVE_COUNTIES = sorted(
        {(b.get("county") or "Wilson") for b in businesses}
        & set(map_counties)
    )
    cc = {}
    for b in businesses:
        cc.setdefault(b["city"], b.get("county") or "Wilson")
    for c in CITIES:
        cc.setdefault(c, "Wilson")
    CITY_COUNTY = cc

    # Home.
    write_page(DIST / "index.html", home_page(businesses))

    write_page(DIST / "find-a-business" / "index.html", find_business_page(businesses))

    # All-categories index.
    write_page(DIST / "categories" / "index.html", categories_page(businesses))

    # All-towns index.
    write_page(DIST / "towns" / "index.html", towns_page(businesses))

    # Category pages.
    for cat in cats:
        write_page(DIST / "category" / slugify(cat) / "index.html",
                   category_page(cat, businesses))

    # City pages.
    for city in cities:
        write_page(DIST / "city" / slugify(city) / "index.html",
                   city_page(city, businesses))

    # County pages (live counties only).
    for county in LIVE_COUNTIES:
        write_page(DIST / "county" / slugify(county) / "index.html",
                   county_page(county, businesses))

    # Business pages.
    for b in businesses:
        write_page(DIST / "business" / b["slug"] / "index.html", business_page(b))

    # Claim and add pages.
    write_page(DIST / "claim" / "index.html", claim_page())
    write_page(DIST / "claim" / "thanks" / "index.html", claim_thanks_page())
    write_page(DIST / "add-your-business" / "index.html", add_page())
    write_page(DIST / "add-your-business" / "thanks" / "index.html", add_thanks_page())

    write_page(DIST / "get-spotlighted" / "index.html", spotlight_page())
    write_page(DIST / "get-spotlighted" / "thanks" / "index.html", spotlight_thanks_page())

    # Unknown URLs get a real 404.
    write_page(DIST / "404.html", not_found_page())

    # Only the form and the near-you lookup run code. Every page and file is
    # served static, so it doesn't count against Cloudflare's daily request limit.
    (DIST / "_routes.json").write_text(json.dumps({
        "version": 1, "include": ["/api/*"], "exclude": [],
    }, indent=2) + "\n", encoding="utf-8")

    # Keep the *.pages.dev copies out of Google.
    (DIST / "_headers").write_text(
        "https://:project.pages.dev/*\n  X-Robots-Tag: noindex\n\n"
        "https://:version.:project.pages.dev/*\n  X-Robots-Tag: noindex\n",
        encoding="utf-8",
    )

    # Client side search index. Coordinates represent listing cities.
    coords = city_coords()
    index = [
        {
            "name": b["name"],
            "category": b["category"],
            "city": b["city"],
            "county": b.get("county") or "Wilson",
            "zip": (re.search(r"\b(\d{5})\b\s*$", b.get("address") or "") or [None, None])[1],
            "coords": coords.get(b["city"]),
            "phone": b.get("phone") or "",
            "address": b.get("address") or "",
            "description": b["description"],
            "slug": b["slug"],
            "claimed": bool(b.get("claimed")),
        }
        for b in businesses
    ]
    (DIST / "nearby.json").write_text(
        json.dumps(nearby_index(businesses), separators=(",", ":")), encoding="utf-8"
    )
    (DIST / "search-index.json").write_text(
        json.dumps(index, indent=2), encoding="utf-8"
    )

    # robots and sitemap on the site domain.
    (DIST / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: https://{DOMAIN}/sitemap.xml\n",
        encoding="utf-8",
    )
    urls = ["/", "/find-a-business/", "/categories/", "/towns/", "/claim/", "/add-your-business/", "/get-spotlighted/"]
    urls += [f"/category/{slugify(c)}/" for c in cats]
    urls += [f"/city/{slugify(c)}/" for c in cities]
    urls += [f"/county/{slugify(c)}/" for c in LIVE_COUNTIES]
    urls += [f"/business/{b['slug']}/" for b in businesses]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"<url><loc>https://{DOMAIN}{u}</loc></url>" for u in urls]
    sitemap.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")

    print(f"Built {len(urls)} pages for {len(businesses)} businesses into dist/")


if __name__ == "__main__":
    main()
