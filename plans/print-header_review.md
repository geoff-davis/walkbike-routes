# Review: print-header

## Current state

- Status: complete, accepted at `1fe28ca`
- Next action: none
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

## Reviewer verdict, round 1

- Loop: `print-header-1`, round 1.
- Target: `24dcb358737bd52290e51703206bfcfd3a429224` ->
  `1fe28ca292888e9d92c49624919ab890f5612cb5`.
- Tier: Small, unchanged.
- Verdict: **accepted at `1fe28ca292888e9d92c49624919ab890f5612cb5`**.
- Findings: none. No blocking defects or confirmed regressions found.
- Reviewed committed changes in isolated local clones with their own `.git`;
  no private layers or existing run outputs were read.
- Checks: `uv sync --locked`, `make check` (1,130 passed; coverage 95.86%),
  and `git diff --check` passed. Browser tests ran outside the sandbox.
- Independent identical Chromium print/PDF probes on base and target used
  fresh made-up demo maps with three synthetic source credits and an
  injected breadcrumb plus `#site-bar{display:flex!important}`. On the
  base, print media showed both the breadcrumb and title block, and the
  breadcrumb appeared in the PDF. On the target the bar computed to
  `display:none`, `#ptitle` was absent and `#pfoot` computed to `block`.
  The footer stayed hidden on screen. PDF text extraction confirmed that
  page 1 keeps the view heading, draft warning, filters, flow note and all
  three source credits under the map, with no breadcrumb text.
- Existing shared-code and browser print-transition checks passed.
- Acceptance does not authorize commit, push, merge, tag or publication.
