# Review: us-spelling

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `f35eacadc470da7768f3bf29346093d528f8ad41` -> `872a988` (full SHA in the prompt)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `us-spelling-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-4` (Claude), pane `wG:p7`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-13 06:09`

## Handoff, round 1

- Tier: Small (text only; no guard added, removed or loosened).
- Intended behavior and acceptance criteria: the user asked for US spelling
  in reader-facing text, to match bike-safety-ca (its PR 353). Reader-facing
  text (map page labels, titles, keys and notes; method pages; docs and
  README; user-visible error messages) uses US spelling: modeled, traveled,
  center/centerline, meter/kilometer, color, favor, neighbor/neighborhood,
  judgment, license, gray, signalized/unsignalized, labeled. Nothing else
  changes: no code identifier, data value, JSON key, config key, CLI flag,
  file name or model term name is renamed.
- Changed areas: `src/walkbike_routes/report/map.html` (strings and
  comments), `src/walkbike_routes/report/methods/*.md` and their copies
  `docs/methods/*.md`, other `docs/*.md`, `README.md`, and five message
  strings (`report/text.py`, `config.py`, `network/sidewalks.py`,
  `network/traffic.py`, `routing/routes.py`). Tests that match those strings
  follow them (`test_map_page.py`, `test_methods_pages.py`,
  `test_core_routing.py`, `test_config.py`).
- Pattern inventory: a word-start regex (so `tripColour`, `treatColour`,
  `modeColour` and `unsignalised_arterial_crossings` stay) over the docs,
  method pages and map page; Python strings edited by hand. Heading anchors
  that changed (`#not-modelled` -> `#not-modeled`, `## Licence`) were checked:
  every link in the repository to them changed with them.
- Verification: `make check` | 872a988 | 1712 passed, coverage 95.66% |
  no skips beyond the usual | implementer.
- Settled decisions (do not re-report):
  - Left in UK spelling on purpose: code identifiers (`metres` parameters,
    `centre_turn`, `tripColour`), Python comments and docstrings, the Furth
    table's row name `"centre line"`, which is a data value written to the
    `lts_furth_defaults` column, pyproj's unit name `"metre"`, model term
    names such as `unsignalised_arterial_crossings`, `config/*.yaml`
    comments, `validation/`, and earlier review records under `plans/`.
  - "towards" and "amongst" are left; they are not UK-only.
- Known limitations and out of scope: guide screenshots under
  `docs/images/guide/` may still show old map text ("Grey:") until they are
  retaken. No re-render.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
