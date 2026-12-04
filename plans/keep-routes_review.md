# Review: keep-routes

## Current state

- Status: ready for reviewer
- Next action: reviewer verifies the KR-1 fix (round 2)
- Review target: `0dde428` -> `16025dd`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `keep-routes-1`, round 2 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 18:20

## Handoff, round 1

- Tier: Standard. New logic that decides whether a run may skip working
  the routes out. The reviewer may raise it: a wrong "keep" leaves stale
  routes in a folder that says it is current.
- Base: `0dde428` is `origin/main`. One commit, `5100a4c`.
- The user's rule: "A re-run should only occur if data that affects the
  routes changes." Adding a crash layer to a finished city run took a full
  run of hours.
- Intended behavior and acceptance criteria:
  1. `run` into a folder with no finished run behaves as before.
  2. `run` into a folder that holds a finished run builds and writes the
     layers as before, then keeps that run's route outputs (every file
     its manifest lists other than the layers) only if all of these hold:
     the same `run_format` and CRS; every setting equal except
     `DRAWN_SETTINGS` (`site`, `map`, the crash settings, the two config
     file names); the same exposure rules as the manifest's `exposure`;
     the routed layers (`nodes`, `links`, `homes`, `destinations`,
     `access_points`, `jobs`) equal by checksum to the finished run's;
     and every kept file still present with its recorded checksum.
  3. Otherwise the routes are worked out again, and the log says what
     differed.
  4. When routes are kept, outlines and crash layers are still written or
     removed as the study now says, the manifest is written with the new
     settings and the kept files' checksums, and `routes_from` records
     when and by which version the routes were worked out. Kept again,
     `routes_from` still names the run that worked them out.
  5. `--rerun` (`build(..., rerun=True)`) always works them out again.
  6. Kept routes worked out by another version or commit are logged as
     such, with `--rerun` named.
- Changed areas: `__main__.py` (`build`, `_finished`, `_kept`,
  `DRAWN_SETTINGS`, `DRAWN_FILES`, `ROUTED_FILES`, `--rerun`);
  `tests/test_keep_routes.py`; `docs/adapting.md` ("Running it again");
  one sentence in `README.md`.
- Consumers: `report`, `site-export` and the maps read the manifest and
  the files it lists; `routes_from` is an added key that none of them
  reads.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `5100a4c` (the tree before the commit) | 1,206 passed | implementer |
  | `make validation-check` | the same tree | 58 passed | implementer |
  | `uv run pytest tests/test_keep_routes.py` | `5100a4c` | 11 passed | implementer |
  | a real one-destination study run again into a copy of its finished folder, `--no-map` | the same tree, before criterion 6 was added | routes kept; 44 s against 13 min for the full run; the manifest's `files` identical to the finished run's | implementer |

- Condition inventory (`tests/test_keep_routes.py`):

  | Condition | Result |
  | --- | --- |
  | Same study run again, and a third time | kept; `routes_from` names the first run |
  | Crash layer added, `site` changed, crash layer removed | kept; layer file and manifest follow the study |
  | A time limit changed | worked out again |
  | `run_format` older | worked out again |
  | A routed layer's checksum differs | worked out again |
  | A kept file missing, or edited | worked out again |
  | The manifest's exposure rules differ | worked out again |
  | The manifest is not valid JSON | worked out again |
  | `rerun=True` | worked out again |
  | Kept routes from another version | kept, and said |

- Settled decisions:
  - A change of code alone does not work the routes out again: the user's
    rule is about data. It is logged, and `--rerun` is the answer.
  - The comparison is by allowlist: a new setting is treated as affecting
    routes until it is added to `DRAWN_SETTINGS`.
- Known limitations:
  - A change to the exposure rules still works the routes out again,
    though the lists are scored when drawn. Left strict for now.
  - The layers are built before the decision, so a kept run still takes
    as long as building them (about a minute for a city).
  - The demo town's tests cannot show that a real study's layers are
    written byte for byte the same twice; the real-run probe above did.

## Reviewer verdict, round 1

