# Dispatches from the Tails

One newspaper story a day from the edges of the future, 5 December 2026 to 2 January 2027.
Served at https://amolkelkar.me/singularity/dispatches-from-the-tails/ (one page per tale at `/singularity/dispatches-from-the-tails/<slug>/`, RSS at `/singularity/dispatches-from-the-tails/feed.xml`).

- `stories/` holds only the tales released so far. Each carries `tale` (its number) and `published` (the real date it went out), which the page shows as a permanent record.
- `data/visuals.json` holds captions and chart data for released tales.
- `build.py` + `template.html` + `config.json` generate the static site into `public/singularity/dispatches-from-the-tails/`. Eleventy copies it through untouched; `scripts/verify-build.mjs` skips `singularity/dispatches-from-the-tails/` routes.

Unreleased tales are not in this repository. A daily scheduled job adds the day's tale and rebuilds:
`python3 release.py --repo <this checkout>` then commit and push to `main`.
