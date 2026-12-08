# Review: python-315

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `914404b` -> `b1b6519`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `python-315-1`, round 1 of at most 2
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 22:23`

## Handoff, round 1

- Tier: Standard. It changes CI and the supported Python range.
- Intended behavior. The user decided to drop 3.12 and test against the
  local Python only:
  1. `.python-version` holds `3.15`, the version uv picks locally. Until
     now nothing pinned it; uv took the newest installed.
  2. CI's `test` job loses its matrix (`3.12`, `3.14`) and its
     `python-version` input, so setup-uv and uv read `.python-version`.
     The `quality` job never set a version and got the runner's system
     Python (3.12). It now reads `.python-version` too.
  3. `pyproject.toml`:
     - `requires-python = ">=3.15"`;
     - ruff `target-version = "py315"`;
     - mypy `python_version = "3.15"`.
  4. `uv.lock`, from `uv lock` with no upgrade: `requires-python`, the
     resolution markers, and the wheels for older Pythons. One marker
     dependency goes: `typing-extensions` for `python_full_version <
     '3.15'`. No `version =` line changes.
  5. `b1b6519` is formatting only. `ruff format` at the py315 target
     rewrites seven `except (A, B):` as `except A, B:` (PEP 758, 3.14+).
     It is a separate commit, as AGENTS.md asks for formatting.
- Changed areas:
  - `.python-version` (new)
  - `.github/workflows/ci.yml`
  - `pyproject.toml`
  - `uv.lock`
  - seven `src/` files, formatting only
- Verification:
  - `uv run python --version` gives 3.15.2.
  - `make check` at `b1b6519`: 1423 passed, coverage 95.63%, exit 0.
  - Before the formatting commit, `make lint` failed on exactly those
    seven files.
- Settled decisions (do not re-report):
  - Dropping 3.12 and 3.14 from CI and raising the floor to 3.15 is the
    user's decision.
  - Branch protection on `main` requires `quality`, `test (3.12)` and
    `test (3.14)`. With one job, the check is named `test`. The user
    approved changing the required checks to `quality` and `test`; the
    implementer does that at merge time, outside the diff. Until then,
    this PR's own two version checks never report.
- Known limitations:
  - Anyone on Python 3.12 to 3.14 can no longer install the package.
  - CI wall-clock time barely changes, since the matrix jobs ran in
    parallel. The gains are one test job to watch, not two, and CI
    running the same Python as local work.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
