# Accessibility reference (web.dev)

Sources: https://web.dev/accessibility and the Learn Accessibility modules:
https://web.dev/learn/accessibility/structure, /images, /forms, /focus, /aria-html,
/color-contrast, /motion, /typography, /more-html, /javascript, /test-automated

Target: WCAG 2.2 AA (the current version; web.dev says to follow the latest) unless the repo or
user names another. Automated tools miss many
issues and give false positives; a Lighthouse score of 100 is not proof of accessibility.

Class: **S** safe to auto-apply, **R** apply and flag for visual/behavior review,
**H** human judgment: leave a `TODO(web-app-optimizer)` with specifics, never guess content.

Grep patterns use `rg -P`, are single-line heuristics, and miss multi-line tags, JSX and
templates. Also search by component name and read the file. Inside table cells, `\|` is only
markdown escaping: type a plain `|` in the real command.

## Contents
1. Document basics
2. Structure
3. Images
4. Accessible names
5. Forms
6. Keyboard and focus
7. ARIA
8. Click handlers on non-semantic elements
9. Color and contrast
10. Motion
11. Typography and zoom
12. Iframes
13. Live regions
14. Testing and axe rule mapping

## 1. Document basics (/more-html)

| # | Rule | Before -> After | Grep | Class |
|---|---|---|---|---|
| 1a | `<html>` has a valid `lang` | `<html>` -> `<html lang="en">` | files lacking `<html[^>]*lang=` | S if locale is known from config/i18n setup, else H |
| 1b | Inline foreign-language text has `lang` | `<span lang="et">...</span>` | manual | H |
| 1c | Unique, descriptive `<title>`, specific part first; SPAs update it on route change | `Site \| Page` -> `Page \| Site` | `<title></title>`, identical titles, router without title updates | H (wording); R to add a route-title mechanism |
| 1d | Don't disable zoom (WCAG 1.4.4) | remove `maximum-scale=1`, `user-scalable=no` | `rg -nP 'user-scalable\s*=\s*["\x27]?(no\|0)\|maximum-scale\s*=\s*["\x27]?1(\.0)?\b'` | S |

## 2. Structure (/structure)

- **Landmarks**: `header`, `nav`, `main` (exactly one), `aside`, `footer`. A `section`/`form` is
  a region only with an accessible name. Swap `<div class="header">` -> `<header>` when the
  role is obvious (S); naming regions is H.
- **Headings**: one logical outline, no skipped levels, no styled `div` headings. Changing the
  element while keeping the class is R; choosing levels is H.
  Grep `rg -nP '<h[1-6]\b'` per file; `class="[^"]*\b(title|heading)\b"` on divs.
- **Lists**: real `ul/ol/li` for list-like repeated siblings (R; check CSS).
- **Tables**: data tables use `th` (with `scope`) and ideally `caption`; layout tables get
  `role="presentation"` and no `th`/`caption`. Header-row `td` -> `th` is S when obvious;
  captions H.

## 3. Images (/images)

| # | Rule | Grep | Class |
|---|---|---|---|
| 3a | Informative images have meaningful `alt` (≤ ~150 chars, purpose not appearance) | `rg -nP '<img\b(?![^>]*\balt\s*=)[^>]*>'` | H for text |
| 3b | Decorative images get `alt=""` | dividers, spacers, backgrounds | S only when clearly decorative; "when in doubt, describe" |
| 3c | Functional images (in links/buttons) describe the action/destination | `rg -nP '<a\b[^>]*>\s*<img\b'` | H |
| 3d | Informative inline SVG: `role="img"` + `<title>`; decorative SVG inside labelled controls: `aria-hidden="true"` | `rg -nP '<svg\b(?![^>]*\b(role\|aria-hidden)\s*=)'` | S for aria-hidden on icons next to visible text; H for titles |
| 3e | No "image of"/"photo of", no keyword stuffing | `rg -niP 'alt\s*=\s*["\x27](image\|photo\|picture\|graphic)\s+of'` | H |
| 3f | Complex images (charts, maps) get short alt + long description (`figure`/`figcaption` or `aria-describedby`) | | H |

When alt text is H, write the TODO next to the image with what it shows if you can tell from
the filename/context, e.g. `TODO(web-app-optimizer): alt text for team photo on About page`.

## 4. Accessible names (/aria-html, /test-automated)

