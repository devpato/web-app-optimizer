# PWA reference (web.dev)

Sources: https://web.dev/explore/progressive-web-apps, https://web.dev/learn/pwa/web-app-manifest,
https://web.dev/articles/install-criteria, https://web.dev/learn/pwa/installation-prompt,
https://web.dev/learn/pwa/service-workers, https://web.dev/learn/pwa/caching,
https://web.dev/learn/pwa/serving, https://web.dev/learn/pwa/update,
https://web.dev/learn/pwa/workbox, https://web.dev/articles/offline-fallback-page,
https://web.dev/articles/pwa-checklist,
https://developer.chrome.com/docs/workbox/caching-strategies-overview

## Contents
1. Choose the implementation path (1a: the app already has a service worker)
2. Manifest
3. Installability and install prompt
4. Service worker registration and lifecycle
5. Caching strategies (maps the intake answers to code)
6. Precache, versioning, cleanup, expiration
7. Offline fallback and navigation preload
8. Update flow
9. Pitfalls
10. Checklist

## 1. Choose the implementation path

Use the framework's integration when one exists; it handles precache manifests for hashed
assets, which hand-rolled workers get wrong most often.

| Stack | Path |
|---|---|
| Vite (React/Vue/Svelte) | `vite-plugin-pwa` (Workbox `generateSW` or `injectManifest`) |
| Angular | `ng add @angular/pwa` (`ngsw-config.json`: `assetGroups` = precache, `dataGroups` with `strategy: "freshness"` = network-first, `"performance"` = cache-first/SWR-like) |
| Next.js | `@serwist/next` or a hand-written `public/sw.js`; check the repo for an existing choice |
| Nuxt | `@vite-pwa/nuxt` |
| webpack | `workbox-webpack-plugin` |
| Server-rendered MPA / static site | Workbox CLI `injectManifest` in the build, or the vanilla worker below |

Don't add a second service worker next to an existing one; extend the existing one. One SW per
scope. Section 1a says how.

### 1a. The app already has a service worker

Many apps that "have no PWA" still have a worker for push or messaging only. Find it before
touching anything:

- `rg -n "serviceWorker\.register\(|provideServiceWorker|ServiceWorkerModule|getToken\(" src`
  and look in the static folder (`public/`, `static/`) for `*sw*.js`, `*worker*.js`,
  `firebase-messaging-sw.js`, `OneSignalSDKWorker.js`.
- Read the worker and list its listeners: `fetch` (it already caches), or only `push`,
  `notificationclick`, `message`, `sync`, `install`/`activate`. Write that list in the
  findings; the PR must show those capabilities still work.

Why it matters: a page that registers a different script at the same scope **replaces** the
existing worker; it does not run alongside it. The registration and its push subscription
survive, but if the new script has no `push` listener, notifications stop arriving, and Chrome
may show a generic "site updated in the background" notice instead. So `ng add @angular/pwa`
or `vite-plugin-pwa`'s `generateSW` on such an app silently breaks push.

Merge into one worker, keeping the existing worker's URL when you can (installed clients
keep checking that URL for updates; renaming it works, but only once each client loads the new
page code that registers the new name):

| Stack | How to merge |
|---|---|
| Angular (ngsw) | Keep the existing file as the entry point and load ngsw from it: `importScripts('./ngsw-worker.js');` as the first line, then the existing push listeners. Register that file with `provideServiceWorker('push-sw.js', { enabled: !isDevMode(), registrationStrategy: 'registerWhenStable:30000' })` (use the real file name) and delete the old manual `register()` call. Make sure the build still copies the file (it sits in `public/` or in `angular.json` `assets`). ngsw shows its own notification only for payloads with a `notification` key and handles `notificationclick` for those; if the backend already sends that shape, drop the custom `push` listener so each message shows once, otherwise keep it. |
| Workbox / `vite-plugin-pwa` | Switch to `injectManifest` with the existing worker as the source (`srcDir` + `filename`) and add `precacheAndRoute(self.__WB_MANIFEST)` plus the chosen routes to it. |
| Firebase Cloud Messaging | Firebase registers `firebase-messaging-sw.js` itself unless told otherwise. Put the messaging code in the merged worker and pass that registration: `getToken(messaging, { vapidKey, serviceWorkerRegistration: reg })`. |
| Hand-rolled | Add the fetch, precache and cleanup code from sections 5 to 7 to the existing file. |

- `self.skipWaiting()` and `clients.claim()` in a push-only worker are harmless: there are no
  cached assets for versions to disagree about. Once the merged worker caches, an unconditional
  `skipWaiting()` becomes the risk section 8 describes: put it behind the update flow chosen at
  intake. ngsw manages its own activation, so with ngsw remove the custom `install`/`activate`
  handlers rather than keeping both.
