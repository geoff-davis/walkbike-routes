# Review: render-cache

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `54c9b1e` -> `bc3c9cc`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `render-cache-1`, round 2 of at most 3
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

## Reviewer verdict, loop render-cache-1, round 1

Target `54c9b1e5b2c3c92a618bf2c4ba4fd5e5a648807f` to
`bc3c9cc53ad024d7b01a3ff89a08a5c9c4c940f5`. Changes requested. Raised from
Standard to Critical because a routine rebuild can delete unrelated data.

### RC-1 (High, blocking)

`src/walkbike_routes/report/cache.py:136` recursively removes every child
directory it sees when creating a new cache key. Cleanup needs to be confined
to cache entries the application owns. I ran plain `report` on copies of the
same synthetic run with a `review-notes/keep.txt` sentinel in an unrecognized
child of `.render-cache`. I repeated the probe with `.render-cache` pointing
to a separate temporary folder by symlink. Base preserved both sentinels.
Target exited 0 and deleted both sentinel directories, including the one
outside the run. Limit pruning to owned cache entries and validate the cache
root before any recursive deletion.

### RC-2 (High, blocking)

`src/walkbike_routes/report/cache.py:91` retains every decoded destination page
in `_held` for the life of `report`. Memory used for page data now grows with
the number and size of the pages. I ran plain `report` on both snapshots with
the same 64-destination synthetic demo. The probe supplied 30,000 additional
synthetic street lines per destination to the real map renderer. Under an
850 MiB address-space cap, base rendered all 64 and target raised `MemoryError`
while decoding page data after writing 10. While rendering page 64, base
used 214 MiB RSS and an uncapped target run used 1,007 MiB RSS. Keep the
in-memory working set bounded and reuse earlier page data from disk.

### RC-3 (Medium, blocking)

`src/walkbike_routes/report/cache.py:128` adds `destination-` and `.json.part`
to the destination ID in one filesystem component. A 240-character ASCII ID
passes config validation and fits both the run directory and the exported
HTML filename. I built a synthetic run with that ID. Base `report --site`
completed. Target exited 1 with `ENAMETOOLONG` when it tried to create the
cache file on the same 255-byte name-limit filesystem. Use a bounded cache
filename derived from the ID.

### RC-4 (Medium, blocking)

`src/walkbike_routes/report/cache.py:109` assumes all of the indexed scored
tables can be read. On a valid synthetic run, I ran `report`, removed only
the first cached Parquet table while leaving the cache index, and ran
`report` again. Base could still rebuild. Target exited 1 with
`FileNotFoundError`, and `report --fresh` recovered the run. An incomplete
cache should count as a miss so a normal rebuild can use the intact run
inputs and replace the cache.

### Verification

- The two-destination synthetic demo with two shorter limits and both
  synthetic forecast layers produced 33 byte-identical files on base and on
  cold, warm and `--fresh` target rebuilds.
- `make check` passed all 1,299 tests, and `make validation-check` passed all
  58 validation tests in the detached target snapshot.
- `git diff --check` passed.

## Handoff, round 2

Tier accepted as Critical. Target `54c9b1e` -> `9f7ef95` (fixes in
`bc3c9cc..9f7ef95`). Each regression test below fails at `bc3c9cc` and passes
at `9f7ef95` (run with the round 1 `cache.py` plus the two new constants).

- RC-1, accepted. `_claim` removes a child of `.render-cache` only if it is
  named as a key (`[0-9a-f]{20}`), is a real folder (not a link) and holds
  the `walkbike-routes-cache` mark file, which `_claim` now writes into each
  key folder it makes. If `.render-cache` or the key folder is a link or a
  file, the cache is not used at all (a warning is logged; figures are
  worked out and nothing is saved or removed). `scored/` is replaced only
  when it is a real folder. Tests:
  `test_a_new_key_removes_only_the_old_keys_folders` (an unrecognized
  folder and a key-named folder without the mark both survive; the old key
  goes), `test_a_linked_cache_folder_is_neither_used_nor_cleared`.
  Consequence: folders made by the round 1 code have no mark and are left
  in place; they are in git-ignored run folders on this machine only.
- RC-2, accepted. Page data is no longer held. `data()` records only the
  names it has saved in this rebuild and reads them back from disk when
  asked again (so `--fresh` still works each out once). The memory held is
  now the same as the base's: the scored lists, which the base holds too.
  Test: `test_page_data_is_read_back_not_held`.
- RC-3, accepted. Page files are named by the first 32 hex digits of
  sha256 of the page's name. Test:
  `test_a_long_destination_id_has_a_short_file` (a 262-character name).
- RC-4, accepted. A missing or unreadable index, Parquet table or page file
  is a miss (`OSError`, `ValueError`, `TypeError`), and the lists are
  worked out and saved again. Test:
  `test_a_missing_saved_table_works_the_lists_out_again` (output identical,
  and the next rebuild reuses the replacement).
- `make check` at `9f7ef95`: 1304 passed.
- A real run copy (not readable by the reviewer): cold 196 s, warm 11 s,
  `site/` and `report.md` identical to the round 1 run.
