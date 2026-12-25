import os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import asyncio, sys, re, time, hashlib, socket, threading, mimetypes
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
# Offline-Test: die Seite wie auf GitHub Pages unter einem Unterpfad von einem lokalen Server (127.0.0.1), mit Cache-Control: max-age=600.
# Erster Besuch (Service Worker, Cache, Zeile „gespeichert“ erst wenn wahr), dann Netz aus UND Server aus (Karte, Blättern, GPS, Einstellungen,
# Sprache), frischer Aufruf von Verzeichnis und index.html, neue Fassung (Wechsel erst beim nächsten Laden, alter Cache weg),
# langsames Netz (20 s Verzögerung), file:// ohne Service Worker. Schreibt Bildschirmfotos offline-*.png ins aktuelle Verzeichnis.
# Aufruf: python3 src/tests/offlinetest.py
SUB = '/roadtrip-fun-facts/'
FILES = ['index.html', 'manifest.webmanifest', 'icon.png', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png']
FAST_MS = 1500   # mit gespeicherter Seite: Karte steht nach höchstens so vielen Millisekunden, auch wenn der Server 20 s braucht

class Server:
    """Statischer Server auf der Repo-Wurzel unter SUB. over: Dateien ersetzen, delay: Verzögerung je Datei (s), slow: alle Antworten verzögern."""
    def __init__(self):
        s = socket.socket(); s.bind(('127.0.0.1', 0)); self.port = s.getsockname()[1]; s.close()
        self.over, self.delay, self.slow, self.log, self.httpd = {}, {}, 0, [], None
    def start(self):
        srv = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                p = urlsplit(self.path).path
                if not p.startswith(SUB): return self.send_error(404)
                name = p[len(SUB):] or 'index.html'
                srv.log.append(name)
                d = srv.slow or srv.delay.get(name, 0)
                if d: time.sleep(d)
                if name in srv.over: body = srv.over[name]
                else:
                    f = os.path.join(ROOT, name)
                    if '..' in name or not os.path.isfile(f): return self.send_error(404)
                    body = open(f, 'rb').read()
                ct = 'application/manifest+json' if name.endswith('.webmanifest') else (mimetypes.guess_type(name)[0] or 'application/octet-stream')
                if ct.startswith('text/') or ct.endswith('javascript'): ct += '; charset=utf-8'
                try:
                    self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
                    self.send_header('Cache-Control', 'max-age=600'); self.end_headers(); self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError): pass
        self.httpd = ThreadingHTTPServer(('127.0.0.1', self.port), H); self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
    def stop(self):
        self.httpd.shutdown(); self.httpd.server_close()

# Zustand von Service Worker und Cache aus Sicht der Seite
STATE = """async()=>{const r=await navigator.serviceWorker.getRegistration(),ks=await caches.keys(),o={};
 for(const k of ks){const c=await caches.open(k);o[k]=(await c.keys()).map(q=>q.url.split('/').pop())}
 return {active:r&&r.active&&r.active.state,installing:!!(r&&(r.installing||r.waiting)),ctrl:!!navigator.serviceWorker.controller,keys:ks,files:o,
  readyHome:!$('readyHome').hidden,optReady:!$('optReady').hidden,txt:$('readyHome').textContent,v2:!!document.getElementById('v2mark')}}"""

