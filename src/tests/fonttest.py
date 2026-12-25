import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, sys
from playwright.async_api import async_playwright
# Schrift-Test: Handschrift oder Druckschrift gilt für die ganze Seite (Startseite, Karte, Titel über dem Bild, Leiste, „Wo sind wir?“,
# Hinweis, beide Blätter); nur die zwei Schriftknöpfe zeigen immer ihre eigene Schrift. Gilt schon beim ersten Bild nach dem Neuladen.
# Nichts ragt waagerecht aus seinem Kasten oder aus dem Bildschirm (360×640 und 412×915, Deutsch und Englisch, alle Textgrößen,
# dazu eine breite Ersatz-Druckschrift wie auf Android: Georgia statt Iowan). Leiste gleich hoch in beiden Schriften. Keine Fehler, keine fremden Anfragen.
# Schreibt Bildschirmfotos font-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/fonttest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE
NOON = '2026-12-22T21:00:00Z'

# Stellvertreter je Bereich
HOME = ['#home .big', '#home .sub', '#go', '#gpsHome', '#home .how', '#home .lang button', '#optsHome', '#shareHome']
CARD = ['#homeBtn', '#day', '#leg', '#where', '#cat', '#title', '#text', '#gps', '#stat', '#jumpBtn', '#optsBtn', '#prev', '#next']
OPTS = ['#optsH', '#optTextSizeL', '#optsBody button[data-sprache="de"]', '#optsBody button[data-groesse="sehrgross"]', '#optsBody button[data-darstellung="auto"]', '#optSound .tl']
JUMP = ['#jumpH', '#legs button', '#legs small']
FAM = "(sels=>sels.map(s=>{const e=document.querySelector(s);return e?getComputedStyle(e).fontFamily.split(',')[0].replace(/\"/g,''):'missing '+s}))"
# Waagerecht: jedes sichtbare Element im Bereich bleibt im Bildschirm, Knöpfe und Blöcke laufen nicht über (scrollWidth)
OVER = """(root=>{const w=document.documentElement.clientWidth,bad=[];
 for(const e of document.querySelectorAll(root+','+root+' *')){if(!(e.offsetParent||e.closest('dialog[open]'))||e.closest('svg')||e.closest('.arw>.sr'))continue;   // .arw>.sr: unsichtbarer Text „→“ (1×1 px, abgeschnitten mit Absicht)
  const r=e.getBoundingClientRect();if(!r.width)continue;const cs=getComputedStyle(e);
  if(r.left<-.5||r.right>w+.5)bad.push((e.id||e.className||e.tagName)+' x '+Math.round(r.left)+'..'+Math.round(r.right));
  if(e.clientWidth&&cs.display!=='inline'&&e.scrollWidth>e.clientWidth+1&&cs.overflowX!=='auto')bad.push((e.id||e.className||e.tagName)+' sw '+e.scrollWidth+'>'+e.clientWidth)}
 return bad})"""
