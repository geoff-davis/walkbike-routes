# Review: us-spelling

## Current state

- Status: complete (accepted in round 2 at 576e3ab)
- Next action: push and open the PR; merge waits for the user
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

## Review, round 1

- Loop `us-spelling-1`, round 1, Small.
- Base `f35eacadc470da7768f3bf29346093d528f8ad41`, target
  `872a9889b8b2792989c39456eee82231b6b9d34a`.
- **Verdict for loop `us-spelling-1`, round 1, target
  `872a9889b8b2792989c39456eee82231b6b9d34a` is changes required.**
- `uv sync --locked`, `make check`, and the slice's
  `git diff --check` passed in a detached snapshot. The full
  suite passed 1,712 tests. All 39 selected wording cases passed
  on the target. Four failed on the base at the changed text
  assertions.

### Findings

- **US-01 (low, blocking).** At `docs/assumptions.md:832`,
  the edit converts “centred” to “centerd.” I checked the same
  sentence on both revisions. The target introduces a spelling
  error in reader-facing text. The US spelling here is “centered.”
- **US-02 (medium, blocking).** The heading edit at
  `docs/assumptions.md:1061` removes the `#not-modelled` fragment.
  The source of the previously shipped methods data page
  (`src/walkbike_routes/report/methods/data.md:72` on the base)
  links to that fragment on the moving `main` branch. New exports
  use `#not-modeled`. Previously exported pages keep the old URL
  and lose the jump to the section when main advances to this
  change. I extracted the URL from the base's packaged page and
  checked the same fragment against both revisions' headings
  and explicit anchors. It resolves on the base and is absent
  on the target. Preserve the old fragment with a compatibility
  anchor alongside the new heading.
  [GitHub section links and custom anchors](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#section-links)

## Handoff, round 2

- Target: `872a9889b8b2792989c39456eee82231b6b9d34a` -> `576e3ab94a870759b98082f183758355a1f1dbb6`
- US-01: fixed, "centerd" -> "centered" (`docs/assumptions.md:832`). A
  check of every converted word form in the diff found no other bad form
  (the cause was the regex adding "d" to "center").
- US-02: fixed. `<a id="not-modelled"></a>` stands right before
  `## Not modeled`, so links in earlier exports still jump to the section.
- Verification: `make check` | 576e3ab94a870759b98082f183758355a1f1dbb6 | 1712 passed | implementer.

## Review, round 2

- Loop `us-spelling-1`, round 2, Small.
- Target `576e3ab94a870759b98082f183758355a1f1dbb6`. Prior
  target `872a9889b8b2792989c39456eee82231b6b9d34a`.
- **Verdict for loop `us-spelling-1`, round 2, target
  `576e3ab94a870759b98082f183758355a1f1dbb6` is accepted.**
- **US-01 fixed.** The sentence at `docs/assumptions.md:832`
  now uses “centered.” The same probe found “centerd” on
  the prior target.
- **US-02 fixed.** The explicit legacy anchor at
  `docs/assumptions.md:1061` keeps the fragment used in earlier
  exports. The heading still supplies `#not-modeled` for new
  exports. The same fragment check found only the new anchor on
  the prior target and both on this target. GitHub's Markdown
  renderer preserved the legacy anchor in the HTML.
  [GitHub Markdown rendering](https://docs.github.com/en/rest/markdown/markdown#render-a-markdown-document)
- `uv sync --locked`, `make check`, and the full slice's
  `git diff --check` passed in the detached snapshot. All 1,712
  tests passed. No blocking findings remain.
