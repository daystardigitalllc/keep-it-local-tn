# Keep It Local TN - Admin Guide

## How claims work

1. A business owner clicks "Claim your listing" (or "Add your business") and fills in the form.
2. Until a form backend exists, the form opens the owner's email app with everything prefilled, addressed to **claims@keepitlocaltn.com**. (That mailbox works once the domain is bought and email is set up on it.)
3. You review the email. If it checks out, tell Muse "approve the claim for [business]" and Muse will:
   - set `claimed: true` on the listing (the orange **Owner verified** badge appears),
   - apply any corrections the owner sent (name, phone, website, hours, address),
   - add a photo if they sent one,
   - rebuild and push, so the change is live in about a minute.

## Editing listings (Muse is the admin)

The whole directory is generated from one data file: `data/businesses.json`.
Every change is a plain-English request to Muse, for example:

- "Change the website for [business] to ..."
- "Rename [business] to ..."
- "Add this photo to [business]" (send the photo in chat)
- "Remove [business]" / "Add a new business: name, category, town, phone, website"
- "Mark [business] as claimed"

Muse edits the data, rebuilds, pushes to GitHub, and Cloudflare Pages redeploys automatically. No logins, no dashboards.

### Listing fields

| Field | Notes |
|---|---|
| name | Business name as displayed |
| category | Must match an existing category to appear in browse tiles |
| city | Town name (Lebanon, Mt. Juliet, Watertown, ...) |
| address | Street address; the ZIP is pulled from it for ZIP search |
| phone | Display format is fine, e.g. (615) 555-0100 |
| website | Full URL, or empty |
| hours | Free text, or empty |
| description | One or two factual sentences |
| photo | Optional. Path like `assets/photos/<slug>.jpg`; shows on the card and the listing page |
| claimed | true shows the Owner verified badge |
| source | Where the seed data came from (internal) |

### Photos

- Send Muse the photo in chat, or the owner emails it with their claim.
- Best size: landscape, at least 1200px wide, JPG. Muse crops/resizes if needed.
- Photos live in `assets/photos/` in this repo.

## Self-serve admin panel (Decap CMS)

The panel lives at **keepitlocaltn.com/admin/** once the site is live. It edits the
same `data/businesses.json` through GitHub, with a friendly form per listing
(name, category, city, address, phone, website, hours, description, photo upload,
Owner verified toggle). Saving in the panel commits to the repo and Cloudflare
Pages redeploys, same as a Muse edit.

The panel files are in this repo (`admin/index.html`, `admin/config.yml`).
GitHub sign-in needs a tiny OAuth helper (GitHub will not let a static page log
in by itself). The helper code is ready at `cms-auth/worker.js`. Three one-time
setup steps, all in Austin's own accounts:

1. **GitHub OAuth App** (github.com -> avatar -> Settings -> Developer settings ->
   OAuth Apps -> New OAuth App):
   - Application name: `Keep It Local TN CMS`
   - Homepage URL: `https://keepitlocaltn.com`
   - Authorization callback URL: the worker URL from step 2, plus `/callback`
     (you can paste it after step 2 and save)
   - Keep the Client ID handy; generate a Client Secret and keep it for step 2.
2. **Cloudflare Worker** (Cloudflare dashboard -> Workers & Pages -> Create ->
   Worker, name it `kilt-cms-auth`): replace the starter code with the contents
   of `cms-auth/worker.js`, deploy, then under Settings -> Variables and Secrets add:
   - `GITHUB_CLIENT_ID` = the Client ID from step 1
   - `GITHUB_CLIENT_SECRET` = the Client Secret (add it as a Secret)
   The worker's URL looks like `https://kilt-cms-auth.<your-subdomain>.workers.dev`.
3. **Tell Muse the worker URL.** Muse sets it as `base_url` in `admin/config.yml`
   and pushes. After that, sign-in at /admin/ works.

Data note: the seed data is Lebanon home services, compiled Dec 15, 2026 from
public sources; websites verified Dec 15, 2026.


## Listing collection standard (Austin, 2026-12-15)

When scraping/collecting new listings, collect the business's logo at the same time, never as a separate later pass. Save the real logo graphic (header logo preferred) to `assets/logos/<business-slug>.<ext>`. Skip photos, homepage screenshots, website-builder logos, cropped icons, and animated GIFs; record "no clean logo" instead. Favicons only as a last resort, flagged.

Austin's standing permission (2026-12-15): Muse may share information with any website being scraped for the directory when the task needs it, and should not ask him per site. Keep sharing to what the task actually needs.

Exclusion rule (Austin, 2026-12-15): do NOT list other web designers or digital marketing agencies that sell website services. They are Daystar's direct competitors and this directory is Daystar's own lead system. Adjacent trades (photographers, printers, sign shops, IT services) are fine to list. Never describe the directory as a complete or exhaustive list of every local business.

Form submissions (Austin, 2026-12-15): the claim form and the add-your-business form submit through the site via the FormSubmit AJAX endpoint (registered to daystardigitalllc@gmail.com, set as FORM_ENDPOINT in assets/app.js); they no longer open the visitor's email app. Submissions arrive in the Daystar Gmail with subjects "KILT claim:" / "KILT new business:". The cron job kilt-submission-processor (every 30 min, owner Pam, state file in the goal's hidden_files) verifies and publishes them automatically: claims get corrections applied and claimed=true; new businesses are checked (real local business, not a chain/franchise, not a duplicate, NOT a web designer or marketing agency per the exclusion rule) and published with the Owner Verified badge and a logo pulled from their website. Failures are held and reported to Austin, never published.

Statewide signups (Austin, 2026-12-15): the add form takes a free-text City plus a County dropdown of all 95 Tennessee counties, and submissions from anywhere in Tennessee are in scope (the processor verifies the business is real, locally owned, and that the city belongs to the stated county). Every business record carries a "county" field. The build is fully data-driven: a listing in a new city creates that city's page, a listing in a new county creates its county page and turns that county live on the state map (Sumner/Rutherford/Davidson show as coming soon only until their first listing). Town map pins need coordinates in data/city_coords.json (seeded with the 7 Wilson towns); the processor adds verified coordinates for new cities, and towns without coordinates still get pages and tiles.

Social posting (Austin, 2026-12-15): Muse posts FREELY on the Keep It Local TN Facebook Page (page_id 1439637709241846) with no per-post approval; Austin watches the Page. The kilt-page-poster job runs Mon/Tue/Thu/Sat early evening on a rotation (new listings, business spotlight, claim reminder, shop local). Group posting: Austin joins groups himself from Muse's candidate list (files/kilt-group-candidates-2026-12-15.md); he is already a member of The MAIN HIP: Lebanon TN, Hip Watertown, Hip Mt Juliet, and HIP LEBANON. Caution: Hip Mt Juliet bans AI-generated posts/images; HIP LEBANON's rules say no promotions.
