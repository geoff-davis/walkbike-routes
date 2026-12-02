# Review: print-header

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `24dcb35` -> `1fe28ca`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `print-header-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02 23:41 UTC`

## Handoff, round 1

- Tier: Small (print layout of the map template; no guard changed)
- Request (user): the site's breadcrumb bar and the title block must not
  appear when a map is printed.
- Acceptance criteria:
  - `#ptitle` (place name, filters, flow note, source list at the top of a
    printed page) is removed. Its filters, flow note and full "Data: ..."
    list move to `#pfoot`, a print-only line after `#pkey` under the map.
    The view heading and the draft banner still print.
  - The print rule hiding `#site-bar` uses `html body #site-bar`, so a
    site style that shows the bar on screen with `!important` (lower
    specificity) cannot show it on paper.
  - Every source is still on the printed page; `map-code` still shared.
- Verification:
  - `make check` | `1fe28ca` | 1130 passed | walkbike-implementer.
  - Chrome headless, demo school map with a breadcrumb injected into the
    bar, including `<style>#site-bar{display:flex!important}</style>`,
    print media: bar not visible, no `#ptitle`, `#pfoot` visible with the
    flow note and "Data: ..."; PDF page 1 has "Data:" and no breadcrumb
    text.
- Tests: `tests/test_report.py` (full source list in `#pfoot`, no
  `#ptitle`, `#pfoot` shown in print, the specific site-bar print rule).
- Known limitations: a site inline style with `!important` on the bar
  element itself would still win; the site fills the bar with content, not
  inline styles on it (docs/site-export.md).
