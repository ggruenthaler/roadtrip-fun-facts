import os, sys, json, asyncio, socket, threading, mimetypes, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit
from playwright.async_api import async_playwright
# Vollständiger Schrift-Test (ca. 4 Minuten, vor einer Veröffentlichung laufen lassen, nicht nach jeder Änderung): für Handschrift/Druckschrift × en/de × hell/dunkel jeden Bildschirm und Zustand mit Text durchgehen
# (Startseite mit „gespeichert“, Karte erste/letzte/Etappengrenze, mitten im Wischen, GPS-Überblendung, alle Statuszeilen und Hinweise,
# beide Blätter modal und inline ohne showModal, Sprach- und Schriftwechsel im Blatt) und für JEDES gerenderte Element mit eigenem Text
# (dazu ::before/::after mit Inhalt, Eingabefelder, <option>, SVG-<text>) die berechnete font-family mit der gewählten vergleichen.
# Ausnahme nur die zwei Schriftknöpfe im Blatt (immer ihre eigene Schrift). Zusätzlich über CDP die tatsächlich benutzte Plattformschrift
# je Element (erklärte Schrift vs. Glyphen-Ersatz für einzelne Zeichen). Ortung, Erlaubnis und Uhr sind nachgebildet, die Seite kommt
# von einem lokalen Server unter /roadtrip-fun-facts/ (Service Worker → Zeile „gespeichert“ echt).
# Kein sichtbarer Text darf ein Zeichen aus einer Ersatzschrift holen (Startseite, Karte, Leiste, Blätter). Ausnahmen, je begründet:
#  - der unsichtbare Text „→“ im gezeichneten Pfeil (.arw>.sr, 1×1 px, nur fürs Vorlesen und Kopieren; geprüft, dass er unsichtbar bleibt)
#  - in Kartentexten nur die Zeichen in CARD_OK (Eigennamen, die Caveat nicht hat)
# Dazu jedes Nicht-ASCII-Zeichen aller sichtbaren Texte (TX in beiden Sprachen, Etappen- und Ortsnamen, Rubriken, feste Texte im HTML,
# alle Kartentitel und -texte) einzeln in beiden Schriften geprüft.
# Aufruf: python3 src/tests/fontaudit.py [repo-wurzel]   (sonst: Ordner über src/tests, bzw. ./repo neben dem Skript). QUICK=1: nur eine Kombination.
# Schreibt fontaudit-results.json ins aktuelle Verzeichnis; Ende: errors [] und FAILS [] wie die anderen Tests.
HERE = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) > 1: ROOT = os.path.abspath(sys.argv[1])
elif os.path.basename(HERE) == 'tests' and os.path.basename(os.path.dirname(HERE)) == 'src': ROOT = os.path.dirname(os.path.dirname(HERE))
else: ROOT = os.path.join(HERE, 'repo')
SUB = '/roadtrip-fun-facts/'
NOON = '2026-12-22T21:00:00Z'      # 13:00 in Los Angeles: Tag
NIGHT = '2026-12-23T07:30:00Z'     # 23:30 in Los Angeles: Nacht
QUICK = os.environ.get('QUICK')    # QUICK=1: nur eine Kombination (Entwicklung)
# Zeichen in Kartentexten ohne Glyphe in Caveat, bewusst nicht ersetzt (Eigennamen): ġ in „Utqiaġvik“ (Iñupiaq), Ł in „Łù’àn Män“ (Southern Tutchone)
CARD_OK = 'ġŁ'

class Server:
    def __init__(self):
        s = socket.socket(); s.bind(('127.0.0.1', 0)); self.port = s.getsockname()[1]; s.close()
    def start(self):
        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                p = urlsplit(self.path).path
                if not p.startswith(SUB): return self.send_error(404)
                name = p[len(SUB):] or 'index.html'
                f = os.path.join(ROOT, name)
                if '..' in name or not os.path.isfile(f): return self.send_error(404)
                body = open(f, 'rb').read()
                ct = 'application/manifest+json' if name.endswith('.webmanifest') else (mimetypes.guess_type(name)[0] or 'application/octet-stream')
                if ct.startswith('text/') or ct.endswith('javascript'): ct += '; charset=utf-8'
                try:
                    self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body)))
                    self.send_header('Cache-Control', 'no-cache'); self.end_headers(); self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError): pass
        self.httpd = ThreadingHTTPServer(('127.0.0.1', self.port), H); self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
    def stop(self): self.httpd.shutdown(); self.httpd.server_close()

