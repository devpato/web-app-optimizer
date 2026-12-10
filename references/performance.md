# Performance reference (web.dev)

Sources: https://web.dev/performance, https://web.dev/articles/vitals,
https://web.dev/articles/optimize-lcp, https://web.dev/articles/optimize-inp,
https://web.dev/articles/optimize-cls, https://web.dev/articles/optimize-ttfb,
https://web.dev/articles/fcp, https://web.dev/articles/optimize-long-tasks,
https://web.dev/articles/font-best-practices, https://web.dev/articles/preload-critical-assets,
https://web.dev/articles/fetch-priority, https://web.dev/articles/browser-level-image-lazy-loading,
https://web.dev/articles/http-cache, https://web.dev/articles/reduce-network-payloads-using-text-compression,
https://web.dev/articles/bfcache

Grep patterns use `rg -P` (PCRE). They find candidates; always open the file and confirm.
Inside table cells, `\|` is only markdown escaping: type a plain `|` in the real command.
Class: **S** safe, **R** reviewed (may change look or behavior), **H** human judgment.

## Contents
0. Thresholds
1. LCP
2. INP and long tasks
3. CLS
4. TTFB and FCP
5. Resource hints and fetchpriority
6. Images
7. Fonts
8. Render-blocking CSS/JS and code splitting
9. HTTP caching
10. Compression
11. bfcache
12. Grep sheet
13. Verification

## 0. Thresholds (p75 of page loads)

| Metric | Good | Poor |
|---|---|---|
| LCP | ≤ 2.5 s | > 4.0 s |
| INP | ≤ 200 ms | > 500 ms |
| CLS | ≤ 0.1 | > 0.25 |
| FCP | ≤ 1.8 s | > 3.0 s |
| TTFB (guide, not a CWV) | ≤ 0.8 s | > 1.8 s |

Field measurement: the `web-vitals` library (`onLCP`, `onINP`, `onCLS`) or CrUX via PageSpeed
Insights. Lab: Lighthouse (TBT is the lab proxy for INP).

## 1. LCP (https://web.dev/articles/optimize-lcp)

LCP = TTFB + resource load delay + resource load duration + element render delay. Aim for the
two delays near zero; TTFB and load duration take roughly 40% each.

| # | Problem | Fix | Grep | Class |
|---|---|---|---|---|
| 1a | LCP image has `loading="lazy"` | Remove it (eager is the default). The LCP element is whatever Lighthouse/DevTools reports at mobile viewport, which may not be the visual hero; fix both if they differ | `rg -n 'loading=["\x27]lazy'` then check above-the-fold | S once LCP element confirmed |
| 1b | LCP image lacks priority | `fetchpriority="high"` on one or two images max | `rg -n 'fetchpriority'`; hero/banner `<img>` | S |
| 1c | LCP image only in CSS/JS (not discoverable) | `<link rel="preload" as="image" href="/hero.webp" fetchpriority="high">` in `<head>`, or render an `<img>` in HTML | `rg -n 'background-image'` on hero selectors; `rg -n 'data-src'` | R |
| 1d | Render-blocking stylesheets bigger than the LCP resource | Inline small critical CSS, remove unused CSS, split non-critical CSS, minify | `<link rel="stylesheet"` in head + file sizes | R |
| 1e | Sync script in `<head>` | `defer` (needs DOM / ordered) or `async` (independent) | `rg -nP '<script(?![^>]*\b(defer\|async\|type=["\x27]module)\b)[^>]*\bsrc='` | S for `defer` on scripts that don't `document.write` or need to run before parse |
| 1f | Hero rendered client-side only | SSR / prerender the hero, or at least put the `<img>` in initial HTML | `createRoot(`, `innerHTML =` building the hero | H |
| 1g | Main thread busy when the image arrives | Defer non-critical JS, break long tasks (section 2) | | R |
| 1h | Oversized / legacy-format image | Modern format (AVIF/WebP), `srcset` + `sizes`, compress, same origin or image CDN | `rg -nP '<img[^>]*src="[^"]+\.(png\|jpe?g)"'`; `find . -size +300k -name '*.jpg' -o -name '*.png'` | R (format conversion needs the asset pipeline) |

Framework equivalents: Next `<Image priority>`, Angular `NgOptimizedImage` with `priority`,
Nuxt `<NuxtImg preload>`.

## 2. INP and long tasks (https://web.dev/articles/optimize-inp, /optimize-long-tasks)

