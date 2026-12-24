# Kiteline docs

The Kiteline documentation site.

- `docs/` is the published site. `docs/index.html` is the page; `docs/three.min.js` is the 3D library its Pinout picture uses.
- `src/` is what the page is built from: the template, the build script, the Outfit font the page embeds, and the Pinout picture
  (`pinout3d.js`, and the Kiteline model it draws, `kiteline-rear.b64`).

## Changing the site

Edit `src/template.html`, then rebuild:

    python3 src/build.py src/template.html src/outfit-latin-400-normal.woff2 docs/index.html

For a copy of the page that stands alone as one file, add the 3D library as a fourth argument:

    python3 src/build.py src/template.html src/outfit-latin-400-normal.woff2 /tmp/kiteline-docs.html docs/three.min.js

`src/check.py` opens the built page in Chrome and clicks through every section at a range of window widths:

    python3 src/check.py "$PWD/docs/index.html" /tmp

## The Pinout picture

The picture is the unit seen from behind, the right way up. Where the browser can draw 3D it is live and turns with the pointer.
Otherwise, and on paper, the flat drawing from `src/build.py` stands in for it. Both number the socket the same way: pins 1 to 4
are the upper row, left to right, and the latch is underneath.

`src/kiteline-rear.b64` holds the enclosure's two shells and the socket header from the product's CAD model, turned so the socket
faces the reader and packed. The comment above `unpack()` in `src/pinout3d.js` describes the format.

## Licences

Outfit is licensed under the SIL Open Font License. See `src/Outfit-LICENSE.txt`.
three.js (r128) is licensed under the MIT License. See `src/three-LICENSE.txt`.
