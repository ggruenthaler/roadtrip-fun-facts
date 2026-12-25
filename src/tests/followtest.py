import os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAGE = 'file://' + os.path.join(ROOT, 'index.html')
import asyncio, sys, re
from playwright.async_api import async_playwright
# Mitfahr-Test: Ton und Vibration (aus, bis eingeschaltet), Mitfahren bleibt nach Neuladen und beim Zurückkommen, Ortungsfehler,
# kein Vorlesen mehr. Ortung, Erlaubnis, Ton, Vibration und Sichtbarkeit sind nachgebildet und werden gezählt.
# Schreibt Bildschirmfotos follow-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/followtest.py [pfad/zu/index.html]
PAGE = ('file://' + os.path.abspath(sys.argv[1])) if len(sys.argv) > 1 else PAGE

# Nachbildung: navigator.geolocation (W.fix = neue Position an alle Beobachter, W.fail = Fehler), Erlaubnis aus localStorage.__perm,
# Startposition aus localStorage.__pos, Vibration gezählt, Sichtbarkeit über window.__vis
MOCK = """(()=>{const W={calls:0,watches:{},n:0,vib:0,cur:null};window.__geo=W;
 try{const p=JSON.parse(localStorage.getItem('__pos')||'null');if(p)W.cur={coords:{latitude:p[0],longitude:p[1],accuracy:10},timestamp:Date.now()}}catch(e){}
 const g={watchPosition(ok,err){W.calls++;const id=++W.n;W.watches[id]={ok,err};if(W.cur){const c=W.cur;setTimeout(()=>W.watches[id]&&W.watches[id].ok(c),60)}return id},
  clearWatch(id){delete W.watches[id]},getCurrentPosition(ok){W.calls++;if(W.cur){const c=W.cur;setTimeout(()=>ok(c),60)}}};
 W.fix=(la,lo)=>{W.cur={coords:{latitude:la,longitude:lo,accuracy:10},timestamp:Date.now()};Object.values(W.watches).forEach(w=>w.ok(W.cur))};
 W.fail=c=>Object.values(W.watches).forEach(w=>w.err({code:c,message:''}));
 Object.defineProperty(navigator,'geolocation',{value:g,configurable:true});
 const perm={query:()=>Promise.resolve({state:localStorage.getItem('__perm')||'granted'})};
 Object.defineProperty(navigator,'permissions',{value:perm,configurable:true});
 navigator.vibrate=()=>{W.vib++;return true};
 Object.defineProperty(document,'visibilityState',{get:()=>window.__vis||'visible',configurable:true});
 Object.defineProperty(document,'hidden',{get:()=>(window.__vis||'visible')==='hidden',configurable:true});
})()"""
# Ton zählen (nach dem Laden, chime ist eine globale Funktion)
SPY = "(()=>{if(!window.__chimeSpy){window.__ch=0;const c=chime;window.chime=function(){window.__ch++;return c()};window.__chimeSpy=1}return 1})()"
S = "({follow,idx,home:document.body.classList.contains('home'),flag:localStorage.getItem('roadtrip-mitfahren'),stat:$('stat').textContent,gps:$('gpsT').textContent,notice:$('notice').textContent,ch:window.__ch||0,vib:__geo.vib,calls:__geo.calls,watches:Object.keys(__geo.watches).length,alert:$('optSoundIn').checked})"
def at(la, lo): return f"(()=>{{const o=locate({la},{lo},new Date());return cardAt(o.leg,o.km)}})()"
SIKANNI, BUCKING, PROPHET, TOAD, FNELSON = (57.24, -122.70), (57.38, -122.84), (58.10, -122.71), (58.85, -125.23), (58.81, -122.70)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(store, vw=412, vh=915):
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True)
            init = ''.join(f"localStorage.setItem({k!r},{v!r});" for k, v in store.items())
            await ctx.add_init_script(f"if(!sessionStorage.x){{sessionStorage.x=1;localStorage.clear();{init}}}")
            await ctx.add_init_script(MOCK)
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            await pg.goto(PAGE); await pg.wait_for_timeout(700); await pg.evaluate(SPY)
            return ctx, pg
        async def reload(pg):
            await pg.reload(); await pg.wait_for_timeout(900); await pg.evaluate(SPY)
        async def st(pg): return await pg.evaluate(S)
        async def fix(pg, pos, ms=900):
            await pg.evaluate(f"__geo.fix({pos[0]},{pos[1]})"); await pg.wait_for_timeout(ms)
        async def visibility(pg, v):
            await pg.evaluate(f"window.__vis='{v}';document.dispatchEvent(new Event('visibilitychange'))"); await pg.wait_for_timeout(100)

        # --- Kein Vorlesen mehr ---
        html = open(PAGE[7:], encoding='utf8').read()
        left = sorted(set(re.findall(r'speechSynthesis|SpeechSynthesis|getVoices|id="speak"|optVoice|roadtrip-vorlesen|barMid', html)))
        check(not left, f'no read-aloud code left in the built page: {left}')

        # --- 1. Frisches Profil: Ton und Vibration aus; Ankunft per GPS wechselt die Karte still ---
        ctx, pg = await page({'roadtrip-karte': '200'})
        s0 = await st(pg)
        check(not s0['alert'] and not s0['follow'] and s0['watches'] == 0 and s0['flag'] is None, f'fresh profile: alerts off, not following, no watch {s0["alert"], s0["follow"], s0["watches"]}')
        await pg.click('#gps'); await fix(pg, SIKANNI)
        s1 = await st(pg); want = await pg.evaluate(at(*SIKANNI))
        check(s1['follow'] and s1['idx'] == want and s1['flag'] == '1', f'tap "Where are we?": following, flag stored, first fix jumps to card {s1["idx"]} (want {want})')
        await fix(pg, BUCKING); s2 = await st(pg); want = await pg.evaluate(at(*BUCKING))
        check(s2['idx'] == want and s2['idx'] != s1['idx'] and s2['ch'] == 0 and s2['vib'] == 0, f'alerts off: arrival switches to card {s2["idx"]} silently (chime {s2["ch"]}, vibrate {s2["vib"]})')
        # Bildschirmfotos: Karte mit Leiste, beide Sprachen
        await pg.evaluate("window.scrollTo(0,0)"); await pg.wait_for_timeout(200)
        await pg.screenshot(path='follow-card-en.png')
        await pg.evaluate("setLang('de')"); await pg.wait_for_timeout(500); await pg.screenshot(path='follow-card-de.png')
        bar = await pg.evaluate("(()=>{const b=$('bar'),p=$('prev').getBoundingClientRect(),n=$('next').getBoundingClientRect();return [b.children.length,Math.round(p.width),Math.round(n.width),Math.round(n.left-p.right)]})()")
        check(bar[0] == 2 and bar[1] == bar[2] and bar[3] == 10, f'bottom bar: just the two buttons, equal width, 10px apart {bar}')
        await pg.evaluate("setLang('en')"); await pg.wait_for_timeout(300)

        # --- 2. Ton an: Ankunft mit Ton und Vibration, die erste Ortung nach dem Antippen still ---
        await pg.click('#optsBtn'); await pg.wait_for_timeout(450)
        await pg.screenshot(path='follow-settings-en.png')
        await pg.click('#optsBody button[data-sprache="de"]'); await pg.wait_for_timeout(400); await pg.screenshot(path='follow-settings-de.png')
        lbl = await pg.evaluate("$('optSound').textContent")
        await pg.click('#optsBody button[data-sprache="en"]'); await pg.wait_for_timeout(300)
        await pg.click('#optSound'); await pg.wait_for_timeout(200)
        t = await st(pg)
        check(t['alert'] and t['ch'] == 1 and await pg.evaluate("localStorage.getItem('roadtrip-ton')") == '1' and lbl == 'Ton und Vibration bei neuer Karte',
              f'switching alerts on plays the chime once and is stored (chime {t["ch"]}); German label {lbl!r}')
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(400)
        await pg.click('#gps'); await pg.wait_for_timeout(200)          # aus
        check(await pg.evaluate("localStorage.getItem('roadtrip-mitfahren')") is None, 'tapping the active button off clears the flag')
        await pg.evaluate("__ch=0;__geo.vib=0")
        await pg.click('#gps'); await fix(pg, BUCKING)
        a = await st(pg)
        await fix(pg, PROPHET); c = await st(pg); want = await pg.evaluate(at(*PROPHET))
        check(a['ch'] == 0 and a['vib'] == 0 and c['idx'] == want and c['ch'] == 1 and c['vib'] == 1, f'alerts on: first fix silent ({a["ch"]},{a["vib"]}), arrival at card {c["idx"]} chimes and vibrates ({c["ch"]},{c["vib"]})')

        # --- 3. Neuladen mit erteilter Erlaubnis: Kartenansicht, mitfahren, nächste Karte, still ---
        await pg.evaluate(f"localStorage.setItem('__pos',JSON.stringify([{TOAD[0]},{TOAD[1]}]))")
        await reload(pg); r = await st(pg); want = await pg.evaluate(at(*TOAD))
        check(not r['home'] and r['follow'] and r['idx'] == want and r['ch'] == 0 and r['vib'] == 0 and r['gps'] == 'riding along …',
              f'reload with permission granted: card screen, following, closest card {r["idx"]} (want {want}), silent, button {r["gps"]!r}')
        # --- 4. Neuladen ohne erteilte Erlaubnis: keine Ortung, keine Nachfrage, Merker bleibt ---
        await pg.evaluate("localStorage.setItem('__perm','prompt')")
        await reload(pg); await pg.wait_for_timeout(600); r = await st(pg)
        check(not r['follow'] and r['calls'] == 0 and r['flag'] == '1' and r['gps'] == 'Where are we?' and not r['home'],
              f'reload without granted permission: no geolocation call ({r["calls"]}), not following, flag kept {r["flag"]}, card screen {not r["home"]}')
        await pg.evaluate("localStorage.setItem('__perm','granted')")

        # --- 5. Von Hand blättern pausiert, Neuladen fährt wieder mit ---
        await reload(pg); r0 = await st(pg)
        await pg.click('#next'); await pg.wait_for_timeout(600); r1 = await st(pg)
        check(r0['follow'] and not r1['follow'] and r1['flag'] == '1' and r1['idx'] == r0['idx'] + 1 and 'paused' in r1['stat'], f'flip by hand: following paused, flag kept: {r1["stat"]!r}')
        # verdeckt und wieder sichtbar: bleibt, wo der Leser ist
        await visibility(pg, 'hidden'); await visibility(pg, 'visible'); await pg.wait_for_timeout(700); r2 = await st(pg)
        check(not r2['follow'] and r2['idx'] == r1['idx'], f'paused by hand, page hidden and shown: reader stays on card {r2["idx"]}')
        await reload(pg); r3 = await st(pg); want = await pg.evaluate(at(*TOAD))
        check(r3['follow'] and r3['idx'] == want, f'after the pause, reload resumes following at the closest card {r3["idx"]} (want {want})')

        # --- 6. Seite verdeckt, Beobachtung vom Browser beendet, weitergefahren; wieder sichtbar: still zur nächsten Karte, kein großer Hinweis ---
        await pg.evaluate("__ch=0;__geo.vib=0")
        await visibility(pg, 'hidden')
        await pg.evaluate(f"__geo.watches={{}};__geo.cur={{coords:{{latitude:{FNELSON[0]},longitude:{FNELSON[1]},accuracy:10}},timestamp:Date.now()}}")
        n0 = await pg.evaluate("__geo.calls")
        await visibility(pg, 'visible'); await pg.wait_for_timeout(900)
        v = await st(pg); want = await pg.evaluate(at(*FNELSON))
        check(v['follow'] and v['calls'] > n0 and v['watches'] == 1 and v['idx'] == want and v['ch'] == 0 and v['vib'] == 0 and v['notice'] == '',
              f'back to the page: watch restarted, jumped to closest card {v["idx"]} (want {want}) silently, no missed pill {v["notice"]!r}')
        await fix(pg, PROPHET); await fix(pg, (58.70, -123.40)); v2 = await st(pg)
        check(v2['ch'] >= 1, f'after the resume, the next arrival alerts again (chime {v2["ch"]})')

        # --- 7. Ortungsfehler: Zeitüberschreitung und „nicht verfügbar“ suchen weiter, „nicht erlaubt“ beendet ---
        for code in (3, 2):
            await pg.evaluate(f"__geo.fail({code})"); await pg.wait_for_timeout(200); e = await st(pg)
            check(e['follow'] and e['flag'] == '1' and e['stat'] == 'Still looking for your position …' and e['gps'] == 'riding along …',
                  f'error code {code}: still following, flag kept, calm status {e["stat"]!r}')
        await pg.evaluate("setLang('de')"); await pg.wait_for_timeout(300); e = await st(pg)
        check(e['stat'] == 'Suche weiter nach eurem Standort …' and e['gps'] == 'fährt mit …', f'German: {e["stat"]!r} / {e["gps"]!r}')
        await pg.wait_for_timeout(5300); e = await st(pg)
        check(e['follow'] and e['watches'] == 1, f'the watch is restarted after an error and keeps running ({e["watches"]} watch)')
        await fix(pg, FNELSON); e = await st(pg)
        check(e['stat'].startswith('Ihr seid bei km'), f'a fix after the errors updates the status again: {e["stat"]!r}')
        await pg.evaluate("__geo.fail(1)"); await pg.wait_for_timeout(200); e = await st(pg)
        check(not e['follow'] and e['flag'] is None and 'nicht freigegeben' in e['stat'] and e['gps'] == 'Wo sind wir?', f'permission denied: stops, flag cleared, {e["stat"]!r}')
        await reload(pg); e = await st(pg)
        check(not e['follow'] and e['watches'] == 0, 'after denial a reload does not follow')
        await ctx.close()

        # --- 8. Merker gesetzt, aber noch nie eine Karte gespeichert: direkt in die Kartenansicht ---
        ctx, pg = await page({'roadtrip-mitfahren': '1', '__pos': '[60.72,-135.05]'})
        await pg.wait_for_timeout(500); e = await st(pg)
        check(not e['home'] and e['follow'] and e['idx'] == await pg.evaluate(at(60.72, -135.05)), f'flag set on a profile without saved card: card screen and following ({e["idx"]})')
        await ctx.close()

        # --- 9. Hinweis „N Karten verpasst“ gilt nur für die aktuelle Lage: nach einer Ortung abseits der Route (andere Etappe) weg,
        #        ebenso nach Sprachwechsel, Etappenwahl, Startseite und zurück; Tippen darauf springt nie auf eine alte Etappe ---
        ctx, pg = await page({'roadtrip-karte': '200'})
        M = "({missed:missed.slice(),pill:!!$('pillMiss'),notice:$('notice').textContent,idx,leg:CARDS[idx][0],follow,ghosts:[...document.querySelectorAll('.pane.ghost .notice')].map(n=>n.textContent)})"
        async def fix_card(i, ms=900):
            await pg.evaluate(f"(()=>{{const c=CARDS[{i}],q=placeAt(c[0],c[1]+.4);__geo.fix(q[0],q[1])}})()"); await pg.wait_for_timeout(ms)
        # Etappe 4 (Fort St. John → Fort Nelson), weg vom Etappenanfang, Karten mehr als 2 km auseinander (cardAt rundet um 1.5 km)
        base = await pg.evaluate("CARDS.findIndex((c,i)=>c[0]===3&&c[1]>30&&[0,1,2,3].every(k=>CARDS[i+k+1][0]===3&&CARDS[i+k+1][1]-CARDS[i+k][1]>2))")
        await pg.click('#gps'); await fix_card(base); await fix_card(base + 3)
        m0 = await pg.evaluate(M)
        check(m0['pill'] and m0['missed'] == [base + 1, base + 2] and m0['idx'] == base + 3, f'following: two cards passed → "2 cards missed" pill {m0["notice"]!r} {m0["missed"]}')
        await fix(pg, (40.0, -100.0))      # Kansas: weit weg, nächste Stelle auf einer anderen Etappe
        m1 = await pg.evaluate(M)
        check(not m1['follow'] and m1['leg'] != 3 and not m1['pill'] and m1['missed'] == [] and 'missed' not in m1['notice'] and not any('missed' in g for g in m1['ghosts']),
              f'off-route fix: card of leg {m1["leg"] + 1} shown, no stale missed pill from leg 4 (notice {m1["notice"]!r}, missed {m1["missed"]}, neighbours {m1["ghosts"]})')
        # dasselbe für die anderen Wege zu einer Karte, ausgehend von einer frischen Liste verpasster Karten auf Etappe 4
        async def missed_again():
            await pg.evaluate(f"manual({base}-1);__geo.cur=null"); await pg.wait_for_timeout(300)   # sonst liefert die Nachbildung beim Start wieder Kansas
            await pg.click('#gps'); await fix_card(base); await fix_card(base + 3)
            return await pg.evaluate(M)
        m = await missed_again()
        await pg.evaluate("setLang('de')"); await pg.wait_for_timeout(300); m2 = await pg.evaluate(M)
        check(m['pill'] and m2['pill'] and m2['notice'] == '2 Karten verpasst · ansehen' and m2['missed'] == m['missed'], f'language switch: same situation, pill re-translated {m2["notice"]!r}')
        await pg.evaluate("setLang('en')"); await pg.wait_for_timeout(300)
        await pg.click('#jumpBtn'); await pg.wait_for_timeout(450); await pg.click('#legs button:nth-child(9)'); await pg.wait_for_timeout(900)
        m3 = await pg.evaluate(M)
        check(m3['leg'] == 8 and not m3['pill'] and 'missed' not in m3['notice'], f'leg sheet jump to leg 9: no missed pill from leg 4 ({m3["notice"]!r})')
        await pg.click('#pillBack'); await pg.wait_for_timeout(1100); m4 = await pg.evaluate(M)
        check(m4['follow'] and m4['leg'] == 3 and m4['pill'] and m4['missed'] == m['missed'], f'"Back to where you are": following again on leg 4, its missed cards still listed {m4["missed"]} {m4["notice"]!r}')
        await visibility(pg, 'hidden'); await visibility(pg, 'visible'); await pg.wait_for_timeout(900); m5 = await pg.evaluate(M)
        ml = await pg.evaluate("missed.map(k=>CARDS[k][0])")
        check(m5['follow'] and m5['leg'] == 3 and all(x == 3 for x in ml), f'page hidden and shown while following: missed list only for the current leg {ml} ({m5["notice"]!r})')
        await pg.click('#homeBtn'); await pg.wait_for_timeout(500); await pg.click('#go'); await pg.wait_for_timeout(700); m6 = await pg.evaluate(M)
        check(m6['leg'] == 3 and m6['missed'] == m['missed'], f'home and back to the same card: same situation, same missed cards {m6["missed"]} ({m6["notice"]!r})')
        # erzwungener Zustand: letzte Position unbekannt bzw. abseits, aber noch verpasste Karten → keine Etappe sonst zeigt den Hinweis
        await pg.evaluate("here={leg:0,km:5,d:200}"); await pg.evaluate("manual(CARDS.findIndex(c=>c[0]===12))"); await pg.wait_for_timeout(700); m7 = await pg.evaluate(M)
        check(not m7['pill'] and 'missed' not in m7['notice'] and not any('missed' in g for g in m7['ghosts']), f'(forced) position off route, card on another leg: no missed pill ({m7["notice"]!r}, neighbours {m7["ghosts"]})')
        await ctx.close()

        # --- 10. Fähre: Abseits-Schwelle je Etappe (Fähre 100 km, sonst 80), Tageszeit auf der mehrtägigen Etappe, Zeitzonen ---
        ctx, pg = await page({'roadtrip-karte': '200'})
        # Punkt im Abstand dist (km) von Etappe li: von Wegpunkt k aus nach Westen (dx -1) oder Osten (+1), bis project() den Abstand meldet; nächste Etappe insgesamt dazu
        AWAY = """([li,k,dir,dist])=>{const q=LEGS[li].p[k],r=LEGS[li].p[k+1];let la=(q[1]+r[1])/2,lo=(q[2]+r[2])/2;
         for(let s=0;s<4000&&project(la,lo)[li].d<dist;s++)lo+=dir*.005;const all=project(la,lo),m=all.reduce((a,b)=>b.d<a.d?b:a);return {la,lo,d:all[li].d,near:m.leg}}"""
        li = await pg.evaluate("LEGS.findIndex(L=>L.e)")
        offs = await pg.evaluate("LEGS.map(L=>OFF(L))")
        check(offs[li] == 100 and all(v == 80 for j, v in enumerate(offs) if j != li), f'off-route threshold per leg: ferry {offs[li]} km, all others 80 ({sorted(set(offs))})')
        # Queen Charlotte Sound (zwischen Bella Bella und Cape Caution), 90 km westlich der Linie: auf der Fähre noch auf der Route
        k = await pg.evaluate(f"LEGS[{li}].p.findIndex(q=>q[0]==='Bella Bella')")
        P90 = await pg.evaluate(AWAY, [li, k, -1, 90])
        await pg.click('#gps'); await fix(pg, (P90['la'], P90['lo'])); f1 = await st(pg)
        leg1 = await pg.evaluate("CARDS[idx][0]")
        check(P90['near'] == li and 88 <= P90['d'] <= 93 and f1['follow'] and leg1 == li and f1['stat'].startswith('You are at km'),
              f'ferry: {P90["d"]:.0f} km off the waypoint line in Queen Charlotte Sound counts as on route (following {f1["follow"]}, leg {leg1 + 1}, {f1["stat"]!r})')
        P110 = await pg.evaluate(AWAY, [li, k, -1, 110])
        await fix(pg, (P110['la'], P110['lo'])); f2 = await st(pg)
        check(P110['near'] == li and not f2['follow'] and f2['stat'].startswith('You are about 110 km from the route'), f'ferry: {P110["d"]:.0f} km off → off route ({f2["stat"][:60]!r}…)')
        # Straße (Etappe 4, Fort St. John → Fort Nelson): 90 km östlich ist abseits
        await pg.evaluate("manual(CARDS.findIndex(c=>c[0]===3));__geo.cur=null"); await pg.wait_for_timeout(300)
        R90 = await pg.evaluate(AWAY, [3, 4, 1, 90])
        await pg.click('#gps'); await fix(pg, (R90['la'], R90['lo'])); f3 = await st(pg)
        check(R90['near'] == 3 and not f3['follow'] and f3['stat'].startswith('You are about 90 km from the route'), f'road leg 4: {R90["d"]:.0f} km off → off route as before ({f3["stat"][:60]!r}…)')
        # Tageszeit ohne frische Ortung: Ort der Karte und der Reisetag zu ihrem km (21. Juni am Anfang der Fähre, 25. Juni am Ende), Ortszeit nach Zeitzone
        DP = """([i,pos])=>{lastPos=pos;const o=sunAt;let got=null;sunAt=function(d,la,lo){got=[d.getTime(),la,lo];return o(d,la,lo)};let r;try{r=dayPhase(i)}finally{sunAt=o}
          const loc=new Date(got[0]+tzAt(got[1],got[2])*36e5),now=new Date();return {day:loc.toISOString().slice(0,10),hm:[loc.getUTCHours(),loc.getUTCMinutes()],dev:[now.getHours(),now.getMinutes()],ph:r}}"""
        ids = await pg.evaluate(f"[CARDS.findIndex(c=>c[0]==={li}),CARDS.findIndex(c=>c[0]==={li}&&c[1]>LEGS[{li}].km*.45&&c[1]<LEGS[{li}].km*.55),CARDS.map(c=>c[0]).lastIndexOf({li}),CARDS.findIndex(c=>c[0]==={li}-1)]")
        days = [await pg.evaluate(DP, [i, None]) for i in ids]
        check([d['day'] for d in days] == ['2027-06-21', '2027-06-23', '2027-06-25', '2027-06-17'] and all(abs((d['hm'][0] * 60 + d['hm'][1]) - (d['dev'][0] * 60 + d['dev'][1])) <= 1 for d in days),
              f'mood when browsing (no fresh position): ferry cards at km 0 / middle / end use {[d["day"] for d in days[:3]]}, leg 18 card {days[3]["day"]}, device clock time as local time there {[d["hm"] for d in days]}')
        fresh = await pg.evaluate("(i)=>{lastPos=[48.75,-122.48,Date.now()];const o=sunAt;let got=null;sunAt=function(d,la,lo){got=[d.getTime(),la,lo];return o(d,la,lo)};try{dayPhase(i)}finally{sunAt=o;lastPos=null}return [Math.abs(got[0]-Date.now())<5000,got[1],got[2]]}", ids[2])
        check(fresh[0] and fresh[1] == 48.75, f'mood with a fresh position (following): real date and time and the device position, not the leg date {fresh}')
        tz = await pg.evaluate("[[59.235,-135.445],[58.3,-134.42],[56.81,-132.96],[55.34,-131.64],[54.31,-130.33],[48.72,-122.51],[59.67,-136.56],[60.72,-135.05],[63.34,-142.99],[61.22,-149.89]].map(q=>tzAt(q[0],q[1]))")
        check(tz == [-8, -8, -8, -8, -7, -7, -7, -7, -8, -8], f'time zones: Haines, Juneau, Petersburg, Ketchikan Alaska; Prince Rupert, Bellingham, Chilkat Pass (BC), Whitehorse Pacific/Yukon; Tok, Anchorage Alaska {tz}')
        await ctx.close()

        # --- 11. Hin und zurück auf einer Etappe (Fähre in Auke Bay und Wrangell hinein und wieder hinaus): km läuft weiter, springt nicht zurück ---
        ctx, pg = await page({'roadtrip-karte': '200'})
        # Fahrt entlang der Wegpunkte von lo bis hi km, alle 250 m eine Ortung, seitlich um off km versetzt; project() mit dem letzten Standort
        TRACK = """([li,lo,hi,off])=>{const p=LEGS[li].p,pts=[];
         for(let k=0;k<p.length-1;k++){const a=p[k],b=p[k+1];if(b[3]<lo||a[3]>hi)continue;const n=Math.max(1,Math.round((b[3]-a[3])/.25));
          for(let i=0;i<n;i++){const t=i/n;let la=a[1]+t*(b[1]-a[1]),ln=a[2]+t*(b[2]-a[2]);const f=Math.cos(la*Math.PI/180),dx=(b[2]-a[2])*f,dy=b[1]-a[1],h=Math.hypot(dx,dy)||1;
           la+=-dx/h*off/111;ln+=dy/h*off/111/f;pts.push([la,ln,a[3]+t*(b[3]-a[3])])}}
         let prev=null,back=0,err=0;for(const q of pts){const o=project(q[0],q[1],prev)[li];if(prev)back=Math.max(back,prev.km-o.km);err=Math.max(err,Math.abs(o.km-q[2]));prev=o}
         return [+back.toFixed(2),+err.toFixed(2),pts.length]}"""
        li = await pg.evaluate("LEGS.findIndex(L=>L.e)")
        for name in ('Auke Bay, Fähranleger (Juneau)', 'Wrangell, Fähranleger'):
            km = await pg.evaluate(f"LEGS[{li}].p.find(q=>q[0]==={name!r})[3]")
            res = [await pg.evaluate(TRACK, [li, km - 15, km + 15, off]) for off in (0, .3, -.3)]
            check(all(r[0] <= .5 and r[1] <= 1.5 for r in res), f'ferry in and out of {name} (km {km}), on the line and 300 m to either side: largest step back / largest km error {[r[:2] for r in res]}')
        road = [await pg.evaluate(TRACK, [17, 0, 401, off]) for off in (0, .3)]
        check(all(r[0] <= .5 and r[1] <= 1.5 for r in road[:1]) and road[1][0] <= .5, f'road leg 18 driven end to end: largest step back / largest km error {[r[:2] for r in road]}')
        await ctx.close()

        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
