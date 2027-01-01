/* Maakt spraak en MP3's op het toestel zelf, met Supertonic 3 (zie LICENSE-supertonic.txt), onnxruntime-web en lamejs. Draait op één draad: meer kan niet zonder speciale headers, en die heeft GitHub Pages niet.
   Erin: {do:'load'}, {do:'make',id,lines} of {do:'wipe'}. Een regel is [tekst, taal] of een pauze in seconden.
   Eruit: at get (stand van het ophalen), start, ready, step, done (de MP3), wiped of error (net: ophalen mislukt, bestand: niet wat het moet zijn). */
importScripts('ort.wasm.min.js','lame.js');
ort.env.wasm.numThreads=1;ort.env.wasm.wasmPaths=new URL('./',self.location.href).href;
const SR=44100,HOP=512*6,DIM=144;let S=null,idx,stem;
const db=new Promise((ok,no)=>{const r=indexedDB.open('toldi-stem',1);r.onupgradeneeded=()=>r.result.createObjectStore('d');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)}).catch(()=>null);
const tx=async(m,f)=>{const d=await db;if(!d)return;return new Promise((ok,no)=>{const t=d.transaction('d',m),r=f(t.objectStore('d'));t.oncomplete=()=>ok(r.result);t.onerror=t.onabort=()=>no(t.error)})};
/* haalt een bestand op, met de stand erbij, en bewaart het op het toestel. sha: de vingerafdruk waaraan een stem herkend wordt; klopt die niet, dan wordt het bestand niet gebruikt */
const WASM=14848852;
async function haal(urls,size,sha,on){const a=new Uint8Array(size);let o=0;
  for(const u of urls){const r=await fetch(u,{referrerPolicy:'no-referrer'}).catch(()=>{throw Error('net')});if(!r.ok)throw Error('net '+r.status);const l=r.body.getReader();for(;;){const{done,value}=await l.read().catch(()=>{throw Error('net')});if(done)break;if(o+value.length>size)throw Error('bestand');a.set(value,o);o+=value.length;on(value.length)}}
  if(o!==size)throw Error('net');
  if(sha&&[...new Uint8Array(await crypto.subtle.digest('SHA-256',a))].map(x=>x.toString(16).padStart(2,'0')).join('')!==sha)throw Error('bestand');
  return a.buffer}
const heeft=k=>tx('readonly',s=>s.count(k)).catch(()=>0),lees=k=>tx('readonly',s=>s.get(k)).catch(()=>0),los={};
async function load(){
  if(S)return;const js=async u=>{const r=await fetch(u).catch(()=>0);if(r&&r.ok){const x=await r.json();await tx('readwrite',s=>s.put(x,u)).catch(()=>{});return x}const x=await lees(u);if(!x)throw Error('net');return x};
  const M=await js('lijst.json'),L=[{n:'wasm',size:WASM,van:['ort-wasm-simd-threaded.wasm']},...M],all=L.reduce((a,m)=>a+m.size,0);idx=await js('indexer.json');stem=await js('stem.json');let got=0;const s={};
  const key=m=>m.n+(m.sha||WASM),pak=async m=>{const a=los[m.n]||await lees(key(m));delete los[m.n];if(!a)throw Error('net');return a};
  // eerst alles op het toestel, dan pas één voor één starten: zo blijft het geheugen klein. Kan het toestel niets bewaren, dan blijft het in het geheugen
  for(const m of L){if(await heeft(key(m)))got+=m.size;else{const a=await haal(m.van,m.size,m.sha,n=>{got+=n;postMessage({at:'get',got,all})});try{if(!await db)throw 0;await tx('readwrite',s=>s.put(a,key(m)))}catch{los[m.n]=a}}postMessage({at:'get',got,all})}
  postMessage({at:'start'});ort.env.wasm.wasmBinary=await pak(L[0]);
  for(const m of M)s[m.n]=await ort.InferenceSession.create(new Uint8Array(await pak(m)),{executionProviders:['wasm'],graphOptimizationLevel:'all'});
  S=s}
