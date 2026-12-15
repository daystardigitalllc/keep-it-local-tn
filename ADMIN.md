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
