# web-app-optimizer

A [Claude Code](https://claude.com/claude-code) skill that audits a web app against the
[web.dev](https://web.dev) standards for **performance**, **progressive web apps** and
**accessibility**, fixes what it safely can, finds the app data worth caching, and ships it all
as a pull request with a comment on every change and a results page with charts.

![Results page overview](docs/screenshots/overview.png)

## What it does

1. **Reads the code before asking anything.** It works out the framework and app type (SPA,
   SSR/SSG, server-rendered pages or static site) from the code, and lists every API call the
   frontend makes, following each one to its backend handler when it's in the repo.
2. **Asks a few short questions** (up to three rounds): what to focus on, how far fixes should
   go, which data to cache, offline behaviour, update behaviour, and the branch and PR settings.
3. **Measures a baseline**: Lighthouse scores and Core Web Vitals, plus API requests per
   screen.
4. **Audits and fixes**, one small commit per area, following web.dev rules for Core Web
   Vitals (LCP, INP, CLS), loading, fonts, images, HTTP caching, compression, back/forward
   cache, manifests, service workers, offline support and WCAG 2.2 AA.
5. **Suggests caching for business data.** It flags data that rarely changes but is fetched
   over and over, such as a student roster or a course catalog, and suggests how long to keep
   it, where to cache it, and what should refresh it.
6. **Verifies** with the project's build, type check and tests, re-runs the measurements, and
   checks the service worker offline in a real browser.
7. **Opens a pull request** with a review comment on every change: what changed, the rule
   behind it, the web.dev source, the expected effect, and what to double-check.
8. **Builds a results page** that summarizes the run with charts.

## Install

Clone it into your Claude Code skills folder:

```bash
git clone git@github.com:devpato/web-app-optimizer.git ~/.claude/skills/web-app-optimizer
```

That makes it available in every project on your machine. To share it with a team through one
repository instead, copy the folder into that repo's `.claude/skills/` and commit it.

### Requirements

- Claude Code (terminal, desktop app or IDE extension)
- `git`, and the [GitHub CLI](https://cli.github.com) (`gh`) signed in, so it can open the PR
  and post review comments
- Node.js and Google Chrome, for Lighthouse (`npx lighthouse`) and the browser checks
- Python 3, to build the results page

## Use it

Open Claude Code in the web app's repository and run:

```
/web-app-optimizer
```

You can add a focus after the command, such as `/web-app-optimizer the checkout page`. You can
also just ask in plain words, and Claude picks the skill up on its own:

- "speed up this app"
- "our Lighthouse score is bad, fix it"
- "make this a PWA that works offline"
- "cache the API data that rarely changes"
- "fix the accessibility issues on the signup form"

### The questions it asks

The skill never asks what kind of app it is; it reads that from the code and shows its
evidence so you can correct it. Then:

| Round | Questions |
|---|---|
| 1. The work | Focus areas (performance, caching, PWA and offline, accessibility), scope, fix level, and a URL to measure if it can't find one |
| 2. Caching and offline | Which data to cache (built from what it found in your code), how much should work offline, how new versions reach open tabs, plus brand colour or icons for a PWA |
| 3. Delivery | Branch name and base, draft or ready PR |

Each question explains what it found and suggests an answer. Example data-caching options from
the sample run:

> **Class roster, up to 10 min** (suggested): Fetched 3 times per class page (StudentList,
> StudentCount, AttendanceSheet); only changed by the student edit form and the nightly SIS
> import. Contains student personal data, so it stays in memory only, keyed by tenant, cleared
> after any edit.

Answering the delivery question is your go-ahead to commit, push and open the PR. Skip it and
the skill stops after verifying, leaving the changes for you to review.

## The results page

Every run ends with a one-page report. These screenshots are from the sample run on a small
school portal (a React SPA with an Express API). The data behind them is in
[`docs/example/results.json`](docs/example/results.json), and
[`docs/example/results.html`](docs/example/results.html) opens in any browser.

**Before and after, measured.** API requests per screen, Lighthouse scores, and each Core Web
Vital placed on web.dev's Good, Needs improvement and Poor bands. Hover or tab to a point for
its value; every chart also has a table view.

![Charts](docs/screenshots/charts.png)

**What was cached, and why.** Every piece of API data the app reads, how often it really
changes according to the code, and what the run did with it: cached, suggested, or never cached.

![What was cached](docs/screenshots/caching.png)

**What changed**, grouped by area, with files and commits.

![What changed](docs/screenshots/changes.png)

**What still needs a person**, how each change was verified, problems found but left alone,
and what wasn't applied.

![Checklists](docs/screenshots/checklists.png)

It follows your light or dark setting and works on phones.

<p>
  <img src="docs/screenshots/charts-dark.png" alt="Charts in dark mode" width="64%">
  &nbsp;
  <img src="docs/screenshots/phone.png" alt="Results page on a phone" width="22%">
</p>

## How it decides what to cache

The skill judges how often data changes from evidence in the code, not just its name:

| Evidence in the code | Treated as | Suggested freshness |
|---|---|---|
| Lookup lists nothing writes (countries, time zones) | Static reference | 1 to 7 days |
| Written by one admin screen or a nightly import (students, courses, products) | Slow-changing | 10 min to 24 h, refreshed after edits |
| Search results, dashboards | Moderate | 30 s to 5 min |
| Money, stock, availability, live status, polling | Volatile | Never cached |

Every cache it adds ships with the rule that refreshes it. Personal data stays in the browser's
memory and is never put in shared or long-lived caches. Logins, form submissions, payments,
and GET requests with side effects are never cached. Data you don't tick stays a suggestion in
the PR.

## Guardrails

- Never commits to your default branch, and follows your repo's branch, PR template and
  ticket rules (`AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`) over its own defaults.
- Never guesses content that needs a person, such as alt text, colours, labels or page titles.
  It leaves a `TODO(web-app-optimizer)` note and lists it in the PR instead.
- Undoes a change that makes a measured score worse. Features you explicitly chose, such as a
  PWA, stay, with the cost measured and flagged at the top of the PR.
- Every number in the PR and on the results page comes from that run's own measurements.

## Repository layout

```
SKILL.md                      The workflow Claude follows
references/intake.md          The questions, word for word, and how answers are suggested
references/performance.md     Core Web Vitals, loading, fonts, images, HTTP caching, bfcache
references/pwa.md             Manifest, install, service worker, caching strategies, offline, updates
references/accessibility.md   WCAG 2.2 AA checks with what to search for and how to fix
references/data-caching.md    Finding cacheable app data, freshness, cache layers, invalidation
references/pr-format.md       PR description and review comment formats
references/results-page.md    Results page data format and how to build it
assets/results-template.html  The results page design
scripts/build_results.py      Builds the results page from a results JSON file
docs/                         Screenshots and the sample run's results
```

## Standards

The rules come from web.dev, with links to each source in the reference files:

- [Performance](https://web.dev/performance)
- [Progressive web apps](https://web.dev/explore/progressive-web-apps)
- [Accessibility](https://web.dev/accessibility)

Cache freshness times, client-side request patterns (N+1 requests, waterfalls) and SPA
navigation checks are the skill's own heuristics. They're labelled that way wherever they
appear in a PR.

## Limitations

- Lighthouse numbers are lab measurements on a simulated mobile connection. They can move for
  reasons real users won't notice, so the skill also reports real request counts and explains
  any change it attributes to a lab artifact.
- Server-side caching (Redis and similar) and hosting configuration are suggested, not applied,
  unless that code lives in the repo.
- Automated accessibility checks can't prove a page is accessible. The PR always lists the
  manual checks (keyboard, screen reader, zoom) still worth doing.

## License

[MIT](LICENSE)
