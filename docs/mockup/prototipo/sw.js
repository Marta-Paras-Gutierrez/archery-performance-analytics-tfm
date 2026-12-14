/* Service worker: guarda la aplicación en el dispositivo para usarla sin cobertura.
 * Al cambiar cualquier archivo de la aplicación hay que subir VERSION para que los móviles descarguen la versión nueva. */
const VERSION = "apa-v2";
const SHELL = ["./", "index.html", "styles.css", "data.js", "real.js", "target.js", "bracket.js", "app.js", "manifest.webmanifest", "assets/icon-192.png", "assets/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

/* Primero la copia guardada y, si hay red, se actualiza en segundo plano. Solo archivos de la propia página. */
self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  event.respondWith(caches.open(VERSION).then(async (cache) => {
    const cached = await cache.match(req, { ignoreSearch: true });
    const fresh = fetch(req).then((res) => { if (res.ok) cache.put(req, res.clone()); return res; }).catch(() => null);
    return cached || (await fresh) || (req.mode === "navigate" ? cache.match("index.html") : Response.error());
  }));
});
