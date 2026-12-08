# Review: deps-2026-12

## Loop

- Loop ID and round: `deps-2026-12-1`, round 1 of 1 (Small)
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer-2` (Codex), pane `wG:p5`
- Expires (UTC): `2026-12-08 03:09`

## Handoff, round 1

- Target: `2f0d78f` -> `c25192d`, branch `deps-2026-12`. It replaces
  Dependabot's #113, which will be closed as superseded.
- **Change.** Five updates, locked again on current main with
  `uv lock --upgrade-package <pkg>==<ver>`:
  - geopandas 1.2.0 -> 1.2.1
  - httpx 0.28.1 -> 0.29.0
  - pandas 3.1.1 -> 3.1.2
  - pandas-stubs 3.1.0.261029 -> 3.1.2.261202
  - prek 0.5.12 -> 0.6.0

  It also removes one `# type: ignore[call-overload]` at
  `validation/wbvalidate/dvrpc.py:138`.
- **Evidence.** #113's CI run failed only in `quality`, at
  `make validation-typecheck`: `validation/wbvalidate/dvrpc.py:138: error:
  Unused "type: ignore" comment [unused-ignore]`. The new pandas-stubs
  type `pd.isna` on `object`. At `c25192d`:
  - `make validation-check`: 58 passed, mypy clean.
  - `make check`: 1394 passed, run on a loaded machine.
- **Acceptance.** The lock is consistent (`uv sync --locked`), and both
  checks pass with no source changes beyond the ignore.
- **Note.** httpx 0.29 is a minor bump with possible API changes. Please
  check the package's httpx use (`grep -rn httpx src validation`)
  against its changelog.
