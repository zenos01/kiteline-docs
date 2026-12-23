# Kiteline docs

The Kiteline documentation site.

- `docs/` is the published site. `docs/index.html` is the whole of it.
- `src/` is what it is built from: the page template, the build script, and the Outfit font the page embeds.

## Changing the site

Edit `src/template.html`, then rebuild:

    python3 src/build.py src/template.html src/outfit-latin-400-normal.woff2 docs/index.html

`src/check.py` opens the built page in Chrome and clicks through every section at a range of window widths:

    python3 src/check.py "$PWD/docs/index.html" /tmp

Outfit is licensed under the SIL Open Font License. See `src/Outfit-LICENSE.txt`.
