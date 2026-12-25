import os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILE = 'file://' + os.path.join(ROOT, 'index.html')
import asyncio, sys, json, socket, threading, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, unquote, parse_qs
from playwright.async_api import async_playwright
# Teilen-Test: Knopf auf jeder Karte (oben rechts auf dem Himmel) und „Teilen“ auf der Startseite. navigator.share ist nachgebildet und zeichnet auf:
# Titel, Text und Link (Ursprung + Pfad + #k=…) für erste, mittlere, letzte Karte und Karten mit Sonderzeichen, Englisch und Deutsch; Startseite = Link
# auf die Seite. Abbrechen (AbortError) still; ein anderer Fehler oder fehlendes navigator.share öffnet das Blatt „Teilen“: WhatsApp- und E-Mail-Link
# richtig kodiert (dekodiert verglichen), Kopieren legt genau den Text in die Zwischenablage (auch auf dem alten Weg), „Kopiert“; Schließen mit ×,
# Hintergrund, Escape, Wischen nach unten (echte Berührungen über CDP), Fokus zurück auf den Knopf. Kartenlink #k=…: landet auf genau der Karte
# (beide Sprachen, mehrere Karten), ohne Startseite, ohne Ortung, auch wenn Mitfahren gemerkt ist; #k=… danach aus der Adresse; unbekannt = Startseite;
# hashchange; offline (Service Worker, Server aus) auch. file:// teilt Text ohne Link. Knopf ganz sichtbar (nicht unter der Leiste, ≥ 44 px) bei
# 412×915 und 360×640, beiden Schriften, Sprachen, drei Textgrößen, hell und dunkel; Kontrast über Tag-, Abend- und Nachtbild (Pixel unter dem Knopf);
# Wischen, das auf dem Knopf beginnt, blättert und teilt nicht; Teilen malt keine Bilder neu und ruft kein fit(); keine Fehler, keine fremden Adressen.
# Seite von einem lokalen Server unter /roadtrip-fun-facts/ (wie offlinetest.py). Uhr fest (siehe sheettest.py).
# Schreibt Bildschirmfotos share-*.png ins aktuelle Verzeichnis. Aufruf: python3 src/tests/sharetest.py
SUB = '/roadtrip-fun-facts/'
NOON, DUSK, NIGHT = '2026-12-22T21:00:00Z', '2026-12-23T05:00:00Z', '2026-12-23T10:30:00Z'   # Los Angeles 13:00, 21:00, 2:30

class Server:
    def __init__(self):
        s = socket.socket(); s.bind(('127.0.0.1', 0)); self.port = s.getsockname()[1]; s.close(); self.httpd = None
    def start(self):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                p = urlsplit(self.path).path
                if not p.startswith(SUB): return self.send_error(404)
                name = p[len(SUB):] or 'index.html'; f = os.path.join(ROOT, name)
                if '..' in name or not os.path.isfile(f): return self.send_error(404)
                body = open(f, 'rb').read()
                ct = 'application/manifest+json' if name.endswith('.webmanifest') else (mimetypes.guess_type(name)[0] or 'application/octet-stream')
                if ct.startswith('text/') or ct.endswith('javascript'): ct += '; charset=utf-8'
                try:
                    self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError): pass
        self.httpd = ThreadingHTTPServer(('127.0.0.1', self.port), H); self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
    def stop(self): self.httpd.shutdown(); self.httpd.server_close()

# navigator.share nachgebildet: zeichnet jedes Argument auf (window.__sh); __shMode: ok | abort | throw (wirft sofort) | reject (NotAllowedError) | none (fehlt)
# Ortung und Erlaubnis nachgebildet und gezählt (__geo.w = watchPosition, __geo.g = getCurrentPosition); Erlaubnis aus localStorage.__perm
STUB = """(()=>{window.__sh=[];window.__shMode=localStorage.getItem('__shMode')||'ok';
 const f=function(d){window.__sh.push(JSON.parse(JSON.stringify(d)));const m=window.__shMode;
  if(m==='abort')return Promise.reject(new DOMException('Share canceled','AbortError'));
  if(m==='throw')throw new TypeError('share blocked');
  if(m==='reject')return Promise.reject(new DOMException('Permission denied','NotAllowedError'));
  return Promise.resolve()};
 Object.defineProperty(navigator,'share',{configurable:true,get:()=>window.__shMode==='none'?undefined:f});
 Object.defineProperty(navigator,'canShare',{configurable:true,get:()=>window.__shMode==='none'?undefined:(()=>true)});
 const G={w:0,g:0};window.__geo=G;
 Object.defineProperty(navigator,'geolocation',{value:{watchPosition(){G.w++;return 1},clearWatch(){},getCurrentPosition(){G.g++}},configurable:true});
 Object.defineProperty(navigator,'permissions',{value:{query:()=>Promise.resolve({state:localStorage.getItem('__perm')||'prompt'})},configurable:true})})()"""
