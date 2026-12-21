import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio, json, sys, random, statistics
from playwright.async_api import async_playwright
# Wisch-Test: Pixel-8a-Kontext, CPU 4x gedrosselt. Aufruf: python3 src/tests/swipetest.py [pfad/zu/index.html] [--perf]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else PAGE
PERF_ONLY = '--perf' in sys.argv

async def drag(cdp, x0, x1, y=430, n=20, ms=250, mid=None, dy=0.3):
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x0, 'y': y}]})
    out = None
    for k in range(1, n + 1):
        await asyncio.sleep(ms / n / 1000)
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x0 + (x1 - x0) * k / n, 'y': y + k * dy}]})
        if mid and k == n // 2: out = await mid()
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    return out

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox', '--disable-features=OverscrollHistoryNavigation'])
        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2.6, has_touch=True, is_mobile=True)
        await ctx.add_init_script("if(!sessionStorage.x){sessionStorage.x=1;localStorage.setItem('roadtrip-karte','120')}")
        pg = await ctx.new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto(PAGE); await pg.wait_for_timeout(1500)
        cdp = await ctx.new_cdp_session(pg)
        await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
        fails = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        midT = lambda: pg.evaluate("getComputedStyle(document.getElementById('pane')).transform")
        # --- Leistung: Bildabstände und Mal-/Rasterarbeit während der Bewegung ---
        ev = []
        cdp.on('Tracing.dataCollected', lambda d: ev.extend(d['value']))
        worst = []
        for direction in ('left', 'right', 'left', 'right', 'left'):
            await pg.wait_for_timeout(1300)
            ev.clear()
            fut = asyncio.get_event_loop().create_future()
            h = lambda d: fut.set_result(1) if not fut.done() else None
            cdp.on('Tracing.tracingComplete', h)
            await cdp.send('Tracing.start', {'categories': 'devtools.timeline,disabled-by-default-devtools.timeline,cc', 'transferMode': 'ReportEvents'})
            await pg.evaluate("window.__f=[];window.__on=1;(function L(t){if(!window.__on)return;__f.push([t,idx]);requestAnimationFrame(L)})(performance.now())")
            i0 = await pg.evaluate('idx')
            t0 = await pg.evaluate("console.timeStamp('DRAG');performance.now()")
            await drag(cdp, 330, 90, ms=250) if direction == 'left' else await drag(cdp, 90, 330, ms=250)
            t1 = await pg.evaluate("console.timeStamp('REL');performance.now()")
            await pg.wait_for_timeout(330)
            await pg.evaluate("console.timeStamp('END')")
            await pg.wait_for_timeout(400)
            await pg.evaluate('window.__on=0')
            await cdp.send('Tracing.end'); await fut
            cdp.remove_listener('Tracing.tracingComplete', h)
            f = await pg.evaluate('__f'); i1 = await pg.evaluate('idx')
            ts = {e['args']['data'].get('message'): e['ts'] for e in ev if e.get('name') == 'TimeStamp'}
            dd = [f[k][0] - f[k - 1][0] for k in range(1, len(f)) if t0 + 40 < f[k][0] <= t1]
            ds = [f[k][0] - f[k - 1][0] for k in range(1, len(f)) if t1 < f[k][0] and f[k][1] == i0]
            dl = [f[k][0] - f[k - 1][0] for k in range(1, len(f)) if f[k][1] != i0][:3]
            lt = [e.get('dur', 0) / 1000 for e in ev if e.get('name') == 'RunTask' and e.get('ph') == 'X' and ts.get('REL', 0) < e['ts'] < ts.get('END', 0) + 400000] if False else []
            def work(a, z):
                r = {}
                for e in ev:
                    if e.get('ph') == 'X' and e.get('name') in ('Paint', 'RasterTask', 'Layout', 'UpdateLayoutTree') and a <= e['ts'] <= z:
                        r.setdefault(e['name'], []).append(e.get('dur', 0) / 1000)
                return {k: (len(v), round(sum(v), 1)) for k, v in r.items()}
            print(f"{direction:5s} idx {i0}->{i1} | drag: worst frame {max(dd or [0]):.1f} ms ({len(dd)} frames), work {work(ts['DRAG'], ts['REL'])} | slide (release->landing): worst frame {max(ds or [0]):.1f} ms ({len(ds)} frames, {sum(ds):.0f} ms), work {work(ts['REL'], ts['REL']+sum(ds)*1000)} | landing frame(s) {[round(x,1) for x in dl]}")
            worst.append(max(ds or [0]))
        if PERF_ONLY:
            print('errors', errs); await b.close(); return
        # --- Funktion ---
        await pg.wait_for_timeout(800)
        i0 = await pg.evaluate('idx')
        m = await drag(cdp, 330, 90, mid=midT)
        await pg.wait_for_timeout(600)
        check(await pg.evaluate('idx') == i0 + 1 and m not in ('none', None), f'swipe left {i0}->{await pg.evaluate("idx")}, mid-drag transform {m}')
        i0 = await pg.evaluate('idx')
        m = await drag(cdp, 90, 330, mid=midT)
        await pg.wait_for_timeout(600)
        check(await pg.evaluate('idx') == i0 - 1 and m not in ('none', None), f'swipe right {i0}->{await pg.evaluate("idx")}, mid-drag transform {m}')
        i0 = await pg.evaluate('idx')
        m = await drag(cdp, 300, 240, n=12, ms=300, mid=midT)
        await pg.wait_for_timeout(600)
        check(await pg.evaluate('idx') == i0 and m not in ('none', None), f'short drag springs back, idx stays {i0}, mid transform {m}')
        await pg.evaluate('show(0)'); await pg.wait_for_timeout(800)
        m = await drag(cdp, 90, 330, mid=midT)
        await pg.wait_for_timeout(600)
        tx = float(m.split(',')[4]) if m and m.startswith('matrix') else 0
        check(await pg.evaluate('idx') == 0 and 0 < tx < 110, f'first card: rubber band (mid offset {tx:.0f}px for ~120px finger), idx stays 0')
        # Ruhezustand: keine Transforms übrig
        rest = await pg.evaluate("[...document.querySelectorAll('.pane,.art')].map(e=>e.style.transform+'|'+e.style.opacity).join(' ')")
        check(rest.replace('|', '').strip() == '', 'transforms/opacities cleared at rest: ' + repr(rest[:80]))
        # 30 zufällige Karten: Vorbereitung des Nachbarn == Ergebnis nach dem Landen, und Text über der Leiste
        random.seed(4)
        state = """(S,T,H,top)=>[S.style.height,S.getAttribute('viewBox'),T.style.fontSize,H.style.fontSize,top]"""
        bad = 0
        await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 1})
        for i in random.sample(range(0, 983), 30):
            await pg.evaluate(f'show({i})'); await pg.wait_for_timeout(450)
            pre = await pg.evaluate(f"({state})(ART.n,GH.n.querySelector('.text'),GH.n.querySelector('h2'),GH.n.style.top)")
            await drag(cdp, 330, 90, n=10, ms=120)
            await pg.wait_for_timeout(450)
            post = await pg.evaluate(f"({state})(ART.c,$('text'),$('title'),$('card').style.paddingTop)")
            ok = await pg.evaluate("(()=>{const t=$('text').getBoundingClientRect(),b=$('bar').getBoundingClientRect();return t.bottom<=b.top})()")
            idxok = await pg.evaluate('idx') == i + 1
            if pre != post or not ok or not idxok:
                bad += 1; print('   card', i, 'pre', pre, 'post', post, 'fits', ok, 'idx', await pg.evaluate('idx'))
        check(bad == 0, f'30 random cards: neighbour prepared == landed card, text above bar ({bad} bad)')
        await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
        # Tasten und Knöpfe
        await pg.evaluate('show(200)'); await pg.wait_for_timeout(600)
        await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(500)
        a = await pg.evaluate('idx')
        await pg.keyboard.press('ArrowLeft'); await pg.wait_for_timeout(500)
        bb = await pg.evaluate('idx')
        await pg.evaluate("$('next').click()"); await pg.wait_for_timeout(500)
        c = await pg.evaluate('idx')
        await pg.evaluate("$('prev').click()"); await pg.wait_for_timeout(500)
        d = await pg.evaluate('idx')
        check((a, bb, c, d) == (201, 200, 201, 200), f'keys/buttons: {a},{bb},{c},{d}')
        # schnelle Folge von Tasten
        for _ in range(5): await pg.keyboard.press('ArrowRight'); await pg.wait_for_timeout(40)
        await pg.wait_for_timeout(700)
        check(await pg.evaluate('idx') == 205, f'5 quick ArrowRight -> {await pg.evaluate("idx")}')
        # Senkrecht scrollen per Touch
        await pg.evaluate('window.scrollTo(0,0)'); await pg.wait_for_timeout(200)
        i0 = await pg.evaluate('idx')
        await drag(cdp, 200, 205, y=800, n=15, ms=250, dy=-30)
        await pg.wait_for_timeout(600)
        sy = await pg.evaluate('scrollY')
        mx = await pg.evaluate('document.documentElement.scrollHeight-innerHeight')
        check(sy >= min(100, mx) and sy > 0 and await pg.evaluate('idx') == i0, f'vertical touch scroll works: scrollY={sy} of max {mx}')
        await pg.evaluate('window.scrollTo(0,0)')
        # Startbildschirm: kein Wischen
        await pg.evaluate("$('homeBtn').click()"); await pg.wait_for_timeout(400)
        i0 = await pg.evaluate('idx'); await drag(cdp, 330, 90); await pg.wait_for_timeout(500)
        check(await pg.evaluate('idx') == i0 and await pg.evaluate("document.body.classList.contains('home')"), 'no swipe on start screen')
        await pg.evaluate("$('go').click()"); await pg.wait_for_timeout(500)
        # GPS-Ankunft: Überblenden
        i0 = await pg.evaluate('idx')
        await pg.evaluate('follow=true;arrive(idx+1)')
        await pg.wait_for_timeout(150)
        mid = await pg.evaluate("[getComputedStyle(GH.p).opacity,getComputedStyle($('pane')).opacity]")
        await pg.wait_for_timeout(600)
        rest = await pg.evaluate("[...document.querySelectorAll('.pane,.art')].map(e=>e.style.transform+e.style.opacity).join('')")
        check(await pg.evaluate('idx') == i0 + 1 and 0 < float(mid[0]) < 1 and rest == '', f'GPS arrive cross-fade: mid opacities {mid}, rest clean')
        await pg.evaluate('follow=false')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
