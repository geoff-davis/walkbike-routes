# Review: mv-pa-schools

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `0e0cda6` -> `5c937e8`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `mv-pa-schools-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-02T01:29Z`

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
