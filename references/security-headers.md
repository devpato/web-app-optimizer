# Security headers reference (web.dev)

Sources: https://web.dev/articles/security-headers, https://web.dev/articles/strict-csp,
https://web.dev/articles/why-coop-coep, https://web.dev/articles/referrer-best-practices

This area covers the HTTP response headers that tell the browser what a page may do: load
scripts from where, be framed by whom, send what referrer, use which device features. It does
**not** cover code-level security: XSS in templates, auth, access control between users,
secrets, dependency vulnerabilities. Those need a security review of the code (the
`security-review` skill or a person); list anything you notice under "Found while auditing"
and leave it.

Class: **S** safe to auto-apply, **R** apply and flag for review, **H** human decision: never
applied by this skill, written into the PR as a step with the exact value to use.

Fix level: "Safe fixes only" applies the S rows; "Safe + reviewed" and "Everything" add the R
rows. The intake answer (round 3) decides whether the CSP is included at all.

Enforcing a Content Security Policy is always **H**. A wrong policy blocks scripts in
production and the site breaks for every user. This skill ships CSP in Report-Only mode only.

## Contents
1. Detect what is there now
2. Headers and values
3. Content Security Policy
4. Where to set them
5. Verify
6. Grep sheet

## 1. Detect what is there now

Read the live headers before anything else; config files can be overridden by a CDN, a proxy
or the framework. Check three kinds of response, because they are often served by different
layers and differ:

```bash
curl -sI <url>/                      # HTML
curl -sI <url>/<a hashed js file>    # static asset
curl -sI <url>/<an api path>         # API, if same origin (a 401 still shows the headers)
```

A common finding is an API (Spring Security, Django, helmet) that sends the right headers while
the HTML from the static server sends none. The HTML is the response that matters for framing
and CSP.

No URL: read the server config (SKILL.md step 1 list) and framework config instead, and mark
the results as "from config, not measured".

Also look for existing helpers so you extend them instead of adding a second source of headers:
`helmet` (Express), `next.config.*` `headers()` or a CSP in `middleware.ts` (Next),
`kit.csp` in `svelte.config.js` (SvelteKit), `nuxt-security` (Nuxt), `security.autoCsp` in
`angular.json` (Angular 19+), `<meta http-equiv="Content-Security-Policy">` in `index.html`,
Django `SECURE_*` settings, Rails `content_security_policy` initializer.

Record, per header: missing, weak (present but with a problem), report-only, or ok.

## 2. Headers and values

| Header | Value | Class | Check before applying |
|---|---|---|---|
| `X-Content-Type-Options` | `nosniff` | S | Scripts and styles must already have correct `Content-Type`; a `.js` served as `text/plain` stops loading. Check with curl. |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | S | Browsers already default to this; setting it explicitly protects older browsers. Use `no-referrer` only on pages whose URLs carry secrets (reset tokens). |
| Framing: `Content-Security-Policy: frame-ancestors 'none'` plus `X-Frame-Options: DENY` | as shown | R | Does anything frame the site on purpose (an embed widget, the app framing its own pages, a partner portal)? Then `frame-ancestors 'self' https://partner.example` and `SAMEORIGIN`. Not settable from a meta tag. |
| `Strict-Transport-Security` | `max-age=31536000` | R | The site must redirect HTTP to HTTPS already. Adding `includeSubDomains` is **H**: it breaks any subdomain not on HTTPS for a year, so ask. Never add `preload`; it is hard to undo and needs a submission. |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=(), payment=(), usb=()` | R | Only turn off features nothing uses. Grep for `getUserMedia`, `geolocation`, `PaymentRequest`, `navigator.usb`, and check third-party iframes (payment widgets use `payment`, video calls use `camera`/`microphone`). |
| `Cross-Origin-Opener-Policy` | `same-origin` | R | Breaks sign-in and payment popups that talk back through `window.opener` (Google, Apple, PayPal popups). If the app opens one, use `same-origin-allow-popups`. |
| `Content-Security-Policy-Report-Only` | section 3 | S/R | Can't break anything; it only reports. R when you also add a report endpoint. |
| `Content-Security-Policy` (enforced) | section 3 | H | Never applied here. PR step: switch after a clean Report-Only period. |

Remove or don't add:
- `X-XSS-Protection`: deprecated and can introduce leaks in old browsers. Leave it out, or `0`.
- `Expect-CT`, `Public-Key-Pins`, `Feature-Policy`: obsolete. Remove them (S).
- `X-Powered-By` and version numbers in `Server`: low risk, but free to remove (S), for example
  Express `app.disable('x-powered-by')`.

Report only, don't change: `Set-Cookie` on auth responses without `Secure`, `HttpOnly` or
`SameSite`. Changing cookie flags changes auth behaviour, which is out of scope. Put it in
"Found while auditing".

## 3. Content Security Policy

web.dev recommends a **strict CSP** (nonces or hashes plus `'strict-dynamic'`) over a list of
allowed domains: domain lists are long, break when a vendor changes hosts, and are often
bypassable.

Pick the shape from the app type:

| App | Approach |
|---|---|
| Server-rendered (any framework with SSR) | Nonce per response: `script-src 'nonce-{random}' 'strict-dynamic'`, nonce added to every script tag. Next: middleware sets the header and the nonce (name the header `Content-Security-Policy-Report-Only`); Angular SSR: `CSP_NONCE` / `ngCspNonce`; SvelteKit: `kit.csp` with `mode: 'auto'`, directives under `reportOnly`, not `directives`. |
| Static SPA or static site | Hashes: `script-src 'sha256-...' 'strict-dynamic'` for each inline script, or move inline scripts to files. Send the policy as a Report-Only header from the server (section 4). Get each hash from the built HTML: `printf '%s' '<script body>' \| openssl dgst -sha256 -binary \| openssl base64`. A build-tool upgrade can change an inline script, so the PR notes that the hash must be checked after upgrades. |

**Framework helpers that enforce.** Some helpers can only write an enforced policy. Angular
19+ `"security": { "autoCsp": true }` hashes the inline scripts and writes the policy into
`index.html` as a `<meta>` tag, and a meta tag can't be report-only, so turning it on
**is** enforcing: class H, never applied in this run. Put it in "Needs a person" as the
enforcement step, and say that once it's on, `script-src` comes out of the server header so
the two policies don't conflict. The same goes for any helper whose output is a meta tag or an
enforced header with no report-only option: use it only for the enforcement step. Before
using a helper, check which header or tag it actually writes in the built output.

Base policy, Report-Only first:

```
Content-Security-Policy-Report-Only:
  script-src <nonce or hashes> 'strict-dynamic' https:;
  object-src 'none';
  base-uri 'self';
  form-action 'self';
  frame-ancestors 'none';
  report-to csp