# Ortung nachgebildet (wie followtest.py): __geo.fix(lat,lon), __geo.fail(code), __geo.mode='throw' → watchPosition wirft
MOCK = """(()=>{const W={calls:0,watches:{},n:0,cur:null,mode:''};window.__geo=W;
 const g={watchPosition(ok,err){if(W.mode==='throw')throw new Error('blocked');W.calls++;const id=++W.n;W.watches[id]={ok,err};if(W.cur){const c=W.cur;setTimeout(()=>W.watches[id]&&W.watches[id].ok(c),60)}return id},
  clearWatch(id){delete W.watches[id]},getCurrentPosition(ok){W.calls++;if(W.cur){const c=W.cur;setTimeout(()=>ok(c),60)}}};
 W.fix=(la,lo)=>{W.cur={coords:{latitude:la,longitude:lo,accuracy:10},timestamp:Date.now()};Object.values(W.watches).forEach(w=>w.ok(W.cur))};
 W.fail=c=>Object.values(W.watches).forEach(w=>w.err({code:c,message:''}));
 Object.defineProperty(navigator,'geolocation',{value:g,configurable:true});
 Object.defineProperty(navigator,'permissions',{value:{query:()=>Promise.resolve({state:'prompt'})},configurable:true});
 navigator.vibrate=()=>true;
})()"""
NOMODAL = "try{HTMLDialogElement.prototype.showModal=undefined}catch(e){}"

# Alle gerenderten Textträger einsammeln. Ausnahmen: nur die beiden Schriftknöpfe (und was in ihnen steht).
WALK = r"""(OKCH=>{
 document.querySelectorAll('[data-fa]').forEach(e=>e.removeAttribute('data-fa'));
 const EX=[['#optsBody button[data-schrift="hand"]','hand'],['#optsBody button[data-schrift="druck"]','print']];
 const R=document.documentElement,sel=R.getAttribute('data-schrift')==='druck'?'print':'hand';
 const fam=cs=>cs.fontFamily.split(',').map(s=>s.trim().replace(/^["']|["']$/g,''));
 const path=e=>{const p=[];while(e&&e.nodeType===1&&e!==R){let s=e.tagName.toLowerCase();if(e.id){p.unshift(s+'#'+e.id);break}
   if(e.classList&&e.classList.length)s+='.'+[...e.classList].join('.');
   for(const a of ['data-sprache','data-groesse','data-schrift','data-darstellung'])if(e.hasAttribute&&e.hasAttribute(a))s+='['+a+'='+e.getAttribute(a)+']';
   const sib=e.parentNode?[...e.parentNode.children].filter(x=>x.tagName===e.tagName):[];if(sib.length>1)s+=':nth-of-type('+(sib.indexOf(e)+1)+')';
   p.unshift(s);e=e.parentElement}return p.join(' > ')};
 const opac=e=>{let o=1;for(let x=e;x&&x.nodeType===1;x=x.parentElement)o*=parseFloat(getComputedStyle(x).opacity);return Math.round(o*100)/100};
 const want=e=>{for(const [s,w] of EX)if(e.closest&&e.closest(s))return w;return sel};
 const rec=[];let skipped=0,emptyPseudo=0;const OK=new RegExp('['+OKCH+']');
 const add=(e,kind,text,cs,mark)=>{const w=want(e),f=fam(cs),bx=e.getBoundingClientRect();const r={i:rec.length,path:path(e)+(kind[0]===':'?kind:''),kind,text:text.slice(0,90),fam:f,want:w,op:opac(e),
   ghost:!!(e.closest&&e.closest('.pane.ghost')),exempt:w!==sel,
   alt:!!(e.closest&&e.closest('.arw>.sr')),box:[Math.round(bx.width*10)/10,Math.round(bx.height*10)/10],
   cardOk:!!(e.closest&&e.closest('.pane .text,.pane h2'))&&OK.test(text)};rec.push(r);if(mark)e.setAttribute('data-fa',r.i)};
 const shown=(e,cs)=>cs.display!=='none'&&cs.visibility==='visible'&&e.getClientRects().length>0;
 for(const e of [document.body,...document.body.querySelectorAll('*')]){
  if(e.tagName==='SCRIPT'||e.tagName==='STYLE')continue;
  const cs=getComputedStyle(e);
  // eigene Textknoten, nur wenn sie selbst eine Fläche haben
  const tn=[...e.childNodes].filter(t=>t.nodeType===3&&t.data.trim());
  if(tn.length){const vis=tn.some(t=>{const g=document.createRange();g.selectNodeContents(t);return [...g.getClientRects()].some(r=>r.width>0&&r.height>0)});
   const txt=tn.map(t=>t.data.trim()).join(' ');
   if(vis&&shown(e,cs))add(e,'text',txt,cs,true);else skipped++}
  // erzeugter Inhalt
  for(const ps of ['::before','::after','::marker']){const p=getComputedStyle(e,ps),c=p.content;
   if(!c||c==='none'||c==='normal')continue;if(c==='""'||c==="''"){emptyPseudo++;continue}
   if(ps==='::marker'&&cs.display!=='list-item')continue;
   if(shown(e,cs))add(e,ps,c,p,false)}
  // Formularfelder
  const tg=e.tagName;
  if(tg==='INPUT'||tg==='TEXTAREA'||tg==='SELECT'){const t=(e.type||'').toLowerCase();
   const txt=tg==='SELECT'?[...e.options].map(o=>o.text).join('|'):(['checkbox','radio','range','color','file','hidden'].includes(t)?'':(e.value||e.placeholder||''));
   if(txt&&shown(e,cs))add(e,'field:'+tg.toLowerCase(),txt,cs,true)}
  if(tg==='OPTION'&&e.text.trim()&&e.parentElement&&shown(e.parentElement,getComputedStyle(e.parentElement)))add(e,'option',e.text,cs,false)}
 const canv=[...document.querySelectorAll('canvas')].filter(c=>c.getClientRects().length).length;
 return {rec,skipped,emptyPseudo,canvas:canv,schrift:R.getAttribute('data-schrift')||'',dark:R.classList.contains('dark'),lang:R.lang,
  home:document.body.classList.contains('home'),idx:typeof idx==='number'?idx:-1}})"""

