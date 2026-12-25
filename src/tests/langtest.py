import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, sys, random
from playwright.async_api import async_playwright
# Sprachtest: Vorgabe Englisch, kein deutscher Text auf der englischen Seite, Umschalten (Einstellungen und Startseite), bleibt nach Neuladen,
# Karten passen in beiden Sprachen über die Leiste, Nachbarkarten nach dem Umschalten in der neuen Sprache.
# Aufruf: python3 src/tests/langtest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE

# Sichtbarer Text der Seite ohne Kartentitel und -text (die kommen aus den Kartendateien, nicht aus TX), dazu Seitentitel und aria-labels
SCAN = """(home)=>{const r=document.body.cloneNode(true);r.querySelectorAll('script,style,h2,.text').forEach(e=>e.remove());
 if(home)r.querySelectorAll('#card').forEach(e=>e.remove());else r.querySelectorAll('#home').forEach(e=>e.remove());
 return [document.title,r.textContent,...[...r.querySelectorAll('[aria-label]')].map(e=>e.getAttribute('aria-label'))].join(' | ')}"""
# Deutsche Wörter, die auf einer englischen Seite nie vorkommen dürfen: alle Texte aus TX.de, die sich vom Englischen unterscheiden,
# deutsche Monate, Rubriken, Wegpunkte und Bausteine der Kopfzeilen
GERMAN = """(()=>{const o=[];for(const k in TX.de){const d=TX.de[k],e=TX.en[k];if(typeof d==='string'&&d!==e&&d.trim().length>2)o.push(d.trim())}
 TX.de.mon.forEach((m,i)=>{if(m!==TX.en.mon[i])o.push(m)});Object.keys(CAT.de).forEach(k=>o.push(CAT.de[k]));
 LEGS.forEach(L=>L.p.forEach(q=>{if(q[4])o.push(q[0])}));
 o.push('Etappe','Karte',' von ','bei ','hinter ','verpasst','Ihr seid','Nächste','Kuriositäten','zurück','weiter','Mai','Juni');return [...new Set(o)]})()"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        errs = []
        async def page(ctx):
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            return pg
        async def german_in(pg, home):
            words = await pg.evaluate(GERMAN); txt = await pg.evaluate(SCAN, home)
            return [w for w in words if w in txt]

        # --- Frisches Profil: Englisch ---
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2)
        pg = await page(ctx)
        await pg.goto(PAGE); await pg.wait_for_timeout(600)
        lang = await pg.evaluate('[LANG,document.documentElement.lang,document.title,$("go").textContent]')
        check(lang == ['en', 'en', 'Roadtrip Cards', 'Let’s go'], f'fresh profile is English: {lang}')
        g = await german_in(pg, True)
        check(not g, f'start screen (English): no German UI text {g}')
        await pg.screenshot(path='lang-home-en.png')
        # Karte, Einstellungen und Etappenliste offen, Hinweis auf verpasste Karten, Statuszeile
        await pg.click('#go'); await pg.wait_for_timeout(500)
        await pg.evaluate("show(300);onPos({coords:{latitude:57.25,longitude:-122.72}});here=null;missed=[301,302];notice();openSheet('opts')")
        await pg.wait_for_timeout(800)
        g = await german_in(pg, False)
        check(not g, f'card + settings + leg list + notice + status (English): no German UI text {g}')
        hdr = await pg.evaluate("[$('day').textContent,$('where').textContent,$('cat').textContent,$('notice').textContent]")
        check(hdr[0].startswith('Leg ') and ' of ' in hdr[1] and 'missed' in hdr[3], f'English card header: {hdr}')
        await pg.evaluate("missed=[];notice();closeSheet()"); await pg.wait_for_timeout(500)
        await pg.evaluate("window.scrollTo(0,0);show(120)"); await pg.wait_for_timeout(500)
        await pg.screenshot(path='lang-card-en.png')

        # --- Umschalten in den Einstellungen ---
        await pg.click('#optsBtn'); await pg.wait_for_timeout(400)
        await pg.click('#optsBody button[data-sprache="de"]'); await pg.wait_for_timeout(500)
        de = await pg.evaluate("[LANG,document.documentElement.lang,$('day').textContent,$('where').textContent,$('prev').textContent,$('optsH').textContent,$('gpsT').textContent]")
        check(de[0] == 'de' and de[1] == 'de' and de[2].startswith('Etappe ') and ' von ' in de[3] and de[4] == '‹ zurück' and de[5] == 'Einstellungen' and de[6] == 'Wo sind wir?',
              f'settings toggle -> German: {de}')
        st = await pg.evaluate("$('stat').textContent")
        check(st == '' or st.startswith('Ihr ') or 'Standort' in st or 'Mitfahren' in st, f'status line re-rendered or cleared after switch: {st!r}')
        await pg.reload(); await pg.wait_for_timeout(600)
        check(await pg.evaluate('LANG') == 'de' and await pg.evaluate("$('next').textContent") == 'weiter ›', 'German survives reload')
        await pg.evaluate("window.scrollTo(0,0)"); await pg.wait_for_timeout(300)
        await pg.screenshot(path='lang-card-de.png')
        # Deutsch zeigt die deutschen Texte
        dtx = await pg.evaluate("[TX.de.jump,TX.de.opts,TX.de.size,TX.de.font,TX.de.prev,TX.de.next,TX.de.close].every(s=>($('card').textContent+$('opts').textContent).includes(s)||$('opts').querySelector('.sheetX').getAttribute('aria-label')===s)")
        check(dtx, 'German mode shows German strings')

        # --- Umschalten auf der Startseite ---
        await pg.evaluate("$('homeBtn').click()"); await pg.wait_for_timeout(500)
        await pg.screenshot(path='lang-home-de.png')
        h = await pg.evaluate("[$('go').textContent,document.querySelector('#home .lang button[aria-pressed=\"true\"]').textContent,document.querySelector('#home .lang button').getBoundingClientRect().height]")
        check(h[0] == 'Los geht’s' and h[1] == 'Deutsch' and h[2] >= 44, f'start screen German, toggle tall enough: {h}')
        await pg.click('#home .lang button[data-sprache="en"]'); await pg.wait_for_timeout(400)
        e1 = await pg.evaluate("[$('go').textContent,document.title,$('home').querySelector('.big').innerText]")
        g = await german_in(pg, True)
        check(e1[0] == 'Let’s go' and e1[1] == 'Roadtrip Cards' and not g, f'start screen toggle -> English: {e1} German left: {g}')
        await pg.reload(); await pg.wait_for_timeout(600)
        check(await pg.evaluate('LANG') == 'en', 'English survives reload')
        await pg.evaluate("$('homeBtn').click()"); await pg.wait_for_timeout(400)
        await pg.click('#home .lang button[data-sprache="de"]'); await pg.wait_for_timeout(300)
        await pg.reload(); await pg.wait_for_timeout(600)
        check(await pg.evaluate("LANG==='de'&&$('go').textContent==='Los geht’s'&&$('next').textContent==='weiter ›'"), 'German from start screen survives reload')
        await ctx.close()

        # --- Mehrtägige Etappe (Fähre): Datumszeile „21–25 June“ / „21.–25. Juni“, Etappenliste, km ab 1000 gegliedert, in beiden Sprachen ---
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2)
        await ctx.add_init_script("localStorage.setItem('roadtrip-sprache','en');localStorage.setItem('roadtrip-karte','0')")
        pg = await page(ctx); await pg.goto(PAGE); await pg.wait_for_timeout(600)
        F = await pg.evaluate("(()=>{const li=LEGS.findIndex(L=>L.e);if(li<0)return null;const i=CARDS.findIndex(c=>c[0]===li&&c[1]>=1000);return {li,i,n:LEGS.length,d:LEGS[li].d,e:LEGS[li].e,km:LEGS[li].km,ck:i<0?null:CARDS[i][1]}})()")
        check(F is not None and F['i'] >= 0 and F['d'] == '2027-06-21' and F['e'] == '2027-06-25', f'one multi-day leg (the ferry) with a card past km 1000: {F}')
        if F and F['i'] >= 0:
            d1, k1 = f"{F['ck']:,}", f"{F['km']:,}"
            want = {'en': (f"Leg {F['n']} of {F['n']} · 21–25 June", f"km {d1} of {k1} · ", f"21–25 June · {k1} km"),
                    'de': (f"Etappe {F['n']} von {F['n']} · 21.–25. Juni", f"km {d1.replace(',', '.')} von {k1.replace(',', '.')} · ", f"21.–25. Juni · {k1.replace(',', '.')} km")}
            for lg in ('en', 'de'):
                await pg.evaluate(f"setLang('{lg}');show({F['i']})"); await pg.wait_for_timeout(300)
                r = await pg.evaluate(f"[$('day').textContent,$('where').textContent,document.querySelectorAll('#legs button')[{F['li']}].querySelector('small').textContent,TX.{lg}.dates(30,5,2,6),$('text').getBoundingClientRect().bottom<=$('bar').getBoundingClientRect().top]")
                w = want[lg]; other = '30 June – 2 July' if lg == 'en' else '30. Juni – 2. Juli'
                check(r[0] == w[0] and r[1].startswith(w[1]) and r[2] == w[2] and r[3] == other and r[4],
                      f'{lg}: ferry card date line {r[0]!r}, km line {r[1]!r}, leg list {r[2]!r}, across a month end {r[3]!r}, fits {r[4]}')
            r = await pg.evaluate("[$('day').textContent,document.querySelectorAll('#legs button')[0].querySelector('small').textContent]")
            await pg.evaluate("setLang('en');show(0)"); await pg.wait_for_timeout(200)
            r2 = await pg.evaluate("[$('day').textContent,document.querySelectorAll('#legs button')[0].querySelector('small').textContent]")
            check(r2[0].endswith(' · 17 May') and r2[1] == '17 May · 485 km' and r[1] == '17. Mai · 485 km', f'one-day legs unchanged: {r2} / de {r[1]!r}')
        await ctx.close()

        # --- Karten passen in beiden Sprachen über die Leiste ---
        for vw, vh in ((412, 915), (360, 640)):
            for lg in ('en', 'de'):
                ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2)
                await ctx.add_init_script(f"localStorage.setItem('roadtrip-sprache','{lg}');localStorage.setItem('roadtrip-karte','0')")
                pg = await page(ctx); await pg.goto(PAGE); await pg.wait_for_timeout(600)
                random.seed(7); bad = []; N = await pg.evaluate('CARDS.length')
                for i in random.sample(range(0, N), 40):
                    await pg.evaluate(f'show({i})'); await pg.wait_for_timeout(60)
                    r = await pg.evaluate("(()=>{const t=$('text').getBoundingClientRect(),b=$('bar').getBoundingClientRect();return [t.bottom<=b.top,Math.round(t.bottom-b.top)]})()")
                    if not r[0]: bad.append((i, r[1]))
                # die bekannte längste Karte auch prüfen
                ln = await pg.evaluate("(()=>{let m=0;CARDS.forEach((c,i)=>{if(ct(c)[1].length>ct(CARDS[m])[1].length)m=i});return m})()")
                await pg.evaluate(f'show({ln})'); await pg.wait_for_timeout(60)
                r = await pg.evaluate("(()=>{const t=$('text').getBoundingClientRect(),b=$('bar').getBoundingClientRect();return [t.bottom<=b.top,Math.round(t.bottom-b.top)]})()")
                longest = f'longest card {ln}: ' + ('fits' if r[0] else f'{r[1]}px under the bar')
                msg = f'{vw}x{vh} {lg}: 40 random cards end above the bar ({len(bad)} bad {bad}); {longest}'
                if vw == 360: print(('ok   ' if not bad else 'NOTE ') + msg + ' (360x640 reported only)')
                else: check(not bad, msg)
                await ctx.close()

        # --- Nachbarkarten nach dem Umschalten: einmal wischen ---
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2, has_touch=True, is_mobile=True)
        await ctx.add_init_script("if(!sessionStorage.x){sessionStorage.x=1;localStorage.setItem('roadtrip-karte','200')}")
        pg = await page(ctx); await pg.goto(PAGE); await pg.wait_for_timeout(1200)
        cdp = await ctx.new_cdp_session(pg)
        async def swipe(x0, x1):
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x0, 'y': 430}]})
            for k in range(1, 13):
                await asyncio.sleep(0.015)
                await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x0 + (x1 - x0) * k / 12, 'y': 430}]})
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        for lg, word, cats in (('de', 'Etappe ', 'de'), ('en', 'Leg ', 'en')):
            await pg.evaluate(f"setLang('{lg}')"); await pg.wait_for_timeout(700)
            pre = await pg.evaluate("[GH.n.querySelector('.day').textContent,GH.n.querySelector('.cat').textContent,GH.p.querySelector('.day').textContent]")
            i0 = await pg.evaluate('idx')
            await swipe(330, 90); await pg.wait_for_timeout(600)
            post = await pg.evaluate(f"[idx,$('day').textContent,$('cat').textContent,CAT.{cats}[CARDS[idx][2]],$('title').textContent===ct(CARDS[idx])[0]]")
            ok = (pre[0].startswith(word) and pre[2].startswith(word) and post[0] == i0 + 1 and post[1].startswith(word) and post[2] == post[3] == pre[1] and post[4])
            check(ok, f'after switch to {lg}: neighbour panes {pre}, after swipe {post}')
        await ctx.close()

        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
