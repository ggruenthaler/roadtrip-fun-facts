import json, base64, re, sys
import os
D = os.path.dirname(os.path.abspath(__file__)) + '/'   # src/
OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'   # Repo-Wurzel
font = base64.b64encode(open(D + 'caveat.woff2', 'rb').read()).decode()

# Etappe: (von, nach, Datum, km, Punkte[, Extras]). Punkte: [Name, Breite, Länge, km ab Etappenstart, englischer Name (nur wenn anders)]
# Extras (nur wo nötig): "e" = letzter Tag einer mehrtägigen Etappe (Fähre), "off" = km Abstand zur Route, ab dem „abseits“ gilt (sonst 80)
WH = ["Whitehorse", 60.72, -135.05]
LEGS = [
 ("Seattle", "Kamloops", "2027-05-17", 485, [["Seattle-Tacoma",47.45,-122.31,0],["Seattle",47.61,-122.33,23],["Everett",47.98,-122.20,65],["Mount Vernon",48.42,-122.33,120],["Bellingham",48.75,-122.48,165],["Grenze bei Sumas",49.00,-122.27,200,"Border at Sumas"],["Abbotsford",49.05,-122.30,212],["Chilliwack",49.16,-121.95,235],["Hope",49.38,-121.44,285],["Coquihalla-Pass",49.60,-121.05,335,"Coquihalla Pass"],["Merritt",50.11,-120.79,395],["Kamloops",50.67,-120.33,485]]),
 ("Kamloops", "Prince George", "2027-05-18", 529, [["Kamloops",50.67,-120.33,0],["Savona",50.75,-120.84,45],["Cache Creek",50.81,-121.32,84],["Clinton",51.09,-121.59,124],["70 Mile House",51.30,-121.40,155],["100 Mile House",51.64,-121.30,198],["Lac la Hache",51.82,-121.47,224],["150 Mile House",52.11,-121.93,277],["Williams Lake",52.13,-122.14,292],["Soda Creek",52.42,-122.30,336],["Quesnel",52.98,-122.49,411],["Hixon",53.42,-122.58,468],["Prince George",53.92,-122.75,529]]),
 ("Prince George", "Fort St. John", "2027-05-19", 437, [["Prince George",53.92,-122.75,0],["Summit Lake",54.28,-122.63,50],["Bear Lake",54.49,-122.68,72],["McLeod Lake",54.99,-123.04,140],["Abzweig Mackenzie",55.10,-122.95,155,"Mackenzie junction"],["Pine Pass",55.40,-122.63,192],["Chetwynd",55.70,-121.63,302],["Hudson’s Hope",56.03,-121.90,366],["Charlie Lake",56.28,-120.96,428],["Fort St. John",56.25,-120.85,437]]),
 ("Fort St. John", "Fort Nelson", "2027-05-20", 381, [["Fort St. John",56.25,-120.85,0],["Wonowon",56.73,-121.80,88],["Pink Mountain",57.04,-122.52,151],["Sikanni Chief",57.24,-122.70,181],["Buckinghorse River",57.38,-122.84,205],["Prophet River",58.10,-122.71,290],["Fort Nelson",58.81,-122.70,381]]),
 ("Fort Nelson", "Muncho Lake", "2027-05-21", 239, [["Fort Nelson",58.81,-122.70,0],["Steamboat",58.68,-123.71,80],["Tetsa River",58.65,-124.23,118],["Summit Lake",58.65,-124.65,142],["Toad River",58.85,-125.23,190],["Muncho Lake",59.00,-125.77,239]]),
 ("Muncho Lake", "Liard Hot Springs", "2027-05-23", 66, [["Muncho Lake",59.00,-125.77,0],["Liard-Brücke",59.41,-126.09,62,"Liard bridge"],["Liard Hot Springs",59.43,-126.10,66]]),
 ("Liard Hot Springs", "Watson Lake", "2027-05-24", 208, [["Liard Hot Springs",59.43,-126.10,0],["Coal River",59.65,-126.95,60],["Whirlpool Canyon",59.63,-126.98,67],["Fireside",59.67,-127.14,75],["Contact Creek",59.99,-127.72,144],["Lower Post",59.93,-128.50,185],["Watson Lake",60.06,-128.71,208]]),
 ("Watson Lake", "Whitehorse", "2027-05-25", 437, [["Watson Lake",60.06,-128.71,0],["Rancheria",60.09,-130.60,118],["Swift River",60.00,-131.18,150],["Teslin",60.17,-132.72,262],["Johnson’s Crossing",60.48,-133.30,314],["Jake’s Corner",60.34,-133.98,360],["Marsh Lake",60.53,-134.35,390],WH+[437]]),
 ("Whitehorse", "Haines Junction", "2027-05-26", 155, [WH+[0],["Champagne",60.79,-136.48,85],["Haines Junction",60.75,-137.51,155]]),
 ("Haines Junction", "Tok", "2027-05-29", 467, [["Haines Junction",60.75,-137.51,0],["Kluane Lake",61.03,-138.50,60],["Destruction Bay",61.25,-138.80,107],["Burwash Landing",61.36,-139.00,123],["Donjek River",61.68,-139.75,180],["Beaver Creek",62.38,-140.88,293],["Grenze",62.62,-141.00,322,"Border"],["Northway Junction",62.98,-141.75,385],["Tetlin Junction",63.32,-142.60,448],["Tok",63.34,-142.99,467]]),
 ("Tok", "Anchorage", "2027-05-31", 512, [["Tok",63.34,-142.99,0],["Mentasta",62.90,-143.75,75],["Slana",62.71,-143.96,100],["Chistochina",62.57,-144.66,140],["Gakona",62.30,-145.30,200],["Glennallen",62.11,-145.55,225],["Eureka Summit",61.94,-147.17,318],["Matanuska-Gletscher",61.80,-147.75,350,"Matanuska Glacier"],["Sutton",61.71,-148.89,410],["Palmer",61.60,-149.11,440],["Eagle River",61.32,-149.57,490],["Anchorage",61.22,-149.89,512]]),
 ("Anchorage", "Talkeetna", "2027-06-03", 183, [["Anchorage",61.22,-149.89,0],["Wasilla",61.58,-149.44,70],["Houston",61.63,-149.82,90],["Willow",61.75,-150.04,112],["Abzweig Talkeetna",62.13,-150.04,160,"Talkeetna junction"],["Talkeetna",62.32,-150.11,183]]),
 ("Talkeetna", "Denali/Healy", "2027-06-04", 263, [["Talkeetna",62.32,-150.11,0],["Abzweig Talkeetna",62.13,-150.04,23,"Talkeetna junction"],["Trapper Creek",62.31,-150.23,40],["Denali-Aussichtspunkt",62.59,-150.24,95,"Denali viewpoint"],["Hurricane Gulch",62.98,-149.65,140],["Cantwell",63.39,-148.95,205],["Denali-Nationalpark",63.73,-148.91,245,"Denali National Park"],["Healy",63.86,-148.97,263]]),
 ("Denali/Healy", "Fairbanks", "2027-06-07", 178, [["Healy",63.86,-148.97,0],["Clear",64.29,-149.19,57],["Nenana",64.56,-149.09,90],["Ester",64.85,-148.01,167],["Fairbanks",64.84,-147.72,178]]),
 ("Fairbanks", "Tok", "2027-06-09", 327, [["Fairbanks",64.84,-147.72,0],["North Pole",64.75,-147.35,22],["Salcha",64.52,-146.90,55],["Birch Lake",64.31,-146.65,90],["Big Delta",64.15,-145.84,145],["Delta Junction",64.04,-145.73,155],["Dot Lake",63.66,-144.07,252],["Tanacross",63.38,-143.35,308],["Tok",63.34,-142.99,327]]),
 ("Tok", "Dawson City", "2027-06-10", 300, [["Tok",63.34,-142.99,0],["Tetlin Junction",63.32,-142.60,19],["Mount Fairplay",63.68,-142.25,75],["Chicken",64.07,-141.94,125],["Jack Wade",64.15,-141.42,155],["Grenze",64.09,-141.00,190,"Border"],["Top of the World",64.20,-140.30,230],["Yukon-Fähre",64.07,-139.44,296,"Yukon ferry"],["Dawson City",64.06,-139.43,300]]),
 ("Dawson City", "Whitehorse", "2027-06-13", 533, [["Dawson City",64.06,-139.43,0],["Abzweig Dempster",63.99,-138.75,40,"Dempster junction"],["McQuesten",63.55,-137.40,105],["Stewart Crossing",63.38,-136.68,180],["Pelly Crossing",62.82,-136.57,252],["Minto",62.59,-136.87,280],["Five Finger Rapids",62.27,-136.35,333],["Carmacks",62.09,-136.29,356],["Braeburn",61.48,-135.78,435],["Lake Laberge",61.05,-135.20,495],WH+[533]]),
 ("Whitehorse", "Haines", "2027-06-17", 401, [WH+[0],["Champagne",60.79,-136.48,85],["Haines Junction",60.75,-137.51,155],["Kathleen Lake",60.59,-137.22,181],["Dezadeash Lake",60.47,-137.03,199],["Klukshu",60.294,-137.004,219],["Million Dollar Falls",60.11,-136.93,241],["Grenze Yukon/BC",60.0,-136.8,259,"Yukon/BC border"],["Chilkat-Pass",59.669,-136.557,299,"Chilkat Pass"],["Grenze (Dalton Cache)",59.4505,-136.362,336,"Border (Dalton Cache)"],["Klukwan",59.4,-135.893,366],["Adlerschutzgebiet",59.37,-135.8,372,"Bald Eagle Preserve"],["Haines",59.235,-135.445,401]]),
 # Fähre (Alaska Marine Highway) durch die Inside Passage: Abfahrt 21. Juni, Ankunft 25. Juni. "e" = letzter Tag; "off": abseits erst ab 100 km,
 # weil der Kurs über offenes Wasser (Dixon Entrance, Queen Charlotte Sound) von der Linie zwischen den Wegpunkten abweichen kann
 ("Haines", "Bellingham", "2027-06-21", 1669, [["Haines",59.2818,-135.4619,0],["Lutak Inlet",59.2828,-135.4322,2],["Battery Point",59.2138,-135.3519,11],["Ayiklutú (Seduction Point)",59.0884,-135.2525,26],["Eldred Rock",58.9832,-135.1964,38],["Point Sherman",58.8567,-135.217,52],["Vanderbilt Reef",58.5649,-134.9825,87],["Favorite Channel",58.4973,-134.8907,96],["Lena Point",58.3861,-134.7959,110],["Coghlan Island",58.3446,-134.7069,117],["Auke Bay, Einfahrt",58.3474,-134.6843,118,"Auke Bay entrance"],["Auke Bay, Fähranleger (Juneau)",58.3814,-134.685,122,"Auke Bay ferry terminal (Juneau)"],["Spuhn Island",58.3455,-134.6776,126],["Outer Point",58.2993,-134.72,132],["Middle Point",58.2273,-134.649,141],["Stephens Passage",58.1769,-134.3482,159],["Point Arden",58.1817,-134.1848,169],["Grand Island",58.0624,-134.0693,184],["Port Snettisham",57.958,-133.9712,197],["Glass Peninsula",57.8578,-133.8771,209],["Holkham Bay",57.746,-133.8127,222],["Point Hugh",57.644,-133.754,234],["The Brothers",57.3172,-133.734,270],["Five Finger",57.27,-133.6936,276],["Cape Fanshaw",57.1625,-133.6017,289],["Frederick Sound",57.0026,-133.0421,327],["Thomas Bay",56.9549,-132.985,334],["Petersburg",56.838,-132.9234,347],["Petersburg, Fähranleger",56.8085,-132.9762,352,"Petersburg ferry terminal"],["Turn Point",56.8057,-132.9859,353],["Scow Bay",56.785,-132.9824,355],["Mountain Point",56.7436,-132.9519,360],["Green Point",56.7021,-132.9493,364],["Rock Point",56.6726,-132.9374,368],["Blind Point",56.6486,-132.9205,371],["Spruce Point",56.6339,-132.9433,373],["Point Humbug",56.6155,-132.9692,375],["Burnt Island",56.6023,-132.9761,377],["Hicks Point",56.5742,-132.9757,380],["Point Lockwood",56.5606,-132.9617,382],["Midway Rock",56.53,-132.9682,385],["Point Alexander",56.505,-132.9664,388],["Sumner Strait",56.493,-132.9458,390],["Station Island",56.4702,-132.7159,404],["Vank Island",56.4409,-132.5918,412],["Wrangell, Fähranleger",56.4744,-132.3917,425,"Wrangell ferry terminal"],["Woronkofski Island",56.4483,-132.5179,434],["Stikine Strait",56.4078,-132.5808,440],["Zarembo Island",56.2716,-132.6205,455],["Kindergarten Bay",56.2447,-132.705,461],["Etolin Island",56.2255,-132.7396,464],["Point Harrington",56.1541,-132.7814,472],["Clarence Strait",56.0751,-132.7623,481],["Onslow Island",55.8675,-132.4844,510],["Ship Island",55.5928,-132.255,544],["Grindall Island",55.5259,-132.1419,554],["Caamano Point",55.4782,-131.969,566],["Guard Island",55.4431,-131.8418,575],["Tongass Narrows",55.4022,-131.7735,581],["Ward Cove",55.3801,-131.7414,584],["Ketchikan",55.355,-131.7009,588],["Ketchikan, Fähranleger",55.3537,-131.6946,589,"Ketchikan ferry terminal"],["Tongass Narrows",55.338,-131.652,592],["Saxman",55.314,-131.603,596],["Mountain Point",55.29,-131.548,601],["Revillagigedo-Kanal",55.2,-131.38,615,"Revillagigedo Channel"],["Mary Island",55.1,-131.15,634],["Tree Point",54.8,-130.975,669],["Grenze in der Dixon Entrance",54.705,-130.84,683,"Border in Dixon Entrance"],["Green Island",54.57,-130.745,699],["Chatham Sound",54.45,-130.66,713],["Einfahrt Prince Rupert",54.3,-130.57,731,"Prince Rupert harbour entrance"],["Holland Rock",54.17,-130.37,750],["Arthur Passage",54.03,-130.24,768],["Einfahrt Grenville Channel",53.935,-130.1,782,"Grenville Channel entrance"],["Klewnuggit Inlet",53.675,-129.745,819],["Lowe Inlet",53.56,-129.6,835],["Sainty Point",53.38,-129.29,864],["Wright Sound",53.32,-129.19,873],["Point Cumming",53.322,-129.1,879],["Kingcome Point",53.29,-128.9,893],["Fraser Reach",53.22,-128.78,904],["Butedale",53.152,-128.665,915],["Graham Reach",53.07,-128.565,926],["Swanson Bay",53.015,-128.53,933],["Tolmie Channel",52.77,-128.545,960],["Boat Bluff",52.645,-128.535,974],["Klemtu",52.595,-128.5,980],["Finlayson Channel",52.5,-128.46,991],["Jorkins Point",52.42,-128.475,1000],["Milbanke Sound",52.32,-128.48,1011],["Ivory Island",52.29,-128.4,1017],["Seaforth Channel",52.245,-128.25,1029],["Dryad Point",52.19,-128.12,1039],["Bella Bella",52.15,-128.1,1044],["Lama Passage",52.08,-128.097,1052],["Pointer Island",52.06,-127.96,1061],["Fitz Hugh Sound",51.97,-127.9,1072],["Namu",51.87,-127.9,1083],["Hakai",51.72,-127.94,1100],["Addenbroke Island",51.605,-127.875,1114],["Ausgang Fitz Hugh Sound",51.45,-127.82,1131,"Mouth of Fitz Hugh Sound"],["Egg Island",51.25,-127.8,1154],["Cape Caution",51.14,-127.83,1166],["Pine Island",50.985,-127.75,1184],["Scarlett Point",50.88,-127.58,1201],["Queen Charlotte Strait",50.76,-127.38,1220],["Pulteney Point",50.615,-127.15,1243],["Port McNeill",50.605,-127.05,1250],["Alert Bay",50.576,-126.935,1259],["Telegraph Cove",50.56,-126.78,1270],["Robson Bight",50.5,-126.58,1286],["Johnstone Strait",50.465,-126.25,1309],["Helmcken Island",50.405,-125.88,1336],["Ripple Point",50.355,-125.58,1358],["Chatham Point",50.325,-125.45,1368],["Discovery Passage",50.25,-125.4,1377],["Seymour Narrows",50.135,-125.352,1391],["Campbell River",50.045,-125.235,1404],["Cape Mudge",49.98,-125.2,1411],["Cape Lazo",49.7,-124.8,1454],["Texada Island",49.56,-124.62,1474],["Sisters Islets",49.47,-124.45,1490],["Ballenas Islands",49.34,-124.12,1518],["Nanaimo",49.19,-123.72,1551],["Straße von Georgia",49.08,-123.45,1574,"Strait of Georgia"],["Grenze in der Straße von Georgia",48.93,-123.15,1602,"Border in the Strait of Georgia"],["Patos Island",48.815,-122.96,1621],["Matia Island",48.775,-122.83,1631],["Rosario-Straße",48.745,-122.75,1638,"Rosario Strait"],["Lummi Island",48.68,-122.7,1646],["Carter Point",48.625,-122.62,1654],["Eliza Island",48.638,-122.565,1659],["Bellingham Bay",48.69,-122.535,1665],["Bellingham (Fairhaven)",48.7217,-122.5127,1669]], {"e": "2027-06-25", "off": 100}),
]

