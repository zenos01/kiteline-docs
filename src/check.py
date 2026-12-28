#!/usr/bin/env python3
"""Clicks through the built page the way a reader would, at a range of window widths and on a phone.
The sidebar: does it stay put, does the button open and close it? The Pinout picture: does the 3D view come up the right way round,
do its pins and the table light each other, and does the flat drawing stand in where 3D cannot be drawn, and on paper?
Usage: check.py <docs/index.html, absolute> <outdir>     (three.min.js must sit beside the page, as it does in docs/)"""
import asyncio, re, sys
from playwright.async_api import async_playwright

SRC, OUT = sys.argv[1], sys.argv[2]
PAGES = ["pinout", "box", "assemble", "register", "connect", "online", "gcs", "code", "lights", "recovery", "specs", "sim", "limits", "rules", "changes"]
WIDTHS = [1440, 1280, 1180, 1000, 900, 880, 800, 700, 640, 600, 560, 520, 500]
SHOTS = {1440: ("start", "connect"), 1000: ("pinout",), 880: ("connect",), 700: ("connect", "pinout"), 600: ("lights",), 500: ("start", "connect", "pinout", "specs")}
SHOWN = "[...document.querySelectorAll('.page')].filter(p=>!p.hidden).map(p=>p.id)[0]"
SIDE = """() => { const s = document.querySelector('.side'), n = document.querySelector('.side nav'), r = n.getBoundingClientRect(), de = document.documentElement;
  const m = document.querySelector('main').getBoundingClientRect(), t = document.querySelector('#toggle'), tr = t.getBoundingClientRect(), sr = s.getBoundingClientRect();
  return { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), shown: n.checkVisibility() && r.width > 0 && r.height > 0,
    beside: r.right <= m.left + 1, pos: getComputedStyle(s).position, box: [Math.round(sr.left), Math.round(sr.top), Math.round(sr.right), Math.round(sr.bottom)],
    main: Math.round(m.width), mainX: Math.round(m.left), fits: de.scrollWidth <= de.clientWidth, one: document.querySelectorAll('.page:not([hidden])').length,
    font: document.fonts.check('16px Outfit'), room: de.scrollHeight - innerHeight, scrollY: Math.round(scrollY), lock: getComputedStyle(de).overflowY,
    head: Math.round(document.querySelector('.bar').getBoundingClientRect().top), rule: document.querySelector('.bar').classList.contains('scrolled'),
    btn: { shown: t.checkVisibility(), x: Math.round(tr.left), y: Math.round(tr.top), open: t.getAttribute('aria-expanded'), tip: t.title },
    twoLine: [...document.querySelectorAll('.side nav a, .side nav summary')].filter(a => a.checkVisibility() && a.getBoundingClientRect().height > 40).map(a => a.textContent.trim()),
    wide: [...document.querySelectorAll('main *, .bar *')].filter(e => { if (e.closest('pre') || e.closest('svg') || e.closest('[hidden]')) return false;
      const b = e.getBoundingClientRect(); return b.width > 0 && b.right > de.clientWidth + 1; }).length }; }"""
DOTS = """() => [...document.querySelectorAll('.journey li')].map(li => { const c = getComputedStyle(li, '::before').backgroundColor;
  return (li.className || '-') + ':' + (c === 'rgb(247, 194, 143)' ? 'apricot' : c === 'rgba(0, 0, 0, 0)' ? 'empty' : c); })"""
# The Pinout picture. UP: the 3D view has taken over from the flat drawing and its opening move is done. PINS: where its eight names are.
UP = "() => !!document.querySelector('#rear.live') && [...document.querySelectorAll('.pn')].every(e => getComputedStyle(e).opacity === '1')"
PINS = """() => { const st = document.querySelector('.stage').getBoundingClientRect();
  const b = [...document.querySelectorAll('.pn')].map(e => { const r = e.getBoundingClientRect(); return { l: r.left, r: r.right, t: r.top, b: r.bottom, cx: (r.left + r.right) / 2 }; });
  const top = b.slice(0, 4), low = b.slice(4), rising = a => a.every((p, i) => !i || p.cx > a[i - 1].cx + 8), apart = a => a.every((p, i) => !i || p.l >= a[i - 1].r - 1);
  return { names: [...document.querySelectorAll('.pn')].map(e => e.innerText.replace(/\\s+/g, ' ')).join(', '), stage: [Math.round(st.width), Math.round(st.height)],
    inside: b.every(p => p.l >= st.left - 1 && p.r <= st.right + 1 && p.t >= st.top - 1 && p.b <= st.bottom + 1), apart: apart(top) && apart(low),
    rightWayUp: b.length === 8 && rising(top) && rising(low) && top.every((p, i) => p.b < low[i].t && Math.abs(p.cx - low[i].cx) < 6),
    flatHidden: getComputedStyle(document.querySelector('.stage > svg')).visibility === 'hidden', x1: b.length ? b[0].cx : 0 }; }"""
