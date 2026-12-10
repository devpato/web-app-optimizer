# Intake questions

Ask these with the AskUserQuestion tool. Use the wording below; replace `<...>` with what
detection found. Put the recommended option first and add " (Recommended)" to its label. Drop
a question when the repo or the user's request already answers it, and say what you inferred.
"Other" (free text) is added automatically, so never add it yourself.

The app type is never a question: step 1 detects it from the code. State it, with its
evidence, at the start of the first question so the user can correct it in "Other".

## Recommendation rules (from step 1 detection)

| Question | Recommend |
|---|---|
| Focus | Multi-select: don't mark a single one Recommended; say "pick all that apply". |
| Scope | Whole app if it has 10 pages/routes or fewer; else "Specific pages or routes". |
| Fix level | Safe + reviewed. |
| Data caching | Multi-select: mark the candidate that saves the most requests Recommended. |
| Offline | SPA: app shell. MPA/static: offline page only. |
| SW updates | Prompt to reload. |
| Security headers | Safe headers + report-only CSP when the live HTML lacks framing protection or CSP; skip the question when they're all present, and say so. |

## Round 1: the work

**Focus** (multiSelect): "I detected `<app type + evidence, e.g. "an SPA: Vite + React, createRoot in src/main.tsx, react-router">`. Which areas should I audit and fix? Pick all that apply."
- Performance / Core Web Vitals: "LCP, INP, CLS: hero image, render-blocking scripts, fonts, layout shifts, long tasks, compression, back/forward cache."
- Caching: "HTTP cache headers for files and pages, plus caching the app's own data where it rarely changes (I found `<N>` candidates, e.g. `<top entity>`)."
- PWA and offline: "Manifest, install prompt, service worker, offline support."
- Accessibility: "WCAG 2.2 AA: labels, alt text, keyboard focus, contrast, motion, zoom, tap targets."

**Scope**: "Which part of the app should I cover?"
- Whole app: "Every page and asset. `<N pages/routes found>`."
- Specific pages or routes: "Name them in Other."
- Only files changed on this branch: "Useful before merging a feature branch."

**Fix level**: "How far should the fixes go? Anything that needs a person, like alt text, colours or wording, is never guessed."
- Safe + reviewed: "Includes markup and style changes, each flagged in the PR for a visual check."
- Safe fixes only: "Mechanical changes only. Nothing looks or behaves differently."
- Everything, with TODOs: "All of the above, plus TODO(web-app-optimizer) notes where a person needs to decide."

**Conditional 4th question** (only if it applies):
- URL to measure, when none was found in `.claude/launch.json`, `package.json` scripts or the README:
  "Is there a URL I can measure before and after (Lighthouse scores, and API requests per page)?"
  Options: "Start the dev server (`<script>`)" / "Skip measurement".
- Otherwise browser support floor, when a planned fix depends on a newer API without a fallback.

## Round 2: caching and offline

Ask Data caching if Caching or PWA is a focus area and the inventory found candidates;
Offline, SW updates and the PWA conditionals only if PWA was picked.

**Data caching** (multiSelect): "These look like data that rarely changes but gets fetched over and over. Which should I cache? The rest go into the PR as suggestions. API data I don't list here stays network-first, and logins, form submissions, payments and anything live are never cached."
Build up to 4 options from the top of the inventory, one per entity. Label: entity and the
**worst-case** staleness across all layers (a 30 min client cache on top of a 30 min HTTP
`max-age` is "up to 1 h"); split it between layers in the description if you use more than one. Description: the evidence and the invalidation, in one or two sentences.
For example:
- "Student roster, 10 min": "Fetched on every class tab by 3 components; only changed by the edit form and the nightly import. Kept private in the browser, refreshed after any edit."
- "Course catalog, 24 h": "Loaded on every page; changed only from the admin screen. Revalidated with ETag, refreshed after admin edits."
- "Countries and time zones, 7 days": "Static lookup lists fetched on every form."
- "Dashboard totals, 1 min": "Recomputed on each visit; showing a minute-old number is usually fine."
Ticking an option is the user's decision to cache it, including personal data. Flag personal data in its description ("contains student personal data, so it stays in memory and is cleared on logout").

**Offline**: "How much should the app do with no connection?"
- Cache the app shell: "The SPA's HTML, JS and CSS are saved at install, so the app opens offline and shows the data it already loaded."
- Offline page only: "A simple branded 'You're offline' page instead of the browser's error page."
- No service worker: "Only the manifest, so the app can be installed. No offline support."

**PWA conditionals** (fill the free slot, first that applies):
- Brand colour, when no `theme-color` meta or colour token was found:
  "No theme colour was found anywhere in the app. What colour should the manifest and the browser's title bar use?"
  Options: "Leave a TODO" / "Use `<most-used brand-looking colour in the CSS>`" (drop the second
  option if the app has no CSS colours; "Other" still takes a hex value).
- Icon source, when no square image ≥ 512px exists:
  "I couldn't find a square image of at least 512x512 for the app icon. Where should it come from?"
  Options: "I'll add one (leave a TODO)" / "Use `<best candidate found>`".

**SW updates**: "When you deploy a new version, how should open tabs pick it up?"
- Prompt to reload: "Shows an 'Update available' banner. The new version takes over when the user clicks it. This is what web.dev recommends."
- Update on next visit: "No prompt. The new version starts once every tab of the app is closed."
- Force it immediately: "Takes over open tabs right away. Only safe if the old and new versions work together."

## Round 3: security headers and delivery

Skip anything the repo rules already settle; never invent a Jira or ticket key.

**Security headers** (its own question because Focus already has the maximum 4 options): "The
HTML from `<url or config file>` sends `<none / the list>` of the browser security headers`<, while the API sends them>`. Should I add them? An enforced Content Security Policy is never turned on in this run: it can break the live site, so it ships in report-only mode and switching it on stays a step for you."
- Safe headers + report-only CSP: "nosniff, referrer, framing protection, HSTS (without subdomains), and permissions and opener policies after checking what the code uses, plus a CSP that only reports violations."
- Safe headers only: "The same, without a CSP."
- Skip: "No header changes. What Lighthouse flags goes into the PR as suggestions."

**Branch**: "What should the branch be called, and from which base?` <naming rule found, if any>`"
- `<rule-conforming name, or perf/web-app-optimizer-<scope>>` from `<default branch>`: "The repo's default branch."
- Same name from `<current branch>` (only when it differs from the default): "Stack on the branch you're on."
- (Other for a custom name, ticket key or base.)

**PR**: "Open the PR as a draft or ready for review?"
- Draft: "Reviewers aren't notified until you mark it ready."
- Ready for review

Answering this round is the go-ahead to commit, push and open the PR at the end of the run.
