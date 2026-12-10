---
name: web-app-optimizer
description: >-
  Audit and fix a web app's performance (Core Web Vitals), PWA setup (manifest, service worker,
  caching, offline, install), accessibility (WCAG 2.2 AA) and security headers (CSP in
  report-only mode, framing, HSTS) against web.dev standards, suggest
  caching for the app's own data that rarely changes (e.g. a student roster), then open a PR
  with a review comment on every changed hunk and a results page with charts. Detects the app type from the code, then asks a
  short questionnaire (focus, scope, fix level, which data to cache, offline, update flow, PR
  settings). Use whenever the user asks to optimize, speed up, audit or "make fast" a web app,
  improve Lighthouse or PageSpeed scores, fix Core Web Vitals, build a PWA or offline support,
  choose caching strategies, cache API data or cut repeated requests, or fix frontend
  accessibility or missing security headers (CSP, clickjacking, HSTS), even without saying
  "web.dev" or "PWA". Also for `/web-app-optimizer`. Not for backend-only work like slow SQL or
  N+1 queries, and not a code security review (XSS, auth, access control).
---

# Web App Optimizer

Turn a web app's frontend into one that meets web.dev's performance, PWA, accessibility and
security-header guidance, ship the changes as a reviewable PR, and annotate the PR so a reviewer understands
every change without re-deriving it.

The reference files hold the actual rules, each with a "what to grep for" hint and code
fixes. Read the ones that match the focus areas the user picks:

| Focus area | Reference | Source |
|---|---|---|
| Performance (CWV, loading, fonts, images, JS, HTTP caching, compression, bfcache) | [references/performance.md](references/performance.md) | web.dev/performance |
| PWA (manifest, install, service worker, caching strategies, offline, updates) | [references/pwa.md](references/pwa.md) | web.dev/explore/progressive-web-apps |
| Accessibility (semantics, names, forms, focus, contrast, motion) | [references/accessibility.md](references/accessibility.md) | web.dev/accessibility |
| Security headers, chosen in intake round 3 (CSP in report-only mode, framing, HSTS, referrer, permissions, COOP) | [references/security-headers.md](references/security-headers.md) | web.dev/articles/security-headers |
| Caching focus: HTTP headers (performance.md section 9) plus business-data caching (which API data to cache, layer, TTL, invalidation) | [references/data-caching.md](references/data-caching.md) | web.dev caching + skill heuristics |

PR body and comment formats live in [references/pr-format.md](references/pr-format.md). The
results page (step 9) is built from [references/results-page.md](references/results-page.md).

## Workflow

1. Detect the stack and app type, inventory the data (no questions yet)
2. Intake questionnaire
3. Baseline measurement (when a URL is available)
4. Audit: build the findings list
5. Fix, in small commits per area
6. Verify: build, tests, re-measure
7. Branch, push, open the PR
8. Comment on every modified hunk
9. Build the results page and report back

### 1. Detect the stack, the app type and the data

Look before asking, so the questions come with sensible recommended defaults and nothing the
repo already answers gets asked. Read, at minimum:

- `package.json` (framework, bundler, scripts: `build`, `dev`, `test`, `lint`), lockfile type.
- Framework config: `next.config.*`, `nuxt.config.*`, `vite.config.*`, `angular.json`,
  `webpack.config.*`, `svelte.config.*`, `astro.config.*`, `gatsby-config.*`.
- Server/CDN headers config: `nginx.conf`, `.htaccess`, `_headers`, `vercel.json`,
  `netlify.toml`, `firebase.json`, `Caddyfile` / `*.caddyfile` / `caddy.json` (also a `caddy`
  image or `caddy.*` labels in `docker-compose.*`), server middleware. If none is in the repo
  but a URL is, read the live response's `server` header (`curl -sI <url>`): the server is
  then known even though its config lives elsewhere, and server fixes become **human** items
  with the snippet for that server in the PR body.
- Existing PWA pieces: `*.webmanifest` / `manifest.json`, `sw.js` / `service-worker.*`,
  `workbox-*` deps, `vite-plugin-pwa`, `@angular/service-worker`, `next-pwa`, and every
  `serviceWorker.register(` call, including workers that only do push or messaging
  (`push-sw.js`, `firebase-messaging-sw.js`, `OneSignalSDKWorker.js`). An app that already
  has a worker follows [references/pwa.md](references/pwa.md) section 1a.
