# Review: render-cache

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `54c9b1e` -> `bc3c9cc`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `render-cache-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 22:37`

## Handoff, round 1

- Tier: Standard (new logic: a cache of computed figures, keyed by a
  fingerprint; a new CLI option). Not Critical: the cache lives in the
  git-ignored run folder and is never published; a wrong hit would show
  stale figures, which the key is designed to prevent.
- Base: `54c9b1e` is the head of `faster-rebuild` (PR #119, accepted at
  `ec2636b`); this branch is stacked on it and will be rebased onto `main`
  after #119 merges.
- Intended behavior and acceptance criteria:
  - `report` and `site-export` save the scored lists (`scoring.score`) and
    each page-data dict (each destination's `_destination_data`,
    `combined_page_data`, `_crash_layers`) in `<run>/.render-cache/<key>/`.
    A later run with the same key reads them instead of working them out.
  - The key is sha256 over (a) every file of the installed
    `walkbike_routes` package except `report/map.html`, `report/guide/**`
    and `__pycache__`, presets included, and (b) `manifest.json`'s bytes
    plus the name, size and `mtime_ns` of each file in `manifest["files"]`.
    So a template or guide edit reuses the figures; any other code, preset
    or run change works them out again.
  - Every input the cached functions read is the manifest or a file it
    lists inside the run (checked: `map.py`, `scoring.py` and
    `site_export.py` read only `out/manifest.json` and listed files; the
    settings they use come from the manifest).
  - `--fresh` on `report` and `site-export` ignores saved figures and saves
    new ones.
  - Rendered output is byte-identical with and without the cache. Page data
    is held as read back from JSON even on a miss, so a cold and a warm run
    draw the same values; scored tables round-trip through Parquet (plain
    `DataFrame`s stay plain).
  - Only the current key's folder is kept; writes go to a temporary name and
    are renamed into place.
- Changed areas: new `report/cache.py`; `report/map.py` (`build_maps` and
  `site_maps` take `cache`, `_saved` helper); `report/site_export.py`
  (`cache`); `__main__.py` (`--fresh`, `RenderCache` passed through);
  `README.md`, `docs/site-export.md`; tests.
- Evidence:
  - New `tests/test_render_cache.py`:
    `test_a_second_rebuild_draws_the_same_pages_from_the_saved_figures`
    (no scoring or page data on the second `report --site` or on
    `site-export`; identical files; one key folder),
    `test_fresh_or_a_changed_run_works_the_figures_out_again` (`--fresh`
    recomputes with identical output; touching `links.parquet` recomputes
    and replaces the old folder),
    `test_the_code_fingerprint_ignores_the_templates_only`. These fail at
    the base, which has no cache.
  - `tests/test_render_from_run.py`: calls made after monkeypatching code
    now pass `--fresh` (a patched function stands for a code change, which
    in real use changes the fingerprint); `_hashes` skips `.render-cache/`;
    the one-scoring test also counts `score` through `cache`.
  - A real run copy (not readable by the reviewer): cold `report --site`
    208 s, warm 12 s, `site/` and `report.md` identical; cache 141 MB.
  - `make check` at `bc3c9cc`: 1299 passed.
- Settled decisions: the user asked for faster UI iteration across many
  cities; template-only edits are the case to make fast. Code changes
  always invalidate, rather than trying to track which modules matter.
- Known limitations:
  - The key uses file times and sizes, not contents, for run files: a file
    rewritten with the same size and time would not invalidate (rerunning
    the pipeline writes new times).
  - Monkeypatching in a test does not change the fingerprint, so tests that
    patch code use `--fresh`.
  - Two processes rebuilding the same run at once are not coordinated.