NOMODAL = "delete HTMLDialogElement.prototype.showModal"
SPY = """(()=>{if(!window.__spy){window.__spy=1;window.__art=0;const _sa=setArt;window.setArt=function(S,a){const r=_sa(S,a);window.__art+=r;return r}}return 0})()"""
ART = "[window.__art,fitGen,[ART.c,ART.p,ART.n].map(S=>S.style.height+'|'+S.getAttribute('viewBox')+'|'+S._h.length).join(' '),$('text').style.fontSize,$('card').style.paddingTop]"
ST = """({idx,home:document.body.classList.contains('home'),hash:location.hash,href:location.href,sh:SH&&SH.id,open:$('share').open,modal:$('share').classList.contains('modal'),
  focus:document.activeElement&&document.activeElement.id,inside:$('share').contains(document.activeElement),n:__sh.length,last:__sh[__sh.length-1]||null,follow,paused,w:__geo.w,g:__geo.g,lock:document.documentElement.classList.contains('lock'),
  title:$('title').textContent,lang:LANG,done:$('shDone').textContent,wa:$('shWa').getAttribute('href'),mail:$('shMail').getAttribute('href')})"""
BTN = """(()=>{window.scrollTo(0,0);const s=$('shareBtn'),r=s.getBoundingClientRect(),b=$('bar').getBoundingClientRect(),t=$('homeBtn').getBoundingClientRect(),
  x=r.left+r.width/2,y=r.top+r.height/2,hit=document.elementFromPoint(x,y);
  return {l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height,bar:b.top,vw:innerWidth,vh:innerHeight,hit:!!(hit&&hit.closest('#shareBtn')),
   title:!(t.right<=r.left||t.left>=r.right||t.bottom<=r.top||t.top>=r.bottom),ov:document.documentElement.scrollWidth>innerWidth,
   label:s.getAttribute('aria-label'),vis:getComputedStyle(s).visibility,disp:getComputedStyle(s).display}})()"""
# Pixel unter dem Knopf (Bildschirmfoto ohne Knopf) → Scheibe darübergelegt → Kontrast des Symbols; Rückgabe: 5-%-Quantil und Minimum
CONTRAST = """async([b64,fg,bg])=>{const bin=atob(b64),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
 const im=await createImageBitmap(new Blob([u],{type:'image/png'})),c=document.createElement('canvas');c.width=im.width;c.height=im.height;
 const x=c.getContext('2d');x.drawImage(im,0,0);const d=x.getImageData(0,0,c.width,c.height).data;
 const P=s=>s.match(/[\\d.]+/g).map(Number),F=P(fg),B=P(bg),a=B.length>3?B[3]:1;
 const L=(r,g,b)=>{const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(r)+.7152*f(g)+.0722*f(b)},lf=L(F[0],F[1],F[2]),out=[];
 const R=c.width/2;for(let j=0;j<c.height;j++)for(let i=0;i<c.width;i++){if(Math.hypot(i+.5-R,j+.5-R)>R*.82)continue;const k=(j*c.width+i)*4;
  const m=[0,1,2].map(q=>B[q]*a+d[k+q]*(1-a)),lb=L(m[0],m[1],m[2]);out.push((Math.max(lf,lb)+.05)/(Math.min(lf,lb)+.05))}
 out.sort((p,q)=>p-q);return [out[Math.floor(out.length*.05)],out[0],out.length]}"""

async def touch(cdp, pts, ms=300):
    x, y = pts[0]
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
    for x, y in pts[1:]:
        await asyncio.sleep(ms / max(1, len(pts) - 1) / 1000)
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y}]})
    await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
def line(x0, y0, x1, y1, n=20): return [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n + 1)]

