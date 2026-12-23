import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, sys
from playwright.async_api import async_playwright
# Links-Test: unter der Karte stehen „Wo sind wir?“ und die Zeile „Etappe wählen · Einstellungen“ im ersten Bild (nicht gescrollt)
# entweder ganz über dem weichen Rand der Blätterleiste oder ganz darunter, nie halb verdeckt. Stichprobe von Karten (darunter Karte 40,
# Deutsch, Druckschrift, 412×915) in 412×915 und 360×640, Deutsch und Englisch, beiden Schriften, drei Textgrößen; dazu beim Mitfahren
# mit wechselnder Statuszeile (ohne neues fit(), ohne Neumalen), nach dem Drehen/Größenwechsel und dunkel. Liegt die Zeile unter der
# Leiste, erreicht man sie durch Scrollen, sie ist dann ganz sichtbar und antippbar (≥ 44 px) und öffnet ihr Blatt. Kartentext nie unter der Leiste.
# Schreibt Bildschirmfotos links-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/linkstest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE
NOON = '2026-12-22T21:00:00Z'
CARDS = [0, 1, 5, 11, 40, 82, 139, 187, 300, 314, 520, 736, 777, 983]

# v = ganz sichtbar (Unterkante über der Leiste), o = ganz unter dem deckenden Teil der Leiste (7 px weicher Rand), p = halb verdeckt
GEO = r"""(()=>{window.scrollTo(0,0);const R=e=>e.getBoundingClientRect(),bt=R($('bar')).top,
 c=(t,b)=>b<=bt+.5?'v':t>=bt+6.5?'o':'p',g=R($('gps')),j=R($('jumpBtn')),o=R($('optsBtn')),x=R($('text'));
 return {g:c(g.top,g.bottom),r:c(Math.min(j.top,o.top),Math.max(j.bottom,o.bottom)),txt:x.bottom<=bt+.5,h:Math.min(j.height,o.height),
  rows:[Math.round(g.top),Math.round(j.top),Math.round(bt)],sy:scrollY}})()"""
