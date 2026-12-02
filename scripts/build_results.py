#!/usr/bin/env python3
"""Build the results page from a results JSON file.

Usage: python3 build_results.py <results.json> <out.html>

The template (assets/results-template.html) is a page-content fragment: it has no <html>/<body>
of its own, which is what the Artifact tool expects. With --standalone it is wrapped in a full
HTML document so it also opens straight from disk in any browser.
"""
import json
import pathlib
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "results-template.html"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    data = json.loads(pathlib.Path(args[0]).read_text())
    title = f"{data.get('meta', {}).get('app', 'App')} Results"
    # Keep "</script>" out of the embedded JSON so it can't close the data tag early.
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    page = TEMPLATE.read_text().replace("__PAGE_TITLE__", title).replace("__RESULTS_JSON__", payload)
    if "--standalone" in sys.argv:
        page = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
                '</head><body>' + page + '</body></html>')
    pathlib.Path(args[1]).write_text(page)
    print(f"wrote {args[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
