// Verhoog het nummer bij elke nieuwe versie.
const C='toldi-v11',F=['./','index.html','data.js','grammar.js','manifest.webmanifest','icon.svg','icon-180.png','icon-512.png',...['alegreya-latin-800','alegreya-latin-ext-800','alegreya-sans-latin-400','alegreya-sans-latin-ext-400','alegreya-sans-latin-700','alegreya-sans-latin-ext-700'].map(x=>x+'-normal.woff2')];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(F)))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('toldi-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const c=r.clone();e.waitUntil(caches.open(C).then(x=>x.put(e.request,c)))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||caches.match('./'))))});