async def main():
    srv = Server(); srv.start(); URL = f'http://127.0.0.1:{srv.port}{SUB}'
    html = open(os.path.join(ROOT, 'index.html'), 'rb').read(); sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf8').read()
    V1 = re.search(r"const V='([0-9a-f]+)'", sw).group(1)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        fails = []; errs = []; failed = []; foreign = []
        def check(c, msg):
            print(('ok   ' if c else 'FAIL ') + msg)
            if not c: fails.append(msg)
        check(hashlib.sha256(html).hexdigest()[:16] == V1, f'sw.js carries the hash of index.html ({V1})')

        # --- Keine fremden Adressen in der gebauten Seite: alles, was nach URL aussieht ---
        txt = html.decode('utf8')
        urls = sorted(set(re.findall(r'(?:https?:)?//[A-Za-z0-9.-]+\.[a-z]{2,}[^\s"\'<>)\\]*', txt)))
        refs = sorted(set(re.findall(r'(?:href|src)\s*=\s*["\']?([^"\'\s>]{0,30})', txt)) | set(m[:30] for m in re.findall(r'url\(([^)]*)\)', txt)))
        # Ausnahme: die beiden Ziele im Blatt „Teilen“ (WhatsApp, E-Mail). Gewöhnliche Links, erst das Antippen öffnet sie; die Seite selbst lädt nichts von dort.
        TAP = ['https://wa.me/?text=', 'mailto:?subject=']
        check(urls == ['http://www.w3.org/2000/svg%22', TAP[0]], f'URL-like strings in index.html: {urls} (only the SVG namespace inside the data: favicon, and the user-tapped WhatsApp link of the share sheet)')
        # Dazu zwei Zuweisungen im Skript, deren Wert eine Objekt-URL (blob:) des selbst gezeichneten Kartenbilds ist: Vorschau im Blatt und „Bild speichern“
        OBJ = ['shPrevU;I.alt=T(', 'u;a.download=r.name;a.style.di']
        check(all(r.startswith(('data:', '#')) or r in ['icon.png', 'manifest.webmanifest'] + TAP + OBJ for r in refs), f'href/src/url() targets: {refs}')

        ctx = await b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2, permissions=['geolocation'],
                                  geolocation={'latitude': 57.24, 'longitude': -122.70})
        ctx.on('requestfailed', lambda r: failed.append(r.url))
        ctx.on('request', lambda r: foreign.append(r.url) if not r.url.startswith((URL, 'data:')) else None)
        async def page():
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            return pg

        # --- 1. Erster Besuch mit Netz; das größte Symbol kommt 2,5 s verzögert, die Zeile darf vorher nicht erscheinen ---
        srv.delay = {'icon-maskable-512.png': 2.5}
        pg = await page(); t0 = time.time()
        await pg.goto(URL); await pg.wait_for_timeout(1000)
        st = await pg.evaluate(STATE)
        check(not st['readyHome'] and not st['optReady'] and st['active'] is None and not any('index.html' in f for f in st['files'].values()),
              f'while installing: no confirmation, SW not active, page not cached yet {st["active"], st["files"]}')
        await pg.screenshot(path='offline-home-installing-en.png')
        await pg.wait_for_function("!$('readyHome').hidden", timeout=15000)
        st = await pg.evaluate(STATE); t1 = time.time() - t0
        check(st['active'] in ('activating', 'activated') and st['keys'] == ['roadtrip-' + V1] and sorted(st['files']['roadtrip-' + V1]) == sorted(FILES) and t1 > 2.4,
              f'first visit: SW {st["active"]}, cache {st["keys"]} holds {sorted(st["files"].get("roadtrip-" + V1, []))}, confirmation after {t1:.1f}s')
        check(st['txt'] == 'Saved on this phone. Works without signal.' and st['optReady'], f'confirmation on start screen and in settings: {st["txt"]!r}')
        await pg.wait_for_timeout(300); await pg.screenshot(path='offline-home-en.png')
        await pg.click('#home .lang button[data-sprache="de"]'); await pg.wait_for_timeout(300)
        t = await pg.evaluate("$('readyHome').textContent")
        check(t == 'Auf diesem Handy gespeichert. Läuft auch ohne Netz.', f'start screen German: {t!r}')
        await pg.screenshot(path='offline-home-de.png')
        await pg.click('#home .lang button[data-sprache="en"]'); await pg.wait_for_timeout(200)
        ctl = await pg.evaluate("!!navigator.serviceWorker.controller")
        check(ctl, 'page is controlled by the service worker after the first visit')
        await pg.close()

        # --- 2. Netz aus und Server aus ---
        await ctx.set_offline(True); srv.stop(); srv.delay = {}
        pg = await page(); await pg.goto(URL); await pg.wait_for_timeout(800)
        st = await pg.evaluate(STATE)
        check(st['readyHome'] and await pg.is_visible('#go'), f'offline reload: start screen with confirmation {st["readyHome"]}')
        await pg.click('#go'); await pg.wait_for_timeout(500)
        c0 = await pg.evaluate("[idx,$('title').textContent]")
        await pg.click('#next'); await pg.wait_for_timeout(600)
        c1 = await pg.evaluate("[idx,$('title').textContent,ct(CARDS[idx])[0]]")
        check(c0[1] and c1[0] == c0[0] + 1 and c1[1] == c1[2], f'offline: card shows and flips {c0} -> {c1}')
        await pg.click('#gps'); await pg.wait_for_timeout(1500)
        g = await pg.evaluate("[CARDS[idx][0],CARDS[idx][1],$('stat').textContent,CARDS.reduce((r,c,i)=>c[0]===3&&c[1]<=182.5?i:r,-1),idx]")
        check(g[0] == 3 and g[4] == g[3] and 'km 18' in g[2], f'offline: GPS fix at Sikanni Chief opens leg 4 km {g[1]} (card {g[4]}, want {g[3]}): {g[2]!r}')
        await pg.click('#gps'); await pg.wait_for_timeout(200)
        await pg.click('#optsBtn'); await pg.wait_for_timeout(500)
        o = await pg.evaluate("[SH&&SH.id,!$('optReady').hidden,$('optReady').textContent]")
        await pg.evaluate("$('optReady').scrollIntoView({block:'end'})"); await pg.wait_for_timeout(100)
        await pg.screenshot(path='offline-settings-en.png')
        await pg.click('#optsBody button[data-sprache="de"]'); await pg.wait_for_timeout(500)
        d = await pg.evaluate("[$('optReady').textContent,$('optsH').textContent,$('day').textContent]")
        await pg.screenshot(path='offline-settings-de.png')
        check(o[0] == 'opts' and o[1] and o[2] == 'Saved on this phone. Works without signal.' and d[0] == 'Auf diesem Handy gespeichert. Läuft auch ohne Netz.'
              and d[1] == 'Einstellungen' and d[2].startswith('Etappe '), f'offline: settings sheet with confirmation {o}, language switch -> {d}')
        await pg.click('#optsBody button[data-sprache="en"]'); await pg.wait_for_timeout(300)
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(400)
        await pg.close()
        for u in (URL, URL + 'index.html', URL + 'index.html?from=homescreen'):
            pg = await page()
            try:
                r = await pg.goto(u); await pg.wait_for_timeout(600)
                ok = await pg.evaluate("[$('title').textContent.length>0,!$('readyHome').hidden]")
            except Exception as e: ok = [False, str(e)[:80]]
            check(ok[0] and ok[1], f'offline fresh navigation to {u[len(URL) - len(SUB):]}: card {ok[0]}, confirmation {ok[1]}')
            await pg.close()

        # --- 3. Neue Fassung: geänderte index.html mit passender sw.js ---
        html2 = html.replace(b'</body>', b'<i id="v2mark" hidden></i></body>'); V2 = hashlib.sha256(html2).hexdigest()[:16]
        srv.over = {'index.html': html2, 'sw.js': sw.replace(V1, V2).encode()}; srv.delay = {'icon-maskable-512.png': 2.5}
        srv.start(); await ctx.set_offline(False)
        pg = await page(); await pg.goto(URL); await pg.wait_for_timeout(800)
        await pg.evaluate("window.__alive=1")
        mid = await pg.evaluate(STATE)
        check(not mid['v2'] and 'index.html' in mid['files'].get('roadtrip-' + V1, []), f'online visit after publishing: old copy opens at once, old cache still complete while the new one loads {mid["keys"]}')
        # alle 200 ms nachsehen: zu jedem Zeitpunkt muss eine vollständige Fassung im Cache liegen
        gap, both = [], False
        for _ in range(150):
            st = await pg.evaluate(STATE)
            full = [k for k, f in st['files'].items() if sorted(f) == sorted(FILES)]
            if not full: gap.append(st['files'])
            both = both or len(st['keys']) == 2
            if st['keys'] == ['roadtrip-' + V2] and full: break
            await pg.wait_for_timeout(200)
        check(not gap and both, f'during the update there was always a complete copy cached (gaps {gap[:2]}), old and new cache seen side by side {both}')
        st = await pg.evaluate(STATE); alive = await pg.evaluate("window.__alive===1")
        check(st['keys'] == ['roadtrip-' + V2] and sorted(st['files']['roadtrip-' + V2]) == sorted(FILES), f'new cache complete, old one gone: {st["keys"]} {st["files"]}')
        check(alive and not st['v2'], f'open page was not swapped mid-session (alive {alive}, new content shown {st["v2"]})')
        await pg.reload(); await pg.wait_for_timeout(600)
        st = await pg.evaluate(STATE)
        check(st['v2'] and st['readyHome'], f'next load shows the new version {st["v2"]}, confirmation {st["readyHome"]}')
        await pg.close()
        # Server liefert eine neue sw.js, aber noch die alte Seite (z. B. halb verteilte Veröffentlichung): nichts übernehmen, alte Fassung bleibt
        srv.over = {'index.html': html2, 'sw.js': sw.replace(V1, '0' * 16).encode()}; srv.delay = {}; n0 = srv.log.count('sw.js')
        pg = await page(); await pg.goto(URL)
        for _ in range(50):
            if srv.log.count('sw.js') > n0: break
            await pg.wait_for_timeout(200)
        await pg.wait_for_timeout(2500)
        st = await pg.evaluate(STATE)
        check(srv.log.count('sw.js') > n0 and st['keys'] == ['roadtrip-' + V2] and st['v2'] and st['readyHome'] and not st['installing'],
              f'sw.js whose hash does not match index.html is rejected, current copy kept: {st["keys"]}')
        await pg.close()

        # --- 4. Langsames Netz: Server antwortet erst nach 20 s ---
        srv.slow = 20; srv.delay = {}
        pg = await page(); t0 = time.time()
        await pg.goto(URL, wait_until='domcontentloaded', timeout=30000)
        await pg.wait_for_function("$('title').textContent.length>0", timeout=30000, polling=20)
        ms = (time.time() - t0) * 1000
        v2 = await pg.evaluate("!!document.getElementById('v2mark')")
        check(ms < FAST_MS and v2, f'slow network (20 s server delay): page with card after {ms:.0f} ms (< {FAST_MS} ms), current version {v2}')
        await pg.close(); srv.slow = 0
        await ctx.close(); srv.stop()

        # --- 5. file:// ohne Service Worker: wie bisher, keine Bestätigung ---
        ctx = await b.new_context(viewport={'width': 412, 'height': 915})
        pg = await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto('file://' + os.path.join(ROOT, 'index.html')); await pg.wait_for_timeout(1500)
        f = await pg.evaluate("[$('readyHome').hidden,$('optReady').hidden,!!(navigator.serviceWorker&&navigator.serviceWorker.controller),$('go').textContent]")
        await pg.click('#go'); await pg.wait_for_timeout(400)
        f.append(await pg.evaluate("$('title').textContent.length>0"))
        check(f == [True, True, False, 'Let’s go', True], f'file:// : no service worker, no confirmation, page works {f}')
        await ctx.close()

        # Fehlgeschlagene Anfragen: offline darf nur die Update-Prüfung von sw.js scheitern
        bad = [u for u in failed if not u.endswith('/sw.js')]
        check(not bad, f'failed requests other than the sw.js update check: {bad} (all failed: {sorted(set(failed))})')
        check(not foreign, f'requests to other hosts: {foreign}')
        print('errors', errs)
        print('FAILS', fails)
        await b.close()
asyncio.run(main())
