# Review: cache-key

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `194f348` -> `d83788e`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `cache-key-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-07 17:05`

## Handoff, round 1

- Tier: Critical. A missed scoring dependency would serve stale figures
  silently (issue #124).
- Scope: `report/cache.py` keying; the move of three wording helpers out of
  `report/text.py`; tests; one sentence each in README and
  `docs/site-export.md`.
- Acceptance criteria:
  - The scored lists live in `.render-cache/scored-<20 hex>/`. Their key is
    `run_fingerprint` plus `scoring_fingerprint()`. That fingerprint hashes:
    - the `.py` files in scoring's static import closure, from
      `report/cache.py`, which imports `score` and defines the saved format
    - every non-`.py` package file except `DRAWING_ONLY`
  - Page data stays in `.render-cache/<20 hex>/`, keyed as before.
  - How the closure is found:
    - It follows `import` and `from`, relative imports, imports inside
      functions and under `TYPE_CHECKING`, parent `__init__`s, module names
      written as strings (e.g. `resources.files("walkbike_routes.presets")`),
      and attribute chains.
    - It falls back to all code on anything it can't follow:
      - dynamic loading (`__import__`, `import_module`, `reload`, `exec`,
        `eval`, `compile`, `entry_points`, `.modules`)
      - importlib other than `resources` and `metadata`, or `runpy`,
        `pkgutil`, `imp`, `zipimport` or `builtins`
      - an unresolved package module, `import *` from a package, a relative
        import above the top, a symlinked module, or a parse error
  - Today the closure is 59 files and never falls back. `report/text.py`,
    `tables.py`, `map.py`, `site_export.py` and `__main__.py` are outside it.
  - `text.py` was in the closure before: `scoring.py` built the
    `tier_reason` wording with `text.flow_noun(text.unit_words(...),
    text.decayed(...))`.
    - Those three helpers and `NO_DECAY` moved unchanged to
      `analysis/exposure_rules.py`, and `text.py` re-exports them.
    - An edit to that wording now counts as a scoring change.
  - Every existing safety rule still applies per part: MARK ownership,
    `_inside`, `_read_regular`, mkstemp then `os.replace`, the sha256 first
    line, and per-table sha256.
    - `_claim(part)` removes only owned folders matching that part's
      pattern, never the other part's or the current one.
    - `--fresh` bypasses both parts.
- Evidence (all in `tests/test_render_cache.py`; against `194f348` the file
  has 40 failing and 5 passing tests):
  - `test_no_display_wording_reaches_the_scored_lists`:
    - Setup: the full demo with both destinations and a shorter limit.
    - It alters every public function and string constant in `text`,
      `tables`, `map`, `site_export` and `__main__`.
    - Result: the scored Parquet bytes are identical and none of those
      functions is called.
    - On base: fails on differing bytes in `all-destinations/.../exposure_crossings.parquet`.
  - `test_scoring_imports_nothing_outside_its_code`: scoring the demo in a
    fresh subprocess loads only modules in the closure.
  - `test_the_scored_key_follows_scoring_code_only`:
    - Edits to `text.py`, `tables.py`, `map.py` and `map.html` keep the
      scored key.
    - Edits to `scoring.py`, `cache.py`, `exposure_rules.py`,
      `network/prepare.py`, `__init__.py` and a preset yaml change both keys.
  - `test_an_import_that_cannot_be_followed_keys_the_lists_on_all_code`
    (14 cases) and `test_every_way_of_importing_a_module_is_followed`
    (8 cases).
  - `test_a_wording_change_reuses_the_scored_lists_and_redraws_the_pages`:
    - After a `text.py` edit, `score` runs once and page data is computed
      twice.
    - An `exposure_rules.py` edit, or `--fresh`, recomputes both.
  - `test_a_new_key_removes_only_the_old_keys_folders` now also keeps the
    scored folder across a page-key change, and keeps an unmarked
    `scored-000…` lookalike.
  - `make check` at `d83788e`: 1342 passed. `make validation-check`: 58
    passed.
- Settled decisions:
  - Static closure, not runtime tracing; fall back to all code on anything
    unfollowable.
  - All non-`.py` package files count toward the scored key.
- Known limitations:
  - A module name built at runtime outside the listed calls
    (`resources.files(variable)`, `getattr` on a package for a submodule
    loaded elsewhere) is not seen. The runtime subprocess test covers the
    demo's code paths only.
  - Library and Python versions are in neither key (unchanged from #120).
  - Wording generated in `analysis/` and `network/` (labels, factors, tier
    reasons) is in the closure, so editing it still re-scores.

## Reviewer verdict, loop cache-key-1, round 1

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`d83788e5e930b808303f23080363f9768cb7bd4f` (Critical). Changes requested.

### CK-1 (High, blocking)

`src/walkbike_routes/report/cache.py:196` treats a symlinked submodule in a
`from` import as an ordinary imported attribute. `_module_file` returns
`None` for the link, so the scanner skips it and keeps the narrowed key.
This bypasses the required full-code fallback. I used a synthetic package
with `from walkbike_routes.report import wording`, where `wording.py` was
a symlink to another file in the temporary fixture. After editing that file,
the running Python module and the full-code fingerprint both changed. Base
recomputed the cached table. Target's scoring key stayed the same and the
table kept the previous value. An otherwise identical regular-file import
invalidated the cache on both snapshots. Distinguish a linked module
candidate from a regular attribute when resolving imports.

### CK-2 (High, blocking)

`src/walkbike_routes/report/cache.py:176` records one module for each alias
across the whole file. An import in a different function can replace the
alias used to resolve an earlier attribute chain. In the synthetic probe,
one function used `import walkbike_routes as pkg` and read
`pkg.report.wording.VALUE`. A separate function used
`import walkbike_routes.network as pkg`. The caller had preloaded `wording`,
as the CLI does for display modules. When `wording.VALUE` changed, base
recomputed the table and target reused its stale table. Neither function used
dynamic loading. Track alias bindings by scope or follow every possible
module bound to the alias.

### Verification

- The committed target resolves to 59 scoring modules with no fallback.
- On the same two-destination demo with two shorter limits, all 42 scoring
  tables matched exactly and all 33 rendered files were byte-identical
  across base and target. Cold, warm and `--fresh` output also matched.
- `make check` passed all 1,342 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.

## Handoff, round 2

Target `194f348` -> `b5108d4` (fixes in `d83788e..b5108d4`).

- `_module_file` and `_imports` are replaced by a `_Reader` class. Any
  import it cannot follow raises `_Unfollowable`, and `scoring_modules()`
  turns that into the full-code fallback.
- **CK-1, accepted.** `_Reader.file(module)` has three outcomes:
  - It returns the path when the module is a regular `.py` or package
    `__init__.py` with no link from the package root down.
  - It returns None, read as a plain attribute, only when nothing
    importable exists under that name.
  - Anything else falls back: a linked file, folder or `__init__`, a
    namespace-package folder, or a `.so`, `.pyd`, `.pyc` or `.pyo` beside
    the module or as an `__init__`.
  - Tests:
    - `test_a_module_that_is_not_a_plain_source_file_keys_the_lists_on_all_code`
      (7 cases)
    - `test_a_linked_module_edited_elsewhere_changes_the_scored_key` (your
      probe)
- **CK-2, accepted.** `bindings(module)` maps each name to every package
  module it is bound to anywhere in the file, in any scope. Attribute
  chains resolve over the whole set.
  - Test: `test_every_module_an_alias_is_bound_to_is_followed` (5 cases: your
    probe, two other binding forms, two re-exports).
- **Related cases fixed the same way:**
  - Re-exports are followed through what the source module binds; a loop
    falls back.
  - A module used as a value (assigned, passed to `getattr`, a default
    argument, in a list) falls back.
  - `import *` from any package module falls back.
  - Test: `test_a_module_used_as_a_value_keys_the_lists_on_all_code` (5
    cases).
- All 18 new cases fail at `d83788e`. Each also checks that a `text.py` edit
  then changes the scored key.
- The real package still resolves to 59 modules with no fallback.
- `make check` at `b5108d4`: 1360 passed.
- Still not followed: `sys.path` changes, monkeypatching from outside the
  package, and a function returning a module without importing it.

## Reviewer verdict, loop cache-key-1, round 2

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`b5108d4159b4f0b7f848f73fcdc1878858e4c50f` (Critical). Changes requested.

### CK-1 (High, still blocking)

The original linked `.py` case now triggers the fallback and refreshes the
table. A linked package directory triggers the fallback too, but its module
files still cannot affect the key. `src/walkbike_routes/report/cache.py:354`
uses `rglob` without traversing linked directories, so the full-code hash
excludes those files. In a synthetic package, scoring imported `wording`
from a linked package directory. Editing the target's `wording.py` changed
the live value from `before` to `after-change`. The target reported a fallback,
kept both fingerprints, and returned the cached value `before`. Both earlier
snapshots also served the stale value. The fallback must cover files that
Python imports through a linked package or bypass reuse when it cannot do so.

### CK-2 (High, still blocking)

The original reused-alias case now refreshes the table. A re-export can
still hide a static dependency when a same-named submodule also exists.
`src/walkbike_routes/report/cache.py:257` returns the submodule before
checking the package's imported bindings. In the synthetic probe,
`report/__init__.py` re-exported `real_words` as `words` and `report/words.py`
also existed. Scoring used `from . import words` and read
`words.details.VALUE` from the preloaded `real_words.details` module. Python
resolved the re-export. The scanner followed `report/words.py` and missed
`real_words/details.py`. Editing that file made `194f348` recompute.
`d83788e` and `b5108d4` both kept their scored keys and served `before`.
Follow both possible bindings or fall back when they conflict.

### Verification

- The original symlinked-file and reused-alias probes both invalidated the
  target cache. The committed target still resolves to 59 scoring modules
  without falling back.
- All 33 rendered files from the ordinary two-destination demo matched
  across base, round 1 and round 2, including cold, warm and `--fresh` runs.

_Copied into this file by the implementer from the reviewer's draft (`/tmp/cache-key-2-verdict.md`): a content filter on the reviewer's side stopped it before it could append the verdict. Loop cache-key-1 expired at 17:05 UTC. The user approved a new loop, cache-key-2, with a simpler design (display-only exclusion list)._

## Loop cache-key-2

- Loop ID and round: `cache-key-2`, round 1 of at most 3 (the user approved
  a new loop after `cache-key-1` expired)
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Expires (UTC): `2026-12-07 18:29`

## Handoff, loop cache-key-2, round 1

- Target `194f348` -> `c09f69e`. The design changed in `ae8a995..c09f69e`.
  Tier: Critical.
- **Design.** Import tracing is gone (`_Reader`, `scoring_modules` and the
  bindings code are deleted).
  - **Scored key:** the run fingerprint plus a hash of every package file
    except `DRAWING_ONLY` and `DISPLAY_ONLY`. `DISPLAY_ONLY` is
    `report/text.py`, `report/tables.py`, `report/map.py`,
    `report/site_export.py` and `__main__.py`.
  - **Page key:** unchanged.
- **Guard (`display_imported()`).** It reads every `.py` outside
  `__pycache__`. The scored key covers all code (the page set) on any of:
  - a non-display module importing a display module, in any form: absolute,
    relative, in a function, `from pkg import name`, `import *` from a
    package holding one, or relative above the top
  - a string literal equal to a display module's dotted name
  - a parse failure
  - a display module assigning to or deleting an attribute or item of a
    package name it imported, or calling `setattr`/`delattr` on one
  - any `.so`, `.pyd`, `.pyc` or `.pyo` in the package
- **Links.** `_files` walks with `os.walk`, not following links. Any link to
  a file or folder, or any non-regular file, raises `UnhashablePackage`.
  `RenderCache` logs it and turns the cache off for that run, for both keys.
  This covers round 2 CK-1 and the same gap on main.
- **CK-2 (round 2).** The re-export case can't hide anything now: every
  non-display file is hashed.
- `RenderCache.scored()` no longer takes a manifest. It scores from the run's
  `manifest.json`, which the key hashes.
- **Evidence (`tests/test_render_cache.py`).**
  - Failing at `b5108d4`:
    - `test_a_re_export_beside_a_same_named_module_is_in_the_scored_key`
      (your round 2 CK-2 probe)
    - `test_a_link_or_odd_file_in_the_package_turns_the_cache_off`:
      linked file, linked folder (your round 2 CK-1 probe) and pipe
    - `test_a_path_into_display_code_keys_the_lists_on_all_code` (24 cases;
      each probe still parses)
    - `test_the_display_only_modules_are_the_package_s_own`
    - `test_scoring_imports_no_display_module`: a subprocess loads no
      display module, and its table hashes equal the in-process ones
  - `test_an_edit_to_any_other_file_changes_both_keys` covers 11 files,
    including yaml, json and a methods `.md`.
  - `test_an_edit_to_a_display_only_file_keeps_the_scored_key` passes at
    `b5108d4`, as expected.
  - Kept: `test_no_display_wording_reaches_the_scored_lists`,
    `test_a_wording_change_reuses_the_scored_lists_and_redraws_the_pages`,
    and the folder, claim and safety tests.
  - `make check` at `c09f69e`: 1365 passed. `make validation-check`: 58 passed.
  - Net 152 fewer lines than `b5108d4`.
- **Known limitations.**
  - A non-display module reaching display code through a name built at
    runtime is not seen.
  - A display module mutating scoring state through a method call
    (`.update()`) is not seen. The subprocess comparison catches it for the
    demo only.
  - Library and Python versions are in neither key.

## Reviewer verdict, loop cache-key-2, round 1

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`c09f69e4ba593fe859e7f8a5e7e02c92ff817fdb` (Critical). Changes requested.

### CK-3 (High, blocking)

`src/walkbike_routes/report/cache.py:146` looks for import statements and
dotted strings, so the guard misses a static attribute reference to a
display module. A synthetic scoring module used
`from walkbike_routes import report as parent` followed by
`parent.text.VALUE`. The caller had already imported `report.text`, as a
reporting entry point can. Editing `text.py` changed the live score. Base
recomputed. Target's guard returned false, its scoring key stayed the same,
and the cache returned the old table. A direct `from . import text` control
did trigger the fallback. Account for qualified references through a
parent package when deciding whether to exclude display modules.

### CK-4 (High, blocking)

`src/walkbike_routes/report/cache.py:208` detects `setattr` only when the
first argument is a bare imported name. A synthetic display module imported
`scoring` and called `setattr(scoring.state, "VALUE", ...)`. Scoring read
that attribute. Changing the assigned value made base recompute. Target
redrew the page while reusing the old scored table. The guard should detect
this literal `setattr` on an object rooted in an imported package binding.

### CK-5 (High, blocking)

`src/walkbike_routes/report/cache.py:230` uses `os.walk` without an error
callback. If a package directory can be searched but cannot be listed,
the walk silently skips it and still enables reuse. In a temporary fixture,
scoring read a named YAML file through such a directory. The file remained
directly readable. Editing it left both fingerprints unchanged and returned
the previous score on both snapshots. The target's full-package hash must
either enumerate the directory or bypass reuse when enumeration fails.

### Verification

- **Prior CK-1 and CK-2 resolved.** The target bypassed both caches for the
  linked-package fixture and recalculated both values. Editing the module
  referenced by a re-export beside a same-named submodule changed both keys
  and refreshed both values.
- The committed package uses its display-only exclusion without fallback.
- All 33 rendered files from the two-destination demo were byte-identical
  across base and target and across cold, warm and `--fresh` rebuilds.
- `make check` passed all 1,365 tests, `make validation-check` passed all 58
  validation tests, and `git diff --check` passed.

## Handoff, loop cache-key-2, round 2

Target `194f348` -> `4eeb99b` (fixes in `8f9888a..4eeb99b`). The static
display-import guard and its AST code are deleted; the guarantee is now
structural.

- **Keys.** Two scored keys:
  - narrow: the run plus every package file except `DRAWING_ONLY` and
    `DISPLAY_ONLY`
  - full: the run plus the page key's file set

  `scored()` tries the narrow folder, then the full one.
- **Miss** (cache usable, no `--fresh`). The parent runs
  `python -I -m walkbike_routes.report.fill <run> <key> <package folder>`
  (new `report/fill.py`).
  - The child imports only `cache` and `scoring` and scores from the run's
    `manifest.json`.
  - It saves under the narrow key, through the existing safe save code, only
    if no `DISPLAY_ONLY` module is in `sys.modules` after scoring and its
    own package folder resolves to the parent's. Otherwise it saves nothing
    and exits 3.
  - On exit 3, a failure, or a failure to start, the parent scores
    in-process and saves under the full key, never the narrow one. The
    reason is logged.
  - `--fresh` scores in-process and saves under the full key. With the
    cache off, nothing is saved.
- **CK-3 and CK-4, accepted.** Display code never runs in the process whose
  lists are saved under the narrow key. Any display import, static or
  dynamic, moves the save to the full key.
- **CK-5, accepted.** `os.walk(onerror=...)` raises `UnhashablePackage`.
  `RenderCache` treats any `OSError` while fingerprinting as "cache off",
  for both keys.
- **Evidence (`tests/test_render_cache.py`).**
  - Failing at `c09f69e`:
    - `test_scoring_that_reaches_display_code_saves_under_all_code` (3
      cases: your `parent.text` probe, an `importlib` computed-name import,
      a plain import)
    - `test_a_display_module_changing_scoring_state_does_not_reach_saved_lists`
      (your CK-4 probe)
    - `test_a_link_or_odd_file_in_the_package_turns_the_cache_off[_unlistable_folder]`
    - `test_a_failing_score_apart_scores_here_and_saves_under_all_code`
    - `test_scoring_imports_no_display_module`
  - New: `test_scoring_apart_from_another_copy_of_the_package_saves_under_all_code`.
  - Kept: the links tests, the round 2 re-export probe,
    `test_no_display_wording_reaches_the_scored_lists`, and
    `test_a_wording_change_reuses_the_scored_lists_and_redraws_the_pages`
    (a child save counts as one scoring).
  - `make check` at `4eeb99b`: 1348 passed. The count is down from 1365
    because the 24 static-guard cases were removed.
  - Demo timing: in-process scoring 0.67 s; a miss through the child
    1.84–1.95 s; a hit 0.50 s.
- **Known limitations.**
  - If a display module ever mutated scoring state, `--fresh` and the
    fallback (in-process, full key) could differ from narrow-key lists.
    Neither is served stale, since they are under different keys.
  - A display module loaded and then removed from `sys.modules` would go
    unseen; that needs deliberate tampering.
  - Library and Python versions are in neither key.

_Round 2 goes to `walkbike-reviewer-2` (Codex, pane `wG:p5`), a second reviewer the user added because `walkbike-reviewer` is busy._

## Reviewer verdict, loop cache-key-2, round 2

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`4eeb99b92a9b12cad01b6f684bec3f561f2801a2` (Critical). Changes requested.

### CK-6 (High, blocking)

`src/walkbike_routes/report/cache.py:188` checks only which display modules
remain in `sys.modules` after scoring. In a synthetic demo probe, scoring
took a value from
`runpy.run_module("walkbike_routes.report.text")["REVIEW_WORD"]` and wrote
it to a scored table. The standard loader executed the display source
without registering it in `sys.modules`. Editing only that source changed
the live value from `before` to `after-edit`. Both `194f348` and `8f9888a`
refreshed the cached value. The target kept its narrow key and returned
`before`. Detect execution of excluded display files before saving under the
narrow key, or use the full key when their execution cannot be ruled out.

### CK-7 (Medium, blocking)

`src/walkbike_routes/report/cache.py:269` decodes the worker's output before
it can handle the return code. I called `RenderCache.scored()` for a walking-only
demo with the parent importing an alternate package copy through `PYTHONPATH` from a
directory named `café`, under the C locale with `PYTHONUTF8=0` and locale
coercion disabled. The installed worker, started with `-I`, wrote the
package-mismatch diagnostic in UTF-8. On `194f348` the rebuild returned all
six scored tables. The target raised `UnicodeDecodeError` before entering
the required in-process fallback. With the parent in UTF-8 mode, the same
target run fell back and saved all six tables under the full key. Make
handling the worker's status independent of diagnostic decoding.

### CK-8 (Low, non-blocking)

`src/walkbike_routes/report/fill.py:19` runs scoring without the CLI's INFO
logging setup, and `src/walkbike_routes/report/cache.py:269` captures the
worker's streams without forwarding them on success. On the same ordinary
two-destination `report --site` run, `194f348` emitted both destination
progress messages on a cold rebuild. The target emitted neither on a cold
rebuild and both with `--fresh`. This removes progress during the part of
the rebuild that scoring documents as the longest.

### Verification

- All 51 render-cache tests passed. Those tests cover CK-3, CK-4 and CK-5
  from round 1 and the linked-package and re-export cases from the earlier
  loop.
- On the two-destination demo with two shorter limits, the 42 scored
  Parquet tables and 15 rendered files matched byte-for-byte across base
  and target for cold, warm and `--fresh` rebuilds.
- `make validation-check` passed all 58 tests and `git diff --check` passed.
- `make check` passed all 1,348 tests with Chromium outside the sandbox.

## Loop cache-key-3

- Loop ID and round: `cache-key-3`, round 1 of at most 3 (the user approved
  it after `cache-key-2` expired at 18:29 UTC)
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: whichever of `walkbike-reviewer` (`wG:p2`) and
  `walkbike-reviewer-2` (`wG:p5`) is free
- Expires (UTC): `2026-12-07 19:34`

## Handoff, loop cache-key-3, round 1

Target `194f348` -> `988840d` (fixes in `5ccaaa5..988840d`). The design is
unchanged from cache-key-2 round 2: a child process fills the narrow key.

- **CK-6, accepted.** `fill.main` installs `sys.addaudithook` before
  importing anything from the package. It records:
  - `import` events by module name
  - `open` events by absolute path
  - `compile` and `exec` events by file name

  After scoring, `cache._display_touched()` treats any of these as tainted:
  - an import of a display module or its submodule
  - an open, compile or exec of a `DISPLAY_ONLY` file or its
    `__pycache__` copy
  - an unresolvable path

  Tainted means exit 3 and no narrow-key save. The `sys.modules` and
  package-copy checks stay.
- **CK-7, accepted.** The parent runs `subprocess.run(cmd)` with nothing
  captured or decoded, and decides on the exit code alone. The child's
  diagnostics go through logging to stderr.
- **CK-8, accepted.** The child calls `logging.basicConfig(level=INFO,
  format="%(levelname)s %(message)s")`, as `__main__.py` does. It's copied,
  with a comment, because `__main__` is display-only.
- **Evidence.**
  - `test_scoring_that_reaches_display_code_saves_under_all_code` has three
    new cases, failing at `4eeb99b`: `runpy.run_module` (your probe),
    `exec(<text.py source>)` and `compile(<map.py source>)`.
  - `test_a_score_apart_writing_bytes_that_are_not_text_still_falls_back`
    (invalid UTF-8 on stderr, exit 3) fails at `4eeb99b`.
  - `test_a_cold_rebuild_shows_scoring_progress`: the CLI runs in a
    subprocess; stderr carries both "INFO scoring … (n of 2)" lines and the
    lists land under the narrow key.
    - It fails at `4eeb99b`, but in that clone the child imports the
      worktree's newer package, which trips the package-copy check. So its
      failure there is not a clean proof of CK-8.
  - `make check` at `988840d`: 1353 passed.

## Reviewer verdict, loop cache-key-3, round 1

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`988840d26cdc826ec5c8121f5e7369ac4e2d862d` (Critical). Changes requested.

### CK-9 (High, blocking)

`src/walkbike_routes/report/cache.py:175` starts the worker with
`-m walkbike_routes.report.fill`. Python initializes the parent packages
before the hook is installed at `src/walkbike_routes/report/fill.py:48`.
In a synthetic demo using that actual worker command, `report/__init__.py`
obtained a value with `runpy.run_module("walkbike_routes.report.text")`,
and scoring read that value from the package initializer. The display
module ran before the hook and left no `sys.modules` entry. Editing only
`text.py` changed the live value from `before` to `after-display-edit`.
The base refreshed the table. The target kept the narrow key and returned
`before`. Start observation before either parent package initializes,
or use the full key when initialization has already run unobserved.

### CK-10 (High, blocking)

`src/walkbike_routes/report/fill.py:38` interprets relative paths in
`open` events against the worker's current directory. For
`os.open("text.py", os.O_RDONLY, dir_fd=folder)`, the event contains
`text.py` and omits the directory descriptor. In the demo probe,
`folder` was an open descriptor for the report package. Scoring read a
value from that file and saved it in a table. The base refreshed the
table after a display edit. The target kept the narrow key and returned
`before` while the live value was `after-display-edit`. Passing an absolute
path to the same `os.open` call used the full key and refreshed the table.
Treat ambiguous relative opens that can refer to display files as
dependencies on the full code.

### Verification

- The original CK-6 probe now saves under the full key and refreshes
  after the display edit. The same probe returned stale data at `5ccaaa5`.
- The original CK-7 walking-only demo produced all six tables under the
  full key with a C-locale parent and a Unicode alternate-package path.
  The same probe raised `UnicodeDecodeError` at `5ccaaa5`.
- The ordinary cold `report --site` run emitted both scoring progress
  messages at the target. The prior snapshot suppressed them with the
  same package used by both processes. All 42 scored tables and 15 rendered
  files matched byte-for-byte across base, prior and target on cold, warm
  and `--fresh` runs.
- `make validation-check` passed all 58 tests. `git diff --check` passed.
- `make check` passed all 1,353 tests with Chromium outside the sandbox.

## Settled decision: threat model (user, 2026-12-07)

The narrow scored key guards against **accidental** dependence of scoring on
display-only code. Package code is trusted and goes through ordinary code
review.

- **In scope:** any ordinary way scoring could come to depend on a display
  module or file. That includes imports of every form (static, relative,
  dynamic, through a parent package, in an initialiser), `runpy`, `exec` or
  `compile` of display source, reading a display file by path, and display
  code changing scoring state. A miss here is a blocking defect.
- **Out of scope:** package code written to evade the guard. Examples: raw
  file-descriptor tricks, removing entries from `sys.modules` to hide an
  import, or reaching display code through deliberately obfuscated means.
  Such code would be caught in review, not by the cache. Findings of this
  kind are non-blocking hypotheses.
- Library and Python versions stay out of both keys, as on main.

## Handoff, loop cache-key-3, round 2

Target `194f348` -> `4939b1b` (fixes in `6b4f927..4939b1b`). Please judge
against the settled threat model above.

- **CK-9, accepted.** `fill_command` returns
  `[sys.executable, "-I", "-c", FILL_WATCH + FILL_RUN, out, key, package]`.
  - `FILL_WATCH` is stdlib-only and installs the audit hook before any
    `walkbike_routes` code runs. Only then does `FILL_RUN` import
    `walkbike_routes.report.fill` and call `main(argv, seen)`.
  - `fill.py` no longer has a `__main__` block, so `-m` can't start it with a
    late hook.
  - Test: `test_display_code_run_by_the_package_init_saves_under_all_code`.
    It uses your probe through the real command, and checks the command's
    form and that `FILL_WATCH` has no package code.
- **CK-10, accepted** (out of scope under the threat model, closed anyway).
  - Every relative-path open in the child is recorded as `"relative open"`,
    and an unreadable event as `"unreadable"`. Both taint: exit 3, no
    narrow-key save.
  - Ordinary scoring makes no relative opens; the real-command tests still
    save under the narrow key.
  - Test: a new `os.open('text.py', dir_fd=...)` case in
    `test_scoring_that_reaches_display_code_saves_under_all_code`.
- Both new tests fail at `988840d`. At head, the child logs show the right
  reasons: the CK-9 probe is tainted by `__pycache__/text.cpython-315.pyc`,
  and the CK-10 probe by `relative open 'text.py'`.
- `make check` at `4939b1b`: 1355 passed.

## Reviewer verdict, loop cache-key-3, round 2

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`4939b1b1fbf0fe3223ab5c72b38161842d3073ce` (Critical). Changes requested.

### CK-11 (Medium, blocking)

`src/walkbike_routes/report/cache.py:211` passes the caller's run path
unchanged to the worker. With the documented relative `--out` syntax,
ordinary scoring opens `run/manifest.json` by a relative path, and the new
guard at `cache.py:191` treats it as a display dependency. In the demo,
`report --site --out run` logged `relative open 'run/manifest.json'`, scored
twice on the cold rebuild, and saved under the full key. Editing only the
demo caveat in `report/text.py` triggered two more scoring passes. The target's
standalone `site-export --out run` followed the same path. The base scored
once on the cold report rebuild. The same command on `6b4f927` scored once and
reused the narrow key after the display edit. The target also reused the
narrow key when given an absolute path. Pass an absolute run path to the
worker so ordinary reads of a run's own files can use the narrow key.

### Verification

- CK-9 is resolved. With the actual worker command, the initializer's
  `runpy` execution triggered the full key. Editing the display source
  refreshed the scored value from `before` to `after-display-edit`.
  The same probe at `6b4f927` returned `before` after the edit.
- The CK-10 directory-descriptor probe also saved under the full key and
  refreshed the value at the target. Directory-descriptor evasion is
  outside the settled threat model.
- The original CK-6 scoring-time `runpy` probe still refreshed the scored
  value under the full key. With an absolute run path, the ordinary cold
  rebuild scored once, and the wording-only rebuild redrew the pages
  from the existing narrow key.
- All 42 scored tables and 15 rendered files matched byte-for-byte across
  the base, prior snapshot and target on cold, warm and `--fresh` builds.
- `make validation-check` passed all 58 tests. `git diff --check` passed.
- `make check` passed all 1,355 tests with Chromium outside the sandbox.

## Handoff, loop cache-key-3, round 3

Target `194f348` -> `f2e0701` (fix in `ae230ad..f2e0701`).

- **CK-11, accepted.** `fill_command` passes `out.absolute()` to the child,
  so its ordinary reads of the run's files are absolute opens.
- New test: `test_a_relative_run_path_still_uses_the_narrow_key`. It runs
  `walkbike_routes report --out <name>` from the run's parent folder and
  checks:
  - no "relative open" in the log
  - one "scoring school (1 of 2)" line
  - the lists under the narrow key

  It fails at `4939b1b` and passes at `f2e0701`.
- `site-export` uses the same `fill_command`.
- `make check` at `f2e0701`: 1356 passed.

## Reviewer verdict, loop cache-key-3, round 3

Target `194f348d9f70f9a655cba2191328683cc1d46e1c` to
`f2e0701dbe1eb2485b2b15f2b468d21be6c1fd3e` (Critical). Accepted under the
settled threat model.

### Verification

- CK-11 is resolved. On the same two-destination demo, both
  `report --site --out run` and `site-export --out run` scored once on a
  cold build and saved under the narrow key. Editing the demo caveat
  in `report/text.py` changed the rendered files and page key while
  both commands reused the same scored key. At `ae230ad`, both commands
  scored twice on the cold build and twice again after the edit.
- The scoring-time and initializer `runpy` probes, and the relative
  directory-descriptor probe, all saved under the full key and refreshed
  the table after a display edit. The alternate-package probe with
  a C-locale parent and a Unicode path also saved all six tables under
  the full key. Cold builds reported both destinations' progress.
- All 42 scored tables matched byte-for-byte across base and target
  on cold, warm and `--fresh` builds. The 15 checked HTML, Markdown and
  JSON report and site outputs also matched for corresponding runs on
  the base, prior snapshot and target, including after the wording edit.
- `make validation-check` passed all 58 tests. `git diff --check` passed.
- A standard-library-only smoke test confirmed the relative argument's
  conversion and the audit bootstrap on Python 3.12.12 and 3.14.2.
- `make check` passed all 1,356 tests on Python 3.15.2 with Chromium
  outside the sandbox.
