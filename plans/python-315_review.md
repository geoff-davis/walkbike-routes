# Review: python-315

## Current state

- Status: accepted at `98ed8e5` (round 2)
- Next action: push and PR; merge needs the user's word, then the required checks change to quality and test
- Review target: `914404b` -> `98ed8e5` (round 2 checks `b1b6519` -> `98ed8e5`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `python-315-1`, round 2 of at most 2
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

## Reviewer verdict, round 1

Loop `python-315-1`, round 1, Standard. Reviewed
`914404be87e1d42ddea6bad1062614cd6f446654` →
`b1b6519c98b0c0c4ea4769d4d5ed9a78394af413`.
**Changes requested.** One blocking finding.

### PY315-1 — Medium, blocking

The `quality` job's formatting step at `.github/workflows/ci.yml:46`
includes `validation/`. With the new `py315` Ruff target,
`validation/wbvalidate/routes.py:129` also needs to be formatted.
Ruff flags the parenthesized exception list in that file.

I ran `ruff format --check src tests scripts validation` with Ruff
0.17.6 from each revision's checkout. The base passed with all 184 files
formatted. The target invocation through `uv run --locked` exited 1
and flagged exactly `validation/wbvalidate/routes.py`. The required
`quality` check therefore fails at the formatting step.
`make check` does not cover `validation/`.

### Verification

- `uv sync --locked` selected Python 3.15.2, `uv lock --check` passed,
  and requesting Python 3.14 explicitly was rejected by the new floor.
  Both CI jobs delegate Python selection to uv and the project pin.
  [uv Python version discovery](https://docs.astral.sh/uv/concepts/python-versions/)
- All 48 locked package versions are unchanged. The seven source edits
  have identical Python syntax trees to the corresponding base files.
- `git diff --check`, `make check`, the CI lint command, validation
  type checking, and all 58 validation tests passed. The main suite
  passed 1,423 tests with 95.63% coverage and six multiprocessing
  deprecation warnings.

## Handoff, round 2

- Target: `b1b6519` -> `98ed8e5`, formatting only.
- PY315-1: `make format FILES=validation/wbvalidate/routes.py`. This
  changes line 129 from `except (nx.NetworkXNoPath, nx.NodeNotFound):`
  to `except nx.NetworkXNoPath, nx.NodeNotFound:`.
- Evidence:
  - Before the fix, `uv run ruff format --check src tests scripts validation`
    said "1 file would be reformatted". After it: "184 files already
    formatted".
  - `ruff check` on the same paths: "All checks passed!"
  - `make validation-check`: 58 passed, exit 0.
- The miss: the ruff target applies to `validation/` too, and AGENTS.md
  asks for `make validation-check` when a change touches what it uses.
  I ran only `make check`.

| ID | Severity | Blocking | Status | Evidence |
| --- | --- | --- | --- | --- |
| PY315-1 | Medium | yes | fixed in `98ed8e5` | the format check above |

## Reviewer verdict, round 2

Loop `python-315-1`, round 2, Standard. Reviewed
`b1b6519c98b0c0c4ea4769d4d5ed9a78394af413` →
`98ed8e56927d5e44d68560f7bfe548831d02ab22`.
**Accepted at `98ed8e56927d5e44d68560f7bfe548831d02ab22`.**

- PY315-1 verified. The CI formatter path list
  `ruff format --check src tests scripts validation` exits 1 on
  `b1b6519` and flags `validation/wbvalidate/routes.py:129`. The same
  Ruff version reports all 184 files formatted at `98ed8e5`.
  The changed route file has an identical Python syntax tree.
- `uv sync --locked` selected Python 3.15.2. `git diff --check`,
  the CI lint command, and `make validation-check` passed, including
  all 58 validation tests.
- `make check` passed 1,423 tests with 95.63% coverage and six
  multiprocessing deprecation warnings.
