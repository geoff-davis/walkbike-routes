# Review: map-test-flake

## Loop

- Loop ID and round: `map-test-flake-1`, round 1
- Tier: Standard. It changes page behaviour in `report/map.html`.
- Implementer: `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Expires (UTC): `2026-12-08 04:00`

## Handoff, round 1

- Target: `2f0d78f` -> `907bcf2`, branch `map-test-flake`.
- **Symptom.** `tests/test_map_page.py::test_an_older_link_pasted_over_an_open_map_shows_the_starting_layers`
  failed now and then under load. Under heavy CPU load it failed 1 in 150
  and 1 in 300 runs.
- **Root cause, in the page.** A late map resize can land between the paste
  and the browser's `hashchange` event. ResizeObserver then calls
  `invalidateSize`, which fires `moveend` and then `remember()`, and that
  writes the *old* view back into the address. The handler read
  `location.hash`, so it reopened the old view. A traced failure under load
  showed this order.
- **Fix.** The handler reads the link from the event's `newURL`;
  `linked()` takes the hash as an argument. It falls back to
  `location.hash` when an event has no `newURL`, as a script-made
  `HashChangeEvent` doesn't; an existing test does that.
- **New test.**
  `test_a_pasted_link_wins_over_a_move_before_the_browser_reports_it`
  forces a map move between the paste and the event. It fails every time
  without the page change and passes with it.
- **Results under load after the fix.** 0 failures in 450 runs, before the
  fallback was added, and 0 in 100 on the final code. `make check`: 1395
  passed.
- **Acceptance.** A pasted link always wins over a stale address write. Old
  links still open. No other hashchange behaviour changes.

## Reviewer verdict, round 1

- Loop `map-test-flake-1`, round 1, Standard.
- Reviewed `map-test-flake` at
  `2f0d78f08de6cb2fb62fb37f72cf5a761e0aac30` → `907bcf247d542248215d9bcc7ae476497390e0f1`.
- **Accepted at `907bcf247d542248215d9bcc7ae476497390e0f1`.** No findings.
- `uv sync --locked`, `make check` (1,395 tests passed, 95.63% coverage),
  and `git diff --check` passed in the review clone.
- The same three focused Chromium tests ran against the base and target map
  templates. The forced `moveend` test failed on the base because the
  previous run, `walk-broach-2016@5`, stayed selected. All three passed on
  the target, covering the stale write, older links, position-only links,
  non-view fragments, and the fallback for a script-generated event.