STATS = ["()=>T('seek')", "()=>T('at')(123,'near Fort Nelson')+T('nextIn')(4)", "()=>T('paused')", "()=>T('off')(120,LEGS[3])", "()=>T('still')", "null"]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []; foreign = []
        def check(c, msg, quiet=False):
            if not c or not quiet: print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(vw=412, vh=915, lang='en', font='hand', size='normal', card=40, look=None):
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles')
            ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
            lk = f"localStorage.setItem('roadtrip-darstellung','{look}');" if look else ''
            await ctx.add_init_script(f"""if(!sessionStorage.x){{sessionStorage.x=1;localStorage.setItem('roadtrip-sprache','{lang}');localStorage.setItem('roadtrip-schrift','{font}');localStorage.setItem('roadtrip-groesse','{size}');localStorage.setItem('roadtrip-karte','{card}');{lk}}}""")
            pg = await ctx.new_page()
            await pg.clock.set_fixed_time(NOON)
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            await pg.goto(PAGE); await pg.wait_for_timeout(600)
            return ctx, pg

        # --- Stichprobe: nie halb verdeckt, Text über der Leiste, Tippfläche ≥ 44 px ---
        n = 0; vis = 0
        for vw, vh in ((412, 915), (360, 640)):
            for lang in ('de', 'en'):
                for font in ('hand', 'druck'):
                    for size in ('normal', 'gross', 'sehrgross'):
                        ctx, pg = await page(vw, vh, lang, font, size, 0)
                        bad = []
                        for i in CARDS:
                            await pg.evaluate(f'show({i})'); r = await pg.evaluate(GEO); n += 1; vis += r['r'] == 'v'
                            if r['g'] == 'p' or r['r'] == 'p' or not r['txt'] or r['h'] < 44: bad.append((i, r))
                            if (vw, lang, font, size, i) == (412, 'de', 'druck', 'normal', 40):
                                check(r['r'] in 'vo' and r['g'] in 'vo', f'card 40 de print 412x915: pill {r["g"]}, row {r["r"]} {r["rows"]}')
                        check(not bad, f'{vw}x{vh} {lang} {font} {size}: pill and row never half covered, text above bar, links >= 44px {bad[:2]}', quiet=True)
                        await ctx.close()
        print(f'     sample: {n} card views checked, links row in first view on {vis}')

        # --- Mitfahren: Statuszeile wechselt (ohne neue Karte): Zeile rückt nach, kein fit(), kein Neumalen ---
        for vw, vh, font in ((412, 915, 'hand'), (412, 915, 'druck'), (360, 640, 'druck')):
            ctx, pg = await page(vw, vh, 'de', font, 'normal', 0)
            await pg.evaluate("(()=>{window.__art=0;const _sa=setArt;window.setArt=function(S,a){const r=_sa(S,a);window.__art+=r;return r}})()")
            bad = []
            for i in CARDS:
                # Nachbarn gleich vorbereiten (sonst malt das verzögerte prep() von show() mitten in der Messung)
                await pg.evaluate(f"show({i});prep();$('gps').classList.add('on');$('gpsT').textContent=T('riding')")
                g0 = await pg.evaluate('[fitGen,window.__art]')
                for s in STATS:
                    await pg.evaluate(f'stat({s})'); r = await pg.evaluate(GEO)
                    if r['g'] == 'p' or r['r'] == 'p': bad.append((i, s[:20], r))
                g1 = await pg.evaluate('[fitGen,window.__art]')
                if g0 != g1: bad.append((i, 'fit/paint', g0, g1))
            check(not bad, f'following {vw}x{vh} {font}: status line changes keep pill and row clean, no fit(), no repaint {bad[:2]}')
            await ctx.close()

        # --- Unter der Leiste: durch Scrollen erreichbar, ganz sichtbar, antippbar, öffnet das Blatt ---
        for vw, vh, font, lang in ((360, 640, 'hand', 'en'), (412, 915, 'hand', 'de'), (412, 915, 'druck', 'de')):
            ctx, pg = await page(vw, vh, lang, font, 'sehrgross' if vw == 412 else 'normal', 0)
            i = await pg.evaluate("(()=>{for(let i=0;i<CARDS.length;i++){show(i);window.scrollTo(0,0);const bt=$('bar').getBoundingClientRect().top;if($('jumpBtn').getBoundingClientRect().top>=bt+7)return i}return -1})()")
            check(i >= 0, f'{vw}x{vh} {font} {lang}: found a card with the row below the bar (card {i})')
            if i >= 0:
                await pg.evaluate(f'show({i})'); await pg.wait_for_timeout(100)
                await pg.mouse.wheel(0, 2000); await pg.wait_for_timeout(400)
                r = await pg.evaluate("(()=>{const bt=$('bar').getBoundingClientRect().top,o=$('optsBtn').getBoundingClientRect(),j=$('jumpBtn').getBoundingClientRect(),g=$('gps').getBoundingClientRect(),x=o.left+o.width/2,y=o.top+o.height/2;return {ok:o.bottom<=bt&&j.bottom<=bt&&g.bottom<=bt,hit:document.elementFromPoint(x,y)===$('optsBtn'),hj:document.elementFromPoint(j.left+j.width/2,j.top+j.height/2)===$('jumpBtn'),x:x,y:y,h:o.height}})()")
                check(r['ok'] and r['hit'] and r['hj'] and r['h'] >= 44, f'{vw}x{vh} {font} {lang} card {i}: after scrolling pill and links fully above the bar and tappable {r}')
                await pg.mouse.click(r['x'], r['y']); await pg.wait_for_timeout(450)
                check(await pg.evaluate("$('opts').open"), f'{vw}x{vh} card {i}: Settings opens from the scrolled row')
                await pg.screenshot(path=f'links-scrolled-{vw}x{vh}-{font}-{lang}.png')
            await ctx.close()

        # --- Sichtbar: im ersten Bild antippbar ---
        ctx, pg = await page(412, 915, 'de', 'druck', 'normal', 40)
        r = await pg.evaluate(GEO)
        if r['r'] == 'v':
            hit = await pg.evaluate("(()=>{const j=$('jumpBtn').getBoundingClientRect();return document.elementFromPoint(j.left+j.width/2,j.top+j.height/2)===$('jumpBtn')})()")
            check(hit, 'card 40 de print 412x915: visible "Etappe wählen" is the element under its centre (not the bar)')
        await pg.screenshot(path='links-card40-de-druck-412.png')
        # Größenwechsel (Drehen, Tastatur, Adressleiste): nach resize wieder sauber
        bad = []
        for w, h in ((412, 860), (412, 780), (390, 844), (360, 700), (412, 915)):
            await pg.set_viewport_size({'width': w, 'height': h}); await pg.wait_for_timeout(150)
            r = await pg.evaluate(GEO)
            if r['g'] == 'p' or r['r'] == 'p' or not r['txt']: bad.append((w, h, r))
        check(not bad, f'after resizes pill and row clean {bad[:2]}')
        await ctx.close()

        # --- Dunkel: gleiche Lage wie hell ---
        L = []
        for look in ('hell', 'dunkel'):
            ctx, pg = await page(412, 915, 'de', 'hand', 'normal', 0, look)
            L.append(await pg.evaluate("CARDS.slice(0,120).map((_,i)=>{show(i);window.scrollTo(0,0);return [$('gps').getBoundingClientRect().top,$('jumpBtn').getBoundingClientRect().top]})"))
            if look == 'dunkel': await pg.evaluate('show(40)'); await pg.screenshot(path='links-card40-de-dark.png')
            await ctx.close()
        check(L[0] == L[1], 'dark: pill and links at the same place as in light (120 cards)')

        check(not foreign, f'no external requests {foreign[:3]}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
