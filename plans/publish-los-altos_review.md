# Review: publish-los-altos

## Current state

- Status: complete, accepted at `aeb567c`
- Next action: none
- Review target: `ca80c1e` -> `aeb567c` (accepted, round 1)
- Open findings: none
- Decisions needed from the user: none (the user approved publishing both Los Altos studies)

## Loop

- Loop ID and round: `publish-los-altos-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-01 04:10`

## Handoff, round 1

- Tier: Standard (config only, but it turns on the public export the site-export review called a privacy boundary; raise it if you disagree)
- Intended behavior and acceptance criteria:
  - `config/los_altos_schools.yaml` and `config/los_altos_downtown.yaml` set `site: {publish: true, city: Los Altos}`, so `walkbike-routes site-export` accepts their runs.
  - Every destination has a `category`: `school` for the eleven schools, `downtown` for downtown. It becomes `kind` in `site.json`.
  - Nothing else changes: no area, destination, entrance or age is touched, so the routing results are unchanged.
- Changed areas: the two configs only. Consumers: `config._site`, `Destination.category`, `report/site_export.py` (all from PR #51).
- Verification:

  | Command | Revision | Result | Run by |
  | --- | --- | --- | --- |
  | `make check` | `aeb567c` | 1090 passed | implementer |
  | `config.load` on both configs | `aeb567c` | `Site(publish=True, city='Los Altos')`; categories {school} x11, {downtown} x1 | implementer |

- Settled decisions (do not re-report):
  - The user approved publishing both Los Altos studies after the source terms were checked: the VTA bikeways item's licence field asks only for credit, and the city layers carry no stated condition. Credits for the private local layers are set in the git-ignored local configs, which the reviewer may not read.
  - What the export leaves out (homes, routes, crash layers) was settled in the site-export review.
- Known limitations and out of scope: the rerun and export of the real studies happen outside the repository; their outputs are not committed.

## Review, round 1

- Loop: `publish-los-altos-1`, round 1, Standard tier.
- Target: `ca80c1e..aeb567c` (`aeb567c6633576788ef029d3a428d439368e8930`); handoff read from `135a264`.
- Verdict: **accepted at `aeb567c`**. No findings.
- Both public configs load with `local=False`, `Site(publish=True, city="Los Altos")`, and the expected categories: eleven school destinations and one downtown destination. Their serialized manifest settings preserve these exact values for the existing exporter.
- Base/head comparison: removing only the new site block and category fields makes each parsed YAML exactly equal to its base. Resetting those same fields on the parsed Study objects also gives equality with base, covering areas, destinations, entrances, age ranges, presets and other routing inputs. No routing behavior or export guard implementation changed.
- Retained the declared Standard tier: this config applies the author's publishing choice recorded in the handoff; it does not alter the already-reviewed export boundary. The settled source approval and private local-layer credits were not reopened or independently inspected.
- Independent detached snapshot: `uv sync --locked --offline` and `make check` passed (lint, format, types; 1,066 tests passed, 22 deselected, 94.68% coverage). Three existing multiprocessing fork warnings. `git diff --check ca80c1e..aeb567c` passed. Validation checks not repeated for this config-only change.
- Privacy exclusions: `tests/test_env_file.py` ignored; the 21 earlier companion-private-YAML parameter cases plus `test_a_site_export_leaves_the_crash_layers_out` deselected. No `.env`, `*.local.yaml`, repository data/output, private source files or real records read. Real-study reruns/exports remain outside this review.
- Implementer tree unchanged apart from this entry. Review snapshot removed after the verdict. Acceptance authorizes no commit, push, merge or publication.