- Icon-only buttons and links need a name: visible text, `aria-label`, or `aria-labelledby`;
  hide the icon with `aria-hidden="true"`.
  ```html
  <button type="button" aria-label="Close dialog"><svg aria-hidden="true">...</svg></button>
  ```
  Grep `rg -nP '<button\b(?![^>]*aria-label)[^>]*>\s*<(svg|i|img|span class="icon)'`.
  The label wording is usually obvious from the handler/icon name (`close`, `search`, `menu`):
  apply as R and list each label in the PR; otherwise H.
- Empty links (`<a ...></a>`, icon-only `<a>`): same treatment.
- `<a role="button" href="#">` / `<div role="button">` -> `<button type="button">` (R; restyle
  as needed).
- Generic link text ("click here", "read more") repeated on a page: H.

## 5. Forms (/forms)

| # | Rule | Fix | Class |
|---|---|---|---|
| 5a | Every input has a visible, programmatic label | `<label for="email">Email</label><input id="email">` or wrap the input | S when an adjacent visible text clearly labels it; else H |
| 5b | Placeholder is not a label | add a label, keep placeholder as an example | H (label text) |
| 5c | `autocomplete` tokens on personal-data fields | `type="email" autocomplete="email"`, `tel`, `name`, `street-address`, `postal-code`, `current-password`, `new-password`, `one-time-code` | S for unambiguous fields |
| 5d | Required fields use `required` / `aria-required` | | H (changes validation) |
| 5e | Radio/checkbox groups and related fields use `fieldset` + `legend` | | R/H |
| 5f | `<div role="form">` -> `<form>` | | S if no JS depends on the div |
| 5g | Errors: identify the field, describe in text, link with `aria-describedby`, announce via focus or a live region; no unexpected context change on input | | H |

Grep for unlabeled inputs:
`rg -nP '<(input|select|textarea)\b(?![^>]*type\s*=\s*["\x27]?(hidden|submit|button|reset|image)\b)(?![^>]*aria-label)[^>]*>'`
then check each for a matching `label for` or wrapping `label`.

## 6. Keyboard and focus (/focus, /javascript)

| # | Rule | Grep | Class |
|---|---|---|---|
| 6a | Never remove the focus indicator without a replacement; aim for 3:1 contrast | `rg -nP 'outline\s*:\s*(none\|0)\b'` | R: replace with `:focus-visible { outline: 2px solid <brand color>; outline-offset: 2px; }`, color from the design tokens; H if no suitable token |
| 6b | No positive `tabindex` | `rg -nP 'tabindex\s*=\s*["\x27]?[1-9]'` | S (remove or set 0); check tab order |
| 6c | No `tabindex="0"` on non-interactive content | `rg -nP '<(p\|h[1-6]\|span\|div)\b[^>]*tabindex\s*=\s*["\x27]?0'` | H |
| 6d | No `aria-hidden="true"` on focusable elements or their ancestors | `aria-hidden="true"` wrappers containing a/button/input | S to remove from the wrapper |
| 6e | Skip link as first focusable element | add `<a class="skip-link" href="#main">Skip to main content</a>` + `<main id="main" tabindex="-1">` and visible-on-focus CSS | S if `main` exists (translate the text if the app is localized) |
| 6f | Dialogs trap focus and return it on close; route changes move focus deliberately | `role="dialog"`, `<dialog`, `aria-modal` | H (prefer native `<dialog>` + `showModal()`) |

Skip link CSS:
```css
.skip-link { position: absolute; left: -9999px; }
.skip-link:focus { left: 1rem; top: 1rem; z-index: 1000; }
```

## 7. ARIA (/aria-html)

- First rule: don't use ARIA when a native element does the job. ARIA-heavy pages average more
  errors, not fewer.
- Remove redundant roles that equal the implicit role (`<ul role="list">` (careful: Safari
  removes list semantics when `list-style: none`; keep it there), `<button role="button">`,
  `<nav role="navigation">`): S.
- Misleading roles on semantic elements (`<h2 role="tab">`): H.
- Check required ARIA parent/child roles (`tablist`/`tab`, `listbox`/`option`) and that
  `aria-*` references (`aria-labelledby`, `aria-controls`) point at existing ids.

## 8. Click handlers on non-semantic elements (/javascript)

- `<div onclick>` / `<span onClick>` -> `<button type="button">` (R: restyle with
  `all: unset` or the button reset already in the codebase). If it navigates, use `<a href>`.
