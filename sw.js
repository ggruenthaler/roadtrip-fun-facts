// Hält die Seite für Strecken ohne Netz bereit. Erzeugt von src/build.py, nicht von Hand ändern.
// Seite, Symbole und Manifest kommen sofort aus dem Cache, auch bei schwachem Netz. Eine neue Fassung erkennt der Browser
// daran, dass sich diese Datei ändert (V = Prüfsumme von index.html), lädt sie im Hintergrund und zeigt sie beim nächsten Öffnen.
const V='2b5bb9179bc541bb',C='roadtrip-'+V,F=["index.html", "manifest.webmanifest", "icon.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png"];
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
