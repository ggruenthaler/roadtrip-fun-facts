import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, sys
from playwright.async_api import async_playwright
# Blatt-Test: Etappenliste und Einstellungen als Blatt von unten. Öffnen/Schließen (×, Hintergrund, Escape), Fokus, Scrollposition,
# keine Bildneuzeichnung, Sprachwechsel im offenen Blatt, Etappe wählen, kein Blättern hinter dem Blatt, Höhe, Ersatz ohne showModal.
# Dazu der Einstellungs-Link auf der Startseite (öffnet dasselbe Blatt, Fokus zurück, Änderungen wirken sofort auf der Startseite, Ersatz ohne showModal).
# Dazu (swipe_down) das Wegwischen nach unten mit echten Berührungen über CDP: beide Blätter, 412×915 und 360×640, von der Karte und (Einstellungen) von der Startseite;
# langer Zug schließt, kurzer federt zurück, Schnippen schließt, Tippen auf Knöpfe/Schalter bleibt Tippen, gescrollter Inhalt scrollt, ganz oben schließt ein Zug im Inhalt,
# waagerecht nichts; danach Fokus, Sperre, Scrollposition, keine Bilder/kein fit(), Karte wischt weiter; dunkel, ohne Bewegung, Maus, Ersatz ohne touch-action pan-down.
# Uhr fest (Los Angeles 13:00): mit der echten Uhr kann die Tageszeit mitten im Test eine Stufe weiterspringen; dann malt das Antippen
# (pointerdown bereitet die Nachbarkarten vor) die Nachbarbilder neu, und „pictures/fit untouched“ schlug sporadisch fehl.
# Schreibt Bildschirmfotos sheet-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/sheettest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE
NOON = '2026-12-22T21:00:00Z'

# Zählt Bildneuzeichnungen und Einpassläufe, merkt sich den Zustand der Bildebenen
SPY = """(()=>{window.__art=0;const _sa=setArt;window.setArt=function(S,a){const r=_sa(S,a);window.__art+=r;return r};return 0})()"""
ART = "[window.__art,fitGen,[ART.c,ART.p,ART.n].map(S=>S.style.height+'|'+S.getAttribute('viewBox')+'|'+S._h.length).join(' ')]"

# ---- Blatt nach unten wegwischen: echte Berührungen über CDP (Input.dispatchTouchEvent, wie swipetest.py) ----
async def touch(cdp, pts, ms=300, hold=0, mid=None):
    """Finger auf pts[0] setzen, gleichmäßig über die übrigen Punkte ziehen (ms gesamt), hold ms liegen lassen, loslassen. mid() nach der Hälfte."""
    x, y = pts[0]
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
    path = pts[1:]; out = None
    for k, (x, y) in enumerate(path, 1):
        await asyncio.sleep(ms / max(1, len(path)) / 1000)
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y}]})
        if mid and k == len(path) // 2: out = await mid()
    if hold: await asyncio.sleep(hold / 1000)
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    return out

def line(x0, y0, x1, y1, n=20):
    return [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n + 1)]

SHEET = """(id=>{const d=$(id),r=d.getBoundingClientRect(),b=d.querySelector('.sheetBody'),q=b.getBoundingClientRect(),t=d.querySelector('.sheetTop').getBoundingClientRect();
  return {sh:SH&&SH.id,open:d.open,top:r.top,h:r.height,tf:d.style.transform,cs:getComputedStyle(d).transform,bo:+getComputedStyle(d,'::backdrop').opacity,
    st:b.scrollTop,scrollable:b.scrollHeight>b.clientHeight+1,bodyTop:q.top,headY:(t.top+t.bottom)/2,lock:document.documentElement.classList.contains('lock'),
    focus:document.activeElement&&document.activeElement.id,y:scrollY,idx:idx,home:document.body.classList.contains('home'),cls:d.className}})"""

