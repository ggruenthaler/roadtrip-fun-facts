import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, sys
from playwright.async_api import async_playwright
# Dunkel-Test: Darstellung automatisch (nachts dunkel), hell oder dunkel. Uhr nachgebildet (Los Angeles: 01:30 = Nacht, 13:00 = Tag;
# ohne Standort gilt Ort und Datum der Karte, Karte 40 liegt auf Etappe 1 bei Seattle). Prüft: Vorgabe folgt dem Nachtbild, Einstellung
# übersteuert und bleibt nach Neuladen, Umschalten von selbst (Sichtbarkeit, 10-Minuten-Takt), nie während einer Bewegung, kein Neumalen,
# kein fit(), gleiche Textmaße, Kontraste im Dunkeln, gesperrter Speicher, keine Fehler, keine fremden Anfragen.
# Schreibt Bildschirmfotos dark-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/darktest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE
NIGHT, DAY = '2026-12-22T09:30:00Z', '2026-12-22T21:00:00Z'

# Zählt Bildneuzeichnungen
SPY = "(()=>{window.__art=0;const _sa=setArt;window.setArt=function(S,a){const r=_sa(S,a);window.__art+=r;return r};return 0})()"
ST = "({dark:document.documentElement.classList.contains('dark'),night:document.body.classList.contains('night'),meta:document.querySelector('meta[name=\"theme-color\"]').content,cs:document.querySelector('meta[name=\"color-scheme\"]').content,stored:(()=>{try{return localStorage.getItem('roadtrip-darstellung')}catch(e){return 'blocked'}})(),pressed:[...document.querySelectorAll('#optsBody button[data-darstellung]')].filter(b=>b.getAttribute('aria-pressed')==='true').map(b=>b.dataset.darstellung).join()})"
# Kontrast: Textfarbe gegen den tatsächlich darunterliegenden Grund (Hintergründe der Vorfahren übereinander gelegt; bei Verläufen zählt die letzte Farbe)
CONTRAST = r"""(sel=>{
 const P=s=>{s=s.trim();let m=s.match(/^rgba?\(([^)]+)\)/);if(m){const v=m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);return [v[0],v[1],v[2],v.length>3?v[3]:1]}
  m=s.match(/^color\(srgb ([^)]+)\)/);if(m){const v=m[1].split(/[ \/]+/).filter(Boolean).map(Number);return [v[0]*255,v[1]*255,v[2]*255,v.length>3?v[3]:1]}return null};
 const over=(top,bot)=>{const a=top[3];return [0,1,2].map(i=>top[i]*a+bot[i]*(1-a)).concat(1)};
 const lum=c=>{const f=x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4)};return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2])};
 const ratio=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};
 const bgOf=e=>{const chain=[];for(let n=e;n&&n.nodeType===1;n=n.parentElement)chain.unshift(n);
  let bg=P(getComputedStyle(document.documentElement).getPropertyValue('--paper'))||[255,255,255,1];
  if(document.querySelector('dialog[open].modal')&&!e.closest('dialog'))bg=over([8,11,18,.7],bg);
  for(const n of chain){const cs=getComputedStyle(n);let c=P(cs.backgroundColor);
   if(cs.backgroundImage&&cs.backgroundImage!=='none'){const all=cs.backgroundImage.match(/(rgba?\([^)]+\)|color\(srgb [^)]+\))/g);if(all)c=P(all[all.length-1])}
   if(c&&c[3]>0)bg=over(c,bg)}return bg};
 return [...document.querySelectorAll(sel)].filter(e=>e.offsetParent!==null||e.closest('dialog[open]')).map(e=>{const fg=P(getComputedStyle(e).color),bg=bgOf(e);
  return [e.id||e.className||e.tagName,+ratio(fg,bg).toFixed(2)]})})"""
