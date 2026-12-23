#!/usr/bin/env python3
"""The sidebar: does it stay put, does the button open and close it, does it work on a phone?
Clicks through every section at a range of window widths, the way a reader would.
Usage: check7.py <file.html> <outdir>"""
import asyncio, re, sys
from playwright.async_api import async_playwright

SRC, OUT = sys.argv[1], sys.argv[2]
PAGES = ["pinout", "box", "assemble", "register", "connect", "online", "gcs", "code", "lights", "recovery", "specs", "sim", "limits", "changes"]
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
    errors, bad, table = [], [], []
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
                await click_section(pg, pid); x = await pg.evaluate(SIDE)
                if not (await pg.evaluate(SHOWN) == pid and not x["shown"] and x["fits"] and x["wide"] == 0 and x["one"] == 1): bad.append((w, pid, x))
            await pg.tap(".brand"); await pg.wait_for_timeout(120); z = await pg.evaluate(SIDE)
            line.append(f"name -> {await pg.evaluate(SHOWN)}, contents back {z['shown'] and z['pos'] == 'static'}")
            print("; ".join(line))
            await ctx.close()
        print("phone problems:", [x for x in bad if x[0] < 500])

        # 3. Dots: no lines, nothing inked in behind you, one highlight
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2); pg = await ctx.new_page(); watch(pg)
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

        # 4. Still working: choices, pin highlight, drop-downs, search, Back
        await click_section(pg, "connect")
        await pg.click('.pick[data-pick="fc"] button[data-value="pads"]'); await pg.click('.pick[data-pick="telem"] button[data-value="1"]')
        print("wiring, pads + TELEM 1:", await pg.evaluate("""[[...document.querySelectorAll('#connect .steps > li')].filter(li=>!li.hidden).map(li=>li.innerText),
          [...document.querySelectorAll('.params tr')].map(r=>r.innerText.replace(/\\s+/g,' ')), [...document.querySelectorAll('.wiring .wide [data-show]')].map(e=>e.getAttribute('data-show')+(e.hasAttribute('hidden')?' off':' on'))]"""))
        await click_section(pg, "pinout"); await pg.hover('#pin-table tr[data-pin="7"]'); await pg.wait_for_timeout(150)
        lit = await pg.evaluate("[...document.querySelectorAll('.cav.on')].map(c=>c.dataset.pin)")
        await pg.focus('.cav[data-pin="2"]')
        print("pinout: row 7 lights pin", lit, "| pin 2 lights row", await pg.evaluate("[...document.querySelectorAll('#pin-table tr.on')].map(c=>c.innerText.replace(/\\s+/g,' '))"))
        await pg.pdf(path=f"{OUT}/v7-print.pdf", format="A4", print_background=True)
        print("printed pinout pages:", len(re.findall(rb"/Type\s*/Page[^s]", open(f"{OUT}/v7-print.pdf", "rb").read())))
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

        # 5. A window too short for the sidebar: it scrolls by itself, so the last link can still be reached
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

        # 6. Dragging a live window across the phone width and back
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

        # 7. Without the script
        for w in (900, 390):
            ctx = await b.new_context(java_script_enabled=False, viewport={"width": w, "height": 850}); pg = await ctx.new_page()
            await pg.goto("file://" + SRC); await pg.wait_for_timeout(150)
            print(f"scripts off at {w}px: sections", await pg.locator("section.page:visible").count(), "| contents shown", await pg.locator(".side nav").is_visible(), "| button shown", await pg.locator("#toggle").is_visible(),
                  "| contents", await pg.evaluate("getComputedStyle(document.querySelector('.side')).position"), "| fits", await pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth"))
            await ctx.close()
        await b.close()
    print("errors:", errors)

asyncio.run(main())
