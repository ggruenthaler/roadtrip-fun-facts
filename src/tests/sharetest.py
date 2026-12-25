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
# Bild der Karte (13.): geteilt wird eine JPEG-Datei (Name, Größe) mit der Unterschrift „Titel\nLink“ ohne eigenes url-Feld, vorbereitet und aus dem Klick heraus;
# im Browser dekodiert: Maße, nicht leer, Aquarell wirklich gemalt, Filter erhalten (Korn gegen die flache Fassung); pixelgleich bei allen drei Textgrößen;
# Sprache/Schrift/hell-dunkel/Tageszeit verwerfen das vorbereitete Bild, das nächste Teilen zeigt den neuen Stand; Vorbereiten nur nach dem Landen, nie beim Wischen,
# nicht auf der Startseite, nicht kurz vor dem Kartenwechsel beim Mitfahren, malt nichts neu, kein fit(); „Bild wird erstellt …“ nach 300 ms; Mitfahren wechselt
# währenddessen → die angetippte Karte wird geteilt; ohne navigator.share Blatt mit Vorschau, Bild speichern (Download), Bild kopieren (PNG), Objekt-URLs freigegeben;
# NotAllowedError → Blatt, Bild bleibt; Abstufung ohne Filter / ohne Bild; nichts exportierbar → Text; offline. canShare ohne Dateien → Text wie bisher.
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

