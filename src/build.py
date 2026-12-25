import json, base64, re, sys
import os
D = os.path.dirname(os.path.abspath(__file__)) + '/'   # src/
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'   # Repo-Wurzel
font = base64.b64encode(open(D + 'caveat.woff2', 'rb').read()).decode()

# Punkte: [Name, Breite, Länge, km ab Etappenstart, englischer Name (nur wenn anders)]
WH = ["Whitehorse", 60.72, -135.05]
LEGS = [
 ("Seattle", "Kamloops", "2027-05-17", 485, [["Seattle-Tacoma",47.45,-122.31,0],["Seattle",47.61,-122.33,23],["Everett",47.98,-122.20,65],["Mount Vernon",48.42,-122.33,120],["Bellingham",48.75,-122.48,165],["Grenze bei Sumas",49.00,-122.27,200,"Border at Sumas"],["Chilliwack",49.16,-121.95,235],["Hope",49.38,-121.44,285],["Coquihalla-Pass",49.60,-121.05,335,"Coquihalla Pass"],["Merritt",50.11,-120.79,395],["Kamloops",50.67,-120.33,485]]),
 ("Kamloops", "Prince George", "2027-05-18", 529, [["Kamloops",50.67,-120.33,0],["Savona",50.75,-120.84,45],["Cache Creek",50.81,-121.32,84],["Clinton",51.09,-121.59,124],["70 Mile House",51.30,-121.40,155],["100 Mile House",51.64,-121.30,198],["Lac la Hache",51.82,-121.47,224],["150 Mile House",52.11,-121.93,277],["Williams Lake",52.13,-122.14,292],["Soda Creek",52.42,-122.30,336],["Quesnel",52.98,-122.49,411],["Hixon",53.42,-122.58,468],["Prince George",53.92,-122.75,529]]),
 ("Prince George", "Fort St. John", "2027-05-19", 437, [["Prince George",53.92,-122.75,0],["Summit Lake",54.28,-122.63,50],["Bear Lake",54.49,-122.68,72],["McLeod Lake",54.99,-123.04,140],["Abzweig Mackenzie",55.10,-122.95,155,"Mackenzie junction"],["Pine Pass",55.40,-122.63,192],["Chetwynd",55.70,-121.63,302],["Hudson’s Hope",56.03,-121.90,366],["Charlie Lake",56.28,-120.96,428],["Fort St. John",56.25,-120.85,437]]),
 ("Fort St. John", "Fort Nelson", "2027-05-20", 381, [["Fort St. John",56.25,-120.85,0],["Wonowon",56.73,-121.80,88],["Pink Mountain",57.04,-122.52,151],["Sikanni Chief",57.24,-122.70,181],["Buckinghorse River",57.38,-122.84,205],["Prophet River",58.10,-122.71,290],["Fort Nelson",58.81,-122.70,381]]),
 ("Fort Nelson", "Muncho Lake", "2027-05-21", 239, [["Fort Nelson",58.81,-122.70,0],["Steamboat",58.68,-123.71,80],["Tetsa River",58.65,-124.23,118],["Summit Lake",58.65,-124.65,142],["Toad River",58.85,-125.23,190],["Muncho Lake",59.00,-125.77,239]]),
 ("Muncho Lake", "Liard Hot Springs", "2027-05-22", 66, [["Muncho Lake",59.00,-125.77,0],["Liard-Brücke",59.41,-126.09,62,"Liard bridge"],["Liard Hot Springs",59.43,-126.10,66]]),
 ("Liard Hot Springs", "Watson Lake", "2027-05-23", 208, [["Liard Hot Springs",59.43,-126.10,0],["Coal River",59.65,-126.95,60],["Fireside",59.67,-127.14,75],["Contact Creek",59.99,-127.72,144],["Lower Post",59.93,-128.50,185],["Watson Lake",60.06,-128.71,208]]),
 ("Watson Lake", "Whitehorse", "2027-05-24", 437, [["Watson Lake",60.06,-128.71,0],["Rancheria",60.09,-130.60,118],["Swift River",60.00,-131.18,150],["Teslin",60.17,-132.72,262],["Johnson’s Crossing",60.48,-133.30,314],["Jake’s Corner",60.34,-133.98,360],["Marsh Lake",60.53,-134.35,390],WH+[437]]),
 ("Whitehorse", "Haines Junction", "2027-05-25", 155, [WH+[0],["Champagne",60.79,-136.48,85],["Haines Junction",60.75,-137.51,155]]),
 ("Haines Junction", "Tok", "2027-05-28", 467, [["Haines Junction",60.75,-137.51,0],["Kluane Lake",61.03,-138.50,60],["Destruction Bay",61.25,-138.80,107],["Burwash Landing",61.36,-139.00,123],["Donjek River",61.68,-139.75,180],["Beaver Creek",62.38,-140.88,293],["Grenze",62.62,-141.00,322,"Border"],["Northway Junction",62.98,-141.75,385],["Tetlin Junction",63.32,-142.60,448],["Tok",63.34,-142.99,467]]),
 ("Tok", "Anchorage", "2027-05-29", 512, [["Tok",63.34,-142.99,0],["Mentasta",62.90,-143.75,75],["Slana",62.71,-143.96,100],["Chistochina",62.57,-144.66,140],["Gakona",62.30,-145.30,200],["Glennallen",62.11,-145.55,225],["Eureka Summit",61.94,-147.17,318],["Matanuska-Gletscher",61.80,-147.75,350,"Matanuska Glacier"],["Sutton",61.71,-148.89,410],["Palmer",61.60,-149.11,440],["Eagle River",61.32,-149.57,490],["Anchorage",61.22,-149.89,512]]),
 ("Anchorage", "Talkeetna", "2027-05-31", 183, [["Anchorage",61.22,-149.89,0],["Wasilla",61.58,-149.44,70],["Houston",61.63,-149.82,90],["Willow",61.75,-150.04,112],["Abzweig Talkeetna",62.13,-150.04,160,"Talkeetna junction"],["Talkeetna",62.32,-150.11,183]]),
 ("Talkeetna", "Denali", "2027-06-01", 245, [["Talkeetna",62.32,-150.11,0],["Abzweig Talkeetna",62.13,-150.04,23,"Talkeetna junction"],["Trapper Creek",62.31,-150.23,40],["Denali-Aussichtspunkt",62.59,-150.24,95,"Denali viewpoint"],["Hurricane Gulch",62.98,-149.65,140],["Cantwell",63.39,-148.95,205],["Denali",63.73,-148.91,245]]),
 ("Denali", "Fairbanks", "2027-06-04", 196, [["Denali",63.73,-148.91,0],["Healy",63.86,-148.97,18],["Clear",64.29,-149.19,75],["Nenana",64.56,-149.09,108],["Ester",64.85,-148.01,185],["Fairbanks",64.84,-147.72,196]]),
 ("Fairbanks", "Tok", "2027-06-07", 327, [["Fairbanks",64.84,-147.72,0],["North Pole",64.75,-147.35,22],["Salcha",64.52,-146.90,55],["Birch Lake",64.31,-146.65,90],["Big Delta",64.15,-145.84,145],["Delta Junction",64.04,-145.73,155],["Dot Lake",63.66,-144.07,252],["Tanacross",63.38,-143.35,308],["Tok",63.34,-142.99,327]]),
 ("Tok", "Dawson City", "2027-06-08", 300, [["Tok",63.34,-142.99,0],["Tetlin Junction",63.32,-142.60,19],["Mount Fairplay",63.68,-142.25,75],["Chicken",64.07,-141.94,125],["Jack Wade",64.15,-141.42,155],["Grenze",64.09,-141.00,190,"Border"],["Top of the World",64.20,-140.30,230],["Yukon-Fähre",64.07,-139.44,296,"Yukon ferry"],["Dawson City",64.06,-139.43,300]]),
 ("Dawson City", "Whitehorse", "2027-06-11", 533, [["Dawson City",64.06,-139.43,0],["Abzweig Dempster",63.99,-138.75,40,"Dempster junction"],["McQuesten",63.55,-137.40,105],["Stewart Crossing",63.38,-136.68,180],["Pelly Crossing",62.82,-136.57,252],["Minto",62.59,-136.87,280],["Five Finger Rapids",62.27,-136.35,333],["Carmacks",62.09,-136.29,356],["Braeburn",61.48,-135.78,435],["Lake Laberge",61.05,-135.20,495],WH+[533]]),
 ("Whitehorse", "Skagway", "2027-06-13", 176, [WH+[0],["Abzweig Carcross",60.60,-134.88,20,"Carcross junction"],["Emerald Lake",60.26,-134.75,62],["Carcross",60.17,-134.71,73],["Windy Arm",59.98,-134.60,100],["Fraser",59.72,-135.05,140],["White Pass",59.62,-135.14,153],["Skagway",59.46,-135.31,176]]),
 ("Skagway", "Whitehorse", "2027-06-15", 175, [["Skagway",59.46,-135.31,0],["White Pass",59.62,-135.14,23],["Fraser",59.72,-135.05,36],["Windy Arm",59.98,-134.60,76],["Carcross",60.17,-134.71,103],["Emerald Lake",60.26,-134.75,114],["Abzweig Carcross",60.60,-134.88,155,"Carcross junction"],WH+[175]]),
 ("Whitehorse", "Atlin", "2027-06-16", 175, [WH+[0],["Marsh Lake",60.53,-134.35,47],["Jake’s Corner",60.34,-133.98,77],["Grenze zu British Columbia",60.00,-133.80,118,"British Columbia border"],["Atlin",59.57,-133.70,175]]),
 ("Atlin", "Whitehorse", "2027-06-18", 175, [["Atlin",59.57,-133.70,0],["Grenze zum Yukon",60.00,-133.80,57,"Yukon border"],["Jake’s Corner",60.34,-133.98,98],["Marsh Lake",60.53,-134.35,128],WH+[175]]),
]