- If the element must stay a div: `role="button"`, `tabindex="0"`, Enter and Space key handlers
  (H).
- Grep: `rg -nP '<(div|span|li|td|p|img)\b[^>]*\bon[cC]lick\s*='`.

## 9. Color and contrast (/color-contrast)

- Text ≥ 4.5:1; large text (≥ 24px, or ≥ 18.5px bold) and essential UI/icons ≥ 3:1. Logos and
  decoration exempt. Example: `#767676` on white is 4.5:1; `#7c7c7c` is 4.2:1 and fails.
- Compute contrast for each text/background pair found in CSS tokens (write a tiny script with
  the WCAG relative-luminance formula rather than eyeballing).
- Palette changes are H: list failing pairs with ratios and a suggested nearest passing color
  in the PR, and only apply them if the user chose "Everything" and the color is a single
  token change.
- Don't convey meaning by color alone ("click the green button", red-only error states): H.
- `prefers-color-scheme` / `prefers-contrast` support is a product decision: informational only.

## 10. Motion (/motion)

- Respect `prefers-reduced-motion`:
  ```css
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
  }
  ```
  Adding a global reduced-motion block is S if the codebase has none (R if animations drive
  logic via `animationend`/`transitionend`; check for those listeners first).
- Auto-playing motion longer than 5 s needs pause/stop/hide (carousels, background video): H.
- No more than 3 flashes per second: H.
- JS animations: check `matchMedia('(prefers-reduced-motion: reduce)')`.

## 11. Typography and zoom (/typography)

- Relative units for font sizes (`rem`), not `px`: R (mechanical conversion at the root size,
  needs a visual check). Grep `rg -nP 'font-size\s*:\s*\d+px'`. Leave a codebase-wide px->rem
  migration out unless the user asked; mention it instead.
- Avoid `text-align: justify` on body text: R.
- Text in images: H. Line length ≤ ~80 characters: H.

## 11b. Target size (WCAG 2.2, 2.5.8)

- Pointer targets are at least 24x24 CSS px, or spaced so a 24px circle around each doesn't
  overlap another target. Inline links in a sentence are exempt.
- Fix: padding or `min-height`/`min-width: 24px` on small links, icon buttons and controls (R).
- Watch for it after your own fixes: turning a `div` into an `<a>` or `<button>` can create a
  failing target. Lighthouse/axe id: `target-size`.

## 12. Iframes (/more-html)

- Every iframe gets a descriptive `title`: `rg -nP '<iframe\b(?![^>]*\btitle\s*=)'`. S when the
  purpose is obvious from the `src` (e.g. "YouTube video: <video title if known>"), else H.

## 13. Live regions (/javascript)

- Status messages (toasts, "Saved", async errors) are announced only if a live region exists in
  the DOM before the text changes:
  ```html
  <div id="status" role="status" aria-live="polite" class="visually-hidden"></div>
  ```
  then set `textContent`. Use `role="alert"` only for urgent errors. Frameworks: Angular CDK
  `LiveAnnouncer`, React `react-aria-live`.
- Adding the region and wiring existing toast/notification code to it: R. Wording: H.

## 14. Testing and axe rule mapping (/test-automated)

Run Lighthouse (accessibility category) or axe (`npx @axe-core/cli <url>`) before and after.
Map failing rule ids to sections here:

| axe / Lighthouse id | Section |
|---|---|
| `html-has-lang`, `html-lang-valid` | 1a |
| `document-title` | 1c |
| `meta-viewport` | 1d |
| `landmark-one-main`, `region` | 2 |
| `heading-order` | 2 |
| `image-alt`, `svg-img-alt`, `role-img-alt` | 3 |
| `button-name`, `link-name` | 4 |
| `label`, `select-name`, `autocomplete-valid` | 5 |
| `tabindex`, `aria-hidden-focus` | 6 |
| `aria-required-children`, `aria-required-parent`, `aria-valid-attr-value` | 7 |
| `color-contrast` | 9 |
| `frame-title` | 12 |
| `target-size` | 11b |
| `list`, `listitem` | 2 |

Manual checks the tools can't do (mention in the PR test plan): tab through the main flow,
visible focus everywhere, screen-reader pass of one key page (VoiceOver: Cmd+F5), 200% zoom
without loss of content.