METRICS = "[getComputedStyle($('text')).fontSize,$('title').style.fontSize,$('scene').style.height,$('card').style.paddingTop,Math.round($('text').getBoundingClientRect().bottom+scrollY),fitGen]"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []; foreign = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(t, store, vw=412, vh=915, block=False, install=False):
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles')
            ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith(('file:', 'data:')) else None)
            if block:
                await ctx.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new DOMException('blocked','SecurityError')},configurable:true})")
            else:
                init = ''.join(f"localStorage.setItem({k!r},{v!r});" for k, v in store.items())
                await ctx.add_init_script(f"if(!sessionStorage.x){{sessionStorage.x=1;localStorage.clear();{init}}}")
            pg = await ctx.new_page()
            if install: await pg.clock.install(time=t)
            else: await pg.clock.set_fixed_time(t)
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            await pg.goto(PAGE); await pg.wait_for_timeout(800)
            return ctx, pg
        async def st(pg): return await pg.evaluate(ST)

        # --- Vorgabe automatisch: nachts dunkel, mittags hell (gleiche Entscheidung wie das Nachtbild) ---
        ctx, pg = await page(NIGHT, {'roadtrip-karte': '40'})
        s = await st(pg)
        check(s['dark'] and s['night'] and s['meta'] == '#1B2130' and s['cs'] == 'dark' and s['pressed'] == 'auto' and s['stored'] is None,
              f'night, no setting: dark, night picture, theme-color/color-scheme follow, "auto" pressed {s}')
        await pg.screenshot(path='dark-card.png')
        # Kontraste im Dunkeln: Karte, Leiste, Hinweiszeilen; dann offenes Blatt
        card = await pg.evaluate(CONTRAST, '#day,#leg,#where,#cat,#title,#text,#prev,#next,#gps,#jumpBtn,#optsBtn')
        m = dict(card)
        check(m['text'] >= 7 and m['title'] >= 7 and min(m['prev'], m['next']) >= 7 and min(v for k, v in card) >= 4.5,
              f'dark contrast: card text {m["text"]}, title {m["title"]}, bar {m["prev"]}/{m["next"]} >= 7; all card lines >= 4.5 {card}')
        await pg.evaluate(SPY)
        a0 = await pg.evaluate(METRICS + ".concat([window.__art])")
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(500)
        await pg.screenshot(path='dark-settings.png')
        sh = await pg.evaluate(CONTRAST, '#optsH,#optsBody .opt>span:not(.tg):not(.tl),#optsBody .seg button,#optsBody .tl')
        check(min(v for k, v in sh) >= 7, f'dark contrast in the open settings sheet >= 7: {sh}')
        bd = await pg.evaluate("getComputedStyle($('opts'),'::backdrop').backgroundColor+' | '+getComputedStyle($('opts')).backgroundColor")
        check('8, 11, 18' in bd, f'dark backdrop and sheet colour {bd}')
        # Einstellung: Hell in der Nacht, ohne Neumalen und ohne fit()
        await pg.tap('#optsBody button[data-darstellung="hell"]'); await pg.wait_for_timeout(300)
        s = await st(pg)
        fading = await pg.evaluate("document.documentElement.classList.contains('fade')")
        await pg.wait_for_timeout(700)
        s2 = await st(pg); a1 = await pg.evaluate(METRICS + ".concat([window.__art])")
        check(not s['dark'] and s['night'] and s['stored'] == 'hell' and s['pressed'] == 'hell' and s['meta'] == '#FAF8F2' and fading and not await pg.evaluate("document.documentElement.classList.contains('fade')"),
              f'"Light" at night: light UI, night picture stays, stored "hell", fades then settles {s} fade {fading}')
        check(a0 == a1, f'switching the theme neither repaints a picture nor refits nor changes text metrics {a0} -> {a1}')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
        await pg.reload(); await pg.wait_for_timeout(800)
        s = await st(pg)
        check(not s['dark'] and s['night'] and s['pressed'] == 'hell', f'"Light" survives reload {s}')
        await pg.screenshot(path='dark-light-at-night.png')
        await ctx.close()

        # --- Mittags: hell; „Dunkel“ macht dunkel und bleibt nach Neuladen; Bild bleibt Tagbild ---
        ctx, pg = await page(DAY, {'roadtrip-karte': '40'})
        s = await st(pg)
        check(not s['dark'] and not s['night'] and s['meta'] == '#FAF8F2' and s['cs'] == 'light', f'midday, no setting: light {s}')
        light = await pg.evaluate(METRICS)
        await pg.screenshot(path='dark-light-card.png')
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(450)
        await pg.tap('#optsBody button[data-darstellung="dunkel"]'); await pg.wait_for_timeout(900)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
        s = await st(pg); dark = await pg.evaluate(METRICS)
        check(s['dark'] and not s['night'] and s['stored'] == 'dunkel', f'"Dark" at midday: dark UI, day picture stays {s}')
        check(light[:5] == dark[:5], f'same text size, title size, picture height, padding and text bottom in both themes {light} {dark}')
        await pg.reload(); await pg.wait_for_timeout(800)
        s = await st(pg)
        early = await pg.evaluate("document.documentElement.classList.contains('dark')")
        check(s['dark'] and s['pressed'] == 'dunkel' and early, f'"Dark" survives reload {s}')
        await pg.screenshot(path='dark-forced-day.png')
        # Zurück auf automatisch: mittags hell
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(450)
        await pg.tap('#optsBody button[data-darstellung="auto"]'); await pg.wait_for_timeout(900)
        s = await st(pg)
        check(not s['dark'] and s['stored'] == 'auto' and s['pressed'] == 'auto', f'back to automatic at midday: light {s}')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
        # Nie während einer Bewegung umfärben: Wechsel wartet, bis die Karte liegt
        await pg.evaluate("document.body.classList.add('swp');setLook('dunkel',true)"); await pg.wait_for_timeout(200)
        during = await pg.evaluate("document.documentElement.classList.contains('dark')")
        await pg.evaluate("document.body.classList.remove('swp')"); await pg.wait_for_timeout(500)
        after = await pg.evaluate("document.documentElement.classList.contains('dark')")
        check(not during and after, f'no theme change while a card is moving ({during}), applied right after ({after})')
        await pg.evaluate("setLook('auto',true)")
        await ctx.close()

        # --- Automatisch schaltet von selbst: beim Zurückkommen auf die Seite und im 10-Minuten-Takt ---
        ctx, pg = await page(DAY, {'roadtrip-karte': '40'})
        await pg.clock.set_fixed_time(NIGHT)
        await pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); await pg.wait_for_timeout(300)
        s = await st(pg)
        check(s['dark'] and s['night'], f'automatic: page comes back at night -> dark without reload {s}')
        await ctx.close()
        ctx, pg = await page(DAY, {'roadtrip-karte': '40'}, install=True)
        s0 = await st(pg)
        await pg.clock.fast_forward(int(12.5 * 3600 * 1000)); await pg.wait_for_timeout(300)
        s1 = await st(pg)
        await pg.clock.fast_forward(int(11 * 3600 * 1000)); await pg.wait_for_timeout(300)
        s2 = await st(pg)
        check(not s0['dark'] and s1['dark'] and s1['night'] and not s2['dark'] and not s2['night'],
              f'automatic: the 10-minute timer turns it dark at night and light again by day {s0["dark"]} -> {s1["dark"]} -> {s2["dark"]}')
        await ctx.close()

        # --- Startseite und Etappenliste im Dunkeln, kleiner Bildschirm ---
        ctx, pg = await page(NIGHT, {}, 360, 640)
        s = await st(pg)
        home = await pg.evaluate(CONTRAST, '#home .big,#home .sub,#go,#gpsHome,#home .how,#home .lang button')
        check(s['dark'] and min(v for k, v in home) >= 7, f'start screen at night: dark, contrast >= 7 {home}')
        await pg.screenshot(path='dark-start-360.png')
        await pg.tap('#go'); await pg.wait_for_timeout(500)
        await pg.tap('#jumpBtn'); await pg.wait_for_timeout(500)
        legs = await pg.evaluate(CONTRAST, '#jumpH,#legs button,#legs small')
        check(min(v for k, v in legs) >= 7, f'leg sheet in the dark: contrast >= 7 (min {min(v for k, v in legs)})')
        await pg.screenshot(path='dark-legs-360.png')
        await ctx.close()

        # --- Gesperrter Speicher: Seite läuft, automatisch gilt ---
        ctx, pg = await page(NIGHT, {}, block=True)
        s = await st(pg)
        await pg.tap('#go'); await pg.wait_for_timeout(400)
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(450)
        await pg.tap('#optsBody button[data-darstellung="hell"]'); await pg.wait_for_timeout(300)
        s2 = await st(pg)
        await pg.tap('#optsBody button[data-darstellung="dunkel"]'); await pg.wait_for_timeout(300)
        s3 = await st(pg)
        check(s['dark'] and s['pressed'] == 'auto' and s['stored'] == 'blocked' and not s2['dark'] and s3['dark'],
              f'localStorage blocked: automatic (dark at night), buttons still switch for the session {s["dark"]},{s2["dark"]},{s3["dark"]}')
        await ctx.close()

        # --- Deutsch: Beschriftung ---
        ctx, pg = await page(NIGHT, {'roadtrip-karte': '40', 'roadtrip-sprache': 'de'})
        de = await pg.evaluate("[$('optLookL').textContent,...[...document.querySelectorAll('#optsBody button[data-darstellung]')].map(b=>b.textContent)]")
        check(de == ['Darstellung', 'Automatisch (nachts dunkel)', 'Hell', 'Dunkel'], f'German labels {de}')
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(500); await pg.screenshot(path='dark-settings-de.png')
        await pg.evaluate("setLang('en')"); await pg.wait_for_timeout(200)
        en = await pg.evaluate("[$('optLookL').textContent,...[...document.querySelectorAll('#optsBody button[data-darstellung]')].map(b=>b.textContent)]")
        check(en == ['Appearance', 'Automatic (dark at night)', 'Light', 'Dark'], f'English labels {en}')
        await ctx.close()

        check(not foreign, f'no requests to other hosts: {foreign}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
