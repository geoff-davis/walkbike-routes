# Review: link-names

## Current state

- Status: complete, accepted at `5509093`
- Next action: none
- Review target: `c5080de` -> `5509093`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `link-names-1`, round 1 of at most 1
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 22:05

## Handoff, round 1

- Tier: Small. Two labels change; no logic, guard or contract does.
- Intended behavior and acceptance criteria:
  1. The map panel's link to this repository reads "Route model code", not
     "Source code". A site that publishes the maps has its own "Source code"
     link in its bar, to its own repository, so one page had two links of the
     same name that went to different places.
  2. The same link on the methods pages that have it (`index.md`, `data.md`)
     reads "Route model code", for the same reason: a site publishes those
     pages under the same bar.
  3. Every methods page closes with a section called "More detail". The index
     closed with "Technical documents"; the other four already used "More
     detail".
  4. The shipped copies under `src/walkbike_routes/report/methods/` still
     match `docs/methods/`.
- Changed areas and affected producers and consumers:
  - `src/walkbike_routes/report/map.html`: one string in the panel's last
    line.
  - `docs/methods/index.md`, `docs/methods/data.md` and their shipped copies:
    the link text; in `index.md` also the last heading. Nothing links to
    `#technical-documents` (searched `src`, `docs`, `tests`, `README.md`,
    `plans`).
  - Consumers: a run's map pages, and a site export, which copies the methods
    pages. Exports already built keep the old labels until their pages are
    built again.
- Pattern inventory (class-level fixes): every "Source code" in `src`, `docs`,
  `tests` and `README.md` at the base: the panel link (changed), `index.md`
  and `data.md` with their shipped copies (changed), and the assertion in
  `tests/test_report.py` (changed). None is left.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | `5509093` | lint, format and mypy pass; 1229 tests pass | none | implementer |
  | `uv run pytest -q tests/test_report.py tests/test_methods_pages.py` with the base's `src/` and `docs/` | tests of `5509093` | 3 fail, 60 pass: `test_the_map_links_the_route_model_and_the_repository`, and `test_each_page_closes_with_the_same_section_and_names_the_code_for_what_it_is` for `index` and `data` | none | implementer |

- Settled decisions (do not re-report):
  - The wording "Route model code" was asked for by the site that publishes
    the maps.
  - The guide's pictures (`docs/images/guide/`) still show "Source code" in
    the panel. They are not retaken here: another open branch (`map-help`)
    retakes six of them and changes the same panel line, and retaking them
    twice would only make conflicts in binary files. They pick the label up
    at the next retake.
- Known limitations and out of scope:
  - `map-help` edits the same line of `map.html` and the same assertion in
    `tests/test_report.py`. Whichever merges second resolves a one-string
    conflict.
  - On the first of two full runs,
    `tests/test_map_page.py::test_an_older_link_pasted_over_an_open_map_shows_the_starting_layers`
    failed once. It passed alone three times, with its file, and in the
    second full run. The machine was also running a routing job on four
    workers. The test drives a headless browser and is not touched by this
    change; the output of the failing run was not kept.
  - `test_the_map_links_the_route_model_and_the_repository` fails when run
    alone, at the base too: it reads a map page that an earlier test in the
    file draws. Not changed here.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, loop link-names-1, round 1

- Loop `link-names-1`, round 1. Small tier, unchanged.
- Target `c5080de29214a4c22846044bb5fd64caf9d3f7d3` to
  `55090935ca7f83776025e3d4c10cf0344520a895`.
- **Accepted at `55090935ca7f83776025e3d4c10cf0344520a895`.**

### Verification

- The same probe built the invented demo study and exported it offline
  on both revisions. On the base, the map panel and a stand-in site bar
  both said “Source code” and linked to different repositories.
  Chromium on the target showed “Route model code” in the map panel,
  both locally and in the export. The host's link still said “Source
  code,” and each link had the same destination as on the base.
- The base index ended with “Technical documents.” At the target all
  five exported methods pages ended with “More detail.” Index and Data
  both used “Route model code” for the same repository URL as before.
  The checked-in, shipped and exported Markdown matched for all five.
- `uv sync --locked`, `git diff --check c5080de..5509093`, `make check`
  (1,229 tests, 95.93% coverage), and `make validation-check` (58 tests)
  passed in the detached target snapshot. The suite reported six
  existing fork deprecation warnings.
