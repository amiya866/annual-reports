const STATIC_CACHE = "annual-reports-static-v3";
const PDF_CACHE = "annual-reports-pdf-v1";
const COVER_CACHE = "annual-reports-covers-v1";
const STATIC_FILES = ["", "index.html", "styles.css", "app.js", "catalog.js", "outlooks.html", "outlooks.css", "outlooks.js", "outlooks_data.js", "manifest.webmanifest", "assets/icon-192.png", "assets/icon-512.png"].map(path => new URL(path, self.registration.scope).toString());

self.addEventListener("install", event => {
  event.waitUntil(caches.open(STATIC_CACHE).then(cache => cache.addAll(STATIC_FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith("annual-reports-") && ![STATIC_CACHE, PDF_CACHE, COVER_CACHE].includes(key) && !key.startsWith("annual-reports-pdf-")).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});

async function rangedResponse(cached, header) {
  const blob = await cached.blob();
  const match = /bytes=(\d*)-(\d*)/.exec(header);
  if (!match) return cached;
  const size = blob.size;
  let start;
  let end;
  if (!match[1]) {
    const suffix = Number(match[2]);
    start = Math.max(0, size - suffix);
    end = size - 1;
  } else {
    start = Number(match[1]);
    end = match[2] ? Math.min(Number(match[2]), size - 1) : size - 1;
  }
  if (start >= size || end < start) return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${size}` } });
  return new Response(blob.slice(start, end + 1), {
    status: 206,
    headers: {
      "Content-Type": "application/pdf",
      "Content-Length": String(end - start + 1),
      "Content-Range": `bytes ${start}-${end}/${size}`,
      "Accept-Ranges": "bytes"
    }
  });
}

async function pdfResponse(event) {
  const request = event.request;
  const cache = await caches.open(PDF_CACHE);
  const cached = await cache.match(request.url);
  const range = request.headers.get("range");
  if (cached) return range ? rangedResponse(cached, range) : cached;
  const response = await fetch(request);
  if (!range && response.status === 200) event.waitUntil(cache.put(request.url, response.clone()));
  return response;
}

async function coverResponse(event) {
  const request = event.request;
  const cache = await caches.open(COVER_CACHE);
  const cached = await cache.match(request);
  if (cached) return cached;
  const response = await fetch(request);
  if (response.ok) event.waitUntil(cache.put(request, response.clone()));
  return response;
}

async function staticResponse(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(STATIC_CACHE);
      cache.put(request, response.clone()).catch(() => {});
    }
    return response;
  } catch {
    const cached = await caches.match(request);
    if (cached) return cached;
    if (request.mode === "navigate") return caches.match(new URL("index.html", self.registration.scope).toString());
    throw new Error("Offline resource unavailable");
  }
}

self.addEventListener("fetch", event => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.toLowerCase().endsWith(".pdf")) {
    event.respondWith(pdfResponse(event));
  } else if (url.pathname.includes("/covers/")) {
    event.respondWith(coverResponse(event));
  } else {
    event.respondWith(staticResponse(request));
  }
});