INP = input delay + processing duration + presentation delay. A long task is > 50 ms.

- **Input delay**: heavy startup scripts, timers. Defer non-critical JS, code-split.
  Grep: heavy work in `DOMContentLoaded` / `window.onload` handlers.
- **Heavy handlers**: do the visual update first, yield, then the rest.
  ```js
  function yieldToMain() {
    if (globalThis.scheduler?.yield) return scheduler.yield();
    return new Promise(r => setTimeout(r, 0));
  }
  async function onSave() {
    showSpinner(); updateUI();     // visible work
    await yieldToMain();
    saveToServer(); sendAnalytics(); // background work
  }
  ```
  Grep: `rg -nP 'addEventListener\(["\x27](input|click|keydown|pointerdown)'`, React `onClick=`
  handlers that loop, fetch, or serialize large data.
- **Long loops**: batch with a deadline instead of yielding every item.
  ```js
  async function runJobs(jobs, budget = 50) {
    let t = performance.now();
    for (const job of jobs) {
      job();
      if (performance.now() - t > budget) { await yieldToMain(); t = performance.now(); }
    }
  }
  ```
- `isInputPending()` is no longer recommended; replace with `scheduler.yield()` /
  `scheduler.postTask()`. Grep `isInputPending`.
- `forEach(async ...)` does not wait. Grep `rg -nP 'forEach\s*\(\s*async'`. Decide what was
  meant: in order (`for...of` + `await`), in parallel (`await Promise.all(items.map(...))`), or
  fire-and-forget after the UI updates (render, `await yieldToMain()`, then send without
  awaiting). A blind `for...of` can serialise N requests in front of rendering.
- **Layout thrashing**: reading layout (`offsetHeight`, `getBoundingClientRect`, `scrollTop`,
  `clientHeight`) after writing styles in the same task, especially in loops. Batch reads, then
  writes. Class R.
- **Large DOM / expensive render**: `content-visibility: auto` on off-screen sections (with
  `contain-intrinsic-size` to avoid CLS), virtualize long lists, avoid rebuilding big
  `innerHTML` strings inside handlers. Class R.
- Move CPU-heavy pure work (parsing, diffing, crypto) to a Web Worker. Class H.

### 2b. SPA navigation and polling (skill heuristics, not web.dev pages)

- Plain `<a href>` to in-app routes inside a client router reloads the whole document: every
  bundle re-parses, and every in-memory cache is wiped. Use the router's link component
  (`<Link>`, `routerLink`, `<NuxtLink>`, `<RouterLink>`). Grep for `<a href="/` in components of
  an SPA. Class R (keep analytics page-view events working on route change).
- Polling with `setInterval` keeps running in hidden tabs. Pause on `document.hidden`
  (`visibilitychange`) or use the query library's `refetchInterval`. Class R.
- Client-side N+1 and waterfalls: see data-caching.md section 7.

## 3. CLS (https://web.dev/articles/optimize-cls)

Main causes: media without dimensions, ads/embeds/iframes without reserved space, content
injected above existing content, web fonts, animating layout properties.

| # | Problem | Fix | Grep | Class |
|---|---|---|---|---|
| 3a | `<img>`/`<video>`/`<iframe>` without `width`+`height` | Add intrinsic attrs; CSS `img { max-width:100%; height:auto; }`. All `srcset` candidates share one aspect ratio. JS-created images need dims too | `rg -nP '<img(?![^>]*\bwidth=)[^>]*>'` (and `height=`, `video`, `iframe`) | S when the real dimensions are known (read the file: `sips -g pixelWidth -g pixelHeight` on macOS, `identify` elsewhere) |
| 3b | Ads/embeds without reserved space | Container `min-height` or `aspect-ratio`; keep the space when the slot is empty | `adsbygoogle`, `googletag`, `youtube.com/embed`, `<iframe` | R |
| 3c | Content inserted above existing content (banners, "load more" at top) | Reserve a placeholder/skeleton, overlay instead of push, append below | `insertBefore`, `prepend(`, cookie/banner components | R |
| 3d | Animating `top`/`left`/`width`/`height`/`margin` | Animate `transform` / `opacity` | `rg -nP 'transition:\s*all'`, `@keyframes` bodies | R |
| 3e | Font swap shift | See section 7 (`font-display`, metric overrides) | `@font-face` | S/R |
| 3f | Lazy-loaded blocks with no reserved space | Reserve height | | R |

