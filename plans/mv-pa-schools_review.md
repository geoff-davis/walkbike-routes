# Review: mv-pa-schools

## Current state

- Status: complete
- Next action: push to PR #54; merge when the user says so
- Review target: `732d77e` -> `59f69c6`
- Open findings: none (accepted at 59f69c6)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `mv-pa-schools-1`, round 3 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02T04:49Z`

## Handoff, round 1

- Tier: Small. The change is config and a README sentence only: two new
  study configs and no code. It adds, removes or loosens no guard.
- Intended behavior and acceptance criteria:
  - `config/mountain_view_schools.yaml` lists 12 schools:
    - the 7 Mountain View Whisman neighbourhood elementary schools;
    - the district's 2 choice elementary schools, Mistral and Stevenson;
    - the 2 middle schools;
    - Mountain View High.
  - `config/palo_alto_schools.yaml` lists 17 schools:
    - the 10 Palo Alto Unified neighbourhood elementary schools;
    - the 2 choice elementary schools, Ohlone and Hoover;
    - the 3 middle schools;
    - the 2 high schools.
  - Each school has a location, an age range (TK-5 is 4-10, 6-8 is 11-13,
    9-12 is 14-17), walk and bike `access_points` and `car_access_points`,
    each commented with its street and what it is.
  - Neighbourhood schools take their attendance area from the private
    `.local.yaml` (`outlines:`), which is not committed and not for review.
    Choice schools carry a committed `outline` of their whole district, from
    Census TIGER/Line 2025 (public domain), with the download steps in the
    header.
  - Each header says where the entrances and areas come from and what is
    unverified:
    - entrances were drafted from aerial imagery;
    - the Mountain View Whisman elementary areas are traced and approximate;
    - the middle-school split is unverified;
    - Mountain View High's polygon is from 2015-16;
    - Vargas and the Castro/Mistral split are assumptions.
  - Both configs load with their local files, every outline selects exactly
    one shape, and each school's location lies inside its own outline.
  - Both studies run end to end.
  - The settings match `los_altos_schools.yaml`: modes, presets, limits,
    `map` and demand.
  - There is no `overrides:`, because the Los Altos overrides name Los Altos
    streets. There is no `site:` block yet, because the entrances need
    checking first.
- Changed areas and affected producers and consumers: the new configs, and
  the README sentence that names the example school configs. No code or test
  reads these files.
- Pattern inventory: not applicable. There are no class-level fixes.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `make check` | 5c937e8 | 1094 passed, coverage 95.85% | none | implementer |
  | `config.load` both configs, plus `missing_files` | 5c937e8 | loads; nothing missing | none | implementer |
  | outline probe: shapes selected, and whether the location is inside | 5c937e8 | 29 of 29 select 1 shape, location inside | none | implementer |
  | `walkbike-routes run` Mountain View | 5c937e8 | exit 0, 12 schools, report written | none | implementer |
  | `walkbike-routes run` Palo Alto | 5c937e8 | exit 0, 17 schools, report written | none | implementer |

  The reviewer cannot repeat the last three without the git-ignored local
  files. The committed configs alone still parse. Without the local file,
  `config.load(path, local=False)` succeeds, and the neighbourhood schools
  then have no outline.
- Condition inventory: not applicable at Small tier.
- Settled decisions (do not re-report):
  - Entrances are drafts from imagery, to be checked on the ground, as the
    Los Altos ones were at first.
  - Attendance areas and their file paths stay out of the repository.
  - Choice schools count their whole district.
  - Alta Vista High, a continuation school, is left out.
  - Elementary age ranges start at 4 for TK.
- Known limitations and out of scope:
  - The traced Mountain View Whisman boundaries are approximate. Better
    boundaries are wanted from the district.
  - There is no `site:` or publishing until the entrances are checked.
  - Choice schools' district-wide outline overlaps the neighbourhood
    schools' areas, so their figures double-count children with those
    schools. Each config says this beside the school.

## Review, round 1

- Loop: `mv-pa-schools-1`, round 1, Small tier.
- Target: `0e0cda6..5c937e8` (`5c937e86358b32e48a0e9042acb8cdd5a657085b`); handoff read from `6390fda`.
- Verdict: **accepted at `5c937e8`**. No findings.
- Both committed configs load with `local=False`: Mountain View has 12 destinations (9 elementary including the 2 choice schools, 2 middle, 1 high); Palo Alto has 17 (12 elementary including the 2 choice schools, 3 middle, 2 high). All have the requested age bands, school category/purpose, locations, walk/bike access points and car access points. All 171 entrance-coordinate lines carry explanatory comments. Modes, presets, time caps/bands, shorter limits, map start and demand match Los Altos exactly. No overrides or site block is present; publishing defaults to false.
- Each config has exactly two public limiting outlines for its choice schools. Synthetic two-polygon probes of the real outline selector kept exactly the matching NAME polygon for each; configured paths resolve under the expected ignored TIGER folders. Other destinations have no outline when loaded without the private companion, as documented. Headers record the source/draft status and the named boundary/placement assumptions.
- Public-source checks: the intended school names align with the [MVWSD directory](https://www.mvwsd.org/quick_links/staff_directory__contact_us) and [PAUSD directory](https://www.pausd.org/schools). Census's 2025 [elementary-district table](https://tigerweb.geo.census.gov/tigerwebmain/Files/acs25/tigerweb_acs25_sdelm_ca.html) and [unified-district table](https://tigerweb.geo.census.gov/tigerwebmain/Files/acs25/tigerweb_acs25_sduni_ca.html) confirm the exact configured district NAME values. The official [ELSD archive directory](https://www2.census.gov/geo/tiger/TIGER2025/ELSD/) and [UNSD archive directory](https://www2.census.gov/geo/tiger/TIGER2025/UNSD/) list the California 2025 downloads used by the headers. These checks used public HTML only, not downloaded boundary files.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,070 tests passed, 22 deselected, 94.68% coverage). Three existing multiprocessing fork warnings. README's `markdownlint-cli2` hook passed; `git diff --check 0e0cda6..5c937e8` passed. Validation checks not repeated for this config/README-only change.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. The implementer's private 29-shape containment checks and real-study end-to-end runs were not repeated or inspected. Draft gate positions and the settled assumptions were not re-reported as findings; acceptance is based on the committed config, public checks, synthetic selection probes and stated handoff evidence.
- Implementer tree unchanged apart from this entry. Review snapshot removed after the verdict. Acceptance authorizes no commit, push, merge or publication.

## Handoff, round 2

- Tier: Small. This round adds comments only: two config headers, no
  settings changed.
- Intended behavior and acceptance criteria: the user asked for a note that
  better entrance data is needed. Each config header now says that better
  entrance data is wanted, and from where. Both configs still load.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `config.load` both configs | 9964c15 | loads | none | implementer |
  | pre-commit hooks (check yaml) | 9964c15 | passed | none | implementer |

- Settled decisions: as in round 1. The entrances stay as drafted for now.
- Known limitations: as in round 1.

## Review, round 2

- Loop: `mv-pa-schools-1`, round 2, Small tier.
- Target: `482bbc8..9964c15` (`9964c153cab7e39841bd51130c8c2bd7e1fa97a9`); handoff read from `c2ea496`.
- Verdict: **accepted at `9964c15`**. No findings.
- Both config headers now explicitly request better entrance data and identify the schools, the city's Safe Routes to School programme and campus visits as sources. The draft-status and existing assumptions remain stated.
- Both committed configs load with `local=False`. Their parsed YAML is exactly equal to base, and their parsed Study objects equal the base objects using the same source path. This confirms the change is comments only: no setting, location, entrance, age range or publishing choice changed.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,070 tests passed, 22 deselected, 94.68% coverage). Three existing multiprocessing fork warnings. `git diff --check 482bbc8..9964c15` passed. Validation checks not repeated for this comment-only change.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Private attendance-area checks and full runs were not repeated; this round does not change their inputs.
- Implementer tree unchanged apart from this entry. Review snapshot removed after the verdict. Acceptance authorizes no commit, push, merge or publication.

## Handoff, round 3

- Tier: Small. Config only.
- Intended behavior and acceptance criteria: the user asked to publish both
  studies with the entrances as drafted. This supersedes the round 1
  settled decision of no `site:` block. Each config now has
  `site: {publish: true, city: ...}` after `study:`, the same block as
  `los_altos_schools.yaml`: Mountain View for one, Palo Alto for the other.
  Every school already has `category: school`. Credits:
  - the local bikeways layer credits VTA, as in Los Altos;
  - each attendance area credits its source, with "approximate" and
    "unverified" where they apply;
  - the choice-school outlines credit Census TIGER/Line.
- Verification:

  | Command | Revision | Result | Skips | Run by |
  | --- | --- | --- | --- | --- |
  | `config.load` both configs, `study.site` | 59f69c6 | `Site(publish=True, city=...)` for each | none | implementer |
  | pre-commit hooks | 59f69c6 | passed | none | implementer |
  | `run` + `site-export` both studies | 59f69c6 | running | none | implementer |

- Settled decisions: as in round 1, except that publishing is now asked
  for.
- Known limitations: as in round 1. Exports use the draft entrances and the
  approximate Mountain View Whisman areas. The configs' headers say so.

## Review, round 3

- Loop: `mv-pa-schools-1`, round 3, Small tier.
- Target: `732d77e..59f69c6` (`59f69c64d2503163197bfd4737a6c579fa21ee1d`); handoff read from `4a5f345`.
- Verdict: **accepted at `59f69c6`**. No findings. This completes the requested third round.
- Both public configs load with `local=False`: publishing is true, with city `Mountain View` and `Palo Alto` respectively. The existing school categories serialize correctly for all 12 and 17 destinations, and public choice-school outline credits remain present.
- Removing only the added site block makes each parsed YAML exactly equal to base. Resetting only the parsed Study.site field likewise gives equality with base Study objects. No area, destination, age, entrance, routing setting or export guard implementation changed.
- The user's approval to publish with draft entrances, recorded in the round-3 handoff, supersedes the earlier no-site decision. That choice was not reopened. Private bikeway/attendance-area credits were not read or independently verified; their status is taken from the handoff. No real-study rerun or export was performed or inspected in this review.
- Independent detached snapshot checks: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,070 tests passed, 22 deselected, 94.68% coverage). Three existing multiprocessing fork warnings. `git diff --check 732d77e..59f69c6` passed. Validation checks not repeated for this config-only change.
- Privacy exclusions applied from the start: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read.
- Implementer tree unchanged apart from this entry. Review snapshot removed after the verdict. Acceptance authorizes no commit, push, merge or publication.
