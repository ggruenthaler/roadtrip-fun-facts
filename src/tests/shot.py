import os
PAGE = 'file://' + os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'index.html')
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':844}, device_scale_factor=2, geolocation={'latitude':57.25,'longitude':-122.72}, permissions=['geolocation'])
        pg = await ctx.new_page()
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.goto(PAGE); await pg.wait_for_timeout(500)
        await pg.screenshot(path='s1.png')
        await pg.click('#go'); await pg.wait_for_timeout(500); await pg.screenshot(path='s2.png', full_page=True)
        await pg.click('#gps'); await pg.wait_for_timeout(1500); await pg.screenshot(path='s3.png', full_page=True)
        print('stat:', await pg.inner_text('#stat'), '|', await pg.inner_text('#title'))
        # Tests der Zuordnung
        tests={'Whitehorse-Marsh Lake (mehrfach)':(60.6,-134.6),'Chicken':(64.07,-141.94),'Vancouver (abseits)':(49.28,-123.12),'Dawson':(64.06,-139.43),'Berlin':(52.5,13.4)}
        for k,(la,lo) in tests.items():
            r = await pg.evaluate(f"(()=>{{const o=locate({la},{lo},new Date('2027-06-16T15:00:00'));return LEGS[o.leg].a+'→'+LEGS[o.leg].b+' km '+Math.round(o.km)+' d='+Math.round(o.d)}})()")
            print(k, '=>', r)
        print('errors', errs)
        await b.close()
asyncio.run(main())