FLAT = """() => { const c = [...document.querySelectorAll('.face .cav')].map(e => { const r = e.querySelector('rect').getBoundingClientRect(); return { n: +e.dataset.pin, x: r.left, y: r.top, b: r.bottom }; }).sort((a, b) => a.n - b.n);
  const top = c.slice(0, 4), low = c.slice(4), latch = [...document.querySelectorAll('.face text')].find(t => t.textContent === 'latch').getBoundingClientRect();
  return c.length === 8 && top.every((p, i) => p.y < low[i].y - 10 && Math.abs(p.x - low[i].x) < 2 && (!i || p.x > top[i - 1].x + 10)) && latch.top > low[0].b - 2; }"""
NO_3D = "const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (t) { return /webgl/.test(t) ? null : g.apply(this, arguments); };"
DROPS = "[...document.querySelectorAll('.drop')].map(d => d.querySelector('summary').textContent.trim() + (d.open ? ' open' : ' closed') + (d.classList.contains('holds') ? ' (holds page)' : ''))"


async def click_section(pg, pid):
    """Pick a section in the contents: bring the contents up if they are folded away, open a drop-down if the section is inside one."""
    if not await pg.locator(".side").is_visible():
        await pg.locator("#toggle").click(); await pg.wait_for_timeout(60)
    link = pg.locator(f'.side nav a[href="#{pid}"]')
    if not await link.is_visible():
        await pg.locator(f'.drop:has(a[href="#{pid}"]) > summary').click(); await pg.wait_for_timeout(260)
    await link.click(); await pg.wait_for_timeout(60)