# navigator.share nachgebildet: zeichnet jedes Argument auf (window.__sh; Dateien als name/type/size, die Datei selbst in window.__shFiles; window.__shEv = noch im Klick aufgerufen);
# __shMode: ok | abort | throw (wirft sofort) | reject (NotAllowedError) | none (fehlt) | nofiles (canShare lehnt Dateien ab)
# Ortung und Erlaubnis nachgebildet und gezählt (__geo.w = watchPosition, __geo.g = getCurrentPosition); Erlaubnis aus localStorage.__perm
STUB = """(()=>{window.__sh=[];window.__shFiles=null;window.__shMode=localStorage.getItem('__shMode')||'ok';
 const f=function(d){const o=JSON.parse(JSON.stringify(d));if(d.files){o.files=[...d.files].map(x=>({name:x.name,type:x.type,size:x.size}));window.__shFiles=[...d.files]}
  (window.__shEv=window.__shEv||[]).push(!!(window.event&&window.event.type==='click'));window.__sh.push(o);const m=window.__shMode;
  if(m==='abort')return Promise.reject(new DOMException('Share canceled','AbortError'));
  if(m==='throw')throw new TypeError('share blocked');
  if(m==='reject')return Promise.reject(new DOMException('Permission denied','NotAllowedError'));
  return Promise.resolve()};
 Object.defineProperty(navigator,'share',{configurable:true,get:()=>window.__shMode==='none'?undefined:f});
 Object.defineProperty(navigator,'canShare',{configurable:true,get:()=>window.__shMode==='none'?undefined:(d=>!(window.__shMode==='nofiles'&&d&&d.files))});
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

# Bild auswerten (im Browser dekodiert): Maße, Streuung der Helligkeit im Bildteil und im Textteil, Korn (mittlerer Unterschied waagerechter Nachbarpixel)
# im Himmel unter dem Titel, Mittelwert, SHA-256 der Bytes. which: 'file' = zuletzt geteilte Datei, 'simg' = vorbereitetes Bild
IMG = """async(which)=>{const B=which==='file'?__shFiles[0]:SIMG.blob,im=await createImageBitmap(B),c=document.createElement('canvas');c.width=im.width;c.height=im.height;
 const x=c.getContext('2d');x.drawImage(im,0,0);const W=im.width;
 const reg=(y0,y1)=>{const d=x.getImageData(0,y0,W,y1-y0).data;let n=0,m=0,q=0,g=0,gn=0,p=0;for(let i=0;i<d.length;i+=4){const l=.3*d[i]+.59*d[i+1]+.11*d[i+2];m+=l;q+=l*l;n++;
  if((i/4)%W){g+=Math.abs(l-(.3*d[i-4]+.59*d[i-3]+.11*d[i-2]));gn++}}m/=n;return {sd:Math.round(Math.sqrt(q/n-m*m)*10)/10,mean:Math.round(m),grain:Math.round(g/gn*100)/100}};
 const h=[...new Uint8Array(await crypto.subtle.digest('SHA-256',await B.arrayBuffer()))].map(v=>v.toString(16).padStart(2,'0')).join('').slice(0,16);
 const px=x.getImageData(0,0,W,im.height).data,ph=[...new Uint8Array(await crypto.subtle.digest('SHA-256',px.buffer))].map(v=>v.toString(16).padStart(2,'0')).join('').slice(0,16);
 return {w:W,h:im.height,pic:reg(140,560),sky:reg(150,230),text:reg(Math.round(im.height*.62),Math.round(im.height*.86)),hash:h,pix:ph,size:B.size,type:B.type}}"""
# Bilder als data:-SVG scheitern lassen oder verzögern: __svgFail = 'filter' (nur mit Aquarellfilter) | 'all'; __svgDelay = ms
SVGSTUB = """(()=>{const d=Object.getOwnPropertyDescriptor(HTMLImageElement.prototype,'src');Object.defineProperty(HTMLImageElement.prototype,'src',{configurable:true,get(){return d.get.call(this)},
 set(v){const s=String(v);if(s.startsWith('data:image/svg+xml')){const f=window.__svgFail;
  if(f==='all'||(f==='filter'&&decodeURIComponent(s).includes('filter="url(#wc)"'))){setTimeout(()=>this.onerror&&this.onerror(new Event('error')),0);return}
  if(window.__svgDelay){setTimeout(()=>d.set.call(this,v),window.__svgDelay);return}}d.set.call(this,v)}})})()"""
# Objekt-URLs zählen (angelegt/freigegeben)
URLSPY = """(()=>{window.__ou={c:0,r:0};const c=URL.createObjectURL,r=URL.revokeObjectURL;URL.createObjectURL=function(b){__ou.c++;return c.call(URL,b)};URL.revokeObjectURL=function(u){__ou.r++;return r.call(URL,u)}})()"""
# Vorbereiten protokollieren: [Zeit, Karte, während einer Bewegung?, Antippen?]
SHOTSPY = """(()=>{if(window.__shotLog)return 0;window.__shotLog=[];const o=shotJob;window.shotJob=function(i,k,tap){if(!(SJOB&&SJOB.k===k))__shotLog.push([Math.round(performance.now()),i,document.body.classList.contains('swp')||!!G||!!X,tap?1:0]);return o(i,k,tap)};return 0})()"""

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
            km = f"{c[1]:,}" if lg == 'en' else f"{c[1]:,}".replace(',', '.')   # ab 1000 gegliedert (Fähre): 1,234 / 1.234
            cl = (f"Roadtrip Cards · Leg {c[0] + 1}: {L['a']} → {L['b']}, km {km}" if lg == 'en' else f"Roadtrip-Karten · Etappe {c[0] + 1}: {L['a']} → {L['b']}, km {km}")
            return t, f"{t}\n\n{x}\n\n{cl}", (URL + '#k=' + card_key(c)) if link else None
        def slug(t):
            import unicodedata, re
            t = t.lower().replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue').replace('ß', 'ss')
            t = ''.join(ch for ch in unicodedata.normalize('NFKD', t) if not unicodedata.combining(ch))
            t = re.sub(r'[^a-z0-9]+', '-', t).lstrip('-')[:48].rstrip('-')
            return t or 'card'
        def fname(i, lg): c = CARDS[i]; return f"roadtrip-{c[0] + 1}-{slug(expect(i, lg)[0])}.jpg"
        find = lambda f: next(i for i, c in enumerate(CARDS) if f(c))
        SPECIAL = sorted({find(lambda c: 'ġ' in c[4] + c[6]), find(lambda c: 'Ł' in c[4] + c[6]), find(lambda c: any(ch in c[3] for ch in 'äöüß') and '„' in c[4]),
                          find(lambda c: '’' in c[5] and '"' not in c[5])})
        SAMPLE = [0, N // 2, N - 1] + SPECIAL
        keys = [card_key(c) for c in CARDS]
        check(len(set(keys)) == N, f'card keys unique: {len(set(keys))} of {N}; special cards {SPECIAL}')

        # --- 1. Karte teilen: Bild (vorbereitet, aus dem Antippen heraus) mit Unterschrift Titel + Link; ohne Dateien wie bisher Titel, Text, Link ---
        for lg in ('en', 'de'):
            ctx, pg = await page(lang=lg, card=0); await pg.evaluate(SPY)
            bad = []
            for i in SAMPLE:
                await pg.evaluate(f"show({i})"); await pg.wait_for_timeout(700)   # Nachbarn und Bild im Leerlauf vorbereiten lassen (900 ms + Leerlauf, bis 1,5 s)
                try: await pg.wait_for_function("!!SIMG&&SIMG.key===shotKey(idx)", timeout=4000); ready = True
                except Exception: ready = False
                a0 = await pg.evaluate(ART)
                await pg.tap('#shareBtn'); await pg.wait_for_timeout(300)
                s = await st(pg); a1 = await pg.evaluate(ART); ev = await pg.evaluate("__shEv[__shEv.length-1]")
                t, x, u = expect(i, lg)
                got = s['last'] or {}; f = (got.get('files') or [{}])[0]
                if not (ready and ev and got.get('title') == t and got.get('text') == t + '\n' + u and 'url' not in got and f.get('type') == 'image/jpeg' and f.get('name') == fname(i, lg)
                        and 10240 < f.get('size', 0) < 1.5e6 and s['idx'] == i and not s['open'] and a0 == a1): bad.append((i, ready, ev, got, u, a0 == a1))
                await pg.wait_for_timeout(700)
            check(not bad, f'{lg}: card share passes a JPEG file (right name, 10 KB-1.5 MB) + caption "title\\nlink" (no separate url) for cards {SAMPLE}; picture prepared before the tap, '
                           f'share called inside the click; no picture repaint, no fit(), card stays: {bad[:2]}')
            await pg.evaluate(f"show({SPECIAL[0] if lg == 'de' else 'CARDS.findIndex(c=>c[0]===5)+3'})"); await pg.wait_for_timeout(1600)
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(300)
            print(f'     example ({lg}):', json.dumps((await st(pg))['last'], ensure_ascii=False))
            await ctx.close()
            # Dateien gehen nicht (canShare lehnt ab): Text wie bisher
            ctx, pg = await page(lang=lg, card=0, mode='nofiles'); bad = []
            for i in SAMPLE:
                await pg.evaluate(f"show({i})"); await pg.wait_for_timeout(1000)
                await pg.tap('#shareBtn'); await pg.wait_for_timeout(300)
                s = await st(pg); t, x, u = expect(i, lg)
                if s['last'] != {'title': t, 'text': x, 'url': u} or s['open']: bad.append((i, s['last']))
                await pg.wait_for_timeout(600)
            check(not bad, f'{lg}: canShare refuses files -> text share exactly as before (title, text, url) for {SAMPLE}: {bad[:2]}')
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
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(700)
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
        await pg.wait_for_timeout(1200); await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s = await st(pg); t, x, _ = expect(SPECIAL[1], 'en')
        lst = s['last'] or {}
        check(lst.get('title') == t and lst.get('text') == t and 'url' not in lst and (lst.get('files') or [{}])[0].get('type') == 'image/jpeg',
              f'file://: shares the picture with the title as caption, no link ({sorted(lst.keys())}, text {lst.get("text")!r})')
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

        # --- 13. Das Bild: Inhalt, Abstufung, Vorbereiten, Einstellungen, Blatt mit Vorschau, Speichern/Kopieren, Fehlerwege ---
        async def ready(pg, ms=4000):
            try: await pg.wait_for_function("!!SIMG&&SIMG.key===shotKey(idx)", timeout=ms); return True
            except Exception: return False
        async def setsize(pg, v):
            await pg.evaluate(f"document.querySelector('#optsBody button[data-groesse=\"{v}\"]').click()")
        async def setfont(pg, v):
            await pg.evaluate(f"document.querySelector('#optsBody button[data-schrift=\"{v}\"]').click()")
        CARD = SPECIAL[2]
        for lg in ('en', 'de'):
            ctx, pg = await page(lang=lg, card=CARD); await pg.evaluate(SPY)
            ok_r = await ready(pg); meta = await pg.evaluate("({lv:SIMG.lv,ms:SIMG.ms,w:SIMG.w,h:SIMG.h})")
            a0 = await pg.evaluate(ART)
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s = await st(pg)
            im = await pg.evaluate(IMG, 'file'); a1 = await pg.evaluate(ART)
            t, x, u = expect(CARD, lg); lst = s['last'] or {}
            check(ok_r and im['w'] == 1080 and 1400 < im['h'] < 3200 and im['pic']['sd'] > 8 and im['text']['sd'] > 8 and lst.get('text') == f'{t}\n{u}' and lst['text'].split('\n')[-1] == u
                  and meta['lv'] == 0 and a0 == a1,
                  f'{lg}: shared picture decodes to {im["w"]}x{im["h"]} ({im["size"] // 1024} KB, {im["type"]}), not blank (spread picture {im["pic"]["sd"]}, text {im["text"]["sd"]}), '
                  f'watercolour SVG really rasterised (level {meta["lv"]}), caption ends with the deep link on its own line; generated in {meta["ms"]} ms; pictures/fit untouched {a0 == a1}')
            if lg == 'en':
                # Aquarellfilter erhalten? Korn im Himmel mit Filter gegen dasselbe Bild ohne Filter
                flat = await pg.evaluate("""async()=>{const o=shotArt;window.shotArt=(h,lv,...a)=>lv===0?Promise.resolve(null):o(h,lv,...a);const r=await cardShot(idx,{k:'t',dead:()=>false});window.shotArt=o;
                  const k=SIMG;SIMG=r;return k}""")
                im_flat = await pg.evaluate(IMG, 'simg'); lv1 = await pg.evaluate("SIMG.lv")
                check(lv1 == 1 and im['sky']['grain'] > im_flat['sky']['grain'] * 1.5, f'watercolour filter survived rasterisation in Chromium: grain in the sky {im["sky"]["grain"]} vs flat fallback {im_flat["sky"]["grain"]} (level {lv1})')
            await ctx.close()

        # Textgröße: das Bild ist bei normal / groß / sehr groß pixelgleich (und bytegleich), das vorbereitete Bild bleibt beim Umschalten erhalten
        for font in ('hand', 'druck'):
            ctx, pg = await page(card=CARD, font=font)
            await ready(pg); await pg.evaluate("window.__s0=SIMG")
            hs = []; kept = []
            for v in ('normal', 'gross', 'sehrgross'):
                await setsize(pg, v); await pg.wait_for_timeout(1300)
                kept.append(await pg.evaluate("SIMG===__s0"))
                r = await pg.evaluate("""async()=>{const r=await cardShot(idx,{k:'t',dead:()=>false});const k=SIMG;SIMG=r;return [r.h,r.lv]}""")
                im = await pg.evaluate(IMG, 'simg'); await pg.evaluate("SIMG=__s0")
                hs.append((v, r[0], im['pix'], im['hash']))
            check(len({h[2] for h in hs}) == 1 and len({h[3] for h in hs}) == 1 and all(kept),
                  f'{font}: picture identical under text size normal/large/very large (pixels and bytes: {[h[1:] for h in hs]}); prepared picture kept across text-size changes {kept}')
            await ctx.close()

        # Sprache, Schrift, hell/dunkel, Tageszeit: das vorbereitete Bild fällt weg, das nächste Teilen zeigt den neuen Zustand (Bild und Unterschrift)
        ctx, pg = await page(card=CARD, look='hell')
        await ready(pg); await pg.tap('#shareBtn'); await pg.wait_for_timeout(300)
        base = await pg.evaluate(IMG, 'file'); last0 = (await st(pg))['last']; res = []
        steps = [('language de', "setLang('de')"), ('font print', "document.querySelector('#optsBody button[data-schrift=\"druck\"]').click()"),
                 ('dark', "setLook('dunkel',true)"), ('night mood', None)]
        prev = base; keys_ = [await pg.evaluate("SIMG.key")]
        for name, js in steps:
            k0 = await pg.evaluate("SIMG&&SIMG.key")
            if js: await pg.evaluate(js)
            else: await pg.clock.set_fixed_time(NIGHT); await pg.evaluate("paint()")
            gone = await pg.evaluate("!SIMG||SIMG.key!==" + json.dumps(k0))
            ok_r = await ready(pg); await pg.wait_for_timeout(900)
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(300)
            im = await pg.evaluate(IMG, 'file'); lst = (await st(pg))['last']; key = await pg.evaluate("SIMG.key")
            res.append((name, gone, ok_r, im['hash'] != prev['hash'], key, lst['text'].split('\n')[0], (lst['files'] or [{}])[0].get('name'), im['text']['mean'])); keys_.append(key)
            prev = im
        de_t = expect(CARD, 'de')[0]
        good = all(r[1] and r[2] and r[3] for r in res) and res[0][5] == de_t and res[0][6] == fname(CARD, 'de') and '|d|' in res[1][4] and '|n|' in res[2][4] and res[2][7] < base['text']['mean'] - 60 and keys_[4].split('|')[4] != keys_[3].split('|')[4]
        check(good, f'switching language / font / appearance / mood discards the prepared picture and the next share carries the new state: {res}')
        await ctx.close()

        # Vorbereiten: erst wenn die Karte liegt, nie während eines Wischens; höchstens ein Bild; veraltetes fällt sofort weg; nicht auf der Startseite
        ctx, pg = await page(card=300, vw=412, vh=915); cdp = await ctx.new_cdp_session(pg)
        await pg.evaluate(SHOTSPY); await pg.evaluate(SPY); await ready(pg)
        await pg.evaluate("__shotLog.length=0")
        await pg.tap('#next'); await pg.wait_for_timeout(350); stale = await pg.evaluate("idx===301&&SIMG===null")
        await pg.wait_for_timeout(2200); lg1 = await pg.evaluate("__shotLog.slice()"); r1 = await pg.evaluate("!!SIMG&&SIMG.i===idx&&SIMG.key===shotKey(idx)")
        # Finger hält mitten im Wischen 3 s still: kein Vorbereiten
        await pg.evaluate("__shotLog.length=0;SIMG=null")
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 300, 'y': 500}]})
        for k in range(1, 9):
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 300 - k * 12, 'y': 502}]}); await asyncio.sleep(.02)
        await pg.wait_for_timeout(3000); during = await pg.evaluate("__shotLog.slice()")
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 60, 'y': 502}]})
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); await pg.wait_for_timeout(2500)
        after = await pg.evaluate("[__shotLog.slice(),idx,!!SIMG&&SIMG.key===shotKey(idx)]"); a = await pg.evaluate(ART)
        await pg.tap('#homeBtn'); await pg.wait_for_timeout(200); await pg.evaluate("__shotLog.length=0"); await pg.wait_for_timeout(2500); home = await pg.evaluate("__shotLog.length")
        check(stale and r1 and lg1 and all(not e[2] for e in lg1) and lg1[0][1] == 301 and not during and after[1] == 302 and after[2] and after[0] and all(not e[2] for e in after[0]) and home == 0,
              f'pre-render after landing only ({lg1}), stale picture dropped at once ({stale}), nothing while a finger holds a swipe for 3 s ({during}), after the swipe lands: {after[0]} ready {after[2]}; none on the start screen ({home})')
        await ctx.close()

        # Vorbereiten selbst malt keine Bildebene neu und ruft kein fit()
        ctx, pg = await page(card=640); await pg.evaluate(SPY); await ready(pg); await pg.wait_for_timeout(500)
        a0 = await pg.evaluate(ART); await pg.evaluate("SIMG=null;clearTimeout(simgT);simgT=0;shotSoon(10)"); r_ = await ready(pg); a1 = await pg.evaluate(ART)
        check(r_ and a0 == a1, f'a pre-render repaints no picture layer and calls no fit() ({a0 == a1}: {a1})')
        await ctx.close()

        # Mitfahren: kurz vor dem Wechsel zur nächsten Karte wird nicht vorbereitet
        ctx, pg = await page(card=300); await pg.evaluate(SHOTSPY); await ready(pg)
        await pg.evaluate("""(()=>{const c=CARDS[idx],nk=CARDS[idx+1][1];here={leg:c[0],km:nk-1.8,d:1};follow=true;__shotLog.length=0;SIMG=null;clearTimeout(simgT);simgT=0;shotSoon(10)})()""")
        await pg.wait_for_timeout(1500); near_ = await pg.evaluate("[__shotLog.length,nextAfter(here.leg,here.km)]")
        await pg.evaluate("here.km-=1;shotSoon(10)"); await pg.wait_for_timeout(2000); far_ = await pg.evaluate("__shotLog.length")
        await pg.evaluate("follow=false;here=null")
        check(near_[0] == 0 and far_ >= 1, f'following, card switch 0.3 km ahead (nextAfter {near_[1]:.2f} km): no pre-render ({near_[0]}); 1.3 km ahead it prepares ({far_})')
        await ctx.close()

        # Nicht vorbereitet + langsam (600 ms): nach 300 ms „Preparing picture …“ am Knopf; Mitfahren wechselt währenddessen die Karte → geteilt wird die angetippte Karte (Bild und Text)
        for lg in ('en', 'de'):
            ctx, pg = await page(lang=lg, card=500); await pg.add_init_script(SVGSTUB); await pg.reload(); await pg.wait_for_timeout(300)
            await pg.evaluate("window.__svgDelay=600;SIMG=null;clearTimeout(simgT);simgT=1")   # kein Vorbereiten
            await pg.tap('#shareBtn'); await pg.wait_for_timeout(150)
            w0 = await pg.evaluate("$('shWait').hidden")
            await pg.evaluate("arrive(idx+1)"); await pg.wait_for_timeout(350)
            w1 = await pg.evaluate("[!$('shWait').hidden,$('shWait').textContent,$('shareBtn').classList.contains('busy'),getComputedStyle($('shWait')).fontFamily.split(',')[0]]")
            await pg.wait_for_timeout(1500); s = await st(pg); w2 = await pg.evaluate("[$('shWait').hidden,idx,SIMG&&SIMG.i]")
            t, x, u = expect(500, lg); lst = s['last'] or {}
            check(w0 and w1[0] and w1[2] and w1[1] == ('Preparing picture …' if lg == 'en' else 'Bild wird erstellt …') and w2[0] and w2[1] == 501 and lst.get('text') == f'{t}\n{u}'
                  and (lst.get('files') or [{}])[0].get('name') == fname(500, lg) and w2[2] != 500,
                  f'{lg}: slow picture: no label before 300 ms ({w0}), then {w1[1]!r} ({w1[3]}), gone afterwards; following switched to card {w2[1]} meanwhile -> shared the tapped card 500 '
                  f'({lst.get("files")}), its picture not kept as prepared ({w2[2]})')
            await ctx.close()

        # Teilen fehlt: Blatt mit Vorschau; Bild speichern = Download mit richtigem Namen; Bild kopieren = PNG in der Zwischenablage; Objekt-URLs werden freigegeben
        for vw, vh in ((360, 640), (412, 915)):
            for lg in ('en', 'de'):
                ctx, pg = await page(lang=lg, card=CARD, mode='none', vw=vw, vh=vh); await pg.add_init_script(URLSPY); await pg.reload(); await pg.wait_for_timeout(300)
                await ready(pg); await pg.tap('#shareBtn'); await pg.wait_for_timeout(500)
                pv = await pg.evaluate("""(()=>{const i=$('shImg'),r=i.getBoundingClientRect(),d=$('share').getBoundingClientRect(),b=$('share').querySelector('.sheetBody');
                  return {vis:!$('shPic').hidden,nw:i.naturalWidth,w:r.width,h:r.height,top:r.top-d.top,save:$('shSave').textContent.trim(),copy:!$('shCopyImg').hidden&&$('shCopyImg').textContent.trim(),
                   scroll:b.scrollHeight-b.clientHeight,sheetH:d.height,vh:innerHeight,fam:getComputedStyle($('shSave')).fontFamily.split(',')[0]}})()""")
                await pg.screenshot(path=f'share-sheet-preview-{lg}-{vw}x{vh}.png')
                async with pg.expect_download() as dl: await pg.tap('#shSave')
                d = await dl.value; dn = d.suggested_filename
                await pg.tap('#shCopyImg'); await pg.wait_for_timeout(600)
                clip = await pg.evaluate("navigator.clipboard.read().then(it=>it.flatMap(i=>i.types)).catch(e=>String(e))"); done = (await st(pg))['done']
                await pg.tap('#share .sheetX'); await pg.wait_for_timeout(4600)
                ou = await pg.evaluate("[__ou.c,__ou.r,$('shImg').getAttribute('src'),SHD&&SHD.img]")
                check(pv['vis'] and pv['nw'] == 1080 and pv['h'] >= 90 and pv['save'] == ('Save picture' if lg == 'en' else 'Bild speichern') and pv['copy'] == ('Copy picture' if lg == 'en' else 'Bild kopieren')
                      and dn == fname(CARD, lg) and 'image/png' in clip and done == ('Copied' if lg == 'en' else 'Kopiert') and ou[0] >= 2 and ou[0] == ou[1] and ou[2] is None and ou[3] is None
                      and (pv['scroll'] <= 0 or vw == 360),
                      f'{lg} {vw}x{vh}: no navigator.share -> sheet with preview ({pv["w"]:.0f}x{pv["h"]:.0f}, sheet {pv["sheetH"]:.0f}/{pv["vh"]}, body overflow {pv["scroll"]}px), '
                      f'"{pv["save"]}" downloads {dn}, "{pv["copy"]}" puts {clip} on the clipboard ({done}); object URLs created {ou[0]} = revoked {ou[1]}, preview released')
                await ctx.close()

        # Geste verfallen (NotAllowedError) beim noch nicht fertigen Bild: Blatt mit Vorschau; das Bild bleibt, das nächste Antippen teilt sofort
        ctx, pg = await page(card=CARD, mode='reject'); await pg.add_init_script(SVGSTUB); await pg.reload(); await pg.wait_for_timeout(300)
        await pg.evaluate("SIMG=null;clearTimeout(simgT);simgT=1")
        await pg.tap('#shareBtn'); await pg.wait_for_timeout(900); s = await st(pg)
        pv = await pg.evaluate("[!$('shPic').hidden,$('shImg').naturalWidth,!!SIMG&&SIMG.key===shotKey(idx)]")
        await pg.tap('#share .sheetX'); await pg.wait_for_timeout(600); await pg.evaluate("window.__shMode='ok'")
        await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s2 = await st(pg); ev = await pg.evaluate("__shEv[__shEv.length-1]")
        check(s['open'] and s['n'] == 1 and pv[0] and pv[1] == 1080 and pv[2] and s2['n'] == 2 and ev and (s2['last'].get('files') or [{}])[0].get('type') == 'image/jpeg',
              f'NotAllowedError after generating: sheet with preview {pv[:2]}, picture kept ({pv[2]}); next tap shares it inside the click ({ev})')
        await ctx.close()

        # Abstufung: Filter scheitert → flach; SVG scheitert ganz → Papierstreifen; jedes Mal wird ein Bild geteilt. Nichts exportierbar → Text wie bisher
        for fail, lvx in (('filter', 1), ('all', 2)):
            ctx, pg = await page(card=CARD); await pg.add_init_script(SVGSTUB); await pg.add_init_script(f"window.__svgFail='{fail}'"); await pg.reload(); await pg.wait_for_timeout(300)
            await ready(pg); lv = await pg.evaluate("SIMG.lv"); await pg.tap('#shareBtn'); await pg.wait_for_timeout(300)
            lst = (await st(pg))['last'] or {}; im = await pg.evaluate(IMG, 'file')
            check(lv == lvx and (lst.get('files') or [{}])[0].get('type') == 'image/jpeg' and im['text']['sd'] > 8,
                  f'SVG rasterisation fails ({fail}): degraded to level {lv} ({im["w"]}x{im["h"]}), picture still shared')
            await ctx.close()
        ctx, pg = await page(card=CARD); await pg.add_init_script("HTMLCanvasElement.prototype.toBlob=function(){throw new Error('blocked')}"); await pg.reload(); await pg.wait_for_timeout(1500)
        await pg.tap('#shareBtn'); await pg.wait_for_timeout(500); s = await st(pg); t, x, u = expect(CARD, 'en')
        check(s['last'] == {'title': t, 'text': x, 'url': u} and not s['open'], f'no picture possible at all (toBlob blocked): silent text share as before ({sorted((s["last"] or {}).keys())})')
        await ctx.close()

        # Zeit unter vierfach gedrosselter CPU (grober Anhalt für ein Mittelklasse-Handy)
        ctx, pg = await page(card=CARD); cdp = await ctx.new_cdp_session(pg); await ready(pg)
        await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 4})
        tms = await pg.evaluate("""async()=>{const o=[];for(const i of [idx,idx+1,idx+2]){const t=performance.now(),r=await cardShot(i,{k:'t',dead:()=>false});o.push([Math.round(performance.now()-t),r.lv])}return o}""")
        await cdp.send('Emulation.setCPUThrottlingRate', {'rate': 1})
        print(f'info generation time with 4x CPU throttling: {tms} (ms, level)')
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
        try: await pg.wait_for_function("!!SIMG&&SIMG.key===shotKey(idx)", timeout=4000)
        except Exception: pass
        await pg.tap('#shareBtn'); await pg.wait_for_timeout(300); s3 = await st(pg)
        check((s3['last'].get('files') or [{}])[0].get('type') == 'image/jpeg' and s3['last']['text'].endswith('#k=' + keys[641]), f'offline: sharing card 641 still sends the picture + deep link')
        await ctx.close()

        check(not foreign, f'no requests to other hosts: {sorted(set(foreign))[:5]}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
