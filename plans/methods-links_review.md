# Review: methods-links

## Current state

- Status: awaiting review, round 1
- Next action: reviewer
- Review target: `abc841c` -> `5c5a806`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `methods-links-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-03 06:00 UTC`

## Handoff, round 1

- Tier: Standard (adds a key to the site.json contract and new outputs)
- Base: `abc841c`, the head of PR #69 (the methods pages, docs only,
  exempt), which this branch builds on.
- Request (user): methods pages in plain words, linked from the right
  places, coordinated with the bike-safety-ca site. That site asked for
  Markdown in the export, listed in site.json as
  `files.methods = {key: {file, title}}`, with Python-Markdown `tables` and
  `sane_lists`, one `#` title, no raw HTML and absolute links.
- Acceptance criteria:
  - `site-export` writes `site/methods/{index,routes,risk,barriers,data}.md`
    and `files.methods` with each page's title from its first `#` line;
    a page without one is refused. `VERSION` stays 1 (an added key).
  - The package ships copies of `docs/methods/*.md` (docs/ is not in the
    wheel), read with `importlib.resources`; a test keeps them identical.
    Checked: a built wheel contains them.
  - The report links "How the route maps are made" under its title, and
    the key terms link Risk points, Expected trips, Priority and Watch to
    their sections. The map panel links the pages from "How this map is
    made", the risk lists' note and the barriers note, through `D.docs`.
    The crash-forecast popup and legend link bike-safety-ca's
    `forecasting_model.md` (the site export already drops crash layers).
    The route model's "how it works" link is unchanged.
  - `tests/test_methods_pages.py` recomputes every number the pages quote
    (default points and tier rule, the child and adult worked examples, the
    travel-survey shares, the barriers example) from the code, so a change
    to the code or the pages that breaks one fails.
  - `docs/site-export.md` documents `files.methods` and the page format.
- Verification:
  - `make check` | `5c5a806` | 1156 passed | walkbike-implementer.
  - A fresh demo run with `site.publish` set wrote `site/methods/*.md` and
    the `files.methods` shape above; headless Chrome showed the index link
    in the map panel.
- Known limitations: the docs copies are duplicated in the package by
  design (the same pattern as `assumption_sections.json`); the test says
  how to refresh them. Links between pages are absolute GitHub links; a
  site may rewrite them to its own copies.
- Note: `bef6e09` was committed while `make check` failed (a pipe hid the
  exit status); `5c5a806` fixes the one failing assertion. The target head
  passes.