# Knöpfe, die einzeilig bleiben sollen: Höhe nicht über eine Zeile hinaus
ONE = "(sels=>sels.filter(s=>{const e=document.querySelector(s);if(!e)return true;const cs=getComputedStyle(e),lh=parseFloat(cs.lineHeight)||parseFloat(cs.fontSize)*1.3;return e.scrollHeight>Math.max(e.clientHeight,48)+1||e.getBoundingClientRect().height>Math.max(52,lh*1.6+14)}))"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []; foreign = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(vw=412, vh=915, lang='en', font='hand', size='normal', card=300):
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles')
            ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
            kc = '' if card is None else f"localStorage.setItem('roadtrip-karte','{card}');"
            # Merkt sich, welche Schrift gilt, sobald die Startseite geparst wird (vor den Skripten unten im Body)
            await ctx.add_init_script(f"""if(!sessionStorage.x){{sessionStorage.x=1;localStorage.setItem('roadtrip-sprache','{lang}');localStorage.setItem('roadtrip-schrift','{font}');localStorage.setItem('roadtrip-groesse','{size}');{kc}}}
              new MutationObserver((m,o)=>{{if(document.getElementById('home')){{window.__early=document.documentElement.getAttribute('data-schrift');o.disconnect()}}}}).observe(document,{{childList:true,subtree:true}})""")
            pg = await ctx.new_page()
            await pg.clock.set_fixed_time(NOON)
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            await pg.goto(PAGE); await pg.wait_for_timeout(700)
            return ctx, pg
        async def fam(pg, sels): return await pg.evaluate(FAM, sels)
        async def sheet(pg, sid, opener):
            await pg.click(opener); await pg.wait_for_timeout(450)
        async def close(pg):
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
        want = {'hand': 'Caveat', 'druck': 'Iowan Old Style'}

        # --- Umschalten im Blatt: alles wechselt, auch hinter dem offenen Blatt; nur die Schriftknöpfe bleiben bei ihrer Schrift ---
        ctx, pg = await page()
        before = await fam(pg, CARD)
        await sheet(pg, 'opts', '#optsBtn')
        bo = await fam(pg, OPTS)
        await pg.click('#optsBody button[data-schrift="druck"]'); await pg.wait_for_timeout(300)
        after = await fam(pg, CARD); ao = await fam(pg, OPTS)
        prev = await fam(pg, ['#optsBody button[data-schrift="hand"]', '#optsBody button[data-schrift="druck"]'])
        await pg.screenshot(path='font-settings-druck.png')
        check(set(before + bo) == {'Caveat'} and set(after + ao) == {'Iowan Old Style'}, f'card, bar and settings sheet switch from Caveat to the print font: {before + bo} -> {after + ao}')
        check(prev == ['Caveat', 'Iowan Old Style'], f'the two font buttons keep previewing their own font: {prev}')
        # Hinweis-Pille „Zurück zum Standort“
        await close(pg)
        await pg.evaluate("here={leg:CARDS[idx][0],km:CARDS[idx][1]+40,d:1};delete $('notice').dataset.k;notice()"); await pg.wait_for_timeout(200)
        pill = await fam(pg, ['#pillBack'])
        check(pill == ['Iowan Old Style'], f'notice pill uses the chosen font: {pill}')
        await sheet(pg, 'jump', '#jumpBtn')
        jf = await fam(pg, JUMP)
        await pg.screenshot(path='font-legs-druck.png')
        check(set(jf) == {'Iowan Old Style'}, f'leg sheet uses the chosen font: {jf}')
        await close(pg)
        await pg.evaluate("$('homeBtn').click()"); await pg.wait_for_timeout(500)
        hf = await fam(pg, HOME)
        check(set(hf) == {'Iowan Old Style'}, f'start screen uses the chosen font: {hf}')
        # Neu laden: gilt schon, bevor die Skripte im Body laufen
        await pg.reload(); await pg.wait_for_timeout(700)
        rl = [await pg.evaluate("window.__early"), await pg.evaluate("localStorage.getItem('roadtrip-schrift')")] + await fam(pg, HOME + CARD[:1])
        check(rl[0] == 'druck' and rl[1] == 'druck' and set(rl[2:]) == {'Iowan Old Style'}, f'after reload the print font applies from the first paint (attribute set while the start screen is parsed): {rl}')
        # Zurück zur Handschrift, vom Startbildschirm aus
        await pg.evaluate("$('homeBtn').click()"); await pg.wait_for_timeout(500)
        await pg.click('#optsHome'); await pg.wait_for_timeout(450)
        await pg.click('#optsBody button[data-schrift="hand"]'); await pg.wait_for_timeout(300)
        back = await fam(pg, HOME + OPTS)
        await close(pg)
        check(set(back) == {'Caveat'}, f'and back to handwriting from the start screen: {back}')
        await ctx.close()

        # --- Leiste gleich hoch in beiden Schriften (fit() rechnet mit ihr) ---
        bars = {}
        for font in ('hand', 'druck'):
            ctx, pg = await page(360, 640, 'de', font)
            bars[font] = await pg.evaluate("[$('bar').offsetHeight,$('prev').offsetHeight,$('next').offsetHeight]")
            await ctx.close()
        check(bars['hand'] == bars['druck'], f'bottom bar height is the same with either font: {bars}')

        # --- Nichts ragt waagerecht hinaus: Startseite, Karte (mit Hinweis), beide Blätter ---
        for vw, vh in ((360, 640), (412, 915)):
            for lang in ('en', 'de'):
                for font in ('hand', 'druck', 'wide'):
                    for size in (('normal', 'gross', 'sehrgross') if vw == 360 else ('normal', 'sehrgross')):
                        ctx, pg = await page(vw, vh, lang, 'hand' if font == 'hand' else 'druck', size, card=None)
                        if font == 'wide':
                            await pg.evaluate("document.documentElement.style.setProperty('--print','Georgia,serif')")
                        bad = {}
                        bad['home'] = await pg.evaluate(OVER, '#home')
                        await pg.click('#optsHome'); await pg.wait_for_timeout(450)
                        bad['opts@home'] = await pg.evaluate(OVER, '#opts')
                        await close(pg)
                        await pg.click('#go'); await pg.wait_for_timeout(500)
                        await pg.evaluate("manual(300);here={leg:CARDS[idx][0],km:CARDS[idx][1]+40,d:1};delete $('notice').dataset.k;notice()"); await pg.wait_for_timeout(300)
                        bad['card'] = await pg.evaluate(OVER, '#card')
                        bad['title'] = await pg.evaluate(OVER, 'h1')
                        one = await pg.evaluate(ONE, ['#prev', '#next', '#jumpBtn', '#optsBtn', '#gps', '#pillBack', '#homeBtn'])
                        fitok = await pg.evaluate("$('text').getBoundingClientRect().bottom<=$('bar').getBoundingClientRect().top")
                        for sid in ('opts', 'jump'):
                            await pg.click(f'#{sid}Btn'); await pg.wait_for_timeout(450)
                            bad[sid] = await pg.evaluate(OVER, '#' + sid)
                            if sid == 'opts':
                                one += await pg.evaluate(ONE, ['#optsBody button[data-sprache="de"]', '#optsBody button[data-groesse="sehrgross"]', '#optsBody button[data-schrift="hand"]', '#optsBody button[data-schrift="druck"]', '#optsBody button[data-darstellung="auto"]', '#optsBody button[data-darstellung="dunkel"]', '#opts .sheetX'])
                            await close(pg)
                        bad = {k: v for k, v in bad.items() if v}
                        check(not bad and not one and fitok, f'{vw}x{vh} {lang} {font} {size}: nothing overflows horizontally {bad}, one-line buttons stay one line {one}, card text above the bar {fitok}')
                        if (vw, lang, font, size) == (360, 'de', 'wide', 'sehrgross'): await pg.screenshot(path='font-card-wide-de-360.png')
                        await ctx.close()

        # --- Bildschirmfotos: Startseite in beiden Schriften ---
        for font in ('hand', 'druck'):
            ctx, pg = await page(360, 640, 'en', font, card=None)
            await pg.screenshot(path=f'font-home-{font}-360.png'); await ctx.close()

        check(not foreign, f'no external requests {foreign[:3]}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