cards = []; floats = {}; leg = 0; noen = 0
import glob
# alle src/cards/cards*.txt (cards.txt zuerst, dann alphabetisch); src/cards/archive/ wird nicht gelesen
for fn in sorted(glob.glob(D + 'cards/cards*.txt')):
    leg = None
    for line in open(fn, encoding='utf8'):
        line = line.rstrip('\n')
        if not line: continue
        if line[0] == 'L' and '|' not in line:
            leg = int(line[1:]) - 1; assert 0 <= leg < len(LEGS), f'{fn}: Etappe {line} gibt es nicht (1 bis {len(LEGS)})'; continue
        assert leg is not None, f'{fn}: Karte vor der ersten Zeile L<n>: {line}'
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
legs = [dict({"a": L[0], "b": L[1], "d": L[2], "km": L[3], "p": L[4]}, **(L[5] if len(L) > 5 else {})) for L in LEGS]
for i, l in enumerate(legs):
    assert set(l) <= {"a", "b", "d", "km", "p", "e", "off"}, l["a"]
    assert l["p"][0][3] == 0 and l["p"][-1][3] == l["km"], l["a"]
    assert all(x[3] < y[3] for x, y in zip(l["p"], l["p"][1:])), l["a"]
    assert "e" not in l or l["e"] > l["d"], l["a"] + ': Enddatum nach dem Startdatum'
    assert i == 0 or l["d"] > (legs[i - 1].get("e") or legs[i - 1]["d"]), l["a"] + ': Datum nach der vorigen Etappe'
# Jede Etappe braucht Karten: eine leere Etappe hätte keine Karte für die Etappenliste, das Mitfahren, den Streifen und das Teilen
from collections import Counter
leer = [f'{i + 1} {l["a"]} → {l["b"]}' for i, l in enumerate(legs) if not any(c[0] == i for c in cards)]
assert not leer, 'Etappe ohne Karten: ' + ', '.join(leer)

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
    print(i + 1, l['a'], '→', l['b'], l['d'] + (' bis ' + l['e'] if 'e' in l else ''), l['km'], 'km', c[i], 'Karten, größte Lücke', g, 'km, Schnitt', round(l['km'] / c[i], 1))
for lg, ti in (('de', 3), ('en', 5)):
    tt = Counter(x[ti] for x in cards); print('doppelte Titel (' + lg + '):', [k for k, v in tt.items() if v > 1])
    print('längste Texte (' + lg + '):', sorted(len(x[ti + 1]) for x in cards)[-5:])
print('Karten ohne Englisch:', noen)
print('Kartenlinks (#k=…) eindeutig:', len(keys), 'von', len(cards))
print('Offline-Fassung (Cache in sw.js):', 'roadtrip-' + V)