# Ersatzschriften für einzelne Zeichen: jedes Nicht-ASCII-Zeichen einzeln in beiden Schriften
PROBE = r"""(chars=>{document.querySelectorAll('.__probe').forEach(e=>e.remove());const out=[];
 for(const f of ['hand','print'])for(const ch of chars){const s=document.createElement('span');s.className='__probe';s.textContent=ch;
  s.style.cssText='font-family:var(--'+f+');position:absolute;left:0;top:0;font-size:20px';s.dataset.pr=f+'|'+ch;document.body.appendChild(s)}
 return document.querySelectorAll('.__probe').length})"""

# Jedes Nicht-ASCII-Zeichen aller sichtbaren Texte mit Herkunft: ui (TX, Etappen/Orte, Rubriken, feste Texte im HTML) oder card (Kartentitel/-texte).
# Der unsichtbare Text im gezeichneten Pfeil zählt nicht (er wird nie gezeigt).
SOURCES = r"""(()=>{const vis=s=>String(s).replace(/<span class="sr">[^<]*<\/span>/g,'').replace(/<[^>]+>/g,'');
 const ui=[],card=[],S={};
 for(const lg of ['de','en']){const X=TX[lg];for(const k in X){let v=X[k];
   if(typeof v==='function'){try{v=k==='off'?v(1120,LEGS[0]):k==='date'?v(1,0):k==='dates'?v(21,5,25,5)+' '+v(30,5,2,6):k==='day'?v(1,LEGS.length,'x'):k==='km'?v(1234,1684,'x'):k==='at'?v(1234,'x'):k==='num'?v(1684):v(1)}catch(e){v=''}}
   ui.push(Array.isArray(v)?v.join(' '):vis(v))}}
 LEGS.forEach(L=>{ui.push(L.a,L.b);L.p.forEach(q=>ui.push(q[0],q[4]||''))});
 for(const lg in CAT)for(const k in CAT[lg])ui.push(CAT[lg][k]);
 document.querySelectorAll('body *').forEach(e=>{if(/^(SCRIPT|STYLE)$/.test(e.tagName)||e.closest('.arw>.sr')||e.closest('.pane .text,.pane h2'))return;
  for(const t of e.childNodes)if(t.nodeType===3)ui.push(t.data)});
 CARDS.forEach(c=>card.push(c[3],c[4],c[5]||'',c[6]||''));
 const add=(arr,k)=>arr.forEach(s=>{for(const ch of String(s))if(ch.charCodeAt(0)>126&&ch.trim())(S[ch]=S[ch]||{})[k]=1});add(ui,'ui');add(card,'card');return S})()"""