cards = []; floats = {}; leg = 0; noen = 0
import glob
for fn in [D + 'cards/cards.txt'] + sorted(glob.glob(D + 'cards/cards2*.txt')) + sorted(glob.glob(D + 'cards/cards3*.txt')):
    for line in open(fn, encoding='utf8'):
        line = line.rstrip('\n')
        if not line: continue
        if line[0] == 'L' and '|' not in line: leg = int(line[1:]) - 1; continue
        f = line.split('|'); assert len(f) in (4, 6), line
        # km|Rubrik|Titel|Text, optional |Title|Text auf Englisch (fehlt es, gilt das Deutsche)
        km, cat, t, x = f[:4]; te, xe = f[4:] if len(f) == 6 else ('', '')
        if not (te and xe): noen += 1; te, xe = te or t, xe or x
        if km == '~': floats.setdefault(leg, []).append([cat, t, x, te, xe]); continue
        km = int(km); assert 0 <= km <= LEGS[leg][3], line
        cards.append([leg, km, cat, t, x, te, xe])
# Karten ohne festen Ort: jeweils in die Mitte der größten Lücke der Etappe
for leg, fl in floats.items():
    L = LEGS[leg][3]
    pts = sorted(set([0, L] + [c[1] for c in cards if c[0] == leg]))
    for fc in fl:
        i = max(range(len(pts) - 1), key=lambda k: pts[k + 1] - pts[k])
        km = (pts[i] + pts[i + 1]) // 2
        pts.insert(i + 1, km); cards.append([leg, km] + fc)