const T=(a,d)=>new ort.Tensor('float32',a,d);
const clean=x=>{x=x.normalize('NFKD').replace(/[–‑—]/g,'-').replace(/[’‘´`]/g,"'").replace(/[_„“”«»"\[\]|/#]/g,' ').replace(/ ([,.!?;:])/g,'$1').replace(/\s+/g,' ').trim();return/[.!?;:,')…]$/.test(x)?x:x+'.'};
async function say(x,l){
  const g=l==='sr'?'hr':l,ids=[...`<${g}>${clean(x)}</${g}>`].map(c=>idx[c.codePointAt(0)]??-1).filter(i=>i>=0),n=ids.length,v=stem[l==='hu'?0:1];
  const text_ids=new ort.Tensor('int64',BigInt64Array.from(ids,BigInt),[1,n]),text_mask=T(new Float32Array(n).fill(1),[1,1,n]),style_ttl=T(Float32Array.from(v.style_ttl),[1,50,256]),style_dp=T(Float32Array.from(v.style_dp),[1,8,16]);
  const one=async(k,f)=>{const o=await S[k].run(f);return Object.values(o)[0]};
  const d=(await one('duration_predictor',{text_ids,style_dp,text_mask})).data[0]/(l==='hu'?.9:1),text_emb=await one('text_encoder',{text_ids,style_ttl,text_mask}),k=Math.ceil(d*SR/HOP);
  let z=new Float32Array(DIM*k);for(let i=0;i<z.length;i++)z[i]=Math.sqrt(-2*Math.log(1-Math.random()))*Math.cos(6.283185307*Math.random());
  let noisy_latent=T(z,[1,DIM,k]);const latent_mask=T(new Float32Array(k).fill(1),[1,1,k]),N=l==='hu'&&x.length<16?8:5;
  for(let i=0;i<N;i++)noisy_latent=await one('vector_estimator',{noisy_latent,text_emb,style_ttl,text_mask,latent_mask,current_step:T(new Float32Array([i]),[1]),total_step:T(new Float32Array([N]),[1])});
  let w=(await one('vocoder',{latent:noisy_latent})).data.slice(0,Math.ceil(d*SR)),a=0,b=w.length-1;while(a<b&&Math.abs(w[a])<.01)a++;while(b>a&&Math.abs(w[b])<.01)b--;
  w=w.slice(Math.max(0,a-.04*SR|0),b+.12*SR|0);let q=0,c=0;for(const y of w)if(Math.abs(y)>.02){q+=y*y;c++}const r=c?.16/Math.sqrt(q/c):1;
  const p=new Int16Array(w.length);for(let i=0;i<w.length;i++)p[i]=Math.tanh(w[i]*r*1.05)*32000;return p}
async function make({id,lines}){
  const mem=new Map(),enc=new lamejs.Mp3Encoder(1,SR,64),out=[];let sec=0;const t0=performance.now();
  const add=p=>{sec+=p.length/SR;for(let i=0;i<p.length;i+=1152){const o=enc.encodeBuffer(p.subarray(i,i+1152));if(o.length)out.push(new Uint8Array(o))}};
  add(new Int16Array(SR/2));
  for(let i=0;i<lines.length;i++){const x=lines[i];
    if(typeof x==='number')add(new Int16Array(x*SR|0));else{const k=x.join('|');if(!mem.has(k))mem.set(k,await say(...x));add(mem.get(k));await new Promise(r=>setTimeout(r))}
    postMessage({at:'step',id,i:i+1,n:lines.length})}
  add(new Int16Array(SR));const e=enc.flush();if(e.length)out.push(new Uint8Array(e));
  postMessage({at:'done',id,blob:new Blob(out,{type:'audio/mpeg'}),sec,took:(performance.now()-t0)/1000,n:mem.size})}
self.onmessage=async({data:m})=>{try{
  if(m.do==='load'){await load();postMessage({at:'ready'})}
  if(m.do==='make'){await load();await make(m)}
  if(m.do==='wipe'){S=null;await tx('readwrite',s=>s.clear());postMessage({at:'wiped'})}
}catch(e){postMessage({at:'error',id:m.id,text:String(e&&e.message||e)})}};
