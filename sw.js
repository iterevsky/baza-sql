// Каждый выпуск устанавливает собственный комплект. При чтении нет записи поверх него.
const scope=self.registration.scope;
const prefix='baza-sql-course-'+scope+'-';
const cacheName=prefix+'3.2.0-92ce9c84fa7b';
const version='3.2.0';
const hashes={
  "index.html": "92ce9c84fa7bbbd5bdd2b1548cc2a8f87e94263558d8e5c56ee858035bdc4079",
  "manifest.webmanifest": "0d25895e68eb4f7ca3e93e6342abd12b31958eaab63133488fbd672683c651c4",
  "mark.svg": "e676d51691521daa3e113aad0cdfe553eec9350a5adcd33d6dd44ecd04c31953",
  "mark-192.png": "a74708ffbd909050486ee7d520c8830302a6763e88b506d049823444637ae480",
  "mark-512.png": "bb26ba2e704006d933857db39eb155cc52c8da8df74adaa0ce5d65fae48ee69b"
};
const names=Object.keys(hashes);
const url=name=>new URL(name,scope).href;

// Проверяем всё тело, включая случай ответа 200 с обрезанным файлом или другой версией.
async function verified(name,signal){
 const r=await fetch(url(name),{cache:'no-store',redirect:'error',signal});
 if(r.status!==200 || (name==='index.html' && !/^text\/html\b/i.test(r.headers.get('Content-Type')||'')))
  throw Error('Ошибка загрузки '+name);
 const bytes=await r.arrayBuffer();
 const digest=await crypto.subtle.digest('SHA-256',bytes);
 const hex=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
 if(hex!==hashes[name])throw Error('Файл не соответствует выпуску: '+name);
 // Ответ уже распакован браузером. Остальные заголовки сервера сохраняются.
 const headers=new Headers(r.headers);
 headers.set('X-SQL-Build',version);
 for(const k of ['content-encoding','content-length','transfer-encoding','vary'])headers.delete(k);
 return new Response(bytes,{headers});
}

async function download(files){
 const abort=new AbortController();
 const timer=setTimeout(()=>abort.abort(),90000);
 try{return await Promise.all(files.map(n=>verified(n,abort.signal)))}
 finally{clearTimeout(timer);abort.abort()}
}

self.addEventListener('install',event=>event.waitUntil((async()=>{
 const responses=await download(names);
 const exists=await caches.has(cacheName);
 const cache=await caches.open(cacheName);
 try{
  for(const [i,name] of names.entries())await cache.put(url(name),responses[i]);
 }catch(error){
  if(!exists)await caches.delete(cacheName);
  throw error;
 }
 await self.skipWaiting();
})()));

self.addEventListener('activate',event=>event.waitUntil((async()=>{
 await self.clients.claim();
 for(const key of await caches.keys())if(key.startsWith(prefix)&&key!==cacheName)await caches.delete(key);
})()));

self.addEventListener('message',event=>{
 if(event.data!=='sql-offline-state' || !event.source)return;
 event.waitUntil((async()=>{
  const cache=await caches.open(cacheName);
  const saved=await Promise.all(names.map(n=>cache.match(url(n))));
  event.source.postMessage({type:'sql-offline-state',version,ready:saved.every(Boolean)});
 })());
});

self.addEventListener('fetch',event=>{
 if(event.request.method!=='GET')return;
 const u=new URL(event.request.url);
 u.hash='';u.search='';
 const name=u.href===scope?'index.html':names.find(n=>u.href===url(n));
 if(!name)return;
 event.respondWith((async()=>{
  const cached=await caches.match(url(name),{cacheName}).catch(()=>null);
  if(cached)return cached;
  // Браузер мог удалить автономную копию. Возвращаем только файл этой версии.
  try{
   const [response]=await download([name]);
   try{
    const cache=await caches.open(cacheName);
    await cache.put(url(name),response.clone());
   }catch{}
   return response;
  }catch{
   return new Response('Нет проверенной копии курса. Проверьте подключение и обновите страницу. Журнал очищать не нужно.',
    {status:503,headers:{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store'}});
  }
 })());
});