cards.sort(key=lambda c: (c[0], c[1]))  # stabil
legs = [{"a": a, "b": b, "d": d, "km": km, "p": p} for a, b, d, km, p in LEGS]
for l in legs:
    assert l["p"][0][3] == 0 and l["p"][-1][3] == l["km"], l["a"]
    assert all(x[3] < y[3] for x, y in zip(l["p"], l["p"][1:])), l["a"]

# Kartenlinks (#k=<Etappe>-<Prüfsumme des deutschen Titels>, gleiche Rechnung wie cardKey() in der Seite): jeder muss eindeutig sein
def card_key(c):
    h = 0x811c9dc5
    for ch in c[3]: h = ((h ^ ord(ch)) * 16777619) & 0xffffffff
    s = ''
    while True:
        h, r = divmod(h, 36); s = '0123456789abcdefghijklmnopqrstuvwxyz'[r] + s
        if not h: break
    return f'{c[0] + 1}-{s}'
from collections import Counter
keys = Counter(card_key(c) for c in cards)
assert all(v == 1 for v in keys.values()), 'Kartenlink doppelt (gleiche Etappe, gleicher deutscher Titel): ' + str([k for k, v in keys.items() if v > 1])

CAT = {"de": {"o": "Orte", "c": "Kaffeepause", "g": "Goldrausch", "n": "Tierwelt", "k": "Köpfe", "b": "Geschäft & Geld", "a": "Land & Leute", "s": "Die Straße"},
       "en": {"o": "Places", "c": "Coffee break", "g": "Gold rush", "n": "Wildlife", "k": "People", "b": "Business & money", "a": "Land & people", "s": "The road"}}

html = open(D + 'template.html', encoding='utf8').read()
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'))
html = (html.replace('/*FONT*/', font).replace('/*LEGS*/', J(legs)).replace('/*CARDS*/', J(cards))
        .replace('/*CAT*/', J(CAT)).replace('/*N*/', str(len(cards))))
open(OUT + 'index.html', 'w', encoding='utf8').write(html)