- Two `fetch` handlers in one worker: the first to call `respondWith()` wins (section 9).
  When importing ngsw or Workbox, add no `fetch` listener of your own.
- Class R. In the review comment, list each original listener and say where it lives now.
- Verify in a real browser (section 10 plus): the registration's script is the merged file
  and "activated"; `(await navigator.serviceWorker.ready).pushManager.getSubscription()` is
  still non-null for a subscribed user; DevTools > Application > Service workers > Push shows
  one notification, and clicking it opens or focuses the app as before.

## 2. Manifest (https://web.dev/learn/pwa/web-app-manifest)

- `<link rel="manifest" href="/app.webmanifest">` on every installable page; served as
  `application/manifest+json`.
- Don't rely on `apple-mobile-web-app-capable`-style meta tags as a substitute.

```json
{
  "id": "/",
  "name": "Full App Name",
  "short_name": "App",
  "description": "One sentence about the app.",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "theme_color": "#1a73e8",
  "background_color": "#ffffff",
  "icons": [
    { "src": "/icons/icon-192.png", "type": "image/png", "sizes": "192x192" },
    { "src": "/icons/icon-512.png", "type": "image/png", "sizes": "512x512" },
    { "src": "/icons/icon-512-maskable.png", "type": "image/png", "sizes": "512x512", "purpose": "maskable" }
  ],
  "screenshots": [
    { "src": "/screenshots/home-wide.png", "type": "image/png", "sizes": "1280x720", "form_factor": "wide" },
    { "src": "/screenshots/home-narrow.png", "type": "image/png", "sizes": "720x1280" }
  ]
}
```

Rules:
- `short_name` under 12 characters. Set `id` explicitly so changing `start_url` later doesn't
  orphan installs.
- Icons: 192 and 512 required for install; square, no transparency; maskable keeps the art
  inside the centre circle of radius 40% (test at maskable.app). Never invent icon files: if
  the repo has no suitable source image, leave a TODO and ask for one (class H).
- Colors: hex, named, `rgb()`/`hsl()` without alpha. No `rgba()`, CSS variables or gradients.
  Take them from the existing theme / `<meta name="theme-color">`.
- `scope` limits in-app navigation; it doesn't change SW scope.
- `description` and `screenshots` enable the richer install dialog. Screenshots need real
  captures: class H (or capture them from the dev server if a browser tool is available).

## 3. Installability and install prompt (https://web.dev/articles/install-criteria, /learn/pwa/installation-prompt)

Chrome criteria: HTTPS; manifest with `name` or `short_name`, 192 and 512 icons, `start_url`,
`display` in `fullscreen|standalone|minimal-ui|window-controls-overlay`,
`prefer_related_applications` absent or false; user engagement (a click and ~30 s). Other
browsers differ; iOS has no `beforeinstallprompt`.

Custom install button (only if the user wants one):

```js
let deferredPrompt;
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  deferredPrompt = e;
  installButton.hidden = false;
});
installButton.addEventListener('click', async () => {
  installButton.hidden = true;
  deferredPrompt.prompt();            // once per event, on a user gesture
  await deferredPrompt.userChoice;    // { outcome: 'accepted' | 'dismissed' }
  deferredPrompt = null;
});
window.addEventListener('appinstalled', () => { deferredPrompt = null; });
```

For iOS, show manual "Add to Home Screen" instructions only in `@media (display-mode: browser)`.

## 4. Service worker registration and lifecycle (https://web.dev/learn/pwa/service-workers)

```js
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js');
  });
}
```

- Register after `load` so it doesn't compete with first-load resources; feature-detect; treat
  the SW as progressive enhancement, never a hard dependency.
- Scope is the SW file's directory: put it at the app root, same origin, not on a CDN, not
  under `/js/`.
- Stable filename (never content-hashed). Updates are detected by byte comparison.
- Lifecycle: install (once) -> waiting (while old SW controls clients) -> activate -> control.
  First visit isn't controlled until reload.
- Workers are killed when idle: no in-memory state; use IndexedDB / Cache Storage.
- `respondWith()` must be called synchronously in the fetch handler (pass it a promise).

## 5. Caching strategies (https://web.dev/learn/pwa/serving, Workbox caching-strategies-overview)

| Strategy | Behavior | Use for |
|---|---|---|
| Cache first | Cache, fall back to network | Hashed JS/CSS, fonts, immutable images |
| Network first | Network, fall back to cache | HTML navigations, API data that should be fresh but work offline |
| Stale-while-revalidate | Serve cache, refresh in background | Avatars, non-critical images, data that may lag one request |
| Network only | Never cache | Mutations (POST/PUT/PATCH/DELETE), auth, payments, real-time, per-user sensitive data |
| Cache only | Precached only | App-shell files precached at install |

