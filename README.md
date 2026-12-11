# saksart.com

The art site of Judith-Ann Saks.

- `www/` is the site: plain static HTML, CSS and images. Edit these files directly.
  Preview with `python3 -m http.server -d www 8000`.
- `pmwiki/` is the original PmWiki installation the static site was converted from,
  kept for reference. Nothing in `www/` depends on it.
- `tools/build_static.py` is the one-off converter that produced `www/` from the
  rendered PmWiki pages. Re-running it overwrites any hand edits in `www/`.
- `www/intro/` is the homepage introduction (a brush paints the logo), a canvas replay of the
  original Flash intro. `tools/extract_flash_intro.py` regenerates its images, music and
  `timeline.js` from `pmwiki/uploads/Flash/saksart.swf`; `intro.js` is hand-written.
- `.github/workflows/pages.yml` publishes `www/` to GitHub Pages on every push to `main`
  (enable it under Settings > Pages > Source: GitHub Actions).