async def main():
    srv = Server(); srv.start(); URL = f'http://127.0.0.1:{srv.port}{SUB}'
    print('auditing', ROOT)
    fails, errs, results = [], [], {}
    glyphs = {}
    src = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])

        async def newpage(font, lang, dark, nomodal=False):
            ctx = await b.new_context(viewport={'width': 412, 'height': 915}, device_scale_factor=2, has_touch=True, is_mobile=True, timezone_id='America/Los_Angeles')
            store = {'roadtrip-sprache': lang, 'roadtrip-schrift': font, 'roadtrip-darstellung': 'dunkel' if dark else 'hell'}
            init = ''.join(f"localStorage.setItem({k!r},{v!r});" for k, v in store.items())
            await ctx.add_init_script(f"if(!sessionStorage.x){{sessionStorage.x=1;localStorage.clear();{init}}}")
            await ctx.add_init_script(MOCK)
            if nomodal: await ctx.add_init_script(NOMODAL)
            if os.environ.get('INJECT'):
                await ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent="+json.dumps(os.environ['INJECT'])+";document.head.appendChild(s)})")
            pg = await ctx.new_page()
            await pg.clock.set_fixed_time(NIGHT if dark else NOON)
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
            cdp = await ctx.new_cdp_session(pg)
            await cdp.send('DOM.enable'); await cdp.send('CSS.enable')
            await pg.goto(URL); await pg.wait_for_timeout(600)
            try: await pg.wait_for_function("!$('readyHome').hidden", timeout=8000)
            except Exception:
                await pg.reload(); await pg.wait_for_timeout(600)
                try: await pg.wait_for_function("!$('readyHome').hidden", timeout=8000)
                except Exception: pass
            await pg.evaluate("document.fonts.ready.then(()=>1)")
            return ctx, pg, cdp

        async def platform(cdp, selector):
            doc = await cdp.send('DOM.getDocument', {'depth': 0})
            q = await cdp.send('DOM.querySelectorAll', {'nodeId': doc['root']['nodeId'], 'selector': selector})
            out = []
            for nid in q['nodeIds']:
                a = (await cdp.send('DOM.getAttributes', {'nodeId': nid}))['attributes']
                at = dict(zip(a[::2], a[1::2]))
                f = (await cdp.send('CSS.getPlatformFontsForNode', {'nodeId': nid}))['fonts']
                out.append((at, [(x['familyName'], x['glyphCount'], x.get('isCustomFont', False)) for x in f]))
            return out

        async def probe(pg, cdp):
            """Primäre Plattformschrift für --hand und --print und Ersatz je Zeichen"""
            src.update(await pg.evaluate(SOURCES))
            chars = sorted(set(await pg.evaluate("[...new Set(document.body.innerText+[...document.querySelectorAll('#legs button,#optsBody *')].map(e=>e.textContent).join(''))].filter(c=>c.charCodeAt(0)>126&&c.trim()).join('')")) | set('‹›→·…–“”’„«»äöüÄÖÜß×') | set(src))
            for attempt in range(5):   # Plattformschriften gibt es erst nach dem Layout
                await pg.evaluate(PROBE, ['Hamburgefonstiv'] + chars)
                await pg.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>{document.body.offsetHeight;r(1)})))")
                r = await platform(cdp, '.__probe')
                if all(f for _, f in r): break
                await pg.wait_for_timeout(300)
            await pg.evaluate("document.querySelectorAll('.__probe').forEach(e=>e.remove())")
            prim, per = {}, {}
            for at, f in r:
                fo, ch = at['data-pr'].split('|', 1)
                if ch == 'Hamburgefonstiv': prim[fo] = max(f, key=lambda x: x[1])[0] if f else '?'
                else: per.setdefault(fo, {})[ch] = [x[0] for x in f]
            return prim, per

        async def walk(pg, cdp, combo, state, how, reach=None, prim=None, expect_sel=None):
            await pg.evaluate("document.fonts.ready.then(()=>1)")
            ok_reach = True if reach is None else await pg.evaluate(reach)
            w = await pg.evaluate(WALK, CARD_OK)
            plat = {int(at['data-fa']): f for at, f in await platform(cdp, '[data-fa]')}
            await pg.evaluate("document.querySelectorAll('[data-fa]').forEach(e=>e.removeAttribute('data-fa'))")
            exp_lists = await pg.evaluate("""(()=>{const s=getComputedStyle(document.documentElement),p=v=>v.split(',').map(x=>x.trim().replace(/^["']|["']$/g,''));
              return {hand:p(s.getPropertyValue('--hand')),print:p(s.getPropertyValue('--print')),font:p(s.getPropertyValue('--font'))}})()""")
            sel = 'print' if w['schrift'] == 'druck' else 'hand'
            viol, rendered_off, fallback = [], [], []
            for r in w['rec']:
                exp = exp_lists[r['want']]
                pf = plat.get(r['i'])
                r['platform'] = pf
                if r['fam'] != exp:
                    viol.append({**r, 'expected': exp})
                if pf:
                    main_f = max(pf, key=lambda x: x[1])[0]
                    others = [x[0] for x in pf if x[0] != prim[r['want']]]
                    if main_f != prim[r['want']]:
                        # nur Zeichen ohne Buchstaben (z. B. „·“) dürfen ganz aus einer Ersatzschrift kommen
                        (fallback if not re.search(r'[A-Za-z0-9À-ž]', r['text']) else rendered_off).append({**r, 'rendered': pf, 'expected_rendered': prim[r['want']]})
                    elif others: fallback.append({**r, 'rendered': pf, 'expected_rendered': prim[r['want']]})
            exempt = [r for r in w['rec'] if r['exempt']]
            # Kein sichtbarer Text mit Zeichen aus einer Ersatzschrift (begründete Ausnahmen siehe oben)
            ui_fb = [v for v in fallback + rendered_off if not (v['alt'] and v['box'][0] <= 1 and v['box'][1] <= 1) and not v['cardOk']]
            alt_vis = [r for r in w['rec'] if r['alt'] and (r['box'][0] > 1 or r['box'][1] > 1)]
            res = {'how': how, 'reached': ok_reach, 'nodes': len(w['rec']), 'ghost_nodes': sum(r['ghost'] for r in w['rec']),
                   'invisible_by_opacity': sum(r['op'] == 0 for r in w['rec']), 'skipped_unrendered_text': w['skipped'], 'empty_pseudo': w['emptyPseudo'],
                   'canvas': w['canvas'], 'schrift': w['schrift'], 'dark': w['dark'], 'lang': w['lang'], 'home': w['home'], 'idx': w['idx'],
                   'font_var_ok': exp_lists['font'] == exp_lists[sel] and (expect_sel is None or expect_sel == sel),
                   'violations': viol, 'rendered_mismatch': rendered_off, 'glyph_fallback': fallback,
                   'exempt': [(r['path'], r['text'], r['fam'][0], [x[0] for x in (r['platform'] or [])]) for r in exempt],
                   'texts': [(r['path'], r['kind'], r['text'], r['fam'][0], r['op']) for r in w['rec']]}
            results.setdefault(combo, {})[state] = res
            tag = f'{combo} | {state}'
            if not ok_reach: fails.append(f'{tag}: state not reached'); print('NOT REACHED', tag)
            if viol: fails.append(f'{tag}: {len(viol)} node(s) not in the chosen font: ' + '; '.join(f"{v['path']} \"{v['text'][:30]}\" {v['fam'][0]}≠{v['expected'][0]}" for v in viol[:6]))
            if rendered_off: fails.append(f'{tag}: {len(rendered_off)} node(s) rendered in another platform font: ' + '; '.join(f"{v['path']} {v['rendered']}" for v in rendered_off[:4]))
            if ui_fb: fails.append(f'{tag}: {len(ui_fb)} visible node(s) take glyphs from a fallback font: ' + '; '.join(f"{v['path']} \"{v['text'][:30]}\" {[x[0] for x in v['rendered']]}" for v in ui_fb[:6]))
            if alt_vis: fails.append(f'{tag}: hidden arrow text is visible: ' + '; '.join(f"{v['path']} {v['box']}" for v in alt_vis[:4]))
            res['ui_glyph_fallback'] = ui_fb
            if not res['font_var_ok']: fails.append(f'{tag}: --font does not match data-schrift ({sel}, expected {expect_sel})')
            if w['canvas']: fails.append(f'{tag}: {w["canvas"]} visible canvas element(s) - not inspectable')
            print(f"{'ok  ' if ok_reach and not viol and not rendered_off else 'FAIL'} {tag}: {len(w['rec'])} nodes, {len(viol)} violations, exempt {[e[0].split(' > ')[-1] + '=' + e[2] for e in res['exempt']]}")
            return res

        async def sheet(pg, opener): await pg.click(opener); await pg.wait_for_timeout(450)
        async def esc(pg): await pg.keyboard.press('Escape'); await pg.wait_for_timeout(450)
        async def ev(pg, js, ms=0):
            r = await pg.evaluate(js)
            if ms: await pg.wait_for_timeout(ms)
            return r

        combos = [(f, l, d) for f in ('hand', 'druck') for l in ('en', 'de') for d in (False, True)]
        if QUICK: combos = combos[:1]
        for font, lang, dark in combos:
            combo = f"{'handwriting' if font == 'hand' else 'print'}/{lang}/{'dark' if dark else 'light'}"
            other = 'druck' if font == 'hand' else 'hand'
            ctx, pg, cdp = await newpage(font, lang, dark)
            prim, per = await probe(pg, cdp)
            glyphs[combo] = {'primary': prim, 'per_char': per}
            W = lambda st, how, reach=None, es=None: walk(pg, cdp, combo, st, how, reach, prim, es or ('print' if font == 'druck' else 'hand'))
            # ---- Startseite ----
            await W('home (fresh, offline-ready line)', 'real: fresh profile; service worker active + cache holds index.html', "document.body.classList.contains('home')&&!$('readyHome').hidden")
            await sheet(pg, '#optsHome')
            await W('settings sheet from start screen (modal)', 'real: tap #optsHome', "$('opts').open&&$('opts').classList.contains('modal')&&!$('optReady').hidden")
            await esc(pg)
            # ---- Karte: erste Karte ----
            await pg.click('#go'); await pg.wait_for_timeout(600)
            await W('card: first card (idx 0, back disabled)', 'real: tap #go', "idx===0&&$('prev').disabled&&!document.body.classList.contains('home')")
            # mitten im Wischen (echte Berührung über CDP, Finger bleibt liegen)
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 320, 'y': 600}]})
            for x in range(310, 150, -16):
                await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': 602}]}); await pg.wait_for_timeout(16)
            await pg.wait_for_timeout(120)
            await W('card: mid-swipe, next card sliding in', 'real: CDP touch drag held mid-way', "document.body.classList.contains('swp')&&[...document.querySelectorAll('.pane.ghost')].some(g=>g.style.opacity==='1')")
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); await pg.wait_for_timeout(700)
            await W('card: second card after swipe', 'real: swipe released', "idx===1")
            # ---- Etappenblatt, Etappengrenze ----
            await sheet(pg, '#jumpBtn')
            await W('leg sheet (modal, all rows)', 'real: tap #jumpBtn', "$('jump').open&&document.querySelectorAll('#legs button').length===LEGS.length")
            await pg.click('#legs button:nth-child(2)'); await pg.wait_for_timeout(700)
            await W('card: first card of leg 2 (leg boundary)', 'real: tap leg 2 in sheet', "CARDS[idx][0]===1&&CARDS[idx-1][0]===0")
            await pg.click('#prev'); await pg.wait_for_timeout(700)
            await W('card: last card of leg 1 (leg boundary)', 'real: tap back', "CARDS[idx][0]===0&&CARDS[idx+1][0]===1")
            # ---- Einstellungen von der Karte ----
            await sheet(pg, '#optsBtn')
            await W('settings sheet from card (modal)', 'real: tap #optsBtn', "$('opts').open&&!$('optReady').hidden")
            await pg.click('#optSound'); await pg.wait_for_timeout(200)
            await W('settings sheet, sound toggle on', 'real: tap the toggle', "$('optSoundIn').checked")
            await pg.click('#optSound'); await esc(pg)
            # ---- Blatt „Teilen“ (ohne Teilen-Menü des Systems) ----
            await ev(pg, "Object.defineProperty(navigator,'share',{value:undefined,configurable:true})")
            await sheet(pg, '#shareBtn'); await pg.click('#shCopy'); await pg.wait_for_timeout(300)
            await W('share sheet from card, after "Copy text" (modal)', 'real: tap #shareBtn with navigator.share missing, tap #shCopy', "$('share').open&&$('share').classList.contains('modal')&&$('shDone').textContent===T('copied')")
            await esc(pg)
            # ---- Ortung ----
            await ev(pg, "manual(CARDS.findIndex(c=>c[0]===3))", 500)   # Etappe 4 (Fort St. John → Fort Nelson)
            await pg.click('#gps'); await pg.wait_for_timeout(300)
            await W('GPS: searching ("Finding your location …", "riding along …")', 'real: tap #gps, mocked geolocation without a fix', f"follow&&$('gpsT').textContent===T('riding')&&$('stat').textContent===T('seek')")
            await ev(pg, "__geo.fail(3)", 200)
            await W('GPS: timeout → "Still looking for your position …"', 'real: mocked error code 3 while following', "follow&&$('stat').textContent===T('still')")
            await ev(pg, "__geo.fail(2)", 200)
            await W('GPS: position unavailable → still looking', 'real: mocked error code 2 while following', "follow&&$('stat').textContent===T('still')")
            # erste Ortung: still zur Karte springen (Überblendung)
            base = await ev(pg, "(()=>{const f=CARDS.findIndex(c=>c[0]===3);return f+2})()")
            async def fix_card(i):
                return await ev(pg, f"(()=>{{const c=CARDS[{i}],q=placeAt(c[0],c[1]+.4);__geo.fix(q[0],q[1]);return [c[0],c[1]]}})()")
            await fix_card(base)
            await W('GPS: first fix, cross-fade in progress (old card copy on top)', 'real: mocked fix; walked immediately during the 420 ms cross-fade', "document.body.classList.contains('swp')||!!X")
            await pg.wait_for_timeout(800)
            await W('GPS: following, "You are at km … Next card in …"', 'real: mocked fix on route', f"follow&&idx==={base}&&$('stat').textContent.indexOf(T('nextIn')(1).trim().split(' ')[0])>=0")
            await fix_card(base + 2); await pg.wait_for_timeout(800)
            await W('GPS: arrival, notice "1 card missed · view"', 'real: mocked fix two cards on', f"idx==={base + 2}&&$('pillMiss')&&$('pillMiss').textContent===T('missed')(1)")
            await fix_card(base + 5); await pg.wait_for_timeout(800)
            await W('GPS: arrival, notice "3 cards missed · view"', 'real: mocked fix three cards on', f"idx==={base + 5}&&$('pillMiss')&&$('pillMiss').textContent===T('missed')(3)")
            await ev(pg, "(()=>{const L=LEGS[3],q=L.p[L.p.length-1];__geo.fix(q[1]-.01,q[2])})()", 900)
            await W('GPS: end of leg, "That was the last card of this leg."', 'real: mocked fix at the end of leg 4', "follow&&$('stat').textContent.endsWith(T('last'))")
            await pg.click('#next'); await pg.wait_for_timeout(700)
            await W('GPS: paused by hand + pill "Back to where you are"', 'real: tap next while following', "!follow&&paused&&$('stat').textContent===T('paused')&&!!$('pillBack')&&$('gpsT').textContent===T('where')")
            await pg.click('#pillBack'); await pg.wait_for_timeout(1100)
            await W('GPS: following again after "Back to where you are"', 'real: tap the pill (mock re-delivers last fix)', "follow")
            await ev(pg, "__geo.fix(40.0,-100.0)", 900)
            await W('GPS: off route, "You are about … km from the route …"', 'real: mocked fix in Kansas while following', "!follow&&$('stat').textContent.indexOf(T('off')(0,LEGS[0]).split('0')[0])===0")
            await ev(pg, "__geo.cur=null")   # keine gemerkte Position mehr: der nächste Start wartet auf die (Fehl-)Meldung
            await pg.click('#gps'); await pg.wait_for_timeout(200); await ev(pg, "__geo.fail(1)", 300)
            await W('GPS: permission denied', 'real: tap #gps, mocked error code 1', "!follow&&$('stat').textContent===T('denied')")
            await ev(pg, "__geo.mode='throw'"); await pg.click('#gps'); await pg.wait_for_timeout(300)
            await W('GPS: location not available ("noPos")', 'real: tap #gps, mocked watchPosition throws (blocked geolocation) → onErr()', "!follow&&$('stat').textContent===T('noPos')")
            await ev(pg, "__geo.mode=''")
            # Sprache live wechseln (Blatt), Statuszeile + Karte werden neu geschrieben
            await sheet(pg, '#optsBtn')
            olang = 'de' if lang == 'en' else 'en'
            await pg.click(f'#optsBody button[data-sprache="{olang}"]'); await pg.wait_for_timeout(400)
            await W(f'settings after live language switch to {olang}', 'real: tap language button in sheet', f"LANG==='{olang}'")
            await esc(pg)
            await W(f'card + status line after live language switch to {olang}', 'real', f"LANG==='{olang}'&&$('stat').textContent===T('noPos')")
            await sheet(pg, '#optsBtn'); await pg.click(f'#optsBody button[data-sprache="{lang}"]'); await pg.wait_for_timeout(300); await esc(pg)
            # ---- letzte Karte ----
            await sheet(pg, '#jumpBtn'); await pg.click('#legs button:last-child'); await pg.wait_for_timeout(700)
            await ev(pg, "manual(CARDS.length-1)", 700)
            await W('card: last card (next disabled)', 'leg sheet tap (real) + manual(CARDS.length-1) (app function, forced)', "idx===CARDS.length-1&&$('next').disabled")
            # ---- zurück zur Startseite, „Wo sind wir?“ von dort ----
            await pg.click('#homeBtn'); await pg.wait_for_timeout(600)
            await W('home again via title (offline-ready line)', 'real: tap title', "document.body.classList.contains('home')&&!$('readyHome').hidden")
            await pg.click('#gpsHome'); await pg.wait_for_timeout(500)
            await W('GPS from start screen (card + searching)', 'real: tap #gpsHome', "follow&&!document.body.classList.contains('home')")
            await pg.click('#gps'); await pg.wait_for_timeout(300)
            await W('card: following switched off', 'real: tap #gps again', "!follow&&$('stat').textContent===''")
            # ---- Schrift live wechseln: alles folgt, nur die Knöpfe bleiben bei ihrer Schrift ----
            await sheet(pg, '#optsBtn')
            await pg.click(f'#optsBody button[data-schrift="{other}"]'); await pg.wait_for_timeout(400)
            osel = 'print' if other == 'druck' else 'hand'
            await walk(pg, cdp, combo, f'settings after live font switch to {osel}', 'real: tap font button in sheet', f"document.documentElement.getAttribute('data-schrift')==='{other}'", prim, osel)
            await esc(pg)
            await walk(pg, cdp, combo, f'card after live font switch to {osel}', 'real', None, prim, osel)
            await pg.click('#homeBtn'); await pg.wait_for_timeout(600)
            await walk(pg, cdp, combo, f'home after live font switch to {osel}', 'real', "document.body.classList.contains('home')", prim, osel)
            await ev(pg, "localStorage.removeItem('roadtrip-karte')"); await pg.reload(); await pg.wait_for_timeout(900)
            await walk(pg, cdp, combo, f'home after reload with {osel}', 'real: reload, <head> script applies stored font', "document.body.classList.contains('home')", prim, osel)
            await ctx.close()

            # ---- ohne showModal: Inhalt klappt inline auf ----
            ctx, pg, cdp = await newpage(font, lang, dark, nomodal=True)
            W = lambda st, how, reach=None, es=None: walk(pg, cdp, combo, st, how, reach, prim, es or ('print' if font == 'druck' else 'hand'))
            await pg.click('#optsHome'); await pg.wait_for_timeout(300)
            await W('inline settings on start screen (no showModal)', 'real: showModal removed from HTMLDialogElement.prototype', "$('opts').hasAttribute('open')&&!$('opts').classList.contains('modal')")
            await pg.click('#optsHome'); await pg.wait_for_timeout(200)
            await pg.click('#go'); await pg.wait_for_timeout(600)
            await pg.click('#jumpBtn'); await pg.wait_for_timeout(300)
            await W('inline leg list under card (no showModal)', 'real: showModal removed', "$('jump').hasAttribute('open')&&!$('jump').classList.contains('modal')")
            await pg.click('#jumpBtn'); await pg.click('#optsBtn'); await pg.wait_for_timeout(300)
            await W('inline settings under card (no showModal)', 'real: showModal removed', "$('opts').hasAttribute('open')&&!$('opts').classList.contains('modal')")
            await ctx.close()
        await b.close()
    srv.stop()

    # ---- Zusammenfassung ----
    print('\n== nodes checked per combination ==')
    for c, sts in results.items():
        print(f"{c}: {sum(s['nodes'] for s in sts.values())} node checks in {len(sts)} states (reached {sum(s['reached'] for s in sts.values())}), "
              f"violations {sum(len(s['violations']) for s in sts.values())}, rendered-font mismatches {sum(len(s['rendered_mismatch']) for s in sts.values())}")
    exem = {}
    for c, sts in results.items():
        for s, r in sts.items():
            for e in r['exempt']: exem.setdefault((e[0].split(' > ')[-1], e[2]), set()).add(c)
    print('exempt nodes seen (path, declared family):', sorted(exem))
    # Glyphen-Ersatz: welche Zeichen nicht aus der primären Schrift kommen
    fb = {}
    for c, g in glyphs.items():
        for fo, chars in g['per_char'].items():
            for ch, fams in chars.items():
                if fams and fams[0] != g['primary'][fo]: fb.setdefault((fo, ch, tuple(fams)), set()).add(c)
    print('primary platform fonts:', {c: g['primary'] for c, g in glyphs.items()}[next(iter(glyphs))] if glyphs else None)
    nf = {}
    for c, sts in results.items():
        for st, r in sts.items():
            for v in r['glyph_fallback']: nf.setdefault((v['path'].split(' > ')[-1], v['want'], tuple(x[0] for x in v['rendered'])), set()).add(c)
    print('nodes whose text uses a fallback font for some glyphs (declared family correct):', sorted(nf)[:40])
    print('glyph fallbacks (font, char, used family):', sorted((k[0], k[1], k[2]) for k in fb))
    # Zeichen ohne Glyphe in der gewählten Schrift: in UI-Texten nie, in Kartentexten nur CARD_OK
    nog = {}
    for (fo, ch, fams), cs in fb.items(): nog.setdefault(ch, set()).add(fo)
    for ch, fos in sorted(nog.items()):
        where = sorted(src.get(ch, {}))
        print(f'  no glyph in {sorted(fos)}: {ch!r} U+{ord(ch):04X} used in {where or ["(hidden arrow text / probe only)"]}')
        if 'ui' in where: fails.append(f'UI text uses {ch!r} U+{ord(ch):04X}, which {sorted(fos)} lacks (draw it or replace it)')
        elif 'card' in where and ch not in CARD_OK: fails.append(f'card text uses {ch!r} U+{ord(ch):04X}, which {sorted(fos)} lacks (add to CARD_OK with a reason, or replace it)')
    print('characters probed:', len(src), 'from texts;', ''.join(sorted(src)))
    with open('fontaudit-results.json', 'w') as f:
        json.dump({'root': ROOT, 'results': results, 'glyphs': glyphs, 'sources': src, 'errors': errs}, f, ensure_ascii=False, indent=1, default=list)
    print('errors', errs)
    print('FAILS', fails)
asyncio.run(main())
