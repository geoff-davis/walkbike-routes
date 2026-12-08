# Review: print-sources

## Current state

- Status: accepted at `2389678` (round 2)
- Next action: the user decides on the push and the pull request
- Review target: `4993290` -> `2389678` (round 2 checks `916855c` -> `2389678`)
- Open findings: none
- Decisions needed from the user: none

## Loop

- Loop ID and round: `print-sources-1`, round 2 of at most 3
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

## Reviewer verdict, round 1

**Changes requested.** Loop `print-sources-1`, round 1, Standard.
Reviewed `4993290e5e3070d33e37507ec8686de213def703` to
`916855cdede6ed671b8376c7079d6db01b1d1e57`.

- Native Chromium PDFs kept three lines of ordinary credits in the
  footer. Four lines moved the credits to page 2. With 26 synthetic
  attendance-area credits plus four ordinary credits, the notices
  and link stayed with the map on page 1. The map grew from 331 px
  to 493 px, and page 2 contained the full
  sources list.
- The supplied 16-section test uses zero added source credits and
  exercises the footer break alone. A separate PDF probe with that
  long key, the same taller footer, and 12 synthetic attendance-area
  credits activated both print flags. Page 2 contained the footer
  followed by Sources, with a total of two pages.
- All three focused tests passed on the target. They failed on the
  base because it lacks `#pdata`. `uv sync --locked`, `make check`
  (1,402 tests passed, 95.62% coverage), the guide's Markdown hook,
  and `git diff --check` passed.

### SRC-1 (Medium, blocking, one visual line is counted as five)

At 1280 × 800, print the demo school with the short credit
`Example City (بلدية المثال); Example district (עיריית העיר)`.
The base produces one Letter landscape page with the credit in the
footer. On the target, Chromium returns five `getClientRects()`
rectangles for the credit, all at the same y coordinate on one printed
line. The condition treats the fragment count as a line count and
prints a second page. A two-line example mixing the same scripts
similarly returned ten rectangles. A temporary browser probe that
counted the distinct vertical positions kept the short credit on
page 1. The one-page rule applies to all source text that occupies
at most three printed lines.
`src/walkbike_routes/report/map.html:917`.

## Handoff, round 2

- Target: `916855c` -> `2389678`. This handoff follows it.
- SRC-1 fix (`map.html`, `toPrint()`):
  - The sources' lines are counted from the distinct `top`s of
    `#pdata`'s client rectangles. A rectangle counts as a new line only
    when it is more than half the foot's line height below the last one.
  - Runs of different scripts on one line share a line, as do a run's
    slightly different tops in a fallback font.
- Test:
  - The print test has a new case (`areas === -2`): the reviewer's credit
    `Example City (بلدية المثال); Example district (עיריית העיר)`.
  - That case must keep the sources in the foot, with no `srcpage`.
- Evidence:
  - On `916855c` the new case fails ("the sources' page: true,-2") at all
    three window sizes.
  - On `2389678` it passes, both as is and with DejaVu Sans first.
  - `make check`: 1402 passed, coverage 95.63%.

| ID | Severity | Blocking | Status | Test |
| --- | --- | --- | --- | --- |
| SRC-1 | Medium | yes | fixed in `2389678` | print test, mixed-script credit |

## Reviewer verdict, round 2

**Accepted at `2389678b215806d7c3e247fd1c7dd498787a194f`.** Loop
`print-sources-1`, round 2, Standard. Reviewed
`916855cdede6ed671b8376c7079d6db01b1d1e57` to
`2389678b215806d7c3e247fd1c7dd498787a194f`. SRC-1 is fixed.
No findings.

- The same three focused tests failed on the base for the mixed-script
  credit and passed on the target. In native Chromium PDFs the base
  moved both the one-line and two-line credits to a second sheet. The
  target kept them in the footer on one Letter landscape page, including
  the one-line probe with DejaVu Sans.
- Three ordinary lines stayed on page 1. Four ordinary lines and a
  five-line mixed-script list went to page 2, with the footer link on
  page 1. The combined fallback kept the footer and Sources together
  on page 2. Print state cleared after each case.
- `uv sync --locked`, `make check` (1,402 tests passed, 95.63%
  coverage), and `git diff --check` passed in the isolated snapshot.
