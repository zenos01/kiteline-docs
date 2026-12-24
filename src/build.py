#!/usr/bin/env python3
"""Builds the docs page: draws the line drawings, embeds the typeface, the 3D model and its script, writes one HTML file.

The drawings are plain technical diagrams: straight ruled lines, one line weight for outlines, colour only on power and ground.
The Pinout page's 3D picture comes from pinout3d.js and kiteline-rear.b64, which sit beside the template.

Usage: python3 build.py <template.html> <outfit-400.woff2> <out.html> [three.min.js]

With the fourth argument the 3D library is written into the page too, for a copy that has to stand alone (a preview sent as one file).
The published page leaves it out and loads docs/three.min.js only when the Pinout page is opened.
"""
import base64
import os
import sys

INK, PAPER, PENCIL = "#1F1D1B", "#FFF8EC", "#B3ABA0"
CORAL, GROUND = "#FC9070", "#6B3A22"
LINE = 1.5            # outlines
DATA_W, POWER_W = 1.8, 3.2

READS = ("One lead from Kiteline’s socket. Pins 1 and 2 go to the battery through an XT30. "
         "Pins 3, 7, 8, 4 and 6 go to the flight controller: RX to TX, TX to RX, RTS to CTS, CTS to RTS, and ground to ground. "
         "The TELEM port’s 5 volt pin is not connected.")


def f(v):
    """A coordinate, short."""
    return ("%.1f" % v).rstrip("0").rstrip(".")


# ---------------------------------------------------------------------------------------------------------------------
# Pinout page: the socket face, seen from behind with the unit the right way up. Two rows of four: circuits 1 to 4 are the row
# next to the board, which is the upper one; the latch is underneath. This flat drawing stands in for the 3D picture and is what prints.
# ---------------------------------------------------------------------------------------------------------------------
SIGNAL = {1: "VBAT", 2: "GND", 3: "RX", 4: "CTS", 5: "unused", 6: "GND", 7: "TX", 8: "RTS"}
SPOKEN = {1: "VBAT", 2: "ground", 3: "RX", 4: "CTS", 5: "unused", 6: "ground", 7: "TX", 8: "RTS"}


def cavity_paint(n):
    """fill, stroke, dashes, class of the number"""
    if n == 1:
        return CORAL, INK, "", "num"
    if n in (2, 6):
        return GROUND, INK, "", "num light"
    if n == 5:
        return PAPER, PENCIL, ' stroke-dasharray="6 5"', "num off"
    return PAPER, INK, "", "num"


def face_svg():
    hx, hy, hw, hh = 110, 74, 340, 190
    cav, gap, sx = 56, 18, 141
    rows = [(98, [1, 2, 3, 4]), (180, [5, 6, 7, 8])]
    out = ['<svg viewBox="78 8 404 316" role="group" aria-label="The 8-pin socket seen from behind, with the unit the right way up and the latch underneath. '
           'Top row, left to right: pins 1 to 4. Bottom row: pins 5 to 8.">']
    # centre lines, as on a technical drawing
    out.append('<g fill="none" stroke="%s" stroke-width="1" stroke-dasharray="16 5 3 5"><path d="M88 167 H472"/><path d="M280 46 V292"/></g>' % PENCIL)
    out.append('<g fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="miter">'
               '<rect x="%d" y="%d" width="%d" height="%d" rx="6"/><path d="M250 264 V286 H310 V264"/></g>' % (INK, LINE, hx, hy, hw, hh))
    out.append('<text x="322" y="284">latch</text>')
    for y, pins in rows:
        for i, n in enumerate(pins):
            x = sx + i * (cav + gap)
            fill, stroke, dash, cls = cavity_paint(n)
            cx = x + cav / 2
            ly = 38 if y < 150 else 314
            out.append('<g class="cav" data-pin="%d" tabindex="0" role="button" aria-label="Pin %d, %s">'
                       '<rect x="%d" y="%d" width="%d" height="%d" rx="3" fill="%s" stroke="%s" stroke-width="%s"%s/>'
                       '<text class="%s" x="%s" y="%s" text-anchor="middle" dominant-baseline="central">%d</text>'
                       '<text class="lab" x="%s" y="%d" text-anchor="middle">%s</text></g>'
                       % (n, n, SPOKEN[n], x, y, cav, cav, fill, stroke, LINE, dash, cls, f(cx), f(y + cav / 2 + 1), n, f(cx), ly, SIGNAL[n]))
    out.append('</svg>')
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------------------------------
# Connect page: the lead, as a wiring diagram. A wide version, and an upright one for narrow screens.
# ---------------------------------------------------------------------------------------------------------------------
def small_face(out, sx, rows, cav, gap):
    for y, pins in rows:
        for i, n in enumerate(pins):
            x = sx + i * (cav + gap)
            fill, stroke, dash, cls = cavity_paint(n)
            out.append('<rect x="%s" y="%d" width="%d" height="%d" rx="2" fill="%s" stroke="%s" stroke-width="1.2"%s/>'
                       % (f(x), y, cav, cav, fill, stroke, dash))
            tcls = "k l" if "light" in cls else ("k m" if "off" in cls else "k")
            out.append('<text class="%s" x="%s" y="%s" text-anchor="middle" dominant-baseline="central">%d</text>'
                       % (tcls, f(x + cav / 2.0), f(y + cav / 2.0 + 1), n))


