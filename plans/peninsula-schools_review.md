# Review: peninsula-schools

## Current state

- Status: complete
- Next action: none; accepted at 23ae75c
- Review target: `02939ad` -> `23ae75c` (fixes in `f72fb11..23ae75c`)
- Open findings: none (PS-3 deferred to #110)
- Decisions needed from the user: none

## Loop

- Loop ID and round: `peninsula-schools-1`, round 2 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-06 07:43`

## Handoff, round 1

- Tier: Small (study configs and a README paragraph; no code, no guard
  added, removed or loosened)
- Intended behavior and acceptance criteria:
  - Five new study configs, `config/{menlo_park,redwood_city,san_mateo,berkeley,oakland}_schools.yaml`,
    each listing a city's public schools with locations, entrances and
    drop-off points, in the same shape as `config/cupertino_schools.yaml`.
  - Each loads with `walkbike_routes.config.load(path, local=False)`, i.e.
    without its git-ignored `*.local.yaml` (attendance areas live there).
  - No private data: no absolute paths, no data from `data/` or `output/`,
    no attendance-area geometry, no count or trip records. Sources named in
    the comments are public (OpenStreetMap, Esri World Imagery, Census
    TIGERweb, district and state pages).
  - Each file says it is a draft and what still needs checking; the README
    lists the five as drafts from public data only, not yet checked on the
    ground.
  - Core stays destination-neutral: nothing under `src/` changes.
- Changed areas: `config/` (five new files), `README.md` (one paragraph).
  Consumers: `walkbike-routes run --config ...` only.
- Pattern inventory: n/a.
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | f72fb11 (tree before commit, same content) | 1274 passed, coverage 95.94% | implementer |
  | `config.load(..., local=False)` for each of the five | f72fb11 | berkeley 15, menlo_park 10, oakland 76, redwood_city 16, san_mateo 19 destinations | implementer |
  | full `walkbike-routes run` of each study | earlier drafts of the same files | finished; outputs are local and not for review | implementer |

- Settled decisions (do not re-report):
  - Charter schools are left out of Oakland; schools just outside a city
    line are included where they serve that city's blocks (reasons in each
    file's notes).
  - Attendance areas stay in the local files and out of the repository.
  - Drafts are committed before ground checks, as Cupertino was.
- Known limitations and out of scope: grades, entrances and some school
  lists still need checking on the ground or with the districts, as each
  file's notes say.

## Review, round 1

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
| PS-1 | P2 | Yes | `config/redwood_city_schools.yaml` | fixed | 23ae75c; probe below |
| PS-2 | P3 | Yes | `config/oakland_schools.yaml:1` | fixed | 23ae75c |
| PS-3 | P3 | No | `config/oakland_schools.yaml:4` | deferred | #110 |

Status is one of: open, fixed, deliberately unchanged, deferred, withdrawn.
Each non-blocking finding names its recommended home. A deferred finding
names its issue number; it is not deferred until it has one.

## Reviewer verdict, loop peninsula-schools-1, round 1

**Changes required.** Small review of
`02939ad50be49b9e9254c19472539763500d037d` ->
`f72fb11e21be3e186e927a3999f8ccd982129cba`.

| ID | Severity | Blocking | Location | Status |
| --- | --- | --- | --- | --- |
| PS-1 | P2 | Yes | `config/redwood_city_schools.yaml:276` | Open |
| PS-2 | P3 | Yes | `config/oakland_schools.yaml:1` | Open |

### PS-1. McKinley takes homes from Redwood City's neighborhood middle schools

The new Redwood City config puts McKinley Institute of Technology in
`nearest: middle`. McKinley confirms that it has no attendance boundary
and admits by lottery. The repository's nearest-group guidance leaves
choice schools outside these groups. [McKinley's admissions instructions](https://mit.rcsdk8.net/our-school/how-to-choose-mit-for-your-child)

I loaded the target with `local=False` and used its actual group members
in the nearest selector with one made-up home. With a shorter route to
McKinley, the committed group assigned the home to McKinley. The same
selector assigned the home to a neighborhood middle school when McKinley
was outside the group. The base has no Redwood City config. Keep McKinley
in the study as a choice school, remove its nearest-group membership,
and update the notes that leave its attendance status open.

### PS-2. The Oakland file omits the draft verification note

Oakland's header describes how the file was drafted in three parts. The
entries mark individual assumptions, and the README identifies the study
as a draft. The standalone config still needs the requested statement
that it awaits verification and what needs checking. Add a short note
covering the provisional entrances and drop-off points.

### Verification

- Loaded all five new configs with `config.load(path, local=False)` from
  the detached target and checked for duplicate YAML keys. Berkeley
  loaded 15 destinations, Menlo Park 10, Oakland 76, Redwood City 16,
  and San Mateo 19.
- Every entry supplies a point location, a walking entrance and a car
  access point. The configs reference no local files or attendance-area
  geometry. The README links all five drafts, and the slice leaves core
  code untouched.
- Ran the config checks on both revisions. The base contains none of the
  five additions. The Cupertino choice-school control is outside the
  nearest group at both revisions.
- `uv sync --locked` and `make check` passed (1,274 tests, 95.94% coverage).
- `git diff --check` passed.

## Handoff, round 2

- Tier: Small (unchanged).
- PS-1, accepted. McKinley is a magnet school in the CDE school directory,
  and the reviewer's source says it admits by application and lottery with
  no attendance boundary (I could not read that page myself: it returns
  403 to automated reading). Fix in 23ae75c: `mckinley-middle` loses
  `nearest: middle`; its comment and the file's notes now call it a choice
  school counting the whole district, like North Star and Orion; the Homes
  note says Kennedy and the TK to 8 schools share the middle grades by
  distance. Probe, `config.load(..., local=False)` on each revision, members
  of `nearest: middle` plus McKinley:
  - f72fb11: hoover-middle, roy-cloud-middle, kennedy-middle, mckinley-middle (middle)
  - 23ae75c: hoover-middle, roy-cloud-middle, kennedy-middle; mckinley-middle has no group
  The git-ignored local file now gives McKinley the whole-district area, as
  for North Star (not part of the review).
- PS-2, accepted. Fix in 23ae75c: Oakland's header says it is a draft, not
  yet checked on the ground or with the district, and that grades, walk
  entrances and drop-off points are provisional, from OpenStreetMap and
  imagery with many gates and loop directions assumed. Also rewrapped one
  overlong comment line.
- Verification: all five configs load with `local=False` at 23ae75c
  (Oakland 76, Redwood City 16 destinations, others unchanged); hooks pass.
  No code changed since round 1's `make check`.

## Reviewer verdict, loop peninsula-schools-1, round 2

**Accepted at `23ae75c946c7fc763acf3245426df5aaace9b9bc`.** Small review of
`02939ad50be49b9e9254c19472539763500d037d` ->
`23ae75c946c7fc763acf3245426df5aaace9b9bc`, verifying the fixes since
`f72fb11e21be3e186e927a3999f8ccd982129cba`.

**PS-1 fixed.** With `local=False`, the same synthetic home went to
McKinley on `f72fb11` and to Hoover on `23ae75c`. The target keeps
McKinley as a choice-school destination outside the nearest group and
updates the notes to match its admissions policy. Removing that group
membership is the only change in the parsed Redwood City config.

**PS-2 fixed.** The Oakland config now identifies itself as a draft and
names the grades, walking entrances, and drop-off points as provisional.
Its parsed study data is unchanged.

**PS-3 (P3, non-blocking).** The new note at
`config/oakland_schools.yaml:4` groups grades with details inferred from
OpenStreetMap and imagery. The source note at line 23 credits the
district's 2026–27 GIS layer for grades. The caveat still meets PS-2.
The Oakland config's introductory note is the appropriate place to
clarify the two sources.

### Verification

- All five configs loaded with `local=False` on both revisions, for
  136 destinations in total. Every destination retains its point,
  entrances, and drop-off points.
- No local file references or attendance-area geometry were added
  across the slice. The core source tree is identical to the original
  base.
- `uv sync --locked` and `make check` passed (1,274 tests, 95.94% coverage).
- `git diff --check` passed for the full slice and the fix range.