Map intake answers to routes:

| Request | Default | Intake "Data caching" pick applies? |
|---|---|---|
| `request.mode === 'navigate'` | SPA with app shell: precached shell (cache-first) for navigations, network-first for data. MPA: network-first + offline fallback | No |
| `destination` in `script`, `style` with hashed URLs | Precache (or cache-first) | No |
| `script`, `style`, images with unhashed URLs | Stale-while-revalidate (cache-first would pin old files until the SW version changes) | No |
| `destination === 'font'` | Cache-first, expiration ~1 year, max ~30 entries | No |
| `destination === 'image'` | Cache-first (immutable) or SWR (may change), max ~60-100 entries, ~30 days | No |
| Same-origin API GET (`/api/`) | Network-first (timeout ~3-5 s) | **Yes** for the entities ticked: their own route with the chosen freshness (data-caching.md); sensitive data stays out of Cache Storage |
| Non-GET, auth endpoints, `Authorization`-bearing requests | Network-only (don't call `respondWith`) | No, always |
| GETs with side effects: tracking pixels, beacons, analytics, `/logout`, one-time links | Network-only | No, always |

Intake "Offline page only" means navigations are network-first with the offline page as the
fallback and are **not** cached at runtime. "App shell" means the shell is precached and
served for navigations.

Workbox (bundled into the SW, or via `injectManifest`):

```js
import { precacheAndRoute, cleanupOutdatedCaches } from 'workbox-precaching';
import { registerRoute, setCatchHandler } from 'workbox-routing';
import { CacheFirst, NetworkFirst, StaleWhileRevalidate } from 'workbox-strategies';
import { CacheableResponsePlugin } from 'workbox-cacheable-response';
import { ExpirationPlugin } from 'workbox-expiration';

precacheAndRoute(self.__WB_MANIFEST);   // hashed build assets + offline.html
cleanupOutdatedCaches();

const ok = new CacheableResponsePlugin({ statuses: [200] });

registerRoute(({ request }) => request.mode === 'navigate',
  new NetworkFirst({ cacheName: 'pages-v1', networkTimeoutSeconds: 4, plugins: [ok] }));

registerRoute(({ request }) => request.destination === 'font',
  new CacheFirst({ cacheName: 'fonts-v1', plugins: [ok,
    new ExpirationPlugin({ maxEntries: 30, maxAgeSeconds: 365 * 24 * 3600 })] }));

registerRoute(({ request }) => request.destination === 'image',
  new StaleWhileRevalidate({ cacheName: 'images-v1', plugins: [ok,
    new ExpirationPlugin({ maxEntries: 80, maxAgeSeconds: 30 * 24 * 3600 })] }));

// API GET default: network-first. Entities ticked at intake get their own route (data-caching.md).
registerRoute(({ url, request }) => url.origin === self.location.origin
    && url.pathname.startsWith('/api/') && request.method === 'GET'
    && !request.headers.has('Authorization'),
  new NetworkFirst({ cacheName: 'api-v1', networkTimeoutSeconds: 4, plugins: [ok,
    new ExpirationPlugin({ maxEntries: 50, maxAgeSeconds: 24 * 3600 })] }));

setCatchHandler(async ({ request }) =>
  request.destination === 'document'
    ? (await caches.match('/offline.html', { ignoreSearch: true })) ?? Response.error()
    : Response.error());
```

(Option names `maxEntries` / `maxAgeSeconds` come from the workbox-expiration module docs,
https://developer.chrome.com/docs/workbox/modules/workbox-expiration; confirm against the
installed version.)

## 6. Precache, versioning, cleanup, expiration (https://web.dev/learn/pwa/caching, /update)

- Precache in `install` with `event.waitUntil(cache.addAll([...]))`: atomic; one non-2xx fails
  the batch. Precache only the shell and offline page, not the whole site.
- Version cache names (`app-shell-v3`), prefix them when several apps share an origin.
- New SW versions don't delete old caches: delete in `activate`.
- Cache Storage ignores HTTP `Cache-Control`; bound growth with expiration limits.
- Storage is best-effort and can be evicted; handle misses.

Vanilla worker skeleton (when no build integration fits):

```js
const VERSION = 'v1';
const SHELL = `shell-${VERSION}`;
const RUNTIME = `runtime-${VERSION}`;
const PRECACHE_URLS = ['/', '/offline.html' /* + app shell */];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(PRECACHE_URLS)));
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL, RUNTIME];
    for (const name of await caches.keys()) if (!keep.includes(name)) await caches.delete(name);
    if (self.registration.navigationPreload) await self.registration.navigationPreload.enable();
  })());
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;                       // network-only
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;            // avoid opaque responses

  if (request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const preload = await event.preloadResponse;
        return preload || await fetch(request);
      } catch {
        return (await caches.match(request)) || caches.match('/offline.html');
      }
    })());
    return;
  }

  if (['style', 'script', 'font', 'image'].includes(request.destination)) {
    // Stale-while-revalidate: safe for unhashed URLs. Use cache-first only for hashed ones.
    event.respondWith(caches.open(RUNTIME).then(async (cache) => {
      const hit = await cache.match(request);
      const network = fetch(request).then(async (res) => {
        if (res.status === 200) { await cache.put(request, res.clone()); await trim(cache, 80); }
        return res;
      }).catch(() => hit);
      if (hit) { event.waitUntil(network); return hit; }
      return network;
    }));
  }
});

async function trim(cache, max) {           // bound growth: drop oldest entries
  const keys = await cache.keys();
  for (const k of keys.slice(0, Math.max(0, keys.length - max))) await cache.delete(k);
}
```

## 7. Offline fallback and navigation preload (https://web.dev/articles/offline-fallback-page)

- Precache a self-contained `offline.html` (inline CSS/JS, no external assets) and serve it
  only for failed navigations. A PWA should never show the browser's default offline page.
- A 4xx/5xx response doesn't throw, so `catch` won't fire for it; that's expected.
- Optional: listen for `online` on the page and reload.
- Enable navigation preload in `activate` and use `event.preloadResponse` for navigations
  (shown above). Translate the offline page's text if the app is localized.

## 8. Update flow (https://web.dev/learn/pwa/update)

- `skipWaiting()` makes a new SW control pages loaded by the old version; web.dev advises
  against it unless versions are compatible. Default: prompt the user.

```js
// SW
self.addEventListener('message', (e) => { if (e.data?.type === 'SKIP_WAITING') self.skipWaiting(); });

// Page
const reg = await navigator.serviceWorker.register('/sw.js');
function promptIfWaiting(r) { if (r.waiting && navigator.serviceWorker.controller) showUpdateBanner(r.waiting); }
promptIfWaiting(reg);
reg.addEventListener('updatefound', () => {
  reg.installing?.addEventListener('statechange', () => promptIfWaiting(reg));
});
let reloading = false;
navigator.serviceWorker.addEventListener('controllerchange', () => {
  if (!reloading) { reloading = true; location.reload(); }
});
// banner button: worker.postMessage({ type: 'SKIP_WAITING' })
```

- Intake "Activate silently": no `skipWaiting`, the new SW takes over after all tabs close.
- Intake "Force immediately": `self.skipWaiting()` in install + `clients.claim()` in activate;
  note the compatibility risk in the PR.
- `workbox-window` (`wb.addEventListener('waiting', ...)`, `wb.messageSkipWaiting()`) or
  `vite-plugin-pwa`'s `registerType: 'prompt'` do the same with less code.
- Don't block first render on update checks.
- Removing a SW later: deleting the file doesn't unregister it; ship a no-op SW or call
  `registration.unregister()`.
- A 404 on the manifest blocks Chrome manifest update checks for a long time; keep the URL stable.

## 9. Pitfalls

- Opaque (cross-origin no-cors) responses: unreadable status, inflated quota (~7 MB each in some
  browsers), break `addAll`. Prefer same-origin or CORS-enabled assets.
- Clone before caching (`res.clone()`); bodies are single-read.
- Only cache 200 responses.
- Never cache non-GET, auth, or per-user sensitive responses (use network-only). Cache keys
  don't include auth, so a shared device could see another user's data after logout; clear
  user caches on logout if any per-user GETs are cached.
- Serve `sw.js` with `Cache-Control: no-cache`; never `immutable`.
- A buggy fetch handler can take the whole site down; keep the handler narrow and test offline.
- Multiple fetch handlers: the first to call `respondWith()` wins.

## 10. Checklist

- [ ] Manifest linked on every page, correct MIME type, `id`, `name`, `short_name`, `start_url`,
      `scope`, `display`, colors, 192/512/maskable icons, description, screenshots (or TODO).
- [ ] `<meta name="theme-color">` matches the manifest.
- [ ] SW at root, stable name, registered after `load`, feature-detected, served `no-cache`.
- [ ] One worker per scope. Any worker the app had before (push, messaging) was merged, not
      replaced, and its listeners still work (section 1a).
- [ ] Strategies per request type as chosen at intake; non-GET/auth bypass.
- [ ] Versioned caches, cleanup in `activate`, expiration limits, only 200s cached.
- [ ] Self-contained offline page for navigations; navigation preload enabled.
- [ ] Update flow matches the intake answer.
- [ ] DevTools > Application: manifest has no errors, SW "activated", offline reload works,
      Lighthouse PWA/installability checks pass.
