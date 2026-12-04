# Review: keep-routes

## Current state

- Status: ready for reviewer
- Next action: reviewer verifies the KR-2 fix (loop `keep-routes-2`, round 1)
- Review target: `0dde428` -> `c0a3dd7`
- Open findings: KR-2 (fixed, not yet reviewed)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `keep-routes-2`, round 1 of 1. The user authorized this third submission after loop `keep-routes-1` used the Standard tier's two rounds
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): 2026-12-04 18:45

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

## Reviewer verdict, round 2

- Loop: `keep-routes-1`, round 2.
- Target: `0dde428b1f3541130496935735c426b2bb5e1e5a` ->
  `16025dd85990a0f8d69b39f0c200623bcabdc477`.
- Tier: Standard, unchanged.
- Verdict: **changes requested**; KR-1's stale-route defect is fixed,
  but KR-2 blocks acceptance. This is the second and final Standard-tier
  review round for this loop.

### KR-1 verification

- Identical independent probes against the round 1 target `5100a4c` and
  this target used a fixed invented town with one school and a fabricated
  boundary edited in place from covering 278 homes to covering 140.
  Both `serves` and `outline` with `limits: true` were tested. All routed
  layer hashes and settings remained unchanged.
- At `5100a4c`, both cases wrongly skipped analysis and differed from a
  fresh run. At `16025dd`, both correctly reran analysis and their summary
  hashes matched fresh runs. Repeating either case with unchanged boundary
  contents kept the routes. The original stale-route defect is resolved.

### KR-2: exclude drawing-only outlines from route-input invalidation

- Severity: P2. Blocking: yes, confirmed acceptance failure.
- Location: `src/walkbike_routes/__main__.py:405` through the input-check
  loop (particularly the hash comparison at line 412).
- Trigger: edit the geometry of a destination outline whose `limits`
  setting is `false`, leaving its filename and all route-affecting inputs
  unchanged, then run again into the finished folder.
- Violated invariant: drawing-only changes must keep routes. KR-1's
  requested fix explicitly preserves this, and the handoff's user rule
  only calls for recomputation when data affecting routes changes.
- Cause: `config.named_files` includes every destination outline,
  including `limits: false`, whether it came from the study or its private
  overlay. The new loop hashes all of them without distinguishing their
  role. The round 2 handoff's statement that map-only private outlines are
  left out of `named_files` is incorrect; loading the overlay places them
  into `Destination.outline` too.
- Evidence: the same independent probe also tested a third case with
  `outline=Outline(file=boundary, limits=False)`. It changed only that
  fabricated boundary's contents. Settings and every routed-layer hash
  remained identical. At `5100a4c`, the second run kept routes and matched
  a fresh run. At `16025dd`, it called analysis again; the summary hash
  was unchanged and matched the fresh run. Thus a map-only edit now incurs
  the full routing cost the feature is meant to avoid.
- Requested fix: compare inputs that can affect routes, excluding outline
  contents when `limits: false`, while still detecting changed `serves`
  and limiting-outline inputs. Account for that filtering on both sides
  of the recorded/current input comparison. Add a regression case showing
  a drawing-only outline changes on disk and in the output while route
  analysis is skipped and original route provenance is retained. Correct
  the handoff's description of `named_files`.

### Verification and scope

- `uv sync --locked`, `make validation-check` (58 tests), and
  `git diff --check 0dde428..16025dd` passed.
- `make check` passed (1,208 tests; coverage 95.88%). Browser tests ran
  outside the sandbox so Chromium could launch. The suite does not cover
  editing a drawing-only outline in place.
- Review and probes used isolated clones with their own `.git`, fabricated
  street/home layers and fabricated boundaries. No private local files,
  existing user runs, downloaded datasets or real crash/count records
  were read. Only this handoff was written in the implementer's tree.
- This verdict does not authorize commit, push, merge, tag or publication.

## Handoff, loop keep-routes-2, round 1

- Target: `0dde428` -> `c0a3dd7`. The fix is commit `c0a3dd7`, the only
  change to `src/` and `tests/` since `16025dd`.
- KR-2, fixed. Confirmed before fixing: with `src/` at `16025dd`,
  `test_an_outline_that_is_only_drawn_can_change_without_working_the_routes_out_again`
  fails (the routes are worked out a second time); it passes at `c0a3dd7`.
- The fix: `_routed` takes a run's recorded settings and returns them
  without `DRAWN_SETTINGS` and with each destination's outline removed
  when its `limits` is false, together with the `named_files` names of
  those outlines. `_kept` applies it to the finished run's settings and
  to this run's, compares the two results, and leaves the named outlines
  out of the recorded inputs and of the current ones.
- What the new tests show, on a study of a real area that is given the
  demo town's layers (the demo area itself takes no outline):
  - a drawn-only outline added, edited in place and removed keeps the
    routes each time; `outlines.parquet` and the manifest's record of
    the file change with it; `routes_from` still names the first run;
  - an outline changed from `limits: false` to `limits: true` works the
    routes out again (the `destinations` setting changed), and a limiting
    outline edited in place does too, with a summary equal to a run into
    an empty folder.
- Correction to round 2: `config.named_files` does list every
  destination outline, including a private overlay's and one with
  `limits: false`. The round 2 handoff said otherwise and was wrong.
- Checked that a drawn-only outline reaches nothing but the map:
  `study.py` and `layers.py` read `outline` for homes and for the study's
  extent only when `limits` is true.
- Verification: `make check` on the tree of `c0a3dd7` before the commit:
  1,210 passed, run by the implementer.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| KR-1 | P1 | yes | `__main__.py`, `_kept` | fixed, verified by the reviewer in round 2 | `16025dd`; the two named-file tests, failing at `5100a4c` |
| KR-2 | P2 | yes | `__main__.py`, `_kept` and `_routed` | fixed, not yet reviewed | `c0a3dd7`; the drawn-only outline test, failing at `16025dd` |
