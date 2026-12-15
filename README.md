# Keep It Local TN

A plain static directory of locally owned businesses in Middle
Tennessee, launching in Wilson County: Lebanon, Mt. Juliet, Watertown,
and the smaller communities, with more counties to follow.
Free listings, free claims, no featured placement sold at launch.
Run by Daystar Digital in Lebanon, and the site says so in the footer.

This is the Wave 0 scaffold. It builds the whole site from one data file
with a single Python script. No framework, no build dependencies beyond
Python 3 (standard library only).

## Regenerate the site

```bash
python3 build.py
```

That reads `data/businesses.json`, copies `assets/` (CSS and JS), and
writes the finished site into `dist/`. Rebuild after every data change.
`dist/` is generated output: do not edit it by hand, edit the data or
`build.py` and rebuild.

Pages generated:

- `dist/index.html` - home: search box, category grid, town browse
  (Lebanon, Mt. Juliet, Watertown), latest listings, claim callout.
- `dist/category/<slug>/index.html` - one page per launch category.
- `dist/city/<slug>/index.html` - one page per town.
- `dist/business/<slug>/index.html` - one page per business: name,
  category, city, address, phone, website and hours when present,
  one-line description, and a claimed or unclaimed badge. Unclaimed
  listings get a "claim this listing" callout.
- `dist/add-your-business/index.html` - how a missing business gets added.
- `dist/claim/index.html` - the claim form (see below).
- `dist/search-index.json` - powers the home page search box.
- `dist/sitemap.xml` and `dist/robots.txt`.

## The claim form (no backend yet)

There is no server behind the site yet, and the form is honest about it.
On submit, `assets/app.js` opens the visitor's own email app with the
claim prefilled (business name, owner name, email, phone, corrections)
and addressed to the claims inbox below. The claim page explains this in
plain words before the visitor submits.

To swap in a real form endpoint later: in `assets/app.js`, set
`FORM_ENDPOINT` at the top of the file to the endpoint URL. The form will
then POST the same fields as JSON instead of using the mailto fallback,
and redirect to `claim/thanks/` on success. No markup changes needed.

## Data schema: data/businesses.json

The file holds one object with a `businesses` array. Each entry:

| Field | Type | Notes |
| --- | --- | --- |
| `name` | string | Business name as shown on the listing. |
| `category` | string | One of the launch categories, or a new one (its page is generated automatically). |
| `city` | string | Lebanon, Mt. Juliet, Watertown, Norene, Statesville, Gladeville, or Laguardo. New cities get pages automatically. |
| `address` | string | Street address. May be empty. |
| `phone` | string | Public phone number. May be empty. |
| `website` | string | Full URL, or empty until the owner supplies one. |
| `hours` | string | Plain text hours, or empty. |
| `description` | string | One line. |
| `claimed` | boolean | `true` once the owner has claimed and verified the listing. |
| `source` | string | Where the listing came from, e.g. `google`, `chamber-lebanon`, `chamber-mt-juliet`, `owner`, or `sample`. |

Launch categories: Home Services, Restaurants and Food, Retail and Shops,
Health and Medical, Beauty and Personal Care, Auto, Professional
Services, Churches and Nonprofits, Community Resources.

Excluded by policy: national chains and franchise locations, and any
business with no Wilson County presence.

### Sample data warning

The 6 entries currently in `data/businesses.json` are SAMPLES. They are
fictional Lebanon home-services businesses with 555 phone numbers and
`example.com` links, marked `"source": "sample"`, and they exist only to
test the layout. Delete them when the real seed list lands. Do not launch
with them live.

## Deploy to Cloudflare Pages

Same route as Daystar's coded client sites:

1. Create a GitHub repo under `daystardigitalllc` (for example
   `keep-it-local-tn`) and push this project to it.
2. In Cloudflare, create a Pages project connected to that repo.
   - Build command: `python3 build.py`
   - Build output directory: `dist`
   - Or skip the build step and commit `dist/` directly; Pages can serve
     it as plain static files either way.
3. Attach the custom domain once it is bought (below) under the Pages
   project's Custom domains tab.

## Placeholders to replace before launch

- **Domain:** `keepitlocaltn.com` was chosen on Dec 15, 2026 as the
  primary domain for the brand. Purchase is still pending, so treat it
  as the working domain until Austin confirms the buy. It appears in
  `build.py` (`DOMAIN`, used for the sitemap and robots file) and in
  this README.
- **Claims email:** `claims@keepitlocaltn.com`. It appears in `build.py`
  (`CLAIMS_EMAIL`, written into the claim and add pages) and in
  `assets/app.js` (`CLAIMS_EMAIL`, used by the mailto fallback). Create
  the mailbox (or a forward) once the domain purchase lands.
- **Site name:** "Keep It Local TN" is the final brand, shown in the
  header and titles. It is set by `SITE_NAME` in `build.py`.
- **Verify email sending:** per the scope doc, outreach mail should send
  from the directory domain, not from Daystar's main address, once the
  domain exists.

## Project layout

```
build.py               the generator (Python 3, stdlib only)
data/businesses.json   all listing data (see schema above)
assets/style.css       all styling, plain CSS, mobile first
assets/app.js          home search + claim form behavior
dist/                  generated site, safe to delete and rebuild
```
