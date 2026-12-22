// Service Worker do brasilciv: só guarda os arquivos do pacote de dados que têm o hash do conteúdo no nome
// (data/pack/<nome>.<hash>.json, gerados por pipeline_br/empacota_br.py). Como um conteúdo novo sempre vem com um
// nome novo, cada arquivo pode ser servido do cache para sempre, sem baixar nem revalidar. Todo o resto (HTML, JS,
// CSS, manifest.json e os arquivos de nome fixo) passa direto para a rede e o cache HTTP do navegador (ETag do Pages).
// A página avisa quais arquivos estão em uso ({tipo: "manter", arquivos}) e as versões velhas saem do cache.

const CACHE = "brasilciv-dados-v1";
const HASHED = /\/data\/pack\/[^/]+\.[0-9a-f]{10}\.json$/;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || !HASHED.test(new URL(req.url).pathname)) return;
  e.respondWith(caches.open(CACHE).then(async (cache) => {
    const hit = await cache.match(req.url);
    if (hit) return hit;
    const res = await fetch(req);
    if (res.ok) cache.put(req.url, res.clone());
    return res;
  }));
});

self.addEventListener("message", (e) => {
  const d = e.data;
  if (!d || d.tipo !== "manter" || !Array.isArray(d.arquivos)) return;
  const keep = new Set(d.arquivos);
  e.waitUntil?.(caches.open(CACHE).then(async (cache) => {
    for (const req of await cache.keys()) if (!keep.has(req.url)) await cache.delete(req);
  }));
});
