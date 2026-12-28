const scope=self.registration.scope;
const prefix='baza-sql-course-'+scope+'-';
const cacheName=prefix+'3.1.0-dc6b54f3229a';
const assets=['index.html','manifest.webmanifest','mark.svg','mark-192.png','mark-512.png'].map(x=>new URL(x,scope).href);
self.addEventListener('install',e=>e.waitUntil((async()=>{
 const cache=await caches.open(cacheName);
 await cache.addAll(assets.map(u=>new Request(u,{cache:'reload'})));
 await self.skipWaiting()
})()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{
 for(const k of await caches.keys())if(k.startsWith(prefix)&&k!==cacheName)await caches.delete(k);
 await self.clients.claim()
})()));
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET')return;
 const u=new URL(e.request.url);
 if(u.origin!==self.location.origin)return;
 u.hash='';u.search='';
 const target=u.href===scope?assets[0]:u.href;
 if(!assets.includes(target))return;
 e.respondWith((async()=>{
  const c=await caches.open(cacheName);
  if(target===assets[0]){
   try{
    const res=await fetch(e.request);
    if(res.ok&&res.headers.get('content-type')?.includes('text/html')){
     try{await c.put(target,res.clone())}catch{}
     return res
    }
    return (await c.match(target))||res
   }catch{}
  }
  return (await c.match(target))||fetch(e.request)
 })())
})
