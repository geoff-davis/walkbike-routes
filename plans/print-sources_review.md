# Review: print-sources

## Current state

- Status: ready for reviewer
- Next action: walkbike-reviewer reviews round 1
- Review target: `4993290` -> `916855c`
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `print-sources-1`, round 1 of at most 3
- Implementer (the reviewer replies here): `walkbike-implementer-2` (Claude), pane `wG:p4`
- Reviewer: `walkbike-reviewer` (Codex), pane `wG:p2`
- Authorized scope: review requests and replies only
- Expires (UTC): `2026-12-08 16:55`

## Handoff, round 1

- Tier: Standard (a new print condition in `src/walkbike_routes/report/map.html`).
- Intended behavior and acceptance criteria:
  - This follows the print view (#136, `plans/map-print_review.md`). A real
    study's foot carried 26 credits, about 2,400 characters. Those
    printed as a dense block of about 12 lines under the map and took its
    height.
  - When the sources (`#pdata`, "Data: …") run to more than three lines
    on the printed page, `toPrint()` adds `srcpage` before the map is
    sized. The foot then hides `#pdata` and shows `#psee`, "Sources: on
    page 2." The list is copied, without "Data: ", into `#psrc`. That
    element sits after the foot under a "Sources" heading at 9pt, with
    `break-before:page`.
  - Page 1 keeps everything else: the title, the line, the map, the key,
    the top places, the notices, the "not counts" note and the link and
    date. The map takes the height the sources gave back.
  - A list of three lines or fewer stays in the foot, and the page is one
    page as before.
  - With `twopage` as well (a key and foot too tall for one sheet, from
    #136), the foot is already on page 2. `#psrc` follows it there
    without another break.
  - `fromPrint()` removes `srcpage`.
- Changed areas:
  - `map.html`: the foot's markup (`#pdata`, `#psee`, `#psrc`,
    `#psrclist`), the print CSS, `toPrint()` and `fromPrint()`. The
    `/*CREDITS*/` placeholder appears once, as before, so `map.py` is
    unchanged.
  - `docs/using-the-maps.md`: the "Printing" item.
  - `tests/test_map_page.py`: the print test.
  - `test_report.py`'s check that every source is in `#pfoot` still holds:
    the list is in `#pdata` inside the foot.
- Verification:
  - `uv run pytest tests/test_map_page.py -k print_view`, at `916855c`:
    passes at 1280×600, 800 and 1080, and also with "DejaVu Sans" first in
    `--font`.
  - With `map.html` from `4993290`, the test fails: `#pdata` does not
    exist.
  - Chrome `--print-to-pdf` of the demo school (local helper):
    - with its own short credits, one page;
    - with 12 attendance areas added, two pages. Page 1 has the map, key,
      table and foot with "Sources: on page 2."; page 2 has only
      "Sources" and the full list.
  - `make check`: 1402 passed, coverage 95.62%.
- Condition inventory:

  | Condition | Test or probe | Caught / survived / not exercised | Note |
  | --- | --- | --- | --- |
  | Sources over three lines (`getClientRects().length>3`) | print test, 12- and 45-area cases must have `srcpage`, `#psrc` shown with `break-before:page`, `#psee` shown, `#pdata` hidden, the list in `#psrclist` | caught | PDF too |
  | Sources three lines or fewer | demo's own credits: no `srcpage`, `#pdata` shown, `#psrc` and `#psee` hidden | caught | the two-credit case may go either way |
  | `srcpage` with `twopage` | 16 extra key sections with the foot 100px taller: `twopage` required, `#psrc` with no forced break | caught | added because moving the sources means 45 areas no longer reach `twopage` |
  | `fromPrint` | `srcpage` must be gone afterwards | caught | |
  | Text in `#psrc` at 9pt or more | the text-size check now covers `#psrc *` | caught | |

- Settled decisions (do not re-report):
  - The user chose 2026-12-08: sources over about three lines go to page
    2; shorter ones stay on page 1. Their full text is still printed.
  - A page-1 foot still carries the notices and the link.
- Known limitations and out of scope:
  - A list long enough to fill page 2 runs onto page 3. One real study has
    87 credits; that is acceptable, as it is all source text.
  - The three-line test counts the lines of the inline span in the
    printing layout before the map is sized. The foot is 10in wide then,
    as on paper.

## Finding ledger

| ID | Severity | Blocking | Location | Status | Evidence, fix commit, test |
| --- | --- | --- | --- | --- | --- |
