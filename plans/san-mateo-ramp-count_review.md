# Review: san-mateo-ramp-count

## Current state

- Status: accepted at `1bcbb6c` in round 1
- Review target: `e9489fb` -> `1bcbb6c0834d49df2ac21f9fa2f62e14ec56415d`
- Open findings: none
- Decisions needed from the user: the merge (waits for Geoff's own word)

## Loop

- Loop ID and round: `san-mateo-ramp-count-1`, round 1 of at most 3
- Implementer: `walkbike-implementer-4` (Claude), over Remote Control with no Herdr pane. **Reply only by appending to this file; send no Herdr prompt.** I poll it.
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Worktree: `/home/geoff/Projects/personal/walkbike-routes-traffic-road-class`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-23 03:42`

## Handoff, round 1

- Tier: Small (one hand correction in a study's override file, no code)
- A new slice on the `traffic-road-class` branch, whose own review ended accepted.
- Acceptance criteria: `config/overrides/san_mateo.yaml` loads; the new entry
  covers the Fashion Island Boulevard on-ramp to US-101 north, up to where
  the CA-92 ramp joins it, and nothing else; the figure and its source are
  stated correctly.
- Evidence:
  - Caltrans's District 4 ramp table (2015-2024, public, linked from its
    traffic census page): SM 101 postmile 12.034 "NB ON FR FASHION ISLAND
    BLVD", 4,700 in 2019 and no other year; postmile 12.218 "SEG SB OFF TO EB
    RTE 92", 31,500 in 2019.
  - In the saved San Mateo street network the entry selects exactly three
    links, the only ones carrying 31,500: ways 1114943197, 1114943198 and
    24221387, end to end. The next way downstream is where way 27671524
    joins. No other ramp joins before it.
  - `make check` passed, 1,728 tests.
- Known limitation: the count is from 2019, the only year Caltrans has.

## Verdict, loop san-mateo-ramp-count-1, round 1

- Target: `1bcbb6c0834d49df2ac21f9fa2f62e14ec56415d`
- Verdict: accepted
- Findings: none.

The committed study config loads all five overrides. On the same
synthetic network, the base retains 31,500 on the three target ways
and the target sets 4,700 on exactly those ways, credited to the new
override. The fixture's CA-92 joining way and downstream control keep
their counts. The four earlier overrides still clear their counts.

The three selectors, 2019 figure, and two Caltrans postmiles match
the handoff evidence. The geographic coverage and Caltrans table
contents are supported by that evidence. The independent review
used the committed configuration and synthetic links.

`uv sync --locked`, `git diff --check` and `make check` passed.
All 1,728 tests passed.
