# Results page

Every run ends with a results page: a one-page summary of what changed, what was cached, the
before/after measurements as charts, and what still needs a person. It is built from one JSON
file by `scripts/build_results.py` into the template `assets/results-template.html`, so the look
stays the same across runs and you only write data.

## Build it

1. Write `results.json` (schema below) in the scratchpad, never in the user's repo. Fill it
   from the change log (step 5), the measurements (steps 3 and 6), the findings list and the
   data inventory. Every number must be one you measured or counted in this run; leave a
   section out rather than estimate it.
2. Build:
   ```bash
   python3 <skill>/scripts/build_results.py results.json results.html               # for the Artifact tool
   python3 <skill>/scripts/build_results.py results.json results-standalone.html --standalone  # opens from disk
   ```
3. Publish `results.html` with the Artifact tool when it's available (it's private to the user
   until they share it; say so). Otherwise hand over `results-standalone.html`.
4. Put the link in the PR body (a "Results page" line under Summary) and in the step 9 report.

Optional check: render the standalone file in headless Chrome (desktop light, 400px dark) and
look once for overlap or overflow before publishing.

## Schema

All fields are optional unless marked; sections without data are skipped. Strings may use
`backticks` for inline code; everything else is escaped.

```jsonc
{
  "meta": {
    "app": "School Portal",                 // required: page heading and title
    "branch": "perf/…", "base": "main",
    "pr": "#123" , "prUrl": "https://github.com/…/pull/123",
    "commits": 5, "files": 16, "date": "December 1, 2026",
    "appType": "SPA", "appTypeEvidence": "Vite + React, `createRoot` in …",
    "focus": ["Performance", "Caching"], "scope": "Whole app", "fixLevel": "Safe + reviewed",
    "generated": "free text for the footer"
  },
  "headline": "Two or three plain sentences: the outcome in the user's terms.",
  "alerts": [ { "level": "warning|critical|info", "title": "…", "body": "…" } ],   // regressions first
  "tiles": [ { "label": "…", "before": 3, "after": 1, "unit": "s", "digits": 2,
               "direction": "lower|higher", "note": "…" } ],                     // 3 or 4 tiles
  "requests": { "subtitle": "…", "beforeLabel": "main", "afterLabel": "This branch",
                "rows": [ { "label": "Class page, first visit", "before": 13, "after": 11, "note": "…" } ],
                "footnote": "…" },
  "lighthouse": { "subtitle": "Lighthouse 13.6.0, mobile, /path, 2 runs",
                  "scores": [ { "name": "Performance", "before": 99, "after": 97 } ],
                  "vitals": [ { "name": "LCP", "unit": "s", "before": 2.25, "after": 2.56, "good": 2.5, "poor": 4.0 } ],
                  "footnote": "…" },
  "notMeasured": "Shown instead of the charts when nothing was measured, with the reason.",
  "dataCaching": [ { "data": "Class roster", "endpoint": "GET /api/…",
                     "decision": "applied|suggestion|never|na", "freshness": "Up to 10 min",
                     "evidence": "…", "layer": "…", "invalidation": "…" } ],
  "securityHeaders": { "subtitle": "`curl -sI` on /, main-*.js and /api/…, before and after",
                      "rows": [ { "header": "X-Frame-Options / frame-ancestors",
                                  "before": "missing|weak|report-only|ok", "after": "missing|weak|report-only|ok",
                                  "value": "DENY / 'none'", "note": "…" } ],
                      "footnote": "…" },
  "changes": [ { "area": "Caching", "items": [ { "title": "…", "detail": "…", "files": ["…"], "commit": "51936e5" } ] } ],
  "human": [ { "text": "…", "file": "path" } ],
  "verification": [ { "text": "…", "status": "pass|fail|manual|skip", "detail": "…" } ],
  "found": [ "…" ],
  "notApplied": [ { "text": "…", "reason": "…" } ]
}
```

Vitals thresholds (web.dev, p75): LCP good 2.5 s / poor 4.0 s, INP 200 / 500 ms, CLS 0.1 / 0.25,
FCP 1.8 / 3.0 s, TTFB 0.8 / 1.8 s. TBT is Lighthouse's lab proxy for INP (200 / 600 ms).

## Writing it

- The headline and alerts are read first. Lead with what changed for users, and put any
  regression in an alert, not only in a chart.
- Tiles: the 3 or 4 numbers that matter most, each with a measured before and after.
- `securityHeaders` rows come from the before and after `curl -sI` checks, one row per
  header (security-headers.md section 2), including ones left as they were. A CSP shipped
  Report-Only has `after: "report-only"`, never `ok`.
- Decisions in `dataCaching` mirror the findings list: `applied` (cached in this run),
  `suggestion` (not ticked or out of scope), `never` (must not be cached), `na` (no change needed).
- Keep it consistent with the PR body; the page is the visual version of the same facts.
