import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, sys
from playwright.async_api import async_playwright
# Blatt-Test: Etappenliste und Einstellungen als Blatt von unten. Öffnen/Schließen (×, Hintergrund, Escape), Fokus, Scrollposition,
# keine Bildneuzeichnung, Sprachwechsel im offenen Blatt, Etappe wählen, kein Blättern hinter dem Blatt, Höhe, Ersatz ohne showModal.
# Dazu der Einstellungs-Link auf der Startseite (öffnet dasselbe Blatt, Fokus zurück, Änderungen wirken sofort auf der Startseite, Ersatz ohne showModal).
# Uhr fest (Los Angeles 13:00): mit der echten Uhr kann die Tageszeit mitten im Test eine Stufe weiterspringen; dann malt das Antippen
# (pointerdown bereitet die Nachbarkarten vor) die Nachbarbilder neu, und „pictures/fit untouched“ schlug sporadisch fehl.
# Schreibt Bildschirmfotos sheet-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/sheettest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE
NOON = '2026-12-22T21:00:00Z'

# Zählt Bildneuzeichnungen und Einpassläufe, merkt sich den Zustand der Bildebenen
SPY = """(()=>{window.__art=0;const _sa=setArt;window.setArt=function(S,a){const r=_sa(S,a);window.__art+=r;return r};return 0})()"""
ART = "[window.__art,fitGen,[ART.c,ART.p,ART.n].map(S=>S.style.height+'|'+S.getAttribute('viewBox')+'|'+S._h.length).join(' ')]"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []; foreign = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(vw=412, vh=915, lang='en', card=300, **kw):
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles', **kw)
            ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
            kc = '' if card is None else f"localStorage.setItem('roadtrip-karte','{card}')"
            await ctx.add_init_script(f"if(!sessionStorage.x){{sessionStorage.x=1;localStorage.setItem('roadtrip-sprache','{lang}');{kc}}}")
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
            centred:Math.abs((b.left+b.right)/2-w/2)<2,haspopup:h.getAttribute('aria-haspopup')}})()"""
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

        check(not foreign, f'no external requests {foreign[:3]}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
