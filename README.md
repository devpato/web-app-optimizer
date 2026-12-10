# web-app-optimizer

A [Claude Code](https://claude.com/claude-code) skill that makes a web app faster, installable,
more accessible and better protected by browser security headers, following [web.dev](https://web.dev). It fixes what it safely can, finds
API data worth caching, and opens a pull request with a comment on every change, plus a results
page with charts.

![Results page overview](docs/screenshots/overview.png)

## Install

```bash
git clone git@github.com:devpato/web-app-optimizer.git ~/.claude/skills/web-app-optimizer
```

You'll also need the [GitHub CLI](https://cli.github.com) signed in (for the PR), Node.js and
Chrome (for Lighthouse), and Python 3 (for the results page).

## Use

In your app's repository, run:

```
/web-app-optimizer
```

Or just ask: "speed up this app", "make this a PWA", "cache the API data that rarely changes".

It works out the app type from the code, then asks up to three short rounds of questions:

1. **The work:** focus areas, scope, and how far fixes should go.
2. **Caching and offline:** which data to cache (picked from what it found in your code),
   offline support, and how updates reach users.
3. **The PR:** branch name, and draft or ready.

Answering round 3 is your go-ahead to push and open the PR.

## What it does

1. **Reads the code:** framework, app type, and every API call the frontend makes.
2. **Measures:** Lighthouse scores, Core Web Vitals, and API requests per screen.
3. **Fixes**, one commit per area: performance, caching, PWA and offline, accessibility
   (WCAG 2.2 AA), and security headers (a Content Security Policy is only ever added in
   report-only mode; turning it on stays your call).
4. **Verifies:** build, tests, measurements again, and an offline check in a real browser.
5. **Opens a PR** with a comment on each change, and builds the results page.

## vs Lighthouse

Lighthouse tells you what's wrong with a page. This skill runs Lighthouse, then fixes the
code.

| | Lighthouse | web-app-optimizer |
|---|---|---|
| Looks at | One page in a lab browser | Your source code, plus Lighthouse |
| Output | A score and audit list | Fix commits, a PR with a comment per change, a results page |
| App data caching | Can't see it | Suggests what to cache and for how long |
| Repeated API calls | Sees the requests | Finds the cause in the code and fixes it |
| PWA | No longer audited | Builds it and checks offline |

Lighthouse is free, fast and repeatable, so keep it in CI to catch regressions. Use this skill
when you want the problems fixed.

## Data caching

It looks for data that rarely changes but is fetched over and over, and judges how often it
really changes from the code:

| What the code shows | Suggested freshness |
|---|---|
| Nothing writes it (countries, time zones) | 1 to 7 days |
| One admin screen or a nightly import writes it (students, courses) | 10 min to 24 h |
| Search results, dashboards | 30 s to 5 min |
| Money, stock, live status | Never cached |

Every cache comes with the rule that refreshes it. Personal data stays in memory only, and
logins, payments and form submissions are never cached.

## Results page

Each run ends with a one-page report. From the sample run
([data](docs/example/results.json), [page](docs/example/results.html)):

**Before and after**: requests per screen, Lighthouse scores, and Core Web Vitals against
web.dev's thresholds.

![Charts](docs/screenshots/charts.png)

**What was cached**, and why.

![What was cached](docs/screenshots/caching.png)

**What changed**, by area.

![What changed](docs/screenshots/changes.png)

**What's left**: items for a person, how it was verified, and what wasn't applied.

![Checklists](docs/screenshots/checklists.png)

## Guardrails

- Never commits to your default branch, and follows your repo's own rules for branches and PRs.
- Never guesses alt text, colours, labels or titles. It leaves a `TODO` and lists it in the PR.
- Undoes any change that makes a measured score worse, unless it's a feature you asked for;
  then it keeps it and flags the cost.
- Every number it reports comes from that run's own measurements.

Lighthouse is a lab test, so the skill also reports real request counts. Server caching and
hosting settings are suggested, not applied, unless that code is in the repo.

## What's inside

```
SKILL.md                 The workflow
references/              Rules per area, the questions, and PR and results formats
assets/                  The results page design
scripts/                 Builds the results page
docs/                    Screenshots and the sample run
```

## License

[MIT](LICENSE)