async def swipe_down(b, page, check, errs):
    async def sheet(pg, sid): return await pg.evaluate(f"{SHEET}('{sid}')")
    async def opened(pg, sid, opener):
        await pg.tap('#' + opener); await pg.wait_for_timeout(450)
        return await sheet(pg, sid)
    async def at_rest(pg, sid, rest):
        s = await sheet(pg, sid)
        return s['open'] and s['tf'] == '' and s['cs'] == 'none' and abs(s['top'] - rest['top']) < 0.5 and s['bo'] == 1 and 'drag' not in s['cls'] and 'snap' not in s['cls'], s
    combos = [(412, 915, 'opts', 'card'), (412, 915, 'jump', 'card'), (412, 915, 'opts', 'home'), (360, 640, 'opts', 'card'), (360, 640, 'jump', 'card'), (360, 640, 'opts', 'home')]
    for vw, vh, sid, frm in combos:
        tag = f'{vw}x{vh} {sid} from {frm}:'
        ctx, pg = await page(vw, vh, card=(300 if frm == 'card' else None))
        cdp = await ctx.new_cdp_session(pg)
        await pg.evaluate(SPY)
        opener = (sid + 'Btn') if frm == 'card' else 'optsHome'
        y0 = await pg.evaluate("Math.min(90,document.documentElement.scrollHeight-innerHeight)") if frm == 'card' else 0
        await pg.evaluate(f"window.scrollTo(0,{y0})"); await pg.wait_for_timeout(150)
        cx = vw // 2 - 70          # Kopfzeile: auf dem Titel, nicht auf dem ×

        # 1. Langer, langsamer Zug an der Kopfzeile: Blatt folgt, Hintergrund heller, Loslassen schließt; danach alles wie nach dem ×
        rest = await opened(pg, sid, opener)
        a0 = await pg.evaluate(ART); yo = await pg.evaluate('shY')
        hy = rest['headY']; dist = rest['h'] * 0.5
        shot = f'sheet-swipe-mid-{sid}-{vw}.png' if frm == 'card' else None
        async def mid():
            s = await sheet(pg, sid)
            if shot: await pg.screenshot(path=shot)
            return s
        m = await touch(cdp, line(cx, hy, cx + 4, hy + dist, 30), ms=700, mid=mid)
        await pg.wait_for_timeout(450)
        s = await sheet(pg, sid); a1 = await pg.evaluate(ART)
        dy = m['top'] - rest['top']
        check(m['open'] and 'translate3d' in m['tf'] and dy > 0.15 * rest['h'] and 0 < m['bo'] < 1 and s['sh'] is None and not s['open'] and not s['lock'] and s['focus'] == opener
              and s['y'] == yo and a0 == a1 and s['tf'] == '' and s['home'] == (frm == 'home'),
              f'{tag} long slow drag on the header: mid-drag sheet {dy:.0f}px down, backdrop {m["bo"]:.2f}; released -> closed {not s["open"]}, SH {s["sh"]}, focus {s["focus"]}, lock {s["lock"]}, scrollY {s["y"]} (before opening {yo}), pictures/fit untouched {a0 == a1}')
        # danach wischt die Karte waagerecht wie immer (von der Startseite aus: erst „Los geht’s“)
        if frm == 'home':
            await pg.tap('#go'); await pg.wait_for_timeout(600)
        await pg.evaluate('window.scrollTo(0,0)'); await pg.wait_for_timeout(150)
        i0 = await pg.evaluate('idx')
        await touch(cdp, line(330 * vw / 412, 430, 90 * vw / 412, 436, 20), ms=250)
        await pg.wait_for_timeout(700)
        i1 = await pg.evaluate('idx')
        check(i1 == i0 + 1, f'{tag} after closing by swipe a horizontal card swipe still works ({i0}->{i1})')
        await pg.evaluate(f"window.scrollTo(0,{y0})"); await pg.wait_for_timeout(150)
        if frm == 'home':
            await pg.tap('#homeBtn'); await pg.wait_for_timeout(500)

        # 2. Wieder öffnen: in Ruhelage, keine Reste von transform/Deckkraft
        ok, s = await at_rest(pg, sid, await opened(pg, sid, opener))
        check(ok and abs(s['top'] - rest['top']) < .5, f'{tag} reopened after swipe-close: at rest (top {s["top"]:.1f} vs {rest["top"]:.1f}, transform {s["tf"]!r}, backdrop {s["bo"]}, classes {s["cls"]})')

        # 3. Kurzer Zug federt zurück; nach oben nie über die Ruhelage
        m = await touch(cdp, line(cx, hy, cx + 2, hy + 50, 12), ms=420, hold=80, mid=lambda: sheet(pg, sid))
        await pg.wait_for_timeout(400)
        ok, s = await at_rest(pg, sid, rest)
        check('translate3d' in m['tf'] and ok and s['sh'] == sid and s['lock'], f'{tag} short drag (50px): followed ({m["tf"]}), springs back, sheet open at rest {ok}')
        m = await touch(cdp, line(cx, hy + 40, cx, hy - 60, 12), ms=300, mid=lambda: sheet(pg, sid))
        await pg.wait_for_timeout(350)
        ok, s = await at_rest(pg, sid, rest)
        check(m['tf'] == '' and abs(m['top'] - rest['top']) < .5 and ok, f'{tag} upward drag on the header: never above the rest position (mid top {m["top"]:.1f}, transform {m["tf"]!r}), still open {ok}')

        # 4. Schnelles kurzes Schnippen schließt
        await touch(cdp, line(cx, hy, cx, hy + 70, 4), ms=48)
        await pg.wait_for_timeout(450)
        s = await sheet(pg, sid)
        check(not s['open'] and s['sh'] is None and s['focus'] == opener and not s['lock'], f'{tag} fast short flick (70px in ~50ms) closes: open {s["open"]}, focus {s["focus"]}')

        # 5. Zug beginnt auf einem Knopf, kaum Bewegung: der Knopf löst aus (× in der Kopfzeile; im Inhalt Textgröße bzw. eine Etappe)
        await opened(pg, sid, opener)
        xb = await pg.evaluate(f"(()=>{{const r=$('{sid}').querySelector('.sheetX').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}})()")
        await touch(cdp, [(xb[0], xb[1]), (xb[0] + 2, xb[1] + 3), (xb[0] + 3, xb[1] + 5)], ms=60)
        await pg.wait_for_timeout(450)
        s = await sheet(pg, sid)
        check(not s['open'] and s['focus'] == opener, f'{tag} touch on × with 5px movement still closes: open {s["open"]}, focus {s["focus"]}')
        await opened(pg, sid, opener)
        if sid == 'opts':
            g0 = await pg.evaluate("document.documentElement.dataset.groesse")
            r = await pg.evaluate("(()=>{const r=document.querySelector('#optsBody button[data-groesse=\"gross\"]').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
            await touch(cdp, [(r[0], r[1]), (r[0] + 2, r[1] + 3), (r[0] + 3, r[1] + 6)], ms=60); await pg.wait_for_timeout(300)
            g1 = await pg.evaluate("document.documentElement.dataset.groesse"); s = await sheet(pg, sid)
            check(g0 == 'normal' and g1 == 'gross' and s['open'], f'{tag} touch on "large" with 6px downward movement still selects it ({g0}->{g1}), sheet stays open')
            await pg.evaluate("document.querySelector('#optsBody button[data-groesse=\"normal\"]').click()")
            # Schalter antippen schaltet
            t0 = await pg.evaluate("$('optSoundIn').checked")
            await pg.evaluate("$('optSound').scrollIntoView({block:'nearest'})"); await pg.wait_for_timeout(150)
            r = await pg.evaluate("(()=>{const r=$('optSound').querySelector('.tg').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
            await touch(cdp, [(r[0], r[1]), (r[0] + 1, r[1] + 2)], ms=40); await pg.wait_for_timeout(250)
            t1 = await pg.evaluate("$('optSoundIn').checked")
            await touch(cdp, [(r[0], r[1])], ms=10); await pg.wait_for_timeout(250)
            t2 = await pg.evaluate("$('optSoundIn').checked"); s = await sheet(pg, sid)
            check(t1 != t0 and t2 == t0 and s['open'], f'{tag} tapping the sound toggle toggles it ({t0}->{t1}->{t2}), sheet stays open')
        else:
            r = await pg.evaluate("(()=>{const b=$('legs').children[CARDS[idx][0]].getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2]})()")
            leg = await pg.evaluate("CARDS[idx][0]")
            await pg.evaluate("show(CARDS.findIndex(c=>c[0]===CARDS[idx][0])+3)"); await pg.wait_for_timeout(200)
            await touch(cdp, [(r[0], r[1]), (r[0] + 2, r[1] + 3), (r[0] + 3, r[1] + 6)], ms=60); await pg.wait_for_timeout(1000)
            s = await sheet(pg, sid); first = await pg.evaluate(f"CARDS.findIndex(c=>c[0]==={leg})")
            check(not s['open'] and s['idx'] == first and s['focus'] == opener, f'{tag} touch on a leg row with 6px movement still picks it (idx {s["idx"]}, want {first}), sheet closed')
            await pg.wait_for_timeout(500); await pg.evaluate(f"window.scrollTo(0,{y0})"); await pg.wait_for_timeout(200)
            await opened(pg, sid, opener)

        # 6. Inhalt nach unten gescrollt: Zug nach unten im Inhalt scrollt, statt zu schließen
        s = await sheet(pg, sid)
        bx = vw // 2; by = s['bodyTop'] + 70
        if s['scrollable']:
            await pg.evaluate(f"$('{sid}').querySelector('.sheetBody').scrollTop=1e5"); await pg.wait_for_timeout(200)
            st0 = (await sheet(pg, sid))['st']
            m = await touch(cdp, line(bx, by, bx + 3, by + 160, 20), ms=400, mid=lambda: sheet(pg, sid))
            await pg.wait_for_timeout(500)
            s = await sheet(pg, sid)
            check(st0 > 0 and s['st'] < st0 and s['open'] and m['tf'] == '' and abs(m['top'] - rest['top']) < .5, f'{tag} content scrolled down ({st0:.0f}px): downward drag in the body scrolls it ({st0:.0f}->{s["st"]:.0f}), sheet does not move, stays open')
        else:
            print(f'     {tag} settings content fits without scrolling here: "scrolled down" case not applicable')
        # 7. Inhalt ganz oben: derselbe Zug schließt
        await pg.evaluate(f"$('{sid}').querySelector('.sheetBody').scrollTop=0"); await pg.wait_for_timeout(200)
        a0 = await pg.evaluate(ART); yo = await pg.evaluate('shY')
        m = await touch(cdp, line(bx, by, bx + 3, by + rest['h'] * .45, 24), ms=550, mid=lambda: sheet(pg, sid))
        await pg.wait_for_timeout(450)
        s = await sheet(pg, sid); a1 = await pg.evaluate(ART)
        check('translate3d' in m['tf'] and not s['open'] and s['focus'] == opener and not s['lock'] and s['y'] == yo and a0 == a1,
              f'{tag} content at the top: downward drag in the body dismisses (mid {m["tf"]}), focus {s["focus"]}, scrollY {s["y"]} (before opening {yo}), pictures/fit untouched {a0 == a1}')
        # und hochwischen im Inhalt scrollt weiter normal (sofern es etwas zu scrollen gibt)
        await opened(pg, sid, opener)
        await pg.evaluate(f"$('{sid}').querySelector('.sheetBody').scrollTop=0"); await pg.wait_for_timeout(200)
        s0 = await sheet(pg, sid)
        await touch(cdp, line(bx, by + 160, bx, by, 20), ms=400); await pg.wait_for_timeout(500)
        s = await sheet(pg, sid)
        check(s['open'] and (s['st'] > 0 if s0['scrollable'] else True) and s['tf'] == '', f'{tag} upward drag in the body scrolls the content as before (scrollTop {s0["st"]:.0f}->{s["st"]:.0f}), sheet open')
        await pg.evaluate(f"$('{sid}').querySelector('.sheetBody').scrollTop=0"); await pg.wait_for_timeout(200)

        # 8. Waagerecht ziehen tut nichts (Kopfzeile und Inhalt)
        i0 = await pg.evaluate('idx')
        await touch(cdp, line(cx + 80, hy, cx - 60, hy + 12, 16), ms=300); await pg.wait_for_timeout(400)
        ok1, _ = await at_rest(pg, sid, rest)
        await touch(cdp, line(vw - 40, by, 40, by + 15, 16), ms=300); await pg.wait_for_timeout(400)
        ok2, s = await at_rest(pg, sid, rest)
        check(ok1 and ok2 and s['idx'] == i0 and s['sh'] == sid, f'{tag} horizontal drags on header and body: sheet stays open at rest ({ok1},{ok2}), card unchanged')

        # 9. ×, Hintergrund und Escape schließen weiter
        res = []
        for how in ('x', 'backdrop', 'escape'):
            if how != 'x': await opened(pg, sid, opener)
            if how == 'x': await pg.tap(f'#{sid} .sheetX')
            elif how == 'backdrop': await pg.mouse.click(vw // 2, 20)
            else: await pg.keyboard.press('Escape')
            await pg.wait_for_timeout(450)
            s = await sheet(pg, sid); res.append(not s['open'] and s['focus'] == opener and not s['lock'])
        check(all(res), f'{tag} ×, backdrop tap and Escape still close the sheet {res}')
        await ctx.close()

    # Dunkel: Griff sichtbar, Zug und Schließen wie hell
    ctx, pg = await page(412, 915, extra="localStorage.setItem('roadtrip-darstellung','dunkel')")
    cdp = await ctx.new_cdp_session(pg); await pg.evaluate(SPY)
    for sid in ('opts', 'jump'):
        rest = await opened(pg, sid, sid + 'Btn')
        g = await pg.evaluate(f"(()=>{{const e=$('{sid}').querySelector('.sheetGrab'),r=e.getBoundingClientRect(),c=getComputedStyle(e);return [document.documentElement.classList.contains('dark'),r.width,r.height,c.backgroundColor,c.opacity,e.getAttribute('aria-hidden'),e.textContent]}})()")
        await pg.screenshot(path=f'sheet-swipe-rest-{sid}-dark-412.png')
        a0 = await pg.evaluate(ART)
        cx = 136; hy = rest['headY']
        m = await touch(cdp, line(cx, hy, cx, hy + rest['h'] * .5, 30), ms=700, mid=lambda: sheet(pg, sid))
        await pg.wait_for_timeout(450)
        s = await sheet(pg, sid); a1 = await pg.evaluate(ART)
        check(g[0] and g[1] == 38 and g[2] == 4 and g[5] == 'true' and g[6] == '' and 0 < m['bo'] < 1 and not s['open'] and s['focus'] == sid + 'Btn' and a0 == a1,
              f'dark {sid}: handle {g}, mid-drag backdrop {m["bo"]:.2f}, closed by swipe, focus back, pictures untouched {a0 == a1}')
    await ctx.close()

    # Ohne Bewegung (prefers-reduced-motion): Ziehen geht, Schließen sofort ohne Hinausgleiten, Zurückfedern sofort
    ctx, pg = await page(412, 915, reduced_motion='reduce')
    cdp = await ctx.new_cdp_session(pg)
    rest = await opened(pg, 'opts', 'optsBtn'); hy = rest['headY']
    m = await touch(cdp, line(136, hy, 136, hy + 60, 12), ms=300, hold=60, mid=lambda: sheet(pg, 'opts'))
    await pg.wait_for_timeout(30)
    ok, s = await at_rest(pg, 'opts', rest)
    m2 = await touch(cdp, line(136, hy, 136, hy + rest['h'] * .5, 24), ms=500, mid=lambda: sheet(pg, 'opts'))
    await pg.wait_for_timeout(30)
    s2 = await sheet(pg, 'opts')
    check('translate3d' in m['tf'] and ok and 'translate3d' in m2['tf'] and not s2['open'] and s2['focus'] == 'optsBtn' and not s2['lock'],
          f'reduced motion: drag follows ({m["tf"]}), spring back immediate ({ok}), swipe-close immediate (open {s2["open"]} 30ms after release), focus {s2["focus"]}')
    await ctx.close()

    # Maus (Desktop) an der Kopfzeile: ziehen und loslassen schließt; kurzer Zug federt zurück und löst keinen Klick auf den Hintergrund aus
    ctx, pg = await page(412, 915)
    rest = await opened(pg, 'opts', 'optsBtn'); hy = rest['headY']
    await pg.mouse.move(136, hy); await pg.mouse.down()
    for k in range(1, 11): await pg.mouse.move(136, hy + 4 * k); await pg.wait_for_timeout(30)
    await pg.wait_for_timeout(150); await pg.mouse.up(); await pg.wait_for_timeout(400)
    ok, s = await at_rest(pg, 'opts', rest)
    await pg.mouse.move(136, hy); await pg.mouse.down()
    for k in range(1, 21): await pg.mouse.move(136, hy + 16 * k); await pg.wait_for_timeout(25)
    await pg.mouse.up(); await pg.wait_for_timeout(450)
    s2 = await sheet(pg, 'opts')
    check(ok and not s2['open'] and s2['focus'] == 'optsBtn', f'mouse drag on the header: short drag springs back, sheet open {ok}; long drag closes {not s2["open"]}')
    await ctx.close()

    # Browser ohne touch-action: pan-down (Safari): der Zug im Inhalt wird über touchmove festgehalten. Hier in Chromium nachgestellt.
    ctx, pg = await page(360, 640, extra="const _s=CSS.supports.bind(CSS);CSS.supports=(a,b)=>a==='touch-action'&&b==='pan-down'?false:_s(a,b)")
    cdp = await ctx.new_cdp_session(pg)
    rest = await opened(pg, 'jump', 'jumpBtn'); bx = 180; by = rest['bodyTop'] + 70
    pd = await pg.evaluate("[PD,$('jump').querySelector('.sheetBody').className]")
    await pg.evaluate("$('jump').querySelector('.sheetBody').scrollTop=200"); await pg.wait_for_timeout(150)
    await touch(cdp, line(bx, by, bx, by + 150, 20), ms=400); await pg.wait_for_timeout(450)
    s1 = await sheet(pg, 'jump')
    await pg.evaluate("$('jump').querySelector('.sheetBody').scrollTop=0"); await pg.wait_for_timeout(150)
    await touch(cdp, line(bx, by, bx, by + 260, 24), ms=500); await pg.wait_for_timeout(450)
    s2 = await sheet(pg, 'jump')
    check(pd[0] is False and 'top' not in pd[1] and s1['open'] and s1['st'] < 200 and not s2['open'] and s2['focus'] == 'jumpBtn',
          f'fallback without touch-action pan-down: scrolled body drag scrolls (200->{s1["st"]:.0f}, open {s1["open"]}), at top dismisses (open {s2["open"]})')
    await ctx.close()

    # Bildschirmfotos in Ruhelage mit Griff (hell und dunkel, beide Größen, beide Blätter)
    for vw, vh in ((360, 640), (412, 915)):
        for dark in (False, True):
            ctx, pg = await page(vw, vh, extra=("localStorage.setItem('roadtrip-darstellung','dunkel')" if dark else ''))
            for sid in ('opts', 'jump'):
                await opened(pg, sid, sid + 'Btn')
                lay = await pg.evaluate(f"""(()=>{{const d=$('{sid}'),g=d.querySelector('.sheetGrab').getBoundingClientRect(),x=d.querySelector('.sheetX').getBoundingClientRect(),h=d.querySelector('h3').getBoundingClientRect(),t=d.querySelector('.sheetTop').getBoundingClientRect(),r=d.getBoundingClientRect();
                  return {{gap:+(x.top-g.bottom).toFixed(1),apart:g.right<x.left&&g.bottom<=h.top+4,centred:Math.abs((g.left+g.right)/2-(r.left+r.right)/2)<1,inside:g.top>=r.top,headH:t.height}}}})()""")
                check(lay['apart'] and lay['centred'] and lay['inside'] and lay['gap'] >= 0, f'{vw}x{vh} {"dark" if dark else "light"} {sid}: handle centred at the top, clear of × and title {lay}')
                await pg.screenshot(path=f'sheet-swipe-rest-{sid}-{"dark" if dark else "light"}-{vw}.png')
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
            await ctx.close()

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []; foreign = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(vw=412, vh=915, lang='en', card=300, extra='', **kw):
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles', **kw)
            ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
            kc = '' if card is None else f"localStorage.setItem('roadtrip-karte','{card}')"
            await ctx.add_init_script(f"if(!sessionStorage.x){{sessionStorage.x=1;localStorage.setItem('roadtrip-sprache','{lang}');{kc}}};{extra}")
            pg = await ctx.new_page()
            await pg.clock.set_fixed_time(NOON)
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            await pg.goto(PAGE); await pg.wait_for_timeout(900)
            return ctx, pg
        state = "[SH&&SH.id,$('jump').open,$('opts').open,document.activeElement&&document.activeElement.id,scrollY,idx]"

        # --- Öffnen und Schließen auf drei Wegen, Fokus zurück, Scrollposition, Bilder unberührt ---
        ctx, pg = await page()
        await pg.evaluate(SPY)
        y0 = await pg.evaluate("Math.min(90,document.documentElement.scrollHeight-innerHeight)")
        for sid in ('opts', 'jump'):
            for how in ('x', 'backdrop', 'escape'):
                await pg.evaluate(f"window.scrollTo(0,{y0})"); await pg.wait_for_timeout(150)
                a0 = await pg.evaluate(ART)
                await pg.tap(f'#{sid}Btn'); await pg.wait_for_timeout(400)
                op = await pg.evaluate(state)
                inside = await pg.evaluate(f"$('{sid}').contains(document.activeElement)")
                if how == 'x': await pg.tap(f'#{sid} .sheetX')
                elif how == 'backdrop': await pg.mouse.click(206, 30)
                else: await pg.keyboard.press('Escape')
                await pg.wait_for_timeout(450)
                cl = await pg.evaluate(state); a1 = await pg.evaluate(ART)
                check(op[0] == sid and inside and cl[0] is None and not cl[1] and not cl[2] and cl[3] == sid + 'Btn' and cl[4] == y0 == op[4] and a0 == a1,
                      f'{sid} sheet: open {op[:2+1]} focus inside {inside}; close by {how}: {cl[:4]} scrollY {op[4]}->{cl[4]} (want {y0}); pictures/fit untouched {a0 == a1}')

        # --- Kein Blättern hinter dem offenen Blatt: waagerecht wischen und Pfeiltasten ---
        cdp = await ctx.new_cdp_session(pg)
        for sid in ('opts', 'jump'):
            await pg.tap(f'#{sid}Btn'); await pg.wait_for_timeout(400)
            i0 = await pg.evaluate('idx')
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 340, 'y': 760}]})
            for k in range(1, 13):
                await asyncio.sleep(0.015)
                await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 340 - 22 * k, 'y': 760}]})
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            await pg.wait_for_timeout(500)
            i1 = await pg.evaluate('idx')
            await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowRight'); await pg.keyboard.press('ArrowLeft'); await pg.wait_for_timeout(500)
            i2 = await pg.evaluate('idx'); still = await pg.evaluate(f"SH===$('{sid}')")
            check(i0 == i1 == i2 and still, f'{sid} sheet open: horizontal drag and arrow keys leave the card alone ({i0},{i1},{i2}), sheet still open {still}')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)

        # --- Sprachwechsel im offenen Einstellungsblatt ---
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(400)
        await pg.tap('#optsBody button[data-sprache="de"]'); await pg.wait_for_timeout(500)
        de = await pg.evaluate("[SH&&SH.id,$('optsH').textContent,$('opts').querySelector('.sheetX').getAttribute('aria-label'),$('optTextSizeL').textContent,$('optSound').textContent,$('day').textContent,$('optsBtn').textContent]")
        check(de[0] == 'opts' and de[1] == 'Einstellungen' and de[2] == 'Schließen' and de[3] == 'Schriftgröße' and de[4] == 'Ton und Vibration bei neuer Karte' and de[5].startswith('Etappe ') and de[6] == 'Einstellungen',
              f'language switch inside the open sheet updates sheet and card behind: {de}')
        await pg.screenshot(path='sheet-settings-de.png')
        await pg.tap('#optsBody button[data-sprache="en"]'); await pg.wait_for_timeout(400)
        en = await pg.evaluate("[SH&&SH.id,$('optsH').textContent,$('opts').querySelector('.sheetX').getAttribute('aria-label'),$('day').textContent]")
        check(en[0] == 'opts' and en[1] == 'Settings' and en[2] == 'Close' and en[3].startswith('Leg '), f'and back to English: {en}')
        await pg.screenshot(path='sheet-settings-en.png')
        # Schriftgröße im offenen Blatt: Karte dahinter passt sich an, Blatt bleibt offen
        await pg.tap('#optsBody button[data-groesse="sehrgross"]'); await pg.wait_for_timeout(400)
        fs = await pg.evaluate("[SH&&SH.id,document.documentElement.dataset.groesse,(()=>{const t=$('text').getBoundingClientRect(),b=$('bar').getBoundingClientRect();return t.bottom<=b.top})()]")
        await pg.tap('#optsBody button[data-groesse="normal"]'); await pg.wait_for_timeout(300)
        check(fs == ['opts', 'sehrgross', True], f'changing a setting keeps the sheet open and the card fits behind it: {fs}')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)

        # --- Etappenliste: aktuelle Etappe sichtbar, Wählen schließt und zeigt die erste Karte der Etappe ---
        await pg.evaluate("window.scrollTo(0,80)"); await pg.wait_for_timeout(150)
        await pg.tap('#jumpBtn'); await pg.wait_for_timeout(400)
        vis = await pg.evaluate("(()=>{const c=$('legs').querySelector('.cur'),r=c.getBoundingClientRect(),q=$('jump').querySelector('.sheetBody').getBoundingClientRect();return [[...$('legs').children].indexOf(c),CARDS[idx][0],r.top>=q.top&&r.bottom<=q.bottom]})()")
        check(vis[0] == vis[1] and vis[2], f'leg sheet opens with the current leg marked and visible: {vis}')
        await pg.screenshot(path='sheet-legs-en.png')
        await pg.evaluate("$('legs').children[15].scrollIntoView({block:'center'})"); await pg.wait_for_timeout(150)
        await pg.tap('#legs button:nth-child(16)'); await pg.wait_for_timeout(1100)
        pk = await pg.evaluate("[SH,$('jump').open,idx,CARDS.findIndex(c=>c[0]===15),scrollY,document.activeElement.id]")
        check(pk[0] is None and not pk[1] and pk[2] == pk[3] and pk[4] == 0 and pk[5] == 'jumpBtn', f'picking leg 16 closes the sheet and shows its first card, page at top: {pk}')
        await ctx.close()

        # --- Höhe ≤ 85 % und Etappenliste bis zur letzten Etappe scrollbar ---
        for vw, vh in ((412, 915), (360, 640)):
            ctx, pg = await page(vw, vh)
            for sid in ('opts', 'jump'):
                await pg.tap(f'#{sid}Btn'); await pg.wait_for_timeout(400)
                h = await pg.evaluate(f"$('{sid}').getBoundingClientRect().height")
                last = True
                if sid == 'jump':
                    last = await pg.evaluate("(()=>{const q=$('jump').querySelector('.sheetBody');q.scrollTop=q.scrollHeight;const r=$('legs').lastElementChild.getBoundingClientRect(),s=q.getBoundingClientRect();return r.bottom<=s.bottom+1&&r.top>=s.top})()")
                    await pg.wait_for_timeout(100)
                check(h <= 0.85 * vh + 1 and last, f'{vw}x{vh} {sid} sheet height {h:.0f} <= {0.85 * vh:.0f}' + (f', last leg reachable {last}' if sid == 'jump' else ''))
                if (vw, sid) == (360, 'opts'): await pg.screenshot(path='sheet-settings-en-360.png')
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
            await ctx.close()

        # --- Die beiden Links unter der Karte: eine Zeile, nicht überlappend, nicht abgeschnitten, ≥ 44 px hoch, Größe unabhängig von der Textgröße ---
        ROW = """(()=>{const r=e=>e.getBoundingClientRect(),j=r($('jumpBtn')),o=r($('optsBtn')),d=r(document.querySelector('.lnks>.dot')),w=document.documentElement.clientWidth;
          return {one:Math.abs(j.top-o.top)<1&&Math.abs(d.top+d.height/2-(j.top+j.height/2))<2,order:j.right<=d.left+.5&&d.right<=o.left+.5,
            inside:j.left>=0&&o.right<=w&&$('jumpBtn').scrollWidth<=$('jumpBtn').clientWidth+1&&$('optsBtn').scrollWidth<=$('optsBtn').clientWidth+1,
            tall:j.height>=44&&o.height>=44,fs:getComputedStyle($('jumpBtn')).fontSize+'/'+getComputedStyle($('optsBtn')).fontSize,
            dot:document.querySelector('.lnks>.dot').getAttribute('aria-hidden'),after:$('jump').compareDocumentPosition(document.querySelector('.lnks'))&2}})()"""
        for vw, vh in ((412, 915), (360, 640)):
            for lang in ('en', 'de'):
                for size in ('normal', 'sehrgross'):
                    ctx, pg = await page(vw, vh, lang)
                    await pg.evaluate(f"document.documentElement.setAttribute('data-groesse','{size}');fit()"); await pg.wait_for_timeout(150)
                    r = await pg.evaluate(ROW)
                    check(r['one'] and r['order'] and r['inside'] and r['tall'] and r['fs'] == '22px/22px' and r['dot'] == 'true' and r['after'],
                          f'{vw}x{vh} {lang} text {size}: both links on one row, no overlap or clipping, >= 44px, 22px: {r}')
                    await ctx.close()

        # --- Deutsch: Bildschirmfoto der Etappenliste ---
        ctx, pg = await page(lang='de')
        await pg.tap('#jumpBtn'); await pg.wait_for_timeout(400)
        await pg.screenshot(path='sheet-legs-de.png')
        await ctx.close()

        # --- Ohne Bewegung (prefers-reduced-motion): sofort offen und zu ---
        ctx, pg = await page(reduced_motion='reduce')
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(50)
        o = await pg.evaluate("SH&&SH.id")
        await pg.tap('#opts .sheetX'); await pg.wait_for_timeout(50)
        check(o == 'opts' and await pg.evaluate('SH') is None, 'reduced motion: opens and closes without waiting')
        await ctx.close()

        # --- Startseite: Einstellungs-Link unter der Sprachzeile, öffnet dasselbe Blatt ---
        HL = """(()=>{const r=e=>e.getBoundingClientRect(),h=$('optsHome'),b=r(h),l=r(document.querySelector('#home .lang')),w=document.documentElement.clientWidth;
          return {home:document.body.classList.contains('home'),text:h.textContent,below:b.top>=l.bottom-.5,tall:b.height>=44,inside:b.left>=0&&b.right<=w&&h.scrollWidth<=h.clientWidth+1,
            centred:(()=>{const s=r($('shareHome'));return Math.abs((b.left+s.right)/2-w/2)<2&&Math.abs(s.top-b.top)<1})(),haspopup:h.getAttribute('aria-haspopup')}})()"""   # centred: die Zeile „Einstellungen · Teilen“ als Ganzes mittig
        HS = "[SH&&SH.id,$('opts').open,document.activeElement&&document.activeElement.id,document.documentElement.classList.contains('lock'),scrollY,document.body.classList.contains('home')]"
        for vw, vh in ((412, 915), (360, 640)):
            for lang, want in (('en', 'Settings'), ('de', 'Einstellungen')):
                ctx, pg = await page(vw, vh, lang, card=None)
                r = await pg.evaluate(HL)
                check(r['home'] and r['text'] == want and r['below'] and r['tall'] and r['inside'] and r['centred'] and r['haspopup'] == 'dialog',
                      f'{vw}x{vh} {lang} start screen: settings link "{want}" below the language line, >= 44px, inside, centred: {r}')
                for how in ('x', 'backdrop', 'escape'):
                    await pg.evaluate("window.scrollTo(0,0)"); await pg.wait_for_timeout(150)
                    await pg.tap('#optsHome'); await pg.wait_for_timeout(400)
                    op = await pg.evaluate(HS); inside = await pg.evaluate("$('opts').contains(document.activeElement)")
                    if how == 'x': await pg.tap('#opts .sheetX')
                    elif how == 'backdrop': await pg.mouse.click(vw // 2, 30)
                    else: await pg.keyboard.press('Escape')
                    await pg.wait_for_timeout(450)
                    cl = await pg.evaluate(HS)
                    check(op[0] == 'opts' and op[1] and inside and op[3] and op[5] and cl[0] is None and not cl[1] and cl[2] == 'optsHome' and not cl[3] and cl[4] == op[4] and cl[5],
                          f'{vw}x{vh} {lang} start screen: sheet opens {op}, focus inside {inside}; close by {how}: {cl} (focus back on the link, lock released, scroll position kept, still home)')
                if (vw, lang) == (360, 'de'):
                    await pg.tap('#optsHome'); await pg.wait_for_timeout(400); await pg.screenshot(path='sheet-home-settings-de-360.png')
                    await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
                await ctx.close()

        # Änderungen im Blatt wirken sofort auf der Startseite (Sprache, Schrift, Textgröße, Darstellung, Ton)
        ctx, pg = await page(card=None)
        await pg.tap('#optsHome'); await pg.wait_for_timeout(400)
        for sel in ('#optsBody button[data-sprache="de"]', '#optsBody button[data-schrift="druck"]', '#optsBody button[data-groesse="gross"]', '#optsBody button[data-darstellung="dunkel"]', '#optSound .tg'):
            await pg.tap(sel); await pg.wait_for_timeout(250)
        ch = await pg.evaluate("""[SH&&SH.id,$('go').textContent,$('optsHome').textContent,document.documentElement.lang,getComputedStyle($('go')).fontFamily.indexOf('Caveat')<0,
          document.documentElement.dataset.groesse,document.documentElement.classList.contains('dark'),localStorage.getItem('roadtrip-ton'),document.body.classList.contains('home')]""")
        await pg.screenshot(path='sheet-home-settings-changed.png')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
        fo = await pg.evaluate("document.activeElement.id")
        check(ch == ['opts', 'Los geht’s', 'Einstellungen', 'de', True, 'gross', True, '1', True] and fo == 'optsHome',
              f'changes made from the start screen apply there at once, sheet stays open: {ch}, focus after close {fo}')
        await pg.reload(); await pg.wait_for_timeout(700)
        rl = await pg.evaluate("[document.body.classList.contains('home'),$('go').textContent,getComputedStyle($('go')).fontFamily.indexOf('Caveat')<0,document.documentElement.classList.contains('dark')]")
        check(rl == [True, 'Los geht’s', True, True], f'and they survive a reload on the start screen: {rl}')
        await ctx.close()

        # --- Ohne showModal: Inhalt klappt wie früher unter der Karte auf ---
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, timezone_id='America/Los_Angeles')
        await ctx.add_init_script("try{HTMLDialogElement.prototype.showModal=undefined}catch(e){};localStorage.setItem('roadtrip-karte','300')")
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); await pg.clock.set_fixed_time(NOON)
        await pg.goto(PAGE); await pg.wait_for_timeout(700)
        await pg.click('#optsBtn'); await pg.wait_for_timeout(200)
        fb = await pg.evaluate("[$('opts').open,$('optsBody').getBoundingClientRect().height>200,getComputedStyle($('opts')).position,$('opts').getBoundingClientRect().top>=document.querySelector('.lnks').getBoundingClientRect().bottom]")
        await pg.click('#optsBody button[data-groesse="gross"]'); await pg.wait_for_timeout(200)
        fb.append(await pg.evaluate("document.documentElement.dataset.groesse"))
        await pg.click('#optsBtn'); await pg.wait_for_timeout(200)
        fb.append(await pg.evaluate("$('opts').open"))
        check(fb == [True, True, 'static', True, 'gross', False], f'fallback without showModal: settings open inline below the link row, usable, close again {fb}')
        await pg.click('#jumpBtn'); await pg.wait_for_timeout(200)
        fj = await pg.evaluate("[$('jump').open,$('jump').getBoundingClientRect().top>=document.querySelector('.lnks').getBoundingClientRect().bottom,Math.abs($('jumpBtn').getBoundingClientRect().top-$('optsBtn').getBoundingClientRect().top)<1]")
        check(fj == [True, True, True], f'fallback: leg list opens inline below the row, row stays one line {fj}')
        await ctx.close()

        # Ersatz ohne showModal auf der Startseite: Einstellungen klappen unter dem Link auf und wieder zu
        ctx = await b.new_context(viewport={'width': 360, 'height': 640}, timezone_id='America/Los_Angeles')
        await ctx.add_init_script("try{HTMLDialogElement.prototype.showModal=undefined}catch(e){}")
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); await pg.clock.set_fixed_time(NOON)
        await pg.goto(PAGE); await pg.wait_for_timeout(700)
        await pg.click('#optsHome'); await pg.wait_for_timeout(200)
        fh = await pg.evaluate("[document.body.classList.contains('home'),$('opts').open,$('optsBody').getBoundingClientRect().height>200,getComputedStyle($('opts')).position,$('opts').getBoundingClientRect().top>=$('optsHome').getBoundingClientRect().bottom,$('opts').getBoundingClientRect().right<=document.documentElement.clientWidth]")
        await pg.click('#optsBody button[data-schrift="druck"]'); await pg.wait_for_timeout(200)
        fh.append(await pg.evaluate("getComputedStyle($('go')).fontFamily.indexOf('Caveat')<0"))
        await pg.click('#optsHome'); await pg.wait_for_timeout(200)
        fh.append(await pg.evaluate("$('opts').open"))
        check(fh == [True, True, True, 'static', True, True, True, False], f'fallback without showModal on the start screen: settings open inline below the link, work, close again {fh}')
        await ctx.close()

        await swipe_down(b, page, check, errs)

        check(not foreign, f'no external requests {foreign[:3]}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
