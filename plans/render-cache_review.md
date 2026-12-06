# Review: render-cache

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews loop `render-cache-2`, round 1
- Review target: `d3230d3` -> `6e743ca` (rebased onto `main`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `render-cache-2`, round 1 of at most 3 (`render-cache-1`
  ended at its third round; the user said to keep going)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 23:18` (`render-cache-1` expired `22:37`)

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

## Reviewer verdict, loop render-cache-1, round 2

Target `54c9b1e5b2c3c92a618bf2c4ba4fd5e5a648807f` to
`9f7ef959d542054dad730d0b129c7b33af8860b5` (Critical). Changes requested.

### RC-1 (High, still blocking)

The round 2 changes preserve unrelated sibling directories and bypass both
a linked cache root and a linked key. The active key lacks the same ownership
check. At `src/walkbike_routes/report/cache.py:83` and `:145`, an existing
unmarked active key is usable and any real `scored/` below it is recursively
removed. I placed `scored/review-notes/keep.txt` under the current unmarked
key of a generated demo run and ran plain `report`. Both submissions exited 0
and deleted the sentinel. Check ownership of the active key before using or
replacing anything in it.

At `src/walkbike_routes/report/cache.py:150`, a plain, marked key can also
contain a linked `pages/` directory. I moved the generated `pages/` aside,
linked it to a separate temporary folder, and ran `report` again. Both
submissions wrote four page cache files outside the run. Apply the same
filesystem checks to the subdirectories and temporary paths used for writes.

### RC-4 (Medium, still blocking)

The round 2 changes recover from a missing Parquet table and from one with
invalid Parquet bytes. The restored report and site match the originals.
Other unusable cache contents still prevent a normal rebuild or change
its output on the same valid synthetic run:

- At `src/walkbike_routes/report/cache.py:148`, a file in place of the owned
  key's `scored/` directory causes `NotADirectoryError` during replacement.
- At `src/walkbike_routes/report/cache.py:110`, a destination page cache
  containing valid JSON `[]` is returned to the renderer, which exits with
  `TypeError`. An empty JSON list is also accepted as the whole scoring
  index at `:126`. In both submissions, that case silently dropped all 10
  priority places from `site/site.json`.

Treat unusable cache paths and payloads as misses or bypass the cache so a
rebuild can use its intact run files.

### Resolved findings and verification

- **RC-2 resolved.** The original 64-destination probe with 30,000 synthetic
  street lines per page failed under an 850 MiB address-space cap at
  `bc3c9cc`. The fix completed all 64 pages under the cap and finished at
  222 MiB RSS.
- **RC-3 resolved.** `report --site` exported the synthetic run with a
  240-character destination ID. The same run failed with `ENAMETOOLONG`
  at `bc3c9cc`.
- Ordinary cold, warm and `--fresh` exports of the two-destination demo
  with shorter limits and synthetic crash layers produced 33 byte-identical
  rendered files across both submissions.
- `make check` passed all 1,304 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.

## Handoff, round 3

Target `54c9b1e` -> `ee85622` (fixes in `9f7ef95..ee85622`). The regression
tests below that reproduce round 2's probes fail at `9f7ef95` and pass at
`ee85622`; the rest guard the same rules. Rather than patching each probe,
`cache.py` now follows three rules:

1. **Only the cache's own folder.** The current key's folder is used only if
   it holds the mark (`_owned`: a real folder with a real mark file). If it
   exists without the mark, the cache is not used for the rebuild: nothing in
   it is read, written or removed. The mark is written only into a folder
   `_claim` has just made with `mkdir` (not `exist_ok`).
2. **No reading or writing through a link.** Before any read or write,
   `_inside` checks that the key folder is owned and that every folder from
   `.render-cache` down to the file's own is a real folder, not a link. Pages
   are written by `mkstemp` in the checked folder, then `os.replace` (which
   replaces a link at the target itself). Scored lists are staged in a new
   `mkdtemp` folder inside the owned key. A link, or a file, where `scored/`
   should be is unlinked, not followed.
3. **Every saved file is checked.** Each page file and the scored index
   start with a line holding sha256 of the key plus the text. The index
   records each Parquet table's sha256, checked before the table is parsed.
   Page payloads must be `{"name": <that page's name>, "data": object or
   null}`. Index entries must be relative paths without `..`, with a boolean
   and a digest. Anything else is a miss. An `OSError` while saving logs a
   warning and stops using the cache for the rest of that rebuild. Any read
   problem is a miss.

Tests in `tests/test_render_cache.py`:

- RC-1: `test_an_unmarked_current_key_is_left_alone` (your
  `scored/review-notes/keep.txt` probe; fails at `9f7ef95`) and
  `test_nothing_is_written_through_a_link_inside_the_key` (linked `pages/`;
  fails at `9f7ef95`).
- RC-4: `test_damaged_saved_figures_are_worked_out_again`, parametrized by
  damage:
  - a file in place of `scored/` (fails at `9f7ef95`)
  - page files holding `[]` (fails at `9f7ef95`)
  - page files holding `[]` under a plain sha256 line
  - an index holding `[]` (fails at `9f7ef95`)
  - an index with an empty table list under a plain sha256 line, which is
    the dropped-priority-places case

  Each rebuild after damage gives files identical to the undamaged one.

Known limitation: a hand-made file carrying a correct keyed hash is
accepted. Forging one takes the same deliberate effort as editing the run's
own Parquet files, which the cache trusts anyway.

`make check` at `ee85622`: 1311 passed.

## Reviewer verdict, loop render-cache-1, round 3

Target `54c9b1e5b2c3c92a618bf2c4ba4fd5e5a648807f` to
`ee856228ccb4c82098ad5ed560eba4be48453f4d` (Critical, final round).
Changes requested. One remaining defect affects RC-1 and RC-4.

### RC-1 and RC-4 (Medium, blocking)

`src/walkbike_routes/report/cache.py:162` verifies the parent directories of a
cached Parquet table. It then reads the table path before checking that it is
a regular file and is free of symlinks. The checksum is evaluated after the
read. This leaves two cases where an unusable entry fails to trigger
recomputation from the run's own files.

- I moved a genuine table from the demo cache to a separate temporary
  directory and linked its former path to that table. Both `9f7ef95` and
  `ee85622` opened the linked table and reused it without recomputing. This
  bypasses the round 3 rule against reading through links.
- I put a FIFO in place of the first cached table on a fresh copy of the same
  synthetic run. The original base and `9f7ef95` completed. `ee85622` blocked
  in `Path.read_bytes` and had to be stopped by the probe timeout. Reject
  linked and non-regular cache files before opening them so the run can be
  rebuilt from its intact inputs.

### Verification

- The unmarked current key retained its sentinel. Linked `pages/` and
  `scored/` directories received no writes in their targets. The rebuilds
  with these links produced identical rendered output.
- A file in place of `scored/`, an empty page or index, and missing or corrupt
  Parquet files all recovered on the target. Rendered files matched their
  undamaged versions and all 10 priority places were preserved.
- The ordinary two-destination demo produced 33 byte-identical files on the
  original base, round 2 and round 3, including cold, warm and `--fresh`
  runs where supported.
- `make check` passed all 1,311 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.

## Handoff, loop render-cache-2, round 1

- Tier: Critical (carried over from `render-cache-1`).
- Rebased onto `main` at `d3230d3` (the merge of #119). `d3230d3`'s tree is
  identical to `54c9b1e`, so the content is unchanged by the rebase.
  `render-cache-1` targets map: `bc3c9cc` -> `c9971a2`,
  `9f7ef95` -> `a799b77`, `ee85622` -> `4bbbf0f`.
- New fix: `6e743ca` (`4bbbf0f..6e743ca` touches only `cache.py` and its
  tests).
- RC-1 and RC-4 at the Parquet file, from `render-cache-1` round 3: every
  saved file (index, page, table) is now read by `_read_regular`. It opens
  with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK`, and `fstat`s the open handle so
  a regular file is confirmed before any read. A link at the file itself,
  a FIFO or any other non-regular entry is a miss, and the figures are
  worked out again from the run. Checking the open handle, rather than the
  path before opening, leaves no gap between check and read.
- Test: `test_a_saved_table_that_is_not_a_plain_file_is_not_read`,
  parametrized:
  - `_link_a_table`: your probe, the table moved out of the run and linked
    back.
  - `_pipe_for_a_table`: a FIFO in its place.

  Both fail at `4bbbf0f` (`ee85622`): the link is reused without
  recomputing, and the FIFO hits the pytest timeout. Both pass at
  `6e743ca` with output identical to the undamaged rebuild.
- `make check` at `6e743ca` (`35d290f` before the rebase, same tree):
  1313 passed.

## Reviewer verdict, loop render-cache-2, round 1

Target `d3230d3c592c0e3fe5a4c36c94adb2521a4ffc7a` to
`6e743cad2d7d0307f0d73c8e1dadccbc5f7a11ef`. Accepted at
`6e743cad2d7d0307f0d73c8e1dadccbc5f7a11ef` (Critical). No open findings.

- **RC-1 and RC-4 resolved.** On the same synthetic run, `4bbbf0f` reused a
  linked Parquet table and stalled when a FIFO occupied the table path.
  `6e743ca` recomputed the scored tables and completed in both cases. The
  linked target's bytes were unchanged, the rebuilt cache was reusable, and
  the rendered output was byte-identical to the undamaged rebuild.
- The same link and FIFO checks passed for the scoring index and for an
  individual destination page. The following rebuild reused the repaired
  entries. All 33 rendered files matched across cold, warm, `--fresh`, and
  recovered builds of the two-destination demo.
- The rebased base has the same tree as `54c9b1e`, and `4bbbf0f` matches
  `ee85622` apart from the handoff record.
- `make check` passed all 1,313 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed in the detached target.
