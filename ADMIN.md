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

## Connect Decap CMS to GitHub

The public admin URL is [keepitlocaltn.com/admin/](https://keepitlocaltn.com/admin/).
The OAuth Worker and GitHub OAuth App must be configured before editors can
sign in. Without `CMS_AUTH_URL`, the site build displays a setup message.

1. In the Cloudflare dashboard, create a Worker named `kilt-cms-auth` and
   deploy the contents of `cms-auth/worker.js`. Copy the Worker HTTPS origin,
   such as `https://kilt-cms-auth.<account-subdomain>.workers.dev`.
2. In GitHub **Settings → Developer settings → OAuth Apps**, create an app
   named **Keep It Local TN CMS**. Set the homepage URL to
   `https://keepitlocaltn.com` and the authorization callback URL to the
   Worker origin followed by `/callback`.
3. In the Worker's **Settings → Variables and Secrets**, set
   `GITHUB_CLIENT_ID` to the OAuth app's client ID and
   `GITHUB_CLIENT_SECRET` to its generated secret. Store the latter as a
   Cloudflare secret.
4. In the Cloudflare Pages project's production build settings, set
   `CMS_AUTH_URL` to the Worker origin. Rebuild the site to generate
   `/admin/config.yml` with that URL.
5. Visit `/admin/` on the production domain and sign in with a GitHub account
   that has write access to `daystardigitalllc/keep-it-local-tn`. Open
   **Business Listings → All listings**. Publishing commits the JSON
   changes to `main` and triggers the Pages rebuild.

The CMS exposes county, logo, photo, owner verification, and the rest of the
listing fields. Uploads go into `assets/photos/` and are copied to the built
site. Existing logos under `assets/logos/` also render on public pages.

Data note: the seed data is Lebanon home services, compiled Dec 15, 2026 from
public sources; websites verified Dec 15, 2026.


## Listing collection standard (Austin, 2026-12-15)

When scraping/collecting new listings, collect the business's logo at the same time, never as a separate later pass. Save the real logo graphic (header logo preferred) to `assets/logos/<business-slug>.<ext>`. Skip photos, homepage screenshots, website-builder logos, cropped icons, and animated GIFs; record "no clean logo" instead. Favicons only as a last resort, flagged.

Austin's standing permission (2026-12-15): Muse may share information with any website being scraped for the directory when the task needs it, and should not ask him per site. Keep sharing to what the task actually needs.

Exclusion rule (Austin, 2026-12-15): do NOT list other web designers or digital marketing agencies that sell website services. They are Daystar's direct competitors and this directory is Daystar's own lead system. Adjacent trades (photographers, printers, sign shops, IT services) are fine to list. Never describe the directory as a complete or exhaustive list of every local business.

Form submissions (Austin, 2026-12-15): the claim form and the add-your-business form post to /api/contact (functions/api/contact.js), which sends through DayStar's Amazon SES mail service to daystardigitalllc@gmail.com. Submissions arrive from forms@mail.daystardigital.co with the subject "New message from <owner's name>"; the body has a "Request:" line reading "KILT claim: <business>" or "KILT new business: <business>". Search by sender and that line, not by subject. The owner's name is the "Name" line, corrections or description are the "Message" line, and the owner's website on the add form is "Business website". The cron job kilt-submission-processor (every 30 min, owner Pam, state file in the goal's hidden_files) verifies and publishes them automatically: claims get corrections applied and claimed=true; new businesses are checked (real local business, not a chain/franchise, not a duplicate, NOT a web designer or marketing agency per the exclusion rule) and published with the Owner Verified badge and a logo pulled from their website. Failures are held and reported to Austin, never published.

Logo uploads (Dec 18, 2026): when the Cloudflare secret KILT_GITHUB_TOKEN is set, /api/contact commits an uploaded logo to `assets/logos/uploads/<slug>-<id>.<ext>` on main, and the email's "Logo" line and `logo_path` field give that path. The processor should move that file to `assets/logos/<business-slug>.<ext>` and point the listing's logo at it (an uploaded logo beats one pulled from the website). Without the token, tiny files ride in `logo_data` and larger ones only produce a note (owner emails claims@keepitlocaltn.com).

Ownership proof gate (Austin, 2026-12-16; loosened the same day at his direction): submitting a form proves nothing about who owns a business, so auto-approval requires ownership proof. The processor may auto-approve a claim or a new-business submission ONLY when at least one of these holds: (a) the submitter's email domain matches the business's website domain, (b) the submitter's email address is publicly listed for that business (on its website, Google listing, or Facebook page; the processor must check and record where it saw it), or (c) the email's username (the part before the @), ignoring digits and punctuation, is a recognizable form of the business's name or website domain (for example levelupautoglass7@gmail.com for LevelUp Auto Glass, or osbornepropclean@gmail.com for Osborne Property Cleaning). A generic or unrelated username (johnsmith88, admin, info123 with no name resemblance) does not count under (c). A fourth pass (Austin, 2026-12-16): (d) the email's username is a recognizable form of the owner's own name AND that owner name is publicly tied to the business (stated on its website, Google listing, or Facebook page as the owner), for example conner.webber000@gmail.com for Conner Webber, named on greenbrierhandyman.com as the owner-operator. A username that merely matches the name typed into the form, with no public source tying that person to the business, does not count under (d). Proof is always judged against the business's CURRENT listing, website, and public contacts, never against replacement values the submission itself supplies, so a claim cannot launder a website swap through its own form. Anything without proof is held for Austin to review, never auto-published and never marked Owner Verified.

Statewide signups (Austin, 2026-12-15): the add form takes a free-text City plus a County dropdown of all 95 Tennessee counties, and submissions from anywhere in Tennessee are in scope (the processor verifies the business is real, locally owned, and that the city belongs to the stated county). Every business record carries a "county" field. The build is fully data-driven: a listing in a new city creates that city's page, a listing in a new county creates its county page and turns that county live on the state map (Sumner/Rutherford/Davidson show as coming soon only until their first listing). Town map pins need coordinates in data/city_coords.json (seeded with the 7 Wilson towns); the processor adds verified coordinates for new cities, and towns without coordinates still get pages and tiles.

Social posting (Austin, 2026-12-15): Muse posts FREELY on the Keep It Local TN Facebook Page (page_id 1439637709241846) with no per-post approval; Austin watches the Page. The kilt-page-poster job runs Mon/Tue/Thu/Sat early evening on a rotation (new listings, business spotlight, claim reminder, shop local). Group posting: Austin joins groups himself from Muse's candidate list (files/kilt-group-candidates-2026-12-15.md); he is already a member of The MAIN HIP: Lebanon TN, Hip Watertown, Hip Mt Juliet, and HIP LEBANON. Caution: Hip Mt Juliet bans AI-generated posts/images; HIP LEBANON's rules say no promotions.