def wire(out, x1, x2, y, colour, width):
    out.append('<path d="M%d %d H%d" stroke="%s" stroke-width="%s"/>' % (x1, y, x2, colour, width))


def ends(out, x1, x2, ys):
    for y in ys:
        out.append('<circle cx="%d" cy="%d" r="3.6" fill="%s"/><circle cx="%d" cy="%d" r="3.6" fill="%s"/>' % (x1, y, INK, x2, y, INK))


def wiring_svg():
    W, H = 1000, 480
    bx, by, bw, bh = 60, 206, 170, 112            # battery plug
    kx, ky, kw, kh = 395, 76, 215, 352            # Kiteline
    fx, fy, fw, fh = 770, 160, 176, 246           # flight controller
    PWR = [(240, 1, "+", CORAL), (284, 2, "\u2212", GROUND)]
    DATA = [(226, 3, "RX"), (264, 7, "TX"), (302, 8, "RTS"), (340, 4, "CTS"), (378, 6, "GND")]
    FC_GH = [(188, 1, "5 V")] + [(y, i + 2, nm) for i, ((y, _, _), nm) in enumerate(zip(DATA, ["TX", "RX", "CTS", "RTS", "GND"]))]
    FC_PADS = [(y, nm) for (y, _, _), nm in zip(DATA, ["TX", "RX", "CTS", "RTS", "G"])]
    cav, gap = 34, 10
    sx = kx + (kw - (4 * cav + 3 * gap)) / 2.0

    out = ['<svg class="wide" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, H, READS)]
    out.append('<g fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="miter">' % (INK, LINE))
    for x, y, w, h in ((bx, by, bw, bh), (kx, ky, kw, kh), (fx, fy, fw, fh)):
        out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="6"/>' % (x, y, w, h))
    out.append('<path d="M482 %d V%d H524 V%d"/>' % (ky + kh, ky + kh + 12, ky + kh))
    out.append('</g>')
    small_face(out, sx, [(98, [1, 2, 3, 4]), (142, [5, 6, 7, 8])], cav, gap)
    out.append('<g fill="none">')
    for y, n, sign, col in PWR:
        wire(out, bx + bw, kx, y, col, POWER_W)
    for y, n, nm in DATA:
        wire(out, kx + kw, fx, y, GROUND if nm == "GND" else INK, DATA_W)
    out.append('</g>')
    ends(out, bx + bw, kx, [r[0] for r in PWR])
    ends(out, kx + kw, fx, [r[0] for r in DATA])
    # words
    out.append('<text x="%d" y="186" text-anchor="middle">Battery</text><text class="s" x="%d" y="344" text-anchor="middle">XT30</text>' % (bx + bw / 2, bx + bw / 2))
    out.append('<text x="%s" y="46" text-anchor="middle">Kiteline</text><text class="s" x="%s" y="462" text-anchor="middle">Rear view</text>' % (f(kx + kw / 2.0), f(kx + kw / 2.0)))
    out.append('<text x="%d" y="140" text-anchor="middle">Flight controller</text>' % (fx + fw / 2))
    for y, n, sign, col in PWR:
        out.append('<text x="%d" y="%d" text-anchor="end" dominant-baseline="central">%s</text>' % (bx + bw - 18, y, sign))
        out.append('<text class="p" x="%d" y="%d" dominant-baseline="central">%d</text><text class="p m" x="%d" y="%d" dominant-baseline="central">%s</text>'
                   % (kx + 16, y, n, kx + 38, y, sign))
    for y, n, nm in DATA:
        out.append('<text class="p m" x="%d" y="%d" text-anchor="end" dominant-baseline="central">%s</text><text class="p" x="%d" y="%d" text-anchor="end" dominant-baseline="central">%d</text>'
                   % (kx + kw - 38, y, nm, kx + kw - 15, y, n))
    # flight controller end: a TELEM socket, or solder pads
    out.append('<g data-show="fc:gh">')
    out.append('<text class="s" x="%d" y="432" text-anchor="middle">TELEM, JST-GH</text>' % (fx + fw / 2))
    for y, n, nm in FC_GH:
        out.append('<text class="p" x="%d" y="%d" dominant-baseline="central">%d</text><text class="p m" x="%d" y="%d" dominant-baseline="central">%s</text>'
                   % (fx + 17, y, n, fx + 40, y, nm))
    out.append('<g fill="none" stroke="%s" stroke-width="%s"><path d="M%d 188 H%d"/><path d="M%d 183 l10 10 m0 -10 l-10 10"/></g>'
               % (INK, LINE, fx, fx - 26, fx - 39))
    out.append('<text class="s c" x="%d" y="188" text-anchor="end" dominant-baseline="central">not connected</text>' % (fx - 48))
    out.append('</g>')
    out.append('<g data-show="fc:pads" hidden>')
    out.append('<text class="s" x="%d" y="432" text-anchor="middle">UART pads</text>' % (fx + fw / 2))
    for y, nm in FC_PADS:
        out.append('<text class="p m" x="%d" y="%d" dominant-baseline="central">%s</text>' % (fx + 17, y, nm))
    out.append('</g>')
    out.append('</svg>')
    return "\n".join(out)


def wiring_tall_svg():
    """The same lead for a narrow screen: Kiteline down the left, the battery and the flight controller stacked on the right."""
    W, H = 520, 722
    kx, ky, kw, kh = 20, 64, 200, 616
    bx, by, bw, bh = 310, 202, 190, 112
    fx, fy, fw, fh = 310, 404, 190, 272
    PWR = [(236, 1, "+", CORAL), (280, 2, "\u2212", GROUND)]
    DATA = [(478, 3, "RX"), (520, 7, "TX"), (562, 8, "RTS"), (604, 4, "CTS"), (646, 6, "GND")]
    FC_NAMES = ["TX", "RX", "CTS", "RTS", "GND"]
    cav, gap = 34, 10
    sx = kx + (kw - (4 * cav + 3 * gap)) / 2.0
    edge = kx + kw

    out = ['<svg class="tall" viewBox="0 0 %d %d" role="img" aria-label="%s">' % (W, H, READS)]
    out.append('<g fill="none" stroke="%s" stroke-width="%s" stroke-linejoin="miter">' % (INK, LINE))
    for x, y, w, h in ((kx, ky, kw, kh), (bx, by, bw, bh), (fx, fy, fw, fh)):
        out.append('<rect x="%d" y="%d" width="%d" height="%d" rx="6"/>' % (x, y, w, h))
    out.append('<path d="M99 %d V%d H141 V%d"/>' % (ky + kh, ky + kh + 12, ky + kh))
    out.append('</g>')
    small_face(out, sx, [(86, [1, 2, 3, 4]), (130, [5, 6, 7, 8])], cav, gap)
    out.append('<g fill="none">')
    for y, n, sign, col in PWR:
        wire(out, edge, bx, y, col, POWER_W)
    for y, n, nm in DATA:
        wire(out, edge, fx, y, GROUND if nm == "GND" else INK, DATA_W)
    out.append('</g>')
    ends(out, edge, bx, [r[0] for r in PWR] + [r[0] for r in DATA])
    mid_k, mid_r = kx + kw / 2, bx + bw / 2
    out.append('<text x="%d" y="38" text-anchor="middle">Kiteline</text><text class="s" x="%d" y="712" text-anchor="middle">Rear view</text>' % (mid_k, mid_k))
    out.append('<text x="%d" y="184" text-anchor="middle">Battery</text><text class="s" x="%d" y="340" text-anchor="middle">XT30</text>' % (mid_r, mid_r))
    out.append('<text x="%d" y="386" text-anchor="middle">Flight controller</text>' % mid_r)
    for y, n, sign, col in PWR:
        out.append('<text class="p m" x="%d" y="%d" text-anchor="end" dominant-baseline="central">%s</text><text class="p" x="%d" y="%d" text-anchor="end" dominant-baseline="central">%d</text>'
                   % (edge - 38, y, sign, edge - 15, y, n))
        out.append('<text x="%d" y="%d" dominant-baseline="central">%s</text>' % (bx + 18, y, sign))
    for y, n, nm in DATA:
        out.append('<text class="p m" x="%d" y="%d" text-anchor="end" dominant-baseline="central">%s</text><text class="p" x="%d" y="%d" text-anchor="end" dominant-baseline="central">%d</text>'
                   % (edge - 38, y, nm, edge - 15, y, n))
    out.append('<g data-show="fc:gh">')
    out.append('<text class="s" x="%d" y="700" text-anchor="middle">TELEM, JST-GH</text>' % mid_r)
    out.append('<circle cx="%d" cy="436" r="3.6" fill="%s" stroke="%s" stroke-width="%s"/>' % (fx, PAPER, INK, LINE))
    out.append('<text class="p" x="%d" y="436" dominant-baseline="central">1</text><text class="p m" x="%d" y="436" dominant-baseline="central">5 V</text><text class="s c" x="%d" y="436" dominant-baseline="central">not connected</text>'
               % (fx + 17, fx + 40, fx + 82))
    for (y, _, _), i, nm in zip(DATA, range(2, 7), FC_NAMES):
        out.append('<text class="p" x="%d" y="%d" dominant-baseline="central">%d</text><text class="p m" x="%d" y="%d" dominant-baseline="central">%s</text>'
                   % (fx + 17, y, i, fx + 40, y, nm))
    out.append('</g>')
    out.append('<g data-show="fc:pads" hidden>')
    out.append('<text class="s" x="%d" y="700" text-anchor="middle">UART pads</text>' % mid_r)
    for (y, _, _), nm in zip(DATA, ["TX", "RX", "CTS", "RTS", "G"]):
        out.append('<text class="p m" x="%d" y="%d" dominant-baseline="central">%s</text>' % (fx + 17, y, nm))
    out.append('</g>')
    out.append('</svg>')
    return "\n".join(out)


def main():
    template, font, dest = sys.argv[1:4]
    html = open(template, encoding="utf-8").read()
    beside = os.path.dirname(os.path.abspath(template))
    script = open(os.path.join(beside, "pinout3d.js"), encoding="utf-8").read().strip()
    model = open(os.path.join(beside, "kiteline-rear.b64"), encoding="ascii").read().strip()
    assert "</script" not in script.lower()
    three = ""
    if len(sys.argv) > 4:      # a copy that stands alone carries the 3D library itself
        library = open(sys.argv[4], encoding="utf-8").read().strip()
        assert "</script" not in library.lower() and "<!--" not in library
        three = "<script>\n" + library + "\n</script>\n"
    parts = {
        "@@OUTFIT400@@": base64.b64encode(open(font, "rb").read()).decode("ascii"),
        "@@FACE@@": face_svg(),
        "@@WIRING@@": wiring_svg() + "\n" + wiring_tall_svg(),
        "@@MODEL@@": model,
        "@@PINOUT3D@@": script,
        "@@THREE@@": three,
    }
    for token, value in parts.items():
        assert html.count(token) == 1, token
        html = html.replace(token, value)
    assert "@@" not in html
    assert "url(#pencil" not in html and "<filter" not in html
    open(dest, "w", encoding="utf-8").write(html)
    print("wrote", dest, len(html.encode("utf-8")), "bytes")


if __name__ == "__main__":
    main()