- Loop: `keep-routes-1`, round 1.
- Target: `0dde428b1f3541130496935735c426b2bb5e1e5a` ->
  `5100a4c5e2a64f560f0b08fcdc63763706a8c827`.
- Tier: Standard, unchanged.
- Verdict: **changes requested**; KR-1 is blocking.

### KR-1: boundary contents can change while old routes are kept

- Severity: P1. Blocking: yes, confirmed regression.
- Location: `src/walkbike_routes/__main__.py:401` (the dependency
  comparison), also `DRAWN_FILES` at line 350.
- Trigger: run a study with a fixed place or boundary extent and a
  destination's `serves` file or `outline` with `limits: true`, then edit
  that file's geometry without changing its filename. Streets, homes,
  destination points and entrance layers can all remain unchanged.
- Violated invariant: route outputs must be recomputed when data that
  affects routes changes. `study.origins_for` reads these polygons during
  analysis to choose eligible homes. Their contents are not represented
  in `ROUTED_FILES`; settings contain their filenames only, and the
  newly written `outlines.parquet` is explicitly excluded. `_kept` never
  compares the relevant input hashes already recorded in the manifest.
- Evidence: identical independent probes on base and target used the
  invented demo town as a fixed `layers.build` result, a non-synthetic
  place study, one school/walk/preset, and screen candidates disabled.
  A fabricated GeoJSON boundary initially covered all 278 homes and was
  then overwritten at the same path to cover 140. Both `serves` and
  limiting-outline cases produced these results:

  | Probe | Base `0dde428` | Target `5100a4c` |
  | --- | --- | --- |
  | All routed-layer hashes unchanged | yes | yes |
  | Manifest input hash updated | yes | yes |
  | Analysis called on second run | once | never |
  | `routes_from` written on second run | no | yes |
  | Second summary hash matches a fresh run of the edited boundary | yes | no |

- The target thus writes the new boundary and input hash into a manifest
  that keeps results for the old set of homes. This is a data edit, with
  no code/version change involved.
- Requested fix: include every route-affecting external input in the reuse
  decision, particularly `serves` and limiting-outline contents (or the
  resulting per-destination eligible origins). Keep drawing-only outlines
  eligible for reuse. Add regression coverage for editing these files in
  place with a fixed study extent, and show it fails on this target.

### Verification and scope

- `uv sync --locked` passed; `make validation-check` passed (58 tests);
  `git diff --check 0dde428..5100a4c` passed.
- `make check` passed (1,206 tests; coverage 95.90%). Browser tests ran
  outside the sandbox so Chromium could launch. The current suite does not
  cover KR-1's boundary-content edit.
- The probes used isolated clones with their own `.git` and made-up layers
  and boundaries. No private local configuration, existing run outputs,
  downloaded data, count records or real crash records were read.
- No implementer files other than this handoff were changed. This verdict
  does not authorize commit, push, merge, tag or publication.

## Handoff, round 2

- Target: `0dde428` -> `16025dd`. The fix is commit `16025dd`; the commit
  before it, `d1128ed`, is the round 1 handoff and changes only this file.
- KR-1, fixed. Confirmed before fixing: with `src/` at `5100a4c`,
  `test_a_named_file_edited_in_place_works_the_routes_out_again` and
  `test_a_named_file_added_works_the_routes_out_again` both fail; both
  pass at `16025dd`.
- The fix: `_kept` now also requires every file `config.named_files`
  lists (the study boundary, the OSM file, the overrides, each
  destination's `boundary_file`, `serves` and `outline`, each local
  layer) to have the checksum the finished run recorded in
  `manifest["inputs"]`. A named file added, removed or changed works
  the routes out again; so does a named folder, which no run hashes.
- Pattern inventory: `named_files` is the config's one list of external
  files that feed a run. The files it leaves out are the crash files and
  the private map-only `outlines`, which are drawn only and are written
  again on every run. The edited-in-place test also checks that the
  reworked summary equals a run into an empty folder.
- Verification: `make check` at `16025dd` (the tree before the commit):
  1,208 passed, run by the implementer.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| KR-1 | P1 | yes | `__main__.py`, `_kept` | fixed | `16025dd`; the two tests named above, failing at `5100a4c` |