# Für „Zum Home-Bildschirm“: Name, Farben, Symbole. Alle Pfade relativ (GitHub Pages liegt unter /roadtrip-fun-facts/).
ICONS = [('icon-192.png', '192x192', 'any'), ('icon-512.png', '512x512', 'any'), ('icon-maskable-512.png', '512x512', 'maskable')]
open(OUT + 'manifest.webmanifest', 'w', encoding='utf8').write(json.dumps({
    "name": "Roadtrip Cards", "short_name": "Roadtrip", "lang": "en", "start_url": "./", "scope": "./", "display": "standalone",
    "background_color": "#FAF8F2", "theme_color": "#FAF8F2",
    "icons": [{"src": f, "sizes": s, "type": "image/png", "purpose": p} for f, s, p in ICONS]}, indent=1) + '\n')

# Service Worker. Der Cache-Name enthält eine Prüfsumme der gebauten Seite: jede neue Fassung ändert sw.js,
# der Browser lädt sie im Hintergrund in einen neuen Cache und löscht den alten erst, wenn der neue vollständig ist.
FILES = ['index.html', 'manifest.webmanifest', 'icon.png'] + [f for f, _, _ in ICONS]
for f in FILES: assert os.path.exists(OUT + f), 'fehlt: ' + f
import hashlib
V = hashlib.sha256(html.encode('utf8')).hexdigest()[:16]
open(OUT + 'sw.js', 'w').write("""// Hält die Seite für Strecken ohne Netz bereit. Erzeugt von src/build.py, nicht von Hand ändern.
// Seite, Symbole und Manifest kommen sofort aus dem Cache, auch bei schwachem Netz. Eine neue Fassung erkennt der Browser
// daran, dass sich diese Datei ändert (V = Prüfsumme von index.html), lädt sie im Hintergrund und zeigt sie beim nächsten Öffnen.
const V='%s',C='roadtrip-'+V,F=%s;
const hex=b=>[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil((async()=>{
 // an Browser- und Server-Cache vorbei laden; nur übernehmen, wenn die Seite genau zu dieser Fassung passt
 const r=await fetch(new Request('index.html',{cache:'reload'}));if(!r.ok)throw new Error('index.html '+r.status);
 const b=await r.arrayBuffer();if(hex(await crypto.subtle.digest('SHA-256',b)).slice(0,16)!==V)throw new Error('index.html passt nicht zu '+V);
 const c=await caches.open(C);await c.addAll(F.slice(1).map(u=>new Request(u,{cache:'reload'})));
 await c.put('index.html',new Response(b,{headers:{'Content-Type':'text/html; charset=utf-8'}}))})())});
// Erst jetzt, mit vollständigem neuem Cache, die alten Fassungen löschen. Eine offene Seite bleibt, wie sie ist.
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('roadtrip-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const q=e.request,u=new URL(q.url),s=new URL(self.registration.scope);
 if(q.method!=='GET'||u.origin!==s.origin)return;
 // Aufruf der Seite (Verzeichnis oder index.html, mit oder ohne ?…): immer die gespeicherte Seite
 const page=q.mode==='navigate'&&(u.pathname===s.pathname||u.pathname===s.pathname+'index.html'),k=page?'index.html':q;
 e.respondWith((async()=>{const c=await caches.open(C);
  const r=await c.match(k,{ignoreSearch:true})||await caches.match(k,{ignoreSearch:true});if(r)return r;
  return fetch(q)})())});
""" % (V, json.dumps(FILES)))
tot = sum(l["km"] for l in legs)
print(len(cards), 'Karten,', tot, 'km,', round(tot / len(cards), 1), 'km je Karte,', len(html) // 1024, 'KB')
from collections import Counter
c = Counter(x[0] for x in cards)
for i, l in enumerate(legs):
    ks = sorted(set([0, l['km']] + [x[1] for x in cards if x[0] == i])); g = max(q - p for p, q in zip(ks, ks[1:]))
    print(i + 1, l['a'], '→', l['b'], l['km'], 'km', c[i], 'Karten, größte Lücke', g, 'km, Schnitt', round(l['km'] / c[i], 1))
for lg, ti in (('de', 3), ('en', 5)):
    tt = Counter(x[ti] for x in cards); print('doppelte Titel (' + lg + '):', [k for k, v in tt.items() if v > 1])
    print('längste Texte (' + lg + '):', sorted(len(x[ti + 1]) for x in cards)[-5:])
print('Karten ohne Englisch:', noen)
print('Kartenlinks (#k=…) eindeutig:', len(keys), 'von', len(cards))
print('Offline-Fassung (Cache in sw.js):', 'roadtrip-' + V)