## 4. TTFB and FCP (https://web.dev/articles/optimize-ttfb, /fcp)

- Avoid redirect chains: link canonical final URLs; HSTS (`Strict-Transport-Security:
  max-age=31536000; includeSubDomains`) to skip the http->https hop. Grep `http://` links,
  redirect rules. Class R (HSTS is a server decision, H if unsure about subdomains).
- CDN in front of HTML; cacheable HTML gets `s-maxage`. Unique query params (analytics) defeat
  caches. Class H (infra).
- Slow server render: stream HTML (React `renderToPipeableStream` / `renderToReadableStream`
  over `renderToString`), cache fragments, add `Server-Timing` headers to measure. Class H.
- `103 Early Hints` with preload `Link` headers when backend work is long. Class H.

## 5. Resource hints and fetchpriority (https://web.dev/articles/preload-critical-assets, /fetch-priority)

- Preload only critical, late-discovered resources (fonts referenced from CSS, CSS
  background LCP images, critical chunks). Overuse competes with everything; unused preloads
  warn in the console ~3 s after load.
- `as` is required; a font preload needs `type` and `crossorigin` or it is fetched twice:
  `<link rel="preload" href="/fonts/inter.woff2" as="font" type="font/woff2" crossorigin>`.
- Resources already in initial HTML (`<img src>`, `<link rel=stylesheet>`) don't need preload;
  the preload scanner finds them.
- Preconnect to a few critical third-party origins; fonts need a second, `crossorigin`
  preconnect:
  ```html
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  ```
  Prefer preload when you know the exact URL, preconnect when you only know the origin.
- `fetchpriority="high|low|auto"` on `img`, `link`, `script`; `fetch(url, { priority: 'low' })`.
  Carousels: first slide high, others low. Non-critical third-party scripts: `async
  fetchpriority="low"`.
- Webpack: `import(/* webpackPreload: true */ './Critical')` only for critical chunks.

Grep: `rg -nP 'rel=["\x27]?preload'` (check `as=`); font preloads missing `crossorigin`;
`fonts.googleapis|fonts.gstatic|cdn\.` without matching preconnect.

## 6. Images (https://web.dev/articles/browser-level-image-lazy-loading)

- `loading="lazy"` only below the fold, always with `width`/`height` (otherwise 0x0 images may
  all load). Works on `<img>` and `<iframe>`, not CSS backgrounds. Inside `<picture>`, put it on
  the `<img>`.
- Native lazy-loading makes `lazysizes` / `lozad` / `vanilla-lazyload` often unnecessary
  (class R to remove).
- `srcset` + `sizes` for responsive images; modern formats; compress. Already-compressed formats
  gain nothing from gzip/brotli; SVG does.
- `display:none` images are not fetched; `opacity:0` images are.

## 7. Fonts (https://web.dev/articles/font-best-practices)

- Every `@font-face` gets `font-display`. `optional` (100 ms block, no late swap) gives the least
  CLS and suits body text; `swap` shows text immediately but may shift; `fallback` is the
  compromise; avoid `block`/`auto`. Values other than `block`/`auto` keep text visible so LCP
  isn't blocked on fonts. Class S to add `font-display: swap` where missing; R to choose
  `optional`.
- WOFF2 only. Grep `rg -nP '\.(ttf|otf|woff)["\x27)]'`. Class R (needs converted files).
- Subset with `unicode-range`; fewer files via `system-ui` or variable fonts; replace icon
  fonts with SVG (H).
- Put `@font-face` in critical CSS; replace `@import url(fonts.googleapis...)` in CSS with
  `<link>` + preconnect in HTML. Class S.
- Matching fallback with `size-adjust`, `ascent-override`, `descent-override`,
  `line-gap-override` reduces swap shift. Class R.
- Always end `font-family` with a generic fallback (`sans-serif`, `system-ui`). Class S.

```css
@font-face {
  font-family: "Inter";
  src: url("/fonts/inter-latin.woff2") format("woff2");
  font-display: swap;
  unicode-range: U+0000-00FF, U+0131, U+0152-0153;
}
body { font-family: "Inter", system-ui, sans-serif; }
```

## 8. Render-blocking CSS/JS and code splitting

- `@import` in CSS adds a serial fetch: move to `<link>` tags or let the bundler inline it.
  Grep `rg -n '@import' -g '*.css'` (not Sass/Less `@import` of partials, which compile away).
