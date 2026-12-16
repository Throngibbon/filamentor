// Filamentor – Service Worker (nur über HTTPS aktiv, z. B. per Tailscale Serve).
// Einzige Aufgabe: Ist der NAS nicht erreichbar, zeigt er statt einer Fehlerseite den Hinweis offline.html.
// Die App selbst wird nicht zwischengespeichert – es gibt also nie veraltete Daten.
const CACHE = 'filamentor-offline-1';
const FILES = ['/offline.html', '/icon-192.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;          // nur Seitenaufrufe, Daten gehen direkt ans Netz
  e.respondWith((async () => {
    try {
      const r = await fetch(e.request);
      if (r.status === 401) {
        // Anmeldung nötig: Service Worker kurz abmelden, damit der Browser die Passwort-Abfrage zeigt.
        // Die App meldet ihn nach dem Anmelden wieder an.
        await self.registration.unregister();
        return new Response('<!doctype html><meta http-equiv="refresh" content="0">', {headers: {'Content-Type': 'text/html; charset=utf-8'}});
      }
      return r;
    } catch (err) {
      return (await caches.match('/offline.html')) || Response.error();
    }
  })());
});
