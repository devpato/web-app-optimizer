# PR body and review comments

## PR title

Follow repo conventions first. Default: `perf(web): <short scope>` or
`web: performance, PWA and a11y fixes for <scope>`.

## PR body

If the repo has `.github/pull_request_template.md` (or a `PULL_REQUEST_TEMPLATE/` folder), fill
it in and place the sections below inside its description/changes area. Otherwise use:

```markdown
## Summary
<2-3 sentences: what was audited (focus areas, scope), against which standard (web.dev), and
the headline result.>

Results page: <link to the published results page, or "attached as results.html">

## Intake choices
| Question | Answer |
|---|---|
| App type (detected) | ... (evidence) |
| Focus areas | ... |
| Scope | ... |
| Fix level | ... |
| Data cached | ... |
| Offline level | ... |
| SW update flow | ... |
| Security headers | ... |

## Results
| Metric | Before | After |
|---|---|---|
| LCP | ... | ... |
| CLS | ... | ... |
| TBT (lab proxy for INP) | ... | ... |
| FCP | ... | ... |
| Accessibility score | ... | ... |
| Best practices score | ... | ... |
Measured with Lighthouse <version>, <device profile>, <url>, median of N runs.

For data caching, add requests per view (base branch vs this branch):
| Screen | Before | After (first visit) | After (revisit) |
|---|---|---|---|
| ... | ... | ... | ... |

Drop rows and sections for areas outside the chosen focus (no Offline or SW rows without PWA).
(Or: "Not measured: no running URL was available; changes are based on a static audit.")

## Changes
### Performance
- <change> (`path`) - <rule>, [web.dev](<source url>)
### PWA
- ...
### Accessibility
- ...
### HTTP caching and compression
- ...
### Security headers
| Header | Before | After | Note |
|---|---|---|---|
| `X-Frame-Options` / `frame-ancestors` | missing | `DENY` / `'none'` | nothing frames the site |
| `Content-Security-Policy-Report-Only` | missing | (policy) | enforcement is a step under Needs a human |
Measured with `curl -sI` on the HTML, a static asset and an API response.
### Data caching
| Data | Endpoint | Today | Volatility (evidence) | Suggestion | Layer | Invalidation | Decision |
|---|---|---|---|---|---|---|---|
| ... |
TTLs are heuristics from the data's observed write paths, not web.dev rules.
### Found while auditing
- <broken or suspicious assets: empty files, wrong formats, invisible icons>

## Needs a human
- [ ] `path` - TODO(web-app-optimizer): <what decision is needed>
- [ ] Color contrast: `#aaa` on `#fff` is 2.3:1 (needs 4.5:1); nearest passing: `#767676`
- [ ] Enforce the CSP: after about a week with no unexpected Report-Only violations on the main
      flows, rename `Content-Security-Policy-Report-Only` to `Content-Security-Policy` (`<file>`)

## Not applied
- <finding> - <reason: out of scope / regressed metric / needs infra access / user chose safe-only>

## Test plan
- [ ] Build, lint and tests pass (<commands run>)
- [ ] <manual checks: keyboard pass, offline reload, install prompt, bfcache test>

Each modified hunk has an inline review comment explaining the change.
```

Append any attribution lines the environment requires at the very end.

## Review comments

Write the comments from the change log kept during step 5. Body format per comment:

```markdown
**<area>: <what changed>**
Why: <rule, one sentence>. Source: <web.dev url>
Effect: <expected metric or user impact>
Risk/review: <what to eyeball, or "none, mechanical">
```

Grouped repeats: put the full comment on the first occurrence and add
`Same fix applied in: path/a.html:12, path/b.html:40`.

### Posting

Build `review.json` in the scratchpad:

```json
{
  "commit_id": "<head sha of the PR>",
  "event": "COMMENT",
  "body": "web-app-optimizer: explanation of each change, one comment per hunk.",
  "comments": [
    {
      "path": "src/index.html",
      "line": 14,
      "side": "RIGHT",
      "body": "**Performance: hero image loads eagerly with high priority**\nWhy: ..."
    },
    {
      "path": "src/styles/main.css",
      "start_line": 40,
      "start_side": "RIGHT",
      "line": 52,
      "side": "RIGHT",
      "body": "..."
    }
  ]
}
```

```bash
gh api repos/{owner}/{repo}/pulls/<number>/reviews --method POST --input review.json
```

- `commit_id`: `gh pr view <number> --json headRefOid -q .headRefOid`.
- `line` / `start_line` must be lines that appear in the PR diff on the new side (added or
  context lines within a hunk). Derive them from `gh pr diff <number>`; a line outside any hunk
  makes the whole request fail with 422.
- Comments on deleted-only hunks: use `side: "LEFT"` with the old line number.
- New files: any line of the file is valid.
- If a 422 persists, drop the offending comment into the review `body` instead, and keep going.
- Fallback when the review API isn't usable (permissions, GitHub Enterprise quirks): one
  `gh pr comment <number> --body-file comments.md` with a table of file, lines and explanation.
