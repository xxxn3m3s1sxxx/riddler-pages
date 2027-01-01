/* Riddler PWA Service Worker — App-Shell offline. Versioniert, kein Tracking. */
var CACHE = 'riddler-v3';
var CORE = ['./', './index.html', './data/cw-layouts.js', './data/cw-lex-de.js', './data/cw-lex-en.js', './manifest.json', './favicon.svg'];

self.addEventListener('install', function(e) {
  e.waitUntil(
    caches.open(CACHE).then(function(c) { return c.addAll(CORE); })
      .then(function() { return self.skipWaiting(); })
  );
});

self.addEventListener('activate', function(e) {
  e.waitUntil(
    caches.keys().then(function(keys) {
      return Promise.all(keys.map(function(k) { if (k !== CACHE) return caches.delete(k); }));
    }).then(function() { return self.clients.claim(); })
  );
});

self.addEventListener('fetch', function(e) {
  if (e.request.method !== 'GET') return;
  var url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;
  var isNav = e.request.mode === 'navigate' || url.pathname === '/' || url.pathname === '/index.html';

  if (isNav) {
    // Network-first for navigations/index.html so deploys update without SW file changes.
    e.respondWith(
      fetch(e.request, { cache: 'no-store' }).then(function(res) {
        if (res && res.ok) {
          var copy = res.clone();
          caches.open(CACHE).then(function(c) { c.put(e.request, copy); });
        }
        return res;
      }).catch(function() {
        return caches.match(e.request).then(function(hit) {
          return hit || caches.match('./index.html');
        });
      })
    );
    return;
  }

  // Cache-first for static assets.
  e.respondWith(
    caches.match(e.request).then(function(hit) {
      if (hit) return hit;
      return fetch(e.request).then(function(res) {
        if (res && res.ok) {
          var copy = res.clone();
          caches.open(CACHE).then(function(c) { c.put(e.request, copy); });
        }
        return res;
      });
    })
  );
});