- Repo conventions: `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `.github/pull_request_template.md`,
  branch naming rules, the default branch (`git symbolic-ref refs/remotes/origin/HEAD`).
  Repo rules beat this skill's defaults (branch names, PR template, required tickets, lint commands).

In a monorepo or a repo with several frontends, list the candidate app roots; the first intake
question then asks which one.

**Work out the app type yourself; never ask it.** The code answers it:

| Signals | App type |
|---|---|
| `next`, `nuxt`, `@remix-run/*`, `@sveltejs/kit`, `astro`, `gatsby` deps or configs | SSR/SSG framework (check `output: 'export'`, `ssr: false`, `prerender` to see which pages are static) |
| `react-dom` `createRoot`, Vue `createApp`, Angular `bootstrapApplication`/`platformBrowserDynamic`, Svelte `mount`, a client router, one `index.html` with an empty root `<div id="root|app">` | SPA |
| `.php`, `.phtml`, `.twig`, `.blade.php`, `.erb`, Django/Jinja templates, `.cshtml`, `.jsp` rendering full pages with server routes | Server-rendered multi-page |
| Hand-written `.html` files, no client router, no server templates; or a static generator (Hugo, Jekyll, Eleventy) | Static / content site |

Mixed apps are common (a PHP app with an Angular section, Next with static marketing pages):
record the type per area and treat each with its own rules. Conflicting hints (an nginx
`try_files ... /index.html` fallback on a plain HTML site) don't change the call when the code is
clear; mention them. Write the result with its evidence in one line ("SPA: Vite + React,
`createRoot` in `src/main.tsx`, react-router") and put that line in the first intake question's
text and in the PR body, so a wrong call is visible and the user can correct it in "Other".

**Inventory the app's data.** Following
[references/data-caching.md](references/data-caching.md) sections 1 to 3, list every data
read the frontend makes (and the backend handler, if it's in the repo), the entity it returns,
how often it's fetched, what caching exists, and how often that data really changes, judged
from the entity and the evidence in the code. Rank candidates by the requests they'd save. The
top ones become the data-caching intake question; the rest go into the PR as suggestions.

### 2. Intake questionnaire

Use the AskUserQuestion tool (max 4 questions per call, so two rounds). Put the option your
detection supports first and mark it "(Recommended)". Skip any question the repo or the user's
request already answered, and say what you inferred instead. Every question gets the free-text
"Other" automatically, so keep options to the 2-4 most likely.

Ask the questions exactly as written in [references/intake.md](references/intake.md): full
question sentences, headers, options with descriptions, and the rules for which option to
recommend from detection. Three rounds at most:

- **Round 1, the work:** focus areas (the question text states the detected app type),
  scope, fix level, and the URL to measure if none was found.
- **Round 2, caching and offline** (only the questions that apply to the focus areas picked):
  which business data to cache (multi-select, built from the data inventory), offline level,
  service worker update flow, and brand colour or icon source only if PWA was picked.
- **Round 3, security headers and delivery:** whether to add security headers (asked on every
  run, since the 4-option Focus question has no room for it; skipped when the live headers are
  already good), branch name or ticket key, base branch, draft or ready. Skip
  anything the repo rules or the user already settled. If nothing is left to ask, state the
  defaults you will use instead.

Bake detection into the question text ("I see a single index.html served by nginx...") so the
user can see why an option is recommended.

Answering the delivery question is the user's go-ahead to commit, push and open the PR at the
end. If they decline or skip it, stop after step 6 and hand over the diff.

### 3. Baseline measurement

If there is a URL (dev server, preview, staging), capture a baseline before changing anything,
so the PR can show before/after rather than claims:

```bash
npx --yes lighthouse <url> --only-categories=performance,accessibility,best-practices \
  --output=json --output-path=<scratch>/lighthouse-before.json --chrome-flags="--headless=new" --quiet
```

Record LCP, CLS, TBT (lab proxy for INP), FCP, TTFB, the accessibility and best-practices
scores, the failing audit IDs, and the **LCP element** Lighthouse reports (it is often not the
image that looks like the hero; prioritise the measured element). macOS has no `timeout`
command, so don't wrap the call in one. If the `chrome-devtools` MCP or a browser preview is available, a performance trace
and a manifest/service-worker check in the Application panel are good complements. No URL: say
so in the PR and rely on the static audit.

For data caching, Lighthouse barely sees the win. Measure **requests per view** instead: on the
dev server, load each changed screen on the base branch and on your branch (DevTools Network or
`performance.getEntriesByType('resource')` filtered to `/api`), including a revisit, and report
the counts. A stubbed or empty backend still gives valid request counts. If the project has no
runnable dev setup, a short script that serves the built app plus canned API responses and
drives headless Chrome works too. If that script also starts Lighthouse, spawn it
asynchronously: a synchronous child process blocks the script's own HTTP server and Lighthouse
hangs. Measure the base branch from a `git worktree` (symlink `node_modules`), never by
stashing: `git stash -u` also stashes untracked `node_modules`. Lab numbers vary run to run; run twice and take the
median when the difference matters.

### 4. Audit

For each selected focus area, open its reference file and walk its grep sheet against the
scoped files. Data-caching findings come from the step 1 inventory: the ones the user ticked are
**apply**, the rest are **suggestion** with the full row from data-caching.md section 8. Produce a findings list before editing anything, each item with:
`id`, area, file and location, rule (with the web.dev source URL from the reference, or "skill heuristic" for rules like
client-side N+1 or cache TTLs that web.dev doesn't cover), evidence,
planned fix, a class (**safe**, **reviewed** or **human**) and a **decision** (apply, TODO, or
not applied with the reason). List every finding, including the ones the chosen fix level
excludes, so the PR can account for all of them. Broken assets you trip over (empty font files,
mislabelled image formats, invisible icons) go in as human findings too.

Then set decisions from the chosen fix level. With "Everything, with TODOs", a human item whose
answer is plain from context (page language from the copy, label text that the placeholder
already states, manifest `name` from `<title>` or `package.json`) is applied as **reviewed**
and called out in its review comment instead of left as a TODO. Rank by expected impact: LCP-blocking issues
(lazy/undiscoverable hero image, render-blocking head scripts, huge CSS) and CLS sources first,
then INP, then the rest. Show the user the ranked list as a short table and proceed; don't stop
for approval unless something surprising turned up (a fix that touches build config, server
config, or more than ~30 files), in which case ask once.

Things to keep in mind while auditing:

- Grep hits are candidates, not verdicts. A `loading="lazy"` is only wrong on the above-the-fold
  image; a missing `alt` may be intentionally empty. Open the file and confirm.
- Framework components hide raw tags (`next/image`, `NuxtImg`, `NgOptimizedImage`, `<Image>`).
  Fix through the component's props (`priority`, `width`/`height`, `sizes`) rather than
  replacing it with a raw `<img>`.
- Generated or vendored code (`dist/`, `build/`, minified bundles, `node_modules`, git
  submodules) is out of scope; fix the source that generates it.

### 5. Fix

Apply fixes area by area, one commit per area (or per logical group), with messages like
`perf: preload and prioritise hero image`, `a11y: label form inputs on checkout`,
`pwa: add service worker with offline fallback`, `perf(data): cache student roster for 10 min`,
`sec: add security headers and report-only CSP`.
Small commits make the PR reviewable and
revertable.

Guidelines:

- Match the codebase's style, formatter and patterns. Run the project's formatter/linter on
  touched files.
- Prefer the platform and the framework's built-in mechanism over new dependencies. Add a
  dependency (for example Workbox or `vite-plugin-pwa`) only when the hand-rolled version would
  be meaningfully worse, and say why in the PR.
- For **human** items, don't guess content. Leave a precise marker where it applies:
  `<!-- TODO(web-app-optimizer): write alt text describing the product photo -->` (or the
  language's comment syntax), and list every marker in the PR body. Never ship
  placeholder alt text like `alt="image"`; an empty `alt=""` is only for images you confirmed
  are decorative.
- Data caching: every cache you add ships with its invalidation in the same commit (data-caching.md
  section 5), and per-user or sensitive data stays in private, in-memory caches unless the user
  explicitly chose otherwise. Ticking a personal-data option at intake is the user's decision on
  that privacy trade-off, so apply it at any fix level, still memory-only. Read data-caching.md
  section 4b before switching hand-rolled fetches to a query library: its defaults change
  behaviour.
- Never remove a control without its replacement in the same change (for example
  `outline: none` stays until a visible `:focus-visible` style exists).
- Keep a running log of each change: file, hunk, finding id, rule, source URL, expected effect,
  and risk. Steps 7 and 8 are written from this log, so record as you go.

### 6. Verify

- Run the build, type check, linter and the test suite the repo uses. Fix what you broke. If a
  failure pre-dates your change, confirm by checking it on the base branch and note it in the
  PR instead of fixing unrelated code. If the checks can't run at all on the base branch (no
  tsconfig, missing types, no lint config), run the closest check that does work (for example
  `vite build`, or `tsc --noEmit` with types installed `--no-save`), leave the repo's setup
  alone, and say exactly what was and wasn't verified.
- If a URL exists, re-run Lighthouse with the same command to `lighthouse-after.json` and
  compute deltas.
- For PWA work, confirm in a real browser: manifest parses, service worker reaches
  "activated", offline reload shows the fallback page, no console errors. Embedded preview
  panes often can't register service workers; if so, use the `chrome-devtools` MCP, Playwright,
  or the `puppeteer-core` that `npx lighthouse` already downloaded, driving headless Chrome.
  Lighthouse 12+ no longer has a PWA category, so it can't do this check for you.
- For security headers, `curl -sI` the HTML, a static asset and an API response before and
  after, and load the main flows with DevTools open to read any CSP violations
  (security-headers.md section 5). Never switch CSP from Report-Only to enforced in this run.
- Fixes can create new failures (turning a div into a link can fail `target-size`); re-read
  the after-report's failing audits, not just the scores.
- If a change regresses a metric or breaks a test you can't fix, revert that change and move
  the finding to "not applied" in the PR body with the reason. Exception: a feature the user
  explicitly chose at intake (for example a PWA) stays. Measure each commit to attribute the cost,
  try one mitigation, and flag the regression at the top of the PR with the commit to drop if
  they'd rather not pay it.
- Data and caching fixes can change which element Lighthouse picks as LCP (content that used to
  arrive last now renders first). Check the LCP element before and after, and reserve space for
  late content so the faster data doesn't create a layout shift.

### 7. Branch, push, open the PR

- Never commit to the default branch. Create the branch from the agreed base using the name
  from intake; follow repo naming rules over the default.
- Commit with the repo's conventions (and any attribution lines the environment requires).
- Push and open the PR with `gh pr create` (draft if chosen), body from
  [references/pr-format.md](references/pr-format.md). If the repo has a PR template, fill the
  template and put the skill's sections inside it rather than replacing it.

### 8. Comment on every change

After the PR exists, post one review (event `COMMENT`) whose inline comments explain each
logical change (git may merge several changes in a small file into one hunk; comment on each
change at its own lines): what changed, the rule it satisfies, the web.dev source, the expected effect, and any
risk or follow-up. One comment per logical hunk; binary files (icons, images) can't take inline comments, so
describe them in the review body. Group trivially repeated fixes (twenty
`width`/`height` additions) into one comment on the first occurrence that names the others.
The exact JSON shape and `gh api` call are in [references/pr-format.md](references/pr-format.md).

Line numbers must refer to the **new** file side of the PR diff (`side: "RIGHT"`); compute them
from `gh pr diff <n>` or `git diff <base>...HEAD`, not from memory, or the API rejects the
review. If the review post fails, fall back to a single PR comment with the same content as a
table, and say so.

### 9. Results page and report

Build the results page following [references/results-page.md](references/results-page.md):
write `results.json` from this run's change log, measurements, findings and data inventory,
run `scripts/build_results.py`, publish the page (Artifact tool when available, otherwise the
standalone HTML file), and add its link to the PR body. Every number on it must come from this
run's measurements.

Then give the user the results page link and: the PR link, the before/after metrics (or "not measured" and why), counts of
applied / not applied / human-TODO items, the detected app type, the data-caching suggestions
not yet applied, and anything that needs their decision (palette,
copy, a risky change left out).

## Defaults the skill applies unless the user overrides them

These come straight from web.dev and are the reason the questionnaire only asks about the
genuinely variable choices:

- CWV "good" thresholds at p75: LCP ≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1 (also FCP ≤ 1.8 s,
  TTFB ≤ 0.8 s as a guide).
- Hashed static assets: `Cache-Control: public, max-age=31536000, immutable`; in the service
  worker, cache-first. Unhashed static assets: `no-cache` + `ETag` over HTTP and
  stale-while-revalidate in the service worker, never cache-first (it would pin old CSS/JS).
- HTML: `Cache-Control: no-cache` (revalidate); in the service worker, network-first with an
  offline fallback. `no-store` only on genuinely sensitive pages (it blocks bfcache).
- Service worker file: stable URL at the app root, served `no-cache`, registered after `load`,
  versioned cache names cleaned up in `activate`, only 200 responses cached, no unconditional
  `skipWaiting()` once the worker caches anything (an existing push-only worker's is fine; see
  pwa.md section 1a). One worker per scope: merge into an existing worker, never add a second.
- Accessibility target: WCAG 2.2 AA, the current version (web.dev says to follow the latest),
  unless the repo or user names another.
  A Lighthouse score of 100 doesn't prove accessibility; say so in the PR.