- `document.write` blocks parsing. Grep `document\.write`. Class R.
- Large main bundle: dynamic `import()` for routes, modals, editors, charts, date libraries;
  framework lazy routes (`React.lazy`, Angular `loadComponent`/`loadChildren`, Vue
  `defineAsyncComponent`). Class R.
- Third-party scripts (tag managers, chat, analytics): `async`/`defer`, load after interaction
  or idle, `fetchpriority="low"`. List them with `rg -nP '<script[^>]*src="https?://'`. Class R.

## 9. HTTP caching (https://web.dev/articles/http-cache)

| Resource | Header |
|---|---|
| Hashed static assets (`app.3f9c2a.js`) | `Cache-Control: public, max-age=31536000, immutable` |
| HTML, unversioned URLs | `Cache-Control: no-cache` (always revalidate) plus `ETag` |
| Sensitive / per-user pages | `Cache-Control: no-store` (blocks bfcache; only when needed) |
| Unhashed static assets (`/css/main.css`, `/img/x.jpg`) | `no-cache` + `ETag`; or a short `max-age` (1 hour to 1 day) for images that rarely change, as a reviewed choice |
| Service worker script | `Cache-Control: no-cache` |

- Omitting `Cache-Control` lets browsers guess; set it explicitly.
- Prefer `ETag` validators; hashed filenames over query-string cache busters.
- Where: `nginx.conf` (`location ~* \.(js|css|woff2|png|jpg|webp|avif|svg)$`), `.htaccess`,
  `_headers`, `vercel.json` / `netlify.toml` / `firebase.json` headers, Next `headers()`,
  Express `express.static(dir, { immutable: true, maxAge: '1y' })`, Caddy `header` with a
  matcher (below).
- Only apply `immutable` to paths whose filenames really are content-hashed; check the build
  output first. Class R.
- nginx trap: a `location` block with any `add_header` drops every `add_header` inherited from
  `server`. Repeat the shared headers inside that location (or use an `include` snippet).

### Caddy

Caddy (`server: Caddy` in responses) sets `ETag` and `Last-Modified` itself but sends no
`Cache-Control` unless told to. A site block for an SPA:

```caddyfile
example.com {
	root * /srv/app
	encode zstd gzip

	@hashed path_regexp -[A-Z0-9]+\.(js|css)$
	header @hashed Cache-Control "public, max-age=31536000, immutable"

	@unhashed {
		not path_regexp -[A-Z0-9]+\.(js|css)$
		not path /api/*
	}
	header @unhashed Cache-Control "no-cache"

	header /manifest.webmanifest Content-Type "application/manifest+json"

	handle /api/* {
		reverse_proxy backend:8080
	}
	handle {
		try_files {path} /index.html
		file_server
	}
}
```

- Build the hash pattern from the real build output (list the dist folder), not from this
  example. Angular's esbuild builder emits `main-KX4IM5NO.js` and `chunk-*.js` (a dash, then
  upper-case letters and digits); Vite emits `assets/index-BzX1y2_a.js` (mixed case, `_` and
  `-`), so for Vite match on the folder instead: `@hashed path /assets/*`. A loose pattern like
  `-[\w-]+\.` also matches `logo-else-blue.png` and pins an unhashed file for a year. Keep
  `{n}` quantifiers out of Caddyfile regexes: braces are Caddy's placeholder syntax, and a
  plain `+` is enough once the pattern is anchored to the extension.
- Exclude every path that goes to `reverse_proxy` (the `not path /api/*` line). A `header`
  set on those paths fights the backend's own `Cache-Control`, and an API that sends
  `no-store` for per-user data must keep it.
- `header` runs before `try_files` rewrites, so it matches the path the browser asked for.
  `header /index.html ...` therefore misses every SPA route (`/shop/123`) that is served
  index.html. Give HTML its header through a catch-all like `@unhashed` above, not by its
  file name.
- The unhashed catch-all also covers the service worker script (`no-cache`, as required) and
  `public/` assets (`/img/`, `/fonts/`). Raising those to a short `max-age` is a **reviewed**
  choice per the table above; keep the service worker at `no-cache`.
- Caddy's `file_server` can serve `.webmanifest` as `text/plain` (it depends on the host's
  MIME table). Check the live `Content-Type`; the `Content-Type` line above fixes it.
