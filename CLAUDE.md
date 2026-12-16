# Notes for anyone (or any AI) working on this site

- **No Pages middleware.** Do not add `functions/_middleware.js`, and if the DayStar forms starter is rerun here, delete the middleware it writes. This site doesn't use Analytics injection, the chat box or the texting checkbox, and middleware makes every page view count against the Cloudflare daily request limit. (Austin, Dec 16 2026.)
- Only `/api/*` runs code (`_routes.json`, written by `build.py`). The `.pages.dev` noindex is in `_headers`, also written by `build.py`.
- **Keep `404.html`.** Without it Cloudflare serves the homepage for any made-up URL, and crawlers loop forever on the relative links.
- `dist/` is generated. Change `build.py`, `assets/` or `data/`, then run `python3 build.py`.
