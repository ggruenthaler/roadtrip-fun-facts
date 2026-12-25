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
        # Zuordnung GPS → Etappe: (Breite, Länge, Datum, erwartete Etappe 1-basiert oder 0 = abseits)
        tests={'Whitehorse-Champagne am 26. Mai (Etappe 9)':(60.75,-135.8,'2027-05-26T15:00:00',9),
               'Whitehorse-Champagne am 17. Juni (Etappe 18, gleiche Straße)':(60.75,-135.8,'2027-06-17T15:00:00',18),
               'Haines Highway, Chilkat Pass':(59.67,-136.56,'2027-06-17T15:00:00',18),
               'Fähre, Wrangell Narrows am 22. Juni':(56.6,-132.9,'2027-06-22T15:00:00',19),
               'Fähre, Johnstone Strait am 24. Juni':(50.45,-126.2,'2027-06-24T03:00:00',19),
               'Bellingham am 25. Juni (Fähre)':(48.72,-122.50,'2027-06-25T08:00:00',19),
               'Bellingham am 17. Mai (Etappe 1)':(48.75,-122.48,'2027-05-17T10:00:00',1),
               'Chicken':(64.07,-141.94,'2027-06-10T12:00:00',16),'Dawson':(64.06,-139.43,'2027-06-12T12:00:00',17),
               'Calgary (abseits)':(51.05,-114.07,'2027-05-20T12:00:00',0),'Berlin (abseits)':(52.5,13.4,'2026-12-24T12:00:00',0)}
        for k,(la,lo,dt,want) in tests.items():
            r = await pg.evaluate(f"(()=>{{const o=locate({la},{lo},new Date('{dt}'));return [o.leg+1,o.d<=OFF(LEGS[o.leg]),LEGS[o.leg].a+'→'+LEGS[o.leg].b+' km '+Math.round(o.km)+' d='+Math.round(o.d)]}})()")
            got = r[0] if r[1] else 0
            print(k, '=>', r[2], '' if got == want else f'  <-- erwartet {want}')
            if got != want: errs.append(f'locate {k}: {r[2]} (erwartet Etappe {want})')
        print('errors', errs)
        await b.close()
asyncio.run(main())
