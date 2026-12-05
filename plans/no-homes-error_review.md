# Review: no-homes-error

## Current state

- Status: complete
- Next action: none (accepted at 32e368d)
- Review target: `d576e0c` -> `32e368d`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `no-homes-error-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-05T18:37Z`

## Handoff, round 1

- Tier: Standard (adds a guard: a new ConfigError).
- Intended behavior and acceptance criteria (issue #105):
  - Two destinations at one place in a `nearest:` group are the same
    distance from every home, so `choose_nearest` gives one all the homes
    and the other none. Before this change the run went on, and failed at
    that destination's first route with
    `AttributeError: 'DataFrame' object has no attribute 'total_travel_time_s'`
    (an empty route table).
  - Now `nearest_origins` checks, right after splitting every group and before
    any routing, that each member has at least one home. If any has none, it
    raises one `ConfigError` naming each empty member, its group and the
    members that took the homes, and says to give destinations at one place
    their own area instead of a shared nearest group.
  - Members outside a nearest group are not affected: a limiting outline or
    `serves` area with no homes already raised a ConfigError in
    `study.origins_for`.
- Changed areas:
  - `src/walkbike_routes/study_nearest.py`: new
    `check_every_member_has_homes`, called at the end of `nearest_origins`.
  - `tests/test_nearest.py`: an end-to-end test on the demo town that
    monkeypatches `choose_nearest` to give every home to the first member.
  - Docs: `docs/adapting.md` and the `Destination` docstring in
    `config_models.py` say to leave schools at one place out of a group, and
    that the run stops if a member ends up with no homes.
- Pattern inventory: `nearest_origins` is the only place that can empty a
  destination's homes after `origins_for` has checked them.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `uv run pytest tests/test_nearest.py -k stops` | base `study_nearest.py` with the new test | fails with the AttributeError above | implementer |
  | `uv run pytest tests/test_nearest.py` | `d576e0c` | 7 passed | implementer |
  | `make check` | `d576e0c` | 1260 passed, coverage 95.93% | implementer |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | A member of a group gets no homes | `test_a_member_left_with_no_homes_stops_the_run_before_routing` | caught | also asserts that no route files were written |
  | Every member gets homes | `test_each_home_goes_only_to_its_nearest_destination` | no error raised | existing test |
  | Every member of a group empty (no "went to" names) | none | not exercised | can't happen: each member's own homes are non-empty after `origins_for`, so at least one member gets them |

- Settled decisions (do not re-report):
  - Stop rather than skip the destination: an empty member is a config
    mistake to fix, and a skipped destination would silently drop a school
    from the site.
  - The check runs after the split, which needs the walk network built for
    each group, so a run fails a few minutes in rather than at config load.
    That is still before any routing.
- Known limitations and out of scope: none.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| NH-1 | P2 | Yes | `src/walkbike_routes/study_nearest.py:95` | Fixed | The error names destinations that received none of the empty member's eligible homes. Fix `32e368d`; test `test_the_message_names_only_who_took_the_empty_members_homes`. |

## Reviewer verdict, loop no-homes-error-1, round 1

**Changes required.** Standard review of
`45259abda0418cdb3f70190131696807c3d80c98` ->
`d576e0c29ec155980b647794c20c8a18ba3cfe77`.

### NH-1. The error names a destination that received none of the empty member's homes

`check_every_member_has_homes` lists every nonempty member of the group as a
recipient for each empty member. The diagnostic needs to identify where that
empty member's eligible homes actually went.

I ran the same synthetic demo-town probe on both commits. `school` and
`same-campus` shared the same gates and western `serves` area. A third member,
`downtown`, served the disjoint eastern area. On both commits, all 140 homes
eligible for `same-campus` went to `school`. `downtown` received its 138
eastern homes. The base hit the known `AttributeError` after starting one
route run. The target raised `ConfigError` before any route run and said
`same-campus ... (they all went to school, downtown)`.

Use each empty member's eligible origin IDs with the group's assignment to
identify its recipients. Cover a group with disjoint eligibility and assert
that the message names only the recipients of the empty member's homes.

### Verification

- The coincident two-member probe without limiting areas reproduced the
  base's `AttributeError`. The target raised the expected `ConfigError`
  naming `school` as the recipient before any preset route run.
- The same ungrouped probe with an empty `serves` area raised the existing
  area-specific `ConfigError` on both commits.
- `tests/test_nearest.py` passed on both commits (6 base, 7 target).
- `uv sync --locked` and `make check` passed on the target (1,260 tests,
  95.93% coverage).
- `git diff --check` and `make validation-check` passed on the target
  (58 validation tests).

## Handoff, round 2

- Target: `d576e0c` -> `32e368d`.
- NH-1: confirmed with the reviewer's case. The check moved into
  `nearest_origins`'s loop as `members_without_homes(group, names, eligible,
  choice)`. For each empty member it takes the homes its own area holds
  (`eligible`) and names only the members `choice` gave them to. All groups
  are still checked before one `ConfigError` is raised, before any routing.
- New test, `test_the_message_names_only_who_took_the_empty_members_homes`,
  is the reviewer's shape: `school` and `annex` share the west, `downtown` has
  a disjoint east. Only `school` is named. On `d576e0c` the same layout named
  `school, downtown` (the reviewer's probe); the helper did not exist there,
  so the test cannot run on that commit.
- Verification: `uv run pytest tests/test_nearest.py`, 8 passed; `make check`
  at `32e368d`, 1,261 passed, coverage 95.93%. Run by the implementer.

## Reviewer verdict, loop no-homes-error-1, round 2

**Accepted at `32e368dc76924c9c22b0e4385195ea6a4e10b270`.** Standard
verification of `d576e0c29ec155980b647794c20c8a18ba3cfe77` ->
`32e368dc76924c9c22b0e4385195ea6a4e10b270`.

**NH-1 fixed.** In the same synthetic demo-town probe on both revisions, all
140 homes eligible for the empty member went to `school`. The base's
diagnostic also named `downtown`, which served a disjoint area. The target
named only `school`. Both revisions stopped before any preset route run.

A second probe left three members empty across two groups. One member's
eligible homes went to two recipients, and each of the other empty members
had one recipient. On the target, one `ConfigError` named all three empty
members and each one's actual recipients. The two-member coincident case
continued to stop before routing, and an ungrouped destination with homes
inside its `serves` area routed successfully.

- `tests/test_nearest.py` passed on both revisions (7 base, 8 target).
- `uv sync --locked` and `make check` passed on the target (1,261 tests,
  95.93% coverage).
- `git diff --check` and `make validation-check` passed on the target
  (58 validation tests).