```

(`https:` after `'strict-dynamic'` is ignored by modern browsers and is only a fallback for old
ones.) Then add, from what the code actually loads, only where needed:

- `connect-src`: every origin the app fetches from (APIs, websockets `wss:`, analytics).
- `img-src`: image hosts, including where image URLs **redirect to** (a same-origin image URL
  that 302s to an S3 or CDN host needs that host).
- `font-src`, `style-src`: font and stylesheet hosts (Google Fonts needs `fonts.googleapis.com`
  in `style-src` and `fonts.gstatic.com` in `font-src`). Most frameworks inject component
  styles, so `style-src 'self' 'unsafe-inline'` is usually needed; that is an accepted
  trade-off, the protection that matters is on scripts.
- `frame-src`: embedded payment forms, maps, video.

How to find them: grep the source and the built bundle for `https://` and `wss://` origins,
then load every main flow in a browser (sign in, browse, cart, checkout, upload) with the
Report-Only header on and read the console. Each violation names the directive and the blocked
URL.

Reports: without an endpoint, violations only show in each visitor's console. If the project
has an error tracker (Sentry, Datadog) it usually offers a CSP report URL; add it with
`Reporting-Endpoints: csp="<url>"` and `report-to csp` (plus `report-uri <url>` for older
browsers). No tracker: leave reporting out and say so in the PR.

A meta tag (`<meta http-equiv="Content-Security-Policy">`) works for hosts with no header
control, but it can't do `frame-ancestors`, Report-Only or reporting. Framing protection still
needs a real header.

The PR's "Needs a person" list gets the enforcement step: watch reports or the console over the
main flows for about a week, add what is legitimately missing, then rename the header to
`Content-Security-Policy` (or, for Angular, turn on `autoCsp` and drop `script-src` from the
header, as above).

## 4. Where to set them

Set security headers on every HTML response; on static assets and API responses they do no
harm. Use the layer the repo already uses for headers (performance.md section 9 lists them).

- **Caddy**: a site-wide `header` block. Use the `?` prefix (`?X-Frame-Options "DENY"`) so a
  header is only added when the response doesn't already have it, which keeps a proxied API's
  own values and avoids sending a header twice.
- **nginx**: `add_header Name "value" always;` (`always` adds it to error responses too). The
  inheritance trap from performance.md section 9 applies: a `location` with its own
  `add_header` loses the server-level security headers. Use an `include` snippet.
- **Netlify** `_headers` / `netlify.toml`, **Vercel** `vercel.json` `headers`, **Firebase**
  `firebase.json` `headers`: a `/*` (or `**`) rule.
- **Express**: `helmet()`, then adjust its defaults; its default CSP is enforced and allow-list
  based, so set `contentSecurityPolicy: { reportOnly: true, directives: {...} }` explicitly.
- **Next**: static headers in `next.config.*` `headers()`; a nonce CSP in `middleware.ts`.
- Header names and values for several servers in one place: keep them identical, or the
  stricter one wins in some responses and not others.

## 5. Verify

- `curl -sI` the same three responses as in section 1 and compare; record before and after.
- Load every main flow with DevTools open: no CSP violations you didn't expect, framing,
  popups and any camera, location or payment features still work.
- Lighthouse best-practices lists `csp-xss`, `has-hsts`, `clickjacking-mitigation` and
  `origin-isolation`; re-read them in the after-report. Most are informative and don't move
  the score, so read the audit, not the number.
- Can't load the flows (no dev server, no test account): say which flows weren't checked.

## 6. Grep sheet

| Looking for | Search |
|---|---|
| existing header config | `rg -n -i 'content-security-policy\|x-frame-options\|strict-transport\|referrer-policy\|permissions-policy' -g '!node_modules'` |
| helpers | `rg -n "helmet\|autoCsp\|kit\.csp\|nuxt-security\|ngCspNonce\|CSP_NONCE"` |
| inline scripts (need a hash or a nonce) | `rg -n '<script(?![^>]*\bsrc=)' -P -g '*.html'` |
| inline event handlers (blocked by strict CSP) | `rg -n -P '\son(click\|load\|error\|submit)=' -g '*.html'` |
| `eval`-like code (needs `'unsafe-eval'`) | `rg -n "new Function\(\|\beval\(\|setTimeout\(\s*['\"]"` |
| external origins | `rg -o -N 'https?://[a-zA-Z0-9.-]+' src \| sort -u` and the same on the built bundle |
| device features | `rg -n "getUserMedia\|geolocation\|PaymentRequest\|navigator\.usb"` |
| popups that use opener | `rg -n "window\.open\(\|window\.opener"` |

Inside table cells, `\|` is markdown escaping only: type a plain `|` in the real command.