async def main():
    errors, bad, table, pictures = [], [], [], []
    def watch(pg):
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append(str(e)))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])

        # 1. Every width: click through all sections. The sidebar stays shown, beside the page, in the same spot. Then close and reopen it.
        for w in WIDTHS:
            ctx = await b.new_context(viewport={"width": w, "height": 850}); pg = await ctx.new_page(); watch(pg)
            await pg.goto("file://" + SRC); await pg.wait_for_timeout(300)
            home = await pg.evaluate(SIDE)
            if not (home["btn"]["shown"] and home["btn"]["open"] == "true" and home["shown"] and home["beside"]): bad.append((w, "start", home))
            if "start" in SHOTS.get(w, ()): await pg.screenshot(path=f"{OUT}/v7-{w}-start.png", full_page=True)
            stuck = []
            for pid in PAGES:
                await click_section(pg, pid)
                if pid == "pinout":   # the 3D picture: up, its eight names inside it, none on top of another, 1 to 4 over 5 to 8
                    try: await pg.wait_for_function(UP, timeout=30000)
                    except Exception: bad.append((w, "the pinout picture did not come up"))
                    v = await pg.evaluate(PINS); pictures.append(f"{w}:{v['stage'][0]}x{v['stage'][1]}")
                    if not (v["inside"] and v["apart"] and v["rightWayUp"] and v["flatHidden"]): bad.append((w, "pinout picture", v))
                s = await pg.evaluate(SIDE)
                ok = (await pg.evaluate(SHOWN)) == pid and s["shown"] and s["beside"] and s["pos"] == "sticky" and (s["x"], s["y"], s["w"]) == (home["x"], home["y"], home["w"]) \
                    and s["fits"] and s["one"] == 1 and s["font"] and s["wide"] == 0 and not s["twoLine"] and s["btn"] == home["btn"]
                if not ok: bad.append((w, pid, s))
                if pid in SHOTS.get(w, ()): await pg.screenshot(path=f"{OUT}/v7-{w}-{pid}.png", full_page=True)
                if s["room"] >= 260:   # a long page: scroll down; the header, the button and the sidebar must all still be at the top of the window
                    await pg.evaluate("window.scrollTo(0, 260)"); await pg.wait_for_timeout(60)
                    t = await pg.evaluate(SIDE); stuck.append(pid)
                    if not (t["y"] == 77 and t["shown"] and t["head"] == 0 and t["btn"]["y"] == home["btn"]["y"] and t["rule"]): bad.append((w, pid, "after scrolling", t))
                    await pg.evaluate("window.scrollTo(0, 0)"); await pg.wait_for_timeout(40)
            # the button: close, move to another page, reopen
            await click_section(pg, "connect")
            await pg.click("#toggle"); await pg.wait_for_timeout(60)
            c = await pg.evaluate(SIDE)
            if w in (1440, 700): await pg.screenshot(path=f"{OUT}/v7-{w}-connect-closed.png", full_page=True)
            await pg.fill("#q", "specs"); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(100)
            c2 = await pg.evaluate(SIDE)
            await pg.click("#toggle"); await pg.wait_for_timeout(60)
            o = await pg.evaluate(SIDE)
            okc = (not c["shown"]) and c["btn"]["open"] == "false" and c["btn"]["tip"] == "Show contents" and c["mainX"] == home["x"] and c["main"] > home["main"] + home["w"] and c["fits"] and c["wide"] == 0 \
                and (not c2["shown"]) and await pg.evaluate(SHOWN) == "specs" \
                and o["shown"] and o["beside"] and (o["x"], o["w"]) == (home["x"], home["w"]) and o["btn"]["open"] == "true" and o["btn"]["tip"] == "Hide contents" \
                and await pg.evaluate("document.querySelector('.side [aria-current]').checkVisibility() && document.querySelector('.side [aria-current]').textContent.trim()") == "Specs"
            if not okc: bad.append((w, "button", c, c2, o))
            table.append(f"{w:>5}px  sidebar {home['w']:>3}px  page {home['main']:>4}px (closed: {c['main']}px)  stays while scrolling on: {', '.join(stuck) or '(no page long enough)'}")
            await ctx.close()
        print("\n".join(table))
        print("pinout picture, window:size ->", "  ".join(pictures))
        print("problems at any width, page or press of the button:", bad)

        # 2. A phone
        for w, h in ((390, 844), (499, 800), (360, 740), (320, 568)):
            ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, has_touch=True); pg = await ctx.new_page(); watch(pg)
            await pg.goto("file://" + SRC); await pg.wait_for_timeout(300)
            s = await pg.evaluate(SIDE)
            under = await pg.evaluate("document.querySelector('.side nav').getBoundingClientRect().top > document.querySelector('#start .lead').getBoundingClientRect().bottom")
            full = await pg.evaluate("[document.querySelector('main'), document.querySelector('.side'), document.querySelector('#start h1')].map(e => Math.round(e.getBoundingClientRect().width))")
            lines = await pg.evaluate("Math.round(document.querySelector('#start h1').getBoundingClientRect().height / parseFloat(getComputedStyle(document.querySelector('#start h1')).lineHeight))")
            if not (min(full) >= round(w * 0.92) - 1 and lines <= 3): bad.append((w, "welcome is squeezed", full, lines))
            head = await pg.evaluate("[Math.round(document.querySelector('.brand').getBoundingClientRect().width), Math.round(document.querySelector('#q').getBoundingClientRect().width)]")
            line = [f"{w}px welcome: full width {full}, heading on {lines} lines, contents under the welcome {under and s['shown'] and s['pos'] == 'static'}, header fits {s['fits'] and s['wide'] == 0} (name {head[0]}px, search {head[1]}px)"]
            if w == 390: await pg.screenshot(path=f"{OUT}/v7-390-start.png", full_page=True)
            await pg.tap("#toggle"); await pg.wait_for_timeout(80); a = await pg.evaluate(SIDE)
            await pg.tap("#toggle"); await pg.wait_for_timeout(80); a2 = await pg.evaluate(SIDE)
            line.append(f"button folds and unfolds them {(not a['shown']) and a2['shown']}")
            await pg.tap('.side nav a[href="#connect"]'); await pg.wait_for_timeout(200); c = await pg.evaluate(SIDE)
            line.append(f"tap Wiring -> {await pg.evaluate(SHOWN)}, contents folded {not c['shown']}, page fits {c['fits'] and c['wide'] == 0}")
            if w == 390: await pg.screenshot(path=f"{OUT}/v7-390-connect.png", full_page=True)
            await pg.evaluate("window.scrollTo(0, 500)"); await pg.wait_for_timeout(80); d = await pg.evaluate(SIDE)
            await pg.tap("#toggle"); await pg.wait_for_timeout(120); e = await pg.evaluate(SIDE)
            if w == 390: await pg.screenshot(path=f"{OUT}/v7-390-sheet.png")
            covers = e["box"] == [0, 61, w, h]
            line.append(f"scrolled down: header still at top {d['head'] == 0 and d['btn']['shown']}; button brings the contents up over the page {e['shown'] and e['pos'] == 'fixed' and covers}, page held still {e['lock'] == 'hidden' and e['scrollY'] == d['scrollY']}")
            await pg.tap("#toggle"); await pg.wait_for_timeout(120); f = await pg.evaluate(SIDE)
            line.append(f"button folds them away, same place on the page {(not f['shown']) and f['scrollY'] == d['scrollY'] and f['lock'] != 'hidden'}")
            await click_section(pg, "specs"); g = await pg.evaluate(SIDE)
            line.append(f"pick Specs from the drop-down -> {await pg.evaluate(SHOWN)}, folded {not g['shown']}, at top {g['scrollY'] == 0}")
            if w == 390: await pg.screenshot(path=f"{OUT}/v7-390-specs.png", full_page=True)
            for pid in PAGES:
                await click_section(pg, pid)
                if pid == "pinout":
                    try: await pg.wait_for_function(UP, timeout=30000)
                    except Exception: bad.append((w, "the pinout picture did not come up"))
                    v = await pg.evaluate(PINS); line.append(f"pinout picture {v['stage'][0]}x{v['stage'][1]}, names inside it and apart {v['inside'] and v['apart']}, right way up {v['rightWayUp']}")
                    if not (v["inside"] and v["apart"] and v["rightWayUp"] and v["flatHidden"]): bad.append((w, "pinout picture", v))
                    if w == 390: await pg.screenshot(path=f"{OUT}/v7-390-pinout.png", full_page=True)
                x = await pg.evaluate(SIDE)
                if not (await pg.evaluate(SHOWN) == pid and not x["shown"] and x["fits"] and x["wide"] == 0 and x["one"] == 1): bad.append((w, pid, x))
            await pg.tap(".brand"); await pg.wait_for_timeout(120); z = await pg.evaluate(SIDE)
            line.append(f"name -> {await pg.evaluate(SHOWN)}, contents back {z['shown'] and z['pos'] == 'static'}")
            print("; ".join(line))
            await ctx.close()
        print("phone problems:", [x for x in bad if x[0] < 500])

        # 3. Dots: no lines, nothing inked in behind you, one highlight
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2); pg = await ctx.new_page(); watch(pg)
        asked = []; pg.on("request", lambda r: asked.append(r.url))
        await pg.goto("file://" + SRC); await pg.wait_for_timeout(300)
        print("lines in the sidebar:", await pg.evaluate("document.querySelectorAll('.side svg, .side .string').length"), "| welcome:", " ".join(x.split(":")[1][0] for x in await pg.evaluate(DOTS)))
        for pid in ("box", "assemble", "register", "connect", "online", "gcs", "code", "connect", "specs", "pinout"):
            await click_section(pg, pid); d = await pg.evaluate(DOTS)
            print(f"  on {pid:<9}", " ".join(x.split(":")[1][0] for x in d), "| filled:", sum(x.endswith("apricot") for x in d), "| 'done' marks:", sum("done" in x for x in d),
                  "| current:", await pg.evaluate("[...document.querySelectorAll('.side [aria-current]')].map(a => a.textContent.trim()).join()"))
        await click_section(pg, "connect")
        await pg.screenshot(path=f"{OUT}/v7-crop-topleft.png", clip={"x": 30, "y": 0, "width": 420, "height": 480})
        await pg.set_viewport_size({"width": 1440, "height": 640}); await pg.evaluate("window.scrollTo(0, 420)"); await pg.wait_for_timeout(120)
        await pg.screenshot(path=f"{OUT}/v7-1440-scrolled.png"); await pg.evaluate("window.scrollTo(0, 0)"); await pg.set_viewport_size({"width": 1440, "height": 900})
        await pg.goto("file://" + SRC); await pg.wait_for_timeout(200)
        await pg.keyboard.press("Tab"); first = await pg.evaluate("document.activeElement.id")
        await pg.keyboard.press("Enter"); await pg.wait_for_timeout(60); k1 = (await pg.evaluate(SIDE))["shown"]
        await pg.screenshot(path=f"{OUT}/v7-crop-focus.png", clip={"x": 30, "y": 0, "width": 420, "height": 130})
        await pg.keyboard.press("Enter"); await pg.wait_for_timeout(60); k2 = (await pg.evaluate(SIDE))["shown"]
        print(f"keyboard: first Tab lands on '{first}', Enter closes {not k1}, Enter opens {k2}")
        await click_section(pg, "connect"); await pg.evaluate("document.activeElement.blur(); window.scrollTo(0, 300)"); await pg.wait_for_timeout(80)
        y0 = await pg.evaluate("Math.round(scrollY)"); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(120)
        y1 = await pg.evaluate("Math.round(scrollY)"); await pg.click("#toggle"); await pg.wait_for_timeout(120); y2 = await pg.evaluate("Math.round(scrollY)")
        await pg.click("#toggle"); await pg.wait_for_timeout(120)
        print(f"scrolled to {y0}: Tab to '{await pg.evaluate('document.activeElement.id')}' leaves the page at {y1}; pressing the button leaves it at {y2} then {await pg.evaluate('Math.round(scrollY)')}")

        # 4. The two things to know before touching the hardware: on the welcome page, small, a sign each; the rule again where the SIM is fitted
        await pg.goto("file://" + SRC); await pg.wait_for_timeout(300)
        heed = await pg.evaluate("""() => [...document.querySelectorAll('#start .heed li')].map(li => { const r = li.getBoundingClientRect(), m = document.querySelector('main').getBoundingClientRect();
          return { says: li.textContent.trim().replace(/\\s+/g, ' '), sign: getComputedStyle(li.querySelector('.sign path')).fill, px: parseFloat(getComputedStyle(li).fontSize), inside: r.left >= m.left - 1 && r.right <= m.right + 1 && r.height > 0 }; })""")
        for h in heed: print("welcome note:", h["says"], "| sign", h["sign"], "|", h["px"], "px | inside the page:", h["inside"])
        if len(heed) != 2 or heed[0]["sign"] == heed[1]["sign"] or not all(h["inside"] and h["px"] >= 14 for h in heed): bad.append(("welcome notes", heed))
        print("elsewhere: SIM page says", await pg.evaluate("document.querySelector('#sim .never') ? document.querySelector('#sim .never').textContent.trim() : null"),
              "| first wiring step:", await pg.evaluate("document.querySelector('#connect .steps .do').textContent"),
              "| notes on other pages:", await pg.evaluate("[...document.querySelectorAll('.page:not(#start) .heed')].length"))

        # 5. Still working: choices, pin highlight, drop-downs, search, Back
        await click_section(pg, "connect")
        await pg.click('.pick[data-pick="fc"] button[data-value="pads"]'); await pg.click('.pick[data-pick="telem"] button[data-value="1"]')
        print("wiring, pads + TELEM 1:", await pg.evaluate("""[[...document.querySelectorAll('#connect .steps > li')].filter(li=>!li.hidden).map(li=>li.innerText),
          [...document.querySelectorAll('.params tr')].map(r=>r.innerText.replace(/\\s+/g,' ')), [...document.querySelectorAll('.wiring .wide [data-show]')].map(e=>e.getAttribute('data-show')+(e.hasAttribute('hidden')?' off':' on'))]"""))
        ROWS = "[...document.querySelectorAll('#pin-table tr.on')].map(c=>c.innerText.replace(/\\s+/g,' '))"
        await click_section(pg, "pinout"); await pg.wait_for_function(UP, timeout=30000); v = await pg.evaluate(PINS)
        print("pinout, 3D:", v["names"], "| right way up (1 to 4 over 5 to 8, left to right):", v["rightWayUp"])
        await pg.hover('#pin-table tr[data-pin="7"]'); await pg.wait_for_timeout(250)
        lit = await pg.evaluate("[...document.querySelectorAll('.pn.on')].map(c=>c.dataset.pin)")
        await pg.focus('.pn[data-pin="2"]'); await pg.wait_for_timeout(150)
        print("  row 7 lights pin", lit, "| the name of pin 2 lights row", await pg.evaluate(ROWS))
        # the pointer over a pocket: 3.25 mm under the foot of its name, the pins being 3 mm apart
        spot = await pg.evaluate("""() => { const r = n => document.querySelector('.pn[data-pin="' + n + '"]').getBoundingClientRect(), a = r(3), mm = ((r(4).left + r(4).right) - (r(1).left + r(1).right)) / 18;
          const s = document.querySelector('.stage').getBoundingClientRect(); return { x: (a.left + a.right) / 2, y: a.bottom + 3.25 * mm, left: s.left + s.width * 0.05, mid: s.top + s.height / 2, out: s.bottom + 150 }; }""")
        await pg.mouse.move(spot["x"], spot["y"], steps=4); await pg.wait_for_timeout(250)
        print("  pointer over the third pocket of the top row lights row", await pg.evaluate(ROWS))
        await pg.mouse.move(spot["left"], spot["mid"], steps=6); await pg.wait_for_timeout(900); turned = (await pg.evaluate(PINS))["x1"]
        await pg.screenshot(path=f"{OUT}/v7-pinout-turned.png", clip={"x": 300, "y": 80, "width": 1120, "height": 660})
        await pg.mouse.move(spot["left"], spot["out"], steps=4); await pg.wait_for_timeout(1200); back = (await pg.evaluate(PINS))["x1"]
        print(f"  pointer at the left edge turns the view: pin 1's name moves {turned - v['x1']:+.0f}px; pointer away: back to within {abs(back - v['x1']):.1f}px")
        beyond = sorted({u.split("?")[0] for u in asked if not u.startswith(("file://" + SRC.rsplit("/", 1)[0] + "/", "data:", "blob:"))})
        print("  fetched from outside the page's own folder:", beyond, "| three.js from:", [u.rsplit("/", 1)[1] for u in asked if "three" in u])
        await pg.emulate_media(media="print")
        print("  on paper: the flat drawing shows", await pg.evaluate("getComputedStyle(document.querySelector('.stage > svg')).visibility === 'visible' && getComputedStyle(document.querySelector('.rear3d')).display === 'none'"),
              "| it is the right way up", await pg.evaluate(FLAT))
        await pg.pdf(path=f"{OUT}/v7-print.pdf", format="A4", print_background=True)
        await pg.emulate_media(media="null")
        print("  printed pinout pages:", len(re.findall(rb"/Type\s*/Page[^s]", open(f"{OUT}/v7-print.pdf", "rb").read())), "| coloured bar at the foot of the page:", await pg.locator(".sunset").count())
        await pg.click('.drop:nth-of-type(2) > summary'); await pg.wait_for_timeout(260); await pg.click('.drop a[href="#limits"]'); await pg.wait_for_timeout(100)
        await pg.click('.drop:nth-of-type(1) > summary'); await pg.wait_for_timeout(260)
        print("drop-downs, on Coverage with the other opened:", await pg.evaluate(DROPS))
        for term in ("vehicle", "light", "zzz"):
            await pg.fill("#q", term); await pg.wait_for_timeout(100)
            print(f"  search '{term}':", await pg.evaluate("[...document.querySelectorAll('#found li')].map(l=>l.innerText.replace(/\\n+/g,' / '))"))
        await pg.fill("#q", "serial"); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(120); e1 = await pg.evaluate(SHOWN)
        await pg.go_back(); await pg.wait_for_timeout(120)
        print("  search Enter ->", e1, "| Back ->", await pg.evaluate(SHOWN))
        await ctx.close()

        # 6. A window too short for the sidebar: it scrolls by itself, so the last link can still be reached
        ctx = await b.new_context(viewport={"width": 1000, "height": 380}); pg = await ctx.new_page(); watch(pg)
        await pg.goto("file://" + SRC + "#connect"); await pg.wait_for_timeout(300)
        await pg.click('.drop:nth-of-type(2) > summary'); await pg.wait_for_timeout(260)
        await pg.evaluate("window.scrollTo(0, 300)"); await pg.wait_for_timeout(60)
        before = await pg.evaluate("(() => { const s = document.querySelector('.side'), r = s.getBoundingClientRect(); return [s.scrollHeight > s.clientHeight, Math.round(r.top), Math.round(r.bottom), innerHeight]; })()")
        await pg.evaluate("(() => { const s = document.querySelector('.side'); s.scrollTop = s.scrollHeight; })()"); await pg.wait_for_timeout(60)
        last = await pg.evaluate("(() => { const r = document.querySelector('.side a[href=\"#changes\"]').getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom), innerHeight]; })()")
        await pg.screenshot(path=f"{OUT}/v7-short.png")
        await pg.click('.side a[href="#changes"]'); await pg.wait_for_timeout(100)
        print("short window (1000x380): sidebar scrolls by itself", before, "| last link after scrolling it", last, "| click ->", await pg.evaluate(SHOWN))
        await ctx.close()

        # 7. Dragging a live window across the phone width and back
        ctx = await b.new_context(viewport={"width": 1200, "height": 800}); pg = await ctx.new_page(); watch(pg)
        await pg.goto("file://" + SRC + "#specs"); await pg.wait_for_timeout(300)
        seq = []
        async def state(w):
            await pg.set_viewport_size({"width": w, "height": 800}); await pg.wait_for_timeout(150)
            s = await pg.evaluate(SIDE)
            return f"{w}:" + ("beside" if s["pos"] == "sticky" and s["shown"] and s["beside"] else "over the page" if s["pos"] == "fixed" and s["shown"] else "closed" if not s["shown"] else "BROKEN")
        for w in (1200, 700, 500, 480): seq.append(await state(w))
        await pg.click("#toggle"); seq.append("press"); seq.append(await state(480))
        for w in (500, 900, 480, 1200): seq.append(await state(w))
        await pg.click("#toggle"); seq.append("press"); seq.append(await state(1200))
        for w in (480, 1200): seq.append(await state(w))
        print("dragging the window narrower and wider on Specs:", " -> ".join(seq))
        await ctx.close()

        # 8. Where the browser cannot draw 3D: the flat drawing stays, nothing is fetched for it, and it lights the table as before
        ctx = await b.new_context(viewport={"width": 1000, "height": 850}); await ctx.add_init_script(NO_3D); pg = await ctx.new_page(); watch(pg)
        asked = []; pg.on("request", lambda r: asked.append(r.url))
        await pg.goto("file://" + SRC + "#pinout"); await pg.wait_for_timeout(700)
        await pg.hover('#pin-table tr[data-pin="7"]'); await pg.wait_for_timeout(150); lit = await pg.evaluate("[...document.querySelectorAll('.cav.on')].map(c=>c.dataset.pin)")
        await pg.focus('.cav[data-pin="2"]')
        print("no 3D: flat drawing shown", await pg.evaluate("!document.querySelector('#rear.live') && getComputedStyle(document.querySelector('.stage > svg')).visibility === 'visible'"), "| right way up", await pg.evaluate(FLAT),
              "| three.js fetched", any("three" in u for u in asked), "| row 7 lights pin", lit, "| pin 2 lights row", await pg.evaluate("[...document.querySelectorAll('#pin-table tr.on')].map(c=>c.innerText.replace(/\\s+/g,' '))"))
        await pg.screenshot(path=f"{OUT}/v7-pinout-flat.png")
        await ctx.close()
        # less motion asked for: no opening move, the view keeps still under the pointer, the pocket under it still lights
        ctx = await b.new_context(viewport={"width": 1000, "height": 850}, reduced_motion="reduce"); pg = await ctx.new_page(); watch(pg)
        await pg.goto("file://" + SRC + "#pinout"); await pg.wait_for_function(UP, timeout=30000); v = await pg.evaluate(PINS)
        s = await pg.evaluate("(() => { const s = document.querySelector('.stage').getBoundingClientRect(), a = document.querySelector('.pn[data-pin=\"1\"]').getBoundingClientRect(); return { x: s.left + s.width * 0.05, y: s.top + s.height / 2, px: (a.left + a.right) / 2, py: a.bottom + 40 }; })()")
        await pg.mouse.move(s["x"], s["y"], steps=4); await pg.wait_for_timeout(600); still = abs((await pg.evaluate(PINS))["x1"] - v["x1"]) < 0.5
        await pg.mouse.move(s["px"], s["py"], steps=4); await pg.wait_for_timeout(200)
        print("less motion: picture up", v["rightWayUp"], "| keeps still under the pointer", still, "| pocket 1 still lights row", await pg.evaluate("[...document.querySelectorAll('#pin-table tr.on')].map(c=>c.innerText.replace(/\\s+/g,' '))"))
        await ctx.close()

        # 9. While the 3D picture loads, its place stays empty: the flat drawing must not flash by. It does show if the library cannot be fetched,
        #    or if the wait gets long. The library is held back here to make the wait long enough to watch, frame by frame.
        WATCH = """() => { window.__seen = []; const svg = document.querySelector('.stage > svg'), fig = document.querySelector('#rear'), page = document.querySelector('#pinout');
          (function tick() { window.__seen.push([!page.hidden, !page.hidden && getComputedStyle(svg).visibility === 'visible', fig.classList.contains('live')]); if (window.__seen.length < 3000) requestAnimationFrame(tick); })(); }"""
        async def held(wait):
            async def route(r):
                await asyncio.sleep(wait); await r.continue_()
            return route
        for name, wait, pause in (("clicked at once", 0.7, 100), ("clicked after a while", 0.7, 2500)):
            ctx = await b.new_context(viewport={"width": 1100, "height": 800}); pg = await ctx.new_page(); watch(pg)
            await pg.route("**/three.min.js", await held(wait)); await pg.goto("file://" + SRC); await pg.wait_for_timeout(pause)
            await pg.evaluate(WATCH); await pg.click('.side nav a[href="#pinout"]'); await pg.wait_for_function(UP, timeout=30000)
            seen = [f for f in await pg.evaluate("window.__seen") if f[0]]
            flat, empty, live = sum(1 for f in seen if f[1]), sum(1 for f in seen if not f[1] and not f[2]), sum(1 for f in seen if f[2])
            print(f"loading, {name}: frames with the flat drawing {flat} | with the place empty {empty} | with the 3D picture {live}")
            if flat or not live: bad.append(("the flat drawing showed while the 3D picture loaded", name, flat, live))
            await ctx.close()
        ctx = await b.new_context(viewport={"width": 1100, "height": 800}); pg = await ctx.new_page()
        await pg.route("**/three.min.js", lambda r: r.abort()); await pg.goto("file://" + SRC + "#pinout"); await pg.wait_for_timeout(1500)
        gone = await pg.evaluate("[document.querySelector('#rear').className, getComputedStyle(document.querySelector('.stage > svg')).visibility]")
        await ctx.close()
        ctx = await b.new_context(viewport={"width": 1100, "height": 800}); pg = await ctx.new_page()
        await pg.route("**/three.min.js", await held(7.5)); await pg.goto("file://" + SRC + "#pinout", wait_until="domcontentloaded"); await pg.wait_for_timeout(3000)
        early = await pg.evaluate("getComputedStyle(document.querySelector('.stage > svg')).visibility"); await pg.wait_for_timeout(3600)
        late = await pg.evaluate("getComputedStyle(document.querySelector('.stage > svg')).visibility"); await pg.wait_for_function(UP, timeout=30000)
        print("library cannot be fetched: figure", gone, "| a very slow line: flat drawing after 3 s", early, ", after 6.6 s", late, ", then the 3D picture", await pg.evaluate("document.querySelector('#rear').classList.contains('live')"))
        if gone != ["draw face", "visible"] or early != "hidden" or late != "visible": bad.append(("flat drawing as the fallback", gone, early, late))
        await ctx.close()
        print("problems while the picture loads:", [x for x in bad if isinstance(x[0], str) and "flat drawing" in x[0]])

        # 10. Without the script
        for w in (900, 390):
            ctx = await b.new_context(java_script_enabled=False, viewport={"width": w, "height": 850}); pg = await ctx.new_page()
            await pg.goto("file://" + SRC); await pg.wait_for_timeout(150)
            print(f"scripts off at {w}px: sections", await pg.locator("section.page:visible").count(), "| contents shown", await pg.locator(".side nav").is_visible(), "| button shown", await pg.locator("#toggle").is_visible(),
                  "| contents", await pg.evaluate("getComputedStyle(document.querySelector('.side')).position"), "| fits", await pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"))
            await ctx.close()
        await b.close()
    print("errors:", errors)

asyncio.run(main())