- Where it lives: `Caddyfile` at the repo root or in a `deploy/`/`docker/` folder, or
  `/etc/caddy/Caddyfile` in a container. A JSON config (`caddy.json`, `caddy adapt` output)
  uses `handlers: [{ handler: "headers", response: { set: {...} } }]` with matchers instead.
- Check edits with `caddy validate --config Caddyfile --adapter caddyfile` and `caddy fmt
  --diff`. Without a local `caddy`: `docker run --rm -v "$PWD/Caddyfile:/etc/caddy/Caddyfile"
  caddy caddy validate --config /etc/caddy/Caddyfile`. Can't validate: say so in the PR.
- Class R when the Caddyfile is in the repo; H (snippet in the PR body) when it isn't.

## 10. Compression (https://web.dev/articles/reduce-network-payloads-using-text-compression)

- Brotli preferred, gzip fallback, for HTML/CSS/JS/SVG/JSON. Responses carry
  `Content-Encoding` and `Vary: Accept-Encoding`.
- Static assets: precompress at max level at build (`.br`, `.gz`); dynamic: middle levels.
- Minify first; compression is additive. Skip already-compressed images.
- Grep server config for `gzip|brotli` (Caddy: `encode`, `precompressed`). Class H/R (infra).
- Caddy: `encode zstd gzip` compresses on the fly, but standard Caddy builds have no
  on-the-fly Brotli encoder. For Brotli, precompress at build (`.br` files beside the
  originals) and serve them with `file_server { precompressed br zstd gzip }`.

## 11. bfcache (https://web.dev/articles/bfcache)

| # | Problem | Fix | Grep | Class |
|---|---|---|---|---|
| 11a | `unload` listener | Use `pagehide` | `rg -nP "addEventListener\(\s*['\"]unload\|\.onunload\s*="` | S |
| 11b | Unconditional `beforeunload` | Add only while there are unsaved changes, remove after save | `beforeunload` | R |
| 11c | `Cache-Control: no-store` on normal pages | `no-cache` | `no-store` | R |
| 11d | Open WebSocket/IndexedDB/RTC at navigation | Close in `pagehide`, reopen in `pageshow` when `e.persisted` | `new WebSocket`, `indexedDB.open` | R |
| 11e | `window.opener` / `window.open` + postMessage | `rel="noopener"` | `target="_blank"` without `noopener` | S |
| 11f | Stale user data after restore | Refresh in `pageshow` when `e.persisted` | | R |

Test: DevTools > Application > Back/forward cache > Run test.

## 12. Grep sheet

| Anti-pattern | Search |
|---|---|
| img without width/height | `rg -nP '<img(?![^>]*\bwidth=)[^>]*>'` |
| lazy on hero | `rg -n 'loading=["\x27]lazy'` (inspect) |
| no fetchpriority anywhere | `rg -n 'fetchpriority'` |
| sync head script | `rg -nP '<script(?![^>]*\b(defer\|async\|type=["\x27]module)\b)[^>]*\bsrc='` |
| CSS @import | `rg -n '@import' -g '*.css'` |
| document.write | `rg -n 'document\.write'` |
| unload | `rg -nP "addEventListener\(\s*['\"]unload"` |
| font-face without font-display | `rg -n '@font-face' -A8` then check |
| non-woff2 fonts | `rg -nP '\.(ttf\|otf\|woff)["\x27)]'` |
| preload without as | `rg -nP 'rel=["\x27]?preload' \| rg -v 'as='` |
| isInputPending | `rg -n 'isInputPending'` |
| async forEach | `rg -nP 'forEach\s*\(\s*async'` |
| transition: all | `rg -nP 'transition:\s*all'` |
| no-store | `rg -ni 'no-store'` |

Multi-line tags, JSX and templating engines defeat single-line regexes; for those, also search
by component name and read the file.

## 13. Verification

- Lighthouse before/after (same command, same device profile), compare LCP, CLS, TBT, FCP and
  the failing audit list. Relevant audits: "Largest Contentful Paint image was lazily loaded",
  "Preload LCP image", "Eliminate render-blocking resources", "Serve static assets with an
  efficient cache policy", "Ensure text remains visible during webfont load", "Image elements
  do not have explicit width and height", "Page prevented back/forward cache restoration".
- DevTools Performance panel for long tasks and layout shifts; Network panel Priority column.
- Console: no unused-preload warnings.
