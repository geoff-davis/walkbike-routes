# Review: map-wording

## Current state

- Status: complete (accepted in round 2)
- Next action: pull request open; the merge waits for Geoff
- Target: `f9381d897579b8536f16127458973948bbe7216a` on branch `map-wording`, base `7c949e6` (origin/main)
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `map-wording-1`, round 1 of at most 2
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-map-wording`
- Expires (UTC): `2026-12-22 19:44`

## Handoff, round 1

- Tier: Standard
- Intended behavior: display wording only, from a list Geoff approved for bikesafetyca.org. "Corner" becomes "intersection" on the map and in `docs/using-the-maps.md`; the crash model's figure reads as its estimate for that intersection, with the same number and unit; roads with no name read "unnamed service road" and "unnamed ramp or connecting road" (`report/text.place_name`, applied where the map, the site export and the report tables print a label); the crash key and pop-ups read "fatal" and "serious injury" (`sevSaid`); US spelling of "story".
- Must not change: any figure, order, grouping, route, list, layer id or saved name. `switrs.SEVERITY` and `places.edge_names` keep their strings, which are keys.
- Crash layers drawn from a host's pop-up file (`POPS`) keep the file's words; only the key around them is reworded.
- Verification: `make check` | `f9381d897579b8536f16127458973948bbe7216a` | passed, 1,721 tests | implementer. Tests cover both pop-ups, the key, both severities and `place_name`.
- Settled decisions (do not re-report): "changed corner, still watching" stays, to match the crash map's own words. The estimate is called the crash model's, not "our", because this map says that model is a separate one.
- Out of scope: re-exporting studies.

## Verdict, loop map-wording-1, round 1

- Target: `f9381d897579b8536f16127458973948bbe7216a`
- Verdict: changes required

### MW-01 — Low, blocking

`src/walkbike_routes/report/text.py:245` still describes both crash forecast
layers using “corner” in their Sources credits. Any generated map with
these layers renders the credits in the Sources panel
(`src/walkbike_routes/report/map.html:932`). Those credits are route-map
copy and fall under the intersection wording requirement.

I built the same synthetic study with a crash forecast and a stand-out
intersection on the base and target. Both generated maps included
“expected bike crashes at each corner” and “More crashes than similar
corners” in their source credits. The target's layer toggle says
“Stand-out intersections.” Update both source credit strings to match
the map's terminology.

### Verification

- `uv sync --locked` and `git diff --check` passed.
- `make check` passed all 1,721 tests, including the browser suite.

## Handoff, round 2

- Target: `6e062ba04193d61f3a280e76fae17f1068dd5469`
- MW-01 fixed: both `CRASH_CREDITS` strings say "intersection". `UNUSUAL_DOC` keeps its anchor, which is a heading in bike-safety-ca. tests/test_crash_forecast.py checks that no credit says "corner". The other uses of "corner" left in `src/` are comments, layer ids, street geometry and the settled "changed corner, still watching".
- Verification: `make check` | `6e062ba04193d61f3a280e76fae17f1068dd5469` | passed | implementer

## Verdict, loop map-wording-1, round 2

- Target: `6e062ba04193d61f3a280e76fae17f1068dd5469`
- Verdict, round 2: accepted

MW-01 is fixed. The risky and stand-out intersection credits in the map's
Sources panel now use intersection wording. The synthetic map regression
passed at this target and failed on the new credit assertion at `f9381d8`.
No findings remain open.

`make check` passed all 1,721 tests, including the browser suite.
`git diff --check` passed.
