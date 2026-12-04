# Review: keep-routes

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `0dde428` -> `5100a4c`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `keep-routes-1`, round 1 of at most 2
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

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
