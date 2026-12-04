# Review: hpms-fallback

## Current state

- Status: ready for reviewer
- Next action: reviewer reviews round 1
- Review target: `588560a` -> `2014841`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `hpms-fallback-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer` (Claude), pane `wG:p1`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-04 01:40`

## Handoff, round 1

- Tier: Standard (new logic: a second source for a downloaded layer)
- Why: FHWA's map server (`geo.dot.gov`), read by `download/hpms.py`, has
  been answering every layer query with
  `{"error": {"code": 500, "message": "The connection attempt failed."}}`
  for more than a day, so any run with `area.traffic_counts: hpms` (the
  default) fails. The user asked for another source.
- Intended behavior and acceptance criteria:
  - `hpms.segments(bbox, fetcher)` first reads each state's own service,
    exactly as before (`_state_segments`: the same requests, columns and
    `source` text, "FHWA HPMS <state> <year>").
  - If that raises `DownloadError` at any step (the state lookup, the list
    of services, a missing state, or a page of a layer), it logs a warning
    with the reason and reads `hpms.NATIONAL` instead: FHWA's "Highway
    Performance Monitoring System (Current)" layer on ArcGIS Online, queried
    by the same box, `AADT > 0`, the fields `AADT, F_SYSTEM, ROUTE_ID,
    DATA_YEAR`, paged by `OBJECTID` at `PAGE` rows. Nothing read from the
    failed state services is kept.
  - The national rows come back with the same columns, in the same order,
    as the state rows (field names lowered), with `source`
    "FHWA HPMS national layer <data year>" (no year if the row has none).
  - If the national layer fails too, the `DownloadError` gives both
    reasons.
  - When the state services answer, the national layer is not requested.
    An area the state services answer for with no sections is still empty
    (no fallback).
- Changed areas: `download/hpms.py` (`segments` split into
  `_state_segments`, `_national_segments`, `_pages`, `_table`;
  `NATIONAL`), `tests/test_traffic.py`, `docs/assumptions.md` (one
  sentence under "Traffic counts").
- Verification:

  | Command | Revision | Result |
  | --- | --- | --- |
  | `pytest tests/test_traffic.py` | `2014841` | 41 passed |
  | `pytest tests/test_traffic.py -k "national or both_failures"`, with `src/` from `588560a` | base | 2 failed (the server's error is raised; no second reason), 1 passed (the state path, unchanged) |
  | `make check` | `2014841` | 1166 passed |
  | live: `hpms.segments` for a box around San Francisco, empty cache | working tree before the commit | FHWA's server failed; 3,060 sections from the national layer, data year 2024, all LineStrings, classes 1 to 5 and 7, in 121 s (most of it retries against the failing server) |

- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | state layer answers with an error | `test_the_national_layer_is_read_when_fhwas_server_fails` | caught on base | request parameters, paging, columns, source, log |
  | both fail | `test_both_failures_are_reported_when_neither_source_answers` | caught on base | both reasons and the national address in the message |
  | state layer answers | `test_the_national_layer_is_left_alone_when_fhwas_server_answers` | passes on base too | guards against a needless second request |
  | missing state, refused query (old tests) | `test_hpms_problems_are_reported_and_empty_areas_are_empty` | unchanged, passes | the first reason is still in the message |
  | empty page that says more follow | `test_an_empty_page_that_says_more_follow_is_paged_past` | unchanged, passes | `_pages` keeps the rule |
  | state lookup (TIGERweb) fails | not exercised by a test | falls back by the same `except` | |

- Settled decisions (do not re-report): FHWA's own server stays first,
  because it has the newer year (2025 for California against 2024);
  the fallback is automatic, with no config switch; the national layer's
  address names "Current", which FHWA will move to a newer year.
- Known limitations and out of scope:
  - A failing state server costs its retries (about two minutes live)
    before the fallback starts.
  - A run that falls back may use counts a year older than a run that
    does not; the streets' `traffic_aadt_source` records which.
  - The national layer appears to carry fewer attributes per section than
    the state services; only the four fields above are read from either.
