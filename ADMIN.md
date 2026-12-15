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

## The other route (future option)

If you ever want to edit listings yourself in a web panel instead of asking Muse,
a free CMS layer (Decap CMS) can be bolted onto this repo later. It edits the same
`data/businesses.json` through GitHub. Not built yet; Muse-as-admin covers everything today.