def card_key(c):
    h = 0x811c9dc5
    for ch in c[3]: h = ((h ^ ord(ch)) * 16777619) & 0xffffffff
    s = ''
    while True:
        h, r = divmod(h, 36); s = '0123456789abcdefghijklmnopqrstuvwxyz'[r] + s
        if not h: break
    return f'{c[0] + 1}-{s}'

async def main():
    srv = Server(); srv.start(); URL = f'http://127.0.0.1:{srv.port}{SUB}'
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails, errs, foreign = [], [], []
        def check(c, msg, quiet=False):
            if not c or not quiet: print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        async def page(url=None, vw=412, vh=915, lang='en', card=None, font='hand', size='normal', look=None, mode='ok', perm=None, follow=False,
                       clock=NOON, nomodal=False, hash=''):
            url = url or URL
            ctx = await b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles')
            if url.startswith('http'): await ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=url.split(SUB)[0])
            ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith((URL, 'file:', 'data:', 'blob:')) else None)
            store = {'roadtrip-sprache': lang, 'roadtrip-schrift': font, 'roadtrip-groesse': size, '__shMode': mode}
            if card is not None: store['roadtrip-karte'] = str(card)
            if look: store['roadtrip-darstellung'] = look
            if perm: store['__perm'] = perm
            if follow: store['roadtrip-mitfahren'] = '1'
            init = ''.join(f"localStorage.setItem({k!r},{v!r});" for k, v in store.items())
            await ctx.add_init_script(f"if(!sessionStorage.x){{sessionStorage.x=1;localStorage.clear();{init}}}")
            await ctx.add_init_script(STUB)
            if nomodal: await ctx.add_init_script(NOMODAL)
            pg = await ctx.new_page(); await pg.clock.set_fixed_time(clock)
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            await pg.goto(url + hash); await pg.wait_for_timeout(600)
            return ctx, pg
        async def st(pg): return await pg.evaluate(ST)

        # Erwartete Texte unabhängig von der Seite (aus den Rohdaten CARDS/LEGS)
        ctx, pg = await page()
        CARDS, LEGS, N = await pg.evaluate("[CARDS,LEGS,CARDS.length]")
        await ctx.close()
        def expect(i, lg, link=True):
            c = CARDS[i]; L = LEGS[c[0]]
            t, x = ((c[5] or c[3]), (c[6] or c[4])) if lg == 'en' else (c[3], c[4])
            cl = (f"Roadtrip Cards · Leg {c[0] + 1}: {L['a']} → {L['b']}, km {c[1]}" if lg == 'en' else f"Roadtrip-Karten · Etappe {c[0] + 1}: {L['a']} → {L['b']}, km {c[1]}")
            return t, f"{t}\n\n{x}\n\n{cl}", (URL + '#k=' + card_key(c)) if link else None
        find = lambda f: next(i for i, c in enumerate(CARDS) if f(c))
        SPECIAL = sorted({find(lambda c: 'ġ' in c[4] + c[6]), find(lambda c: 'Ł' in c[4] + c[6]), find(lambda c: any(ch in c[3] for ch in 'äöüß') and '„' in c[4]),
                          find(lambda c: '’' in c[5] and '"' not in c[5])})
        SAMPLE = [0, N // 2, N - 1] + SPECIAL
        keys = [card_key(c) for c in CARDS]
        check(len(set(keys)) == N, f'card keys unique: {len(set(keys))} of {N}; special cards {SPECIAL}')

        # --- 1. Karte teilen: Titel, Text, Link in beiden Sprachen ---
        for lg in ('en', 'de'):
            ctx, pg = await page(lang=lg, card=0); await pg.evaluate(SPY)
            bad = []
            for i in SAMPLE:
                await pg.evaluate(f"show({i})"); await pg.wait_for_timeout(600)   # Nachbarn erst fertig vorbereiten lassen (prepSoon)
                a0 = await pg.evaluate(ART)
                await pg.tap('#shareBtn'); await pg.wait_for_timeout(250)
                s = await st(pg); a1 = await pg.evaluate(ART)
                t, x, u = expect(i, lg)
                got = s['last'] or {}
                if not (got.get('title') == t and got.get('text') == x and got.get('url') == u and s['idx'] == i and not s['open'] and a0 == a1): bad.append((i, got, u, a0 == a1))
                await pg.wait_for_timeout(700)
            check(not bad, f'{lg}: card share passes title/text/url for cards {SAMPLE} (first, middle, last, special characters); no picture repaint, no fit(), card stays: {bad[:2]}')
            if lg == 'de':
                await pg.evaluate(f"show({SPECIAL[0]})"); await pg.tap('#shareBtn'); await pg.wait_for_timeout(250)
                print('     example (de):', json.dumps((await st(pg))['last'], ensure_ascii=False))
            else:
                await pg.evaluate("show(CARDS.findIndex(c=>c[0]===5)+3)"); await pg.tap('#shareBtn'); await pg.wait_for_timeout(250)
                print('     example (en):', json.dumps((await st(pg))['last'], ensure_ascii=False))
            await ctx.close()

        # --- 2. Startseite teilen: Link auf die Seite ---
        for lg in ('en', 'de'):
            ctx, pg = await page(lang=lg)
            await pg.tap('#shareHome'); await pg.wait_for_timeout(250)
            s = await st(pg); exp = {'title': 'Roadtrip Cards', 'text': f'Roadtrip Cards: {N} curiosities between Seattle, Alaska and the Yukon', 'url': URL} if lg == 'en' else \
                {'title': 'Roadtrip-Karten', 'text': f'Roadtrip-Karten: {N} Kuriositäten zwischen Seattle, Alaska und dem Yukon', 'url': URL}
            check(s['last'] == exp and s['home'] and not s['open'], f'{lg}: start screen share passes the plain page URL: {s["last"]}')
            await ctx.close()

        # --- 3. Abbrechen still, andere Fehler und fehlendes navigator.share → Blatt ---
        for mode in ('abort', 'throw', 'reject', 'none'):
            ctx, pg = await page(card=40, mode=mode)
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(450)
            s = await st(pg)
            if mode == 'abort': check(s['n'] == 1 and not s['open'] and s['sh'] is None and not s['lock'], f'AbortError (user cancelled): silent, no sheet ({s["n"]} share call, open {s["open"]})')
            else: check(s['open'] and s['modal'] and s['sh'] == 'share' and s['inside'] and s['lock'], f'{mode}: fallback sheet opens as a modal bottom sheet, focus inside, page locked (share calls {s["n"]})')
            await ctx.close()

        # --- 4. Blatt: WhatsApp, E-Mail, Kopieren (Zwischenablage und alter Weg), Schließen auf vier Wegen, Fokus zurück ---
        for lg in ('en', 'de'):
            for frm in ('card', 'home'):
                ctx, pg = await page(lang=lg, card=(SPECIAL[0] if frm == 'card' else None), mode='none')
                cdp = await ctx.new_cdp_session(pg)
                opener = 'shareBtn' if frm == 'card' else 'shareHome'
                if frm == 'card':
                    t, x, u = expect(SPECIAL[0], lg); full = x + '\n' + u
                else:
                    t = 'Roadtrip Cards' if lg == 'en' else 'Roadtrip-Karten'
                    full = (f'Roadtrip Cards: {N} curiosities between Seattle, Alaska and the Yukon' if lg == 'en' else f'Roadtrip-Karten: {N} Kuriositäten zwischen Seattle, Alaska und dem Yukon') + '\n' + URL
                await pg.evaluate(SPY) if frm == 'card' else None
                a0 = await pg.evaluate(ART) if frm == 'card' else None
                await pg.tap('#' + opener); await pg.wait_for_timeout(450)
                s = await st(pg)
                wa = urlsplit(s['wa']); wt = parse_qs(wa.query).get('text', [''])[0]
                ml = s['mail']; mq = parse_qs(ml.split('?', 1)[1]) if '?' in ml else {}
                check(s['open'] and wa.scheme == 'https' and wa.netloc == 'wa.me' and wt == full and ml.startswith('mailto:?') and mq.get('subject') == [t] and mq.get('body') == [full]
                      and '+' not in s['wa'] and '%0A' in s['wa'],
                      f'{lg} from {frm}: WhatsApp and mail links carry the exact text + link (decoded equal; newlines %0A, spaces %20)')
                labels = await pg.evaluate("[...document.querySelectorAll('#shareBody .shr')].map(e=>[e.textContent.trim(),e.getBoundingClientRect().height,e.tagName,e.getAttribute('target')])+'|'+$('shareH').textContent")
                check(('WhatsApp,' in labels and ('E-mail' in labels if lg == 'en' else 'E-Mail' in labels) and ('Copy text' in labels if lg == 'en' else 'Text kopieren' in labels)
                       and ('|Share' if lg == 'en' else '|Teilen') in labels), f'{lg}: sheet labels {labels}')
                await pg.tap('#shCopy'); await pg.wait_for_timeout(300)
                clip = await pg.evaluate("navigator.clipboard.readText()"); s = await st(pg)
                check(clip == full and s['done'] == ('Copied' if lg == 'en' else 'Kopiert') and s['open'], f'{lg} from {frm}: copy puts the exact text on the clipboard, confirmation {s["done"]!r}')
                # alter Weg (keine Clipboard-API): execCommand
                await pg.evaluate("window.__clip=navigator.clipboard;navigator.__proto__&&Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true});__clip.writeText('-');$('shDone').textContent=''")
                await pg.tap('#shCopy'); await pg.wait_for_timeout(300)
                clip2 = await pg.evaluate("__clip.readText()"); s = await st(pg)
                check(clip2 == full and s['done'] == ('Copied' if lg == 'en' else 'Kopiert') and s['focus'] == 'shCopy' and s['open'],
                      f'{lg} from {frm}: copy without the Clipboard API (execCommand) works too, focus stays on the button ({s["focus"]})')
                # Schließen: ×
                await pg.tap('#share .sheetX'); await pg.wait_for_timeout(450); s = await st(pg)
                ok1 = not s['open'] and s['focus'] == opener and not s['lock']
                # Hintergrund
                await pg.wait_for_timeout(500); await pg.tap('#' + opener); await pg.wait_for_timeout(450)
                await pg.touchscreen.tap(200, 30); await pg.wait_for_timeout(450); s = await st(pg)
                ok2 = not s['open'] and s['focus'] == opener
                # Escape
                await pg.wait_for_timeout(500); await pg.tap('#' + opener); await pg.wait_for_timeout(450)
                await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450); s = await st(pg)
                ok3 = not s['open'] and s['focus'] == opener
                # Wischen nach unten an der Kopfzeile
                await pg.wait_for_timeout(500); await pg.tap('#' + opener); await pg.wait_for_timeout(450)
                g = await pg.evaluate("(()=>{const t=$('share').querySelector('.sheetTop h3').getBoundingClientRect(),d=$('share').getBoundingClientRect();return [t.left+20,(t.top+t.bottom)/2,d.height]})()")
                await touch(cdp, line(g[0], g[1], g[0] + 3, g[1] + g[2] * .6, 24), ms=500); await pg.wait_for_timeout(500); s = await st(pg)
                ok4 = not s['open'] and s['focus'] == opener and not s['lock']
                # WhatsApp antippen schließt das Blatt (Navigation hier unterdrückt: keine fremde Adresse)
                await pg.wait_for_timeout(500); await pg.tap('#' + opener); await pg.wait_for_timeout(450)
                await pg.evaluate("document.addEventListener('click',e=>{if(e.target.closest('a.shr'))e.preventDefault()},{once:true})")
                await pg.tap('#shWa'); await pg.wait_for_timeout(450); s = await st(pg)
                ok5 = not s['open'] and s['focus'] == opener
                a1 = await pg.evaluate(ART) if frm == 'card' else None
                check(ok1 and ok2 and ok3 and ok4 and ok5 and a0 == a1 and s['home'] == (frm == 'home'),
                      f'{lg} from {frm}: sheet closes by × {ok1}, backdrop {ok2}, Escape {ok3}, swipe down {ok4}, tapping WhatsApp {ok5}; focus back on #{opener}; pictures/fit untouched {a0 == a1}')
                if lg == 'en' and frm == 'card':
                    await pg.tap('#shareBtn'); await pg.wait_for_timeout(450); await pg.screenshot(path='share-sheet-en.png')
                await ctx.close()

        # --- 5. Ersatz ohne showModal: Blatt klappt unter der Karte auf ---
        ctx, pg = await page(card=40, mode='none', nomodal=True)
        await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s = await st(pg)
        await pg.wait_for_timeout(700); await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s2 = await st(pg)
        check(s['open'] and not s['modal'] and s['sh'] is None and not s2['open'], f'without showModal: share panel opens inline under the card and closes on the next tap ({s["open"]}, {s2["open"]})')
        await ctx.close()

        # --- 6. Kartenlink #k=… ---
        for lg in ('en', 'de'):
            for i in [0, 137, N // 2, N - 1] + SPECIAL[:2]:
                ctx, pg = await page(lang=lg, hash='#k=' + keys[i])
                s = await st(pg); t = expect(i, lg)[0]
                check(s['idx'] == i and not s['home'] and s['title'] == t and s['lang'] == lg and s['hash'] == '' and s['href'] == URL and not s['follow'] and s['w'] == 0 and s['g'] == 0,
                      f'{lg}: #k={keys[i]} opens card {i} directly ({s["title"]!r}), no start screen, no geolocation (watch {s["w"]}, get {s["g"]}), fragment dropped -> {s["href"]}', quiet=True)
                if i == 137:
                    await pg.tap('#next'); await pg.wait_for_timeout(500); s2 = await st(pg)
                    await pg.reload(); await pg.wait_for_timeout(600); s3 = await st(pg)
                    check(s2['idx'] == i + 1 and s3['idx'] == i + 1 and not s3['home'], f'{lg}: after a deep link, next works ({s2["idx"]}) and a reload resumes normally ({s3["idx"]})')
                await ctx.close()
        print(f'ok   (deep links checked quietly: 6 cards x en/de)' if not any('opens card' in f for f in fails) else 'FAIL deep links')
        # gemerktes Mitfahren mit erteilter Erlaubnis: der Link startet keine Ortung (pausiert bis zum nächsten Laden), danach läuft resume() wie immer
        ctx, pg = await page(card=5, follow=True, perm='granted', hash='#k=' + keys[300])
        s = await st(pg)
        await pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); await pg.wait_for_timeout(300); s1 = await st(pg)
        await pg.reload(); await pg.wait_for_timeout(700); s2 = await st(pg)
        check(s['idx'] == 300 and not s['follow'] and s['paused'] and s['w'] == 0 and not s1['follow'] and s2['follow'] and s2['w'] >= 1,
              f'deep link with stored following + granted permission: lands on card 300 without geolocation ({s["w"]}), stays paused when visible again; the next plain load resumes following ({s2["follow"]})')
        await ctx.close()
        # unbekannt, fremdes Fragment, hashchange
        ctx, pg = await page(card=12, hash='#k=6-zzzzzz')
        s = await st(pg)
        check(s['home'] and s['hash'] == '', f'unknown #k=6-zzzzzz: start screen, fragment dropped, no error ({s["home"]})')
        await pg.evaluate(f"location.hash='#k={keys[500]}'"); await pg.wait_for_timeout(500); s = await st(pg)
        check(s['idx'] == 500 and not s['home'] and s['hash'] == '' and s['paused'], f'hashchange from the start screen opens card 500 ({s["idx"]})')
        await pg.tap('#optsBtn'); await pg.wait_for_timeout(450)
        await pg.evaluate(f"location.hash='#k={keys[N - 1]}'"); await pg.wait_for_timeout(600); s = await st(pg)
        op = await pg.evaluate("$('opts').open")
        check(s['idx'] == N - 1 and not op and not s['lock'] and s['hash'] == '', f'hashchange with the settings sheet open: sheet closes, card {s["idx"]}')
        await pg.evaluate("location.hash='#k=3-nope'"); await pg.wait_for_timeout(300); s = await st(pg)
        check(s['idx'] == N - 1 and not s['home'] and s['hash'] == '', 'hashchange to an unknown card: stays, fragment dropped')
        await pg.evaluate("location.hash='#etwas'"); await pg.wait_for_timeout(300); s = await st(pg)
        check(s['idx'] == N - 1 and s['hash'] == '#etwas', 'other fragments are left alone')
        await ctx.close()

        # --- 7. file://: Text ohne Link, Kartenlink geht auch ---
        ctx, pg = await page(url=FILE, card=SPECIAL[1])
        await pg.tap('#shareBtn'); await pg.wait_for_timeout(250); s = await st(pg); t, x, _ = expect(SPECIAL[1], 'en')
        check(s['last'] == {'title': t, 'text': x}, f'file://: shares title and text without a link ({sorted((s["last"] or {}).keys())})')
        await pg.evaluate("window.__shMode='none'"); await pg.wait_for_timeout(700); await pg.tap('#shareBtn'); await pg.wait_for_timeout(450); s = await st(pg)
        check(s['open'] and parse_qs(urlsplit(s['wa']).query).get('text') == [x], 'file:// fallback sheet: WhatsApp text without a link')
        await ctx.close()
        ctx, pg = await page(url=FILE, hash='#k=' + keys[222]); s = await st(pg)
        check(s['idx'] == 222 and s['hash'] == '', f'file:// deep link opens card 222 ({s["idx"]})')
        await ctx.close()

        # --- 8. Knopf ganz sichtbar: Größen, Schriften, Sprachen, Textgrößen, hell/dunkel ---
        bad = []; n = 0
        for vw, vh in ((412, 915), (360, 640)):
            for font in ('hand', 'druck'):
                for lg in ('en', 'de'):
                    for size in ('normal', 'gross', 'sehrgross'):
                        for look in ('hell', 'dunkel'):
                            ctx, pg = await page(vw=vw, vh=vh, lang=lg, font=font, size=size, look=look, card=0)
                            for i in (0, 1, 40, 139, 300, 437, 520, 777, N - 1):
                                await pg.evaluate(f"show({i})"); r = await pg.evaluate(BTN); n += 1
                                lab = 'Share this card' if lg == 'en' else 'Diese Karte teilen'
                                if not (r['l'] >= 0 and r['r'] <= r['vw'] and r['t'] >= 0 and r['b'] <= r['bar'] and r['w'] >= 44 and r['h'] >= 44 and r['hit'] and not r['title'] and not r['ov']
                                        and r['label'] == lab and r['vis'] == 'visible'):
                                    bad.append((vw, font, lg, size, look, i, r))
                            await ctx.close()
        check(not bad, f'share button fully visible, inside the viewport, above the bar, >= 44 px, hit-testable, clear of the title, labelled, no horizontal overflow: {n} checks, {len(bad)} bad {bad[:2]}')
        ctx, pg = await page(card=0)
        r = await pg.evaluate("(()=>{const s=getComputedStyle($('shareBtn'));return [s.display]})()")
        await pg.tap('#homeBtn'); await pg.wait_for_timeout(300)
        h = await pg.evaluate("getComputedStyle($('shareBtn')).display")
        check(r == ['flex'] and h == 'none', f'card share button hidden on the start screen ({h})')
        await ctx.close()

        # --- 9. Kontrast über dem Bild: Tag, Abend, Nacht (Mond auch rechts), hell und dunkel ---
        worst = []
        for clock, cards, mood in ((NOON, (0, 300, 520, 900), 'day'), (DUSK, (0, 20, 41), 'dusk'), (NIGHT, (0, 7, 15, 22, 33, 40, 48, 60, 70), 'night')):
            for look in ('hell', 'dunkel'):
                ctx, pg = await page(card=0, look=look, clock=clock, vw=412, vh=915)
                for i in cards:
                    await pg.evaluate(f"show({i})"); await pg.wait_for_timeout(80)
                    ph = await pg.evaluate("[PH,document.body.classList.contains('night')]")
                    r = await pg.evaluate("(()=>{const r=$('shareBtn').getBoundingClientRect(),s=getComputedStyle($('shareBtn'));return [r.left,r.top,r.width,r.height,s.color,s.backgroundColor]})()")
                    await pg.evaluate("$('shareBtn').style.visibility='hidden'")
                    png = await pg.screenshot(clip={'x': r[0], 'y': r[1], 'width': r[2], 'height': r[3]})
                    await pg.evaluate("$('shareBtn').style.visibility=''")
                    import base64
                    q = await pg.evaluate(CONTRAST, [base64.b64encode(png).decode(), r[4], r[5]])
                    worst.append((round(q[0], 2), round(q[1], 2), mood, look, i, ph[1]))
                await ctx.close()
        lo = min(worst)
        check(lo[0] >= 3.0, f'share icon contrast against the picture under it (disc composited), 5th percentile >= 3:1 (WCAG non-text): worst {lo}; per mood ' +
              str({m: min(w[0] for w in worst if w[2] == m) for m in ('day', 'dusk', 'night')}))

        # --- 10. Wischen, das auf dem Knopf beginnt: blättert, teilt nicht; Tippen blättert nicht ---
        for vw, vh in ((412, 915), (360, 640)):
            ctx, pg = await page(vw=vw, vh=vh, card=200); cdp = await ctx.new_cdp_session(pg)
            r = await pg.evaluate("(()=>{const r=$('shareBtn').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
            await touch(cdp, line(r[0], r[1], r[0] - vw * .6, r[1] + 6, 14), ms=260); await pg.wait_for_timeout(700); s = await st(pg)
            await touch(cdp, line(r[0], r[1], r[0] + vw * .6, r[1] + 6, 14), ms=260); await pg.wait_for_timeout(700); s2 = await st(pg)
            check(s['idx'] == 201 and s2['idx'] == 200 and s['n'] == 0 and s2['n'] == 0 and not s['open'] and not s2['open'],
                  f'{vw}x{vh}: horizontal swipe starting on the share button flips the card ({s["idx"]}, back {s2["idx"]}) and does not share ({s2["n"]} calls)')
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s = await st(pg)
            check(s['idx'] == 200 and s['n'] == 1, f'{vw}x{vh}: a tap on it shares once and does not flip ({s["n"]}, idx {s["idx"]})')
            await ctx.close()

        # --- 11. Startseite: „Einstellungen · Teilen“ in einer Zeile, ohne Scrollen bei 412×915, keine Überschneidung bei 360×640 ---
        for vw, vh in ((412, 915), (360, 640)):
            for font in ('hand', 'druck'):
                for lg in ('en', 'de'):
                    ctx, pg = await page(vw=vw, vh=vh, lang=lg, font=font)
                    # gemessen ohne die Zeile „gespeichert“ (sie macht die Startseite in Handschrift schon vorher 10/58 px zu hoch, siehe info)
                    rdy = await pg.evaluate("(()=>{const e=$('readyHome'),h=e.hidden;e.hidden=false;const v=document.documentElement.scrollHeight-innerHeight;e.hidden=true;return v})()")
                    r = await pg.evaluate("""(()=>{const o=$('optsHome').getBoundingClientRect(),s=$('shareHome').getBoundingClientRect(),p=document.querySelector('#home .hset').getBoundingClientRect();
                      return {row:Math.abs(o.top-s.top)<1,apart:o.right<=s.left,inside:o.left>=0&&s.right<=innerWidth,h:[o.height,s.height,p.height],scroll:document.documentElement.scrollHeight-innerHeight,
                       txt:$('shareHome').textContent,fam:getComputedStyle($('shareHome')).fontFamily.split(',')[0]}})()""")
                    ok = r['row'] and r['apart'] and r['inside'] and min(r['h'][:2]) >= 44 and r['h'][2] < 45 and (r['scroll'] <= 0 or vh == 640) and r['txt'] == ('Share' if lg == 'en' else 'Teilen')
                    check(ok, f'{vw}x{vh} {font} {lg}: start screen "Settings · {r["txt"]}" in one row, no collision, >= 44 px, line height unchanged {r["h"][2]}, overflow {r["scroll"]} px (info: with the "saved" line {rdy} px), font {r["fam"]}')
                    if vw == 412 and lg == 'de': await pg.screenshot(path=f'share-home-{font}-de.png')
                    await ctx.close()

        # --- 12. Offline: Service Worker aktiv, Server aus, Netz aus → der Kartenlink öffnet trotzdem die Karte ---
        ctx, pg = await page(lang='de')
        try: await pg.wait_for_function("!$('readyHome').hidden", timeout=15000); ready = True
        except Exception: ready = False
        ck = await pg.evaluate("caches.keys().then(ks=>Promise.all(ks.map(k=>caches.open(k).then(c=>c.keys()).then(r=>r.map(q=>q.url)))))")
        srv.stop(); await ctx.set_offline(True)
        await pg.goto(URL + '#k=' + keys[640]); await pg.wait_for_timeout(800); s = await st(pg)
        await pg.goto(URL + 'index.html#k=' + keys[641]); await pg.wait_for_timeout(800); s2 = await st(pg)
        flat = [u for c in ck for u in c]
        check(ready and s['idx'] == 640 and not s['home'] and s['hash'] == '' and s2['idx'] == 641 and not any('#' in u for u in flat),
              f'offline (server stopped): deep link opens card 640 ({s["idx"]}) and via index.html card 641 ({s2["idx"]}); cache keys carry no fragment ({len(flat)} entries)')
        await pg.screenshot(path='share-offline-deeplink-de.png')
        await ctx.close()

        check(not foreign, f'no requests to other hosts: {sorted(set(foreign))[:5]}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
