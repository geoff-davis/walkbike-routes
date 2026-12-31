"""The map page runs in a real browser: every mode and layer draws without a script error.

Skipped where no Chrome or Chromium is installed.
"""

from __future__ import annotations

import dataclasses
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import geopandas as gpd
import pytest

from walkbike_routes import __main__ as cli
from walkbike_routes import config, demo
from walkbike_routes.report import map as map_module
from walkbike_routes.report import scoring, site_export, tables
from walkbike_routes.report.map import build_maps
from walkbike_routes.report.text import DRAFT, SYNTHETIC

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
CHROME = next((found for name in BROWSERS if (found := shutil.which(name))), None)

# Runs in the page once it has drawn: every mode and time limit in turn, with
# every layer on, a list row clicked, zoomed in and out, then set for printing and back.
EXERCISE = """
for (const mode of [...$("mode").options].map(o => o.value)) {
  $("mode").value = mode; $("mode").dispatchEvent(new Event("change"));
  for (const limit of [...$("limit").options].map(o => o.value)) {
    $("limit").value = limit; $("limit").dispatchEvent(new Event("change"));
    for (const box of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) box.checked = true;
    draw();
    const row = document.querySelector("tr[data-go]"); if (row) row.click();
    map.setZoom(16); map.setZoom(12);
    toPrint(); fromPrint();
    for (const box of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) box.checked = false;
    draw();
  }
}
"""
WATCH = (
    "<script>window.addEventListener('error',"
    "e=>document.body.setAttribute('data-err',e.message));</script>"
)
RUN = """<script>window.addEventListener("load", () => setTimeout(() => {
  try { %s; document.body.setAttribute("data-ok", "ok"); }
  catch (e) { document.body.setAttribute("data-err", String(e && e.message || e)); }
}, 500));</script></body>"""


@pytest.fixture(scope="module")
def pages(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    """The demo town's maps: one for each destination and one for all together.

    With a shorter time limit, so each page can switch to it, and set to open
    on cycling at that limit.
    """
    out = tmp_path_factory.mktemp("maps")
    study = dataclasses.replace(
        config.load(DEMO), shorter_limits_min=(5.0,), map=config.MapStart("bike", 5.0)
    )
    cli.build(study, out)
    return build_maps(out, offline=True)


# The same for an exercise that waits on the browser (``await``) before it is done.
# The study's own crash layers are of bike crashes, so they are drawn in Biking alone.
BIKING = """
modeSel.value = "bike"; modeSel.dispatchEvent(new Event("change"));
"""
RUN_WAITING = """<script>window.addEventListener("load", () => setTimeout(async () => {
  try { %s; document.body.setAttribute("data-ok", "ok"); }
  catch (e) { document.body.setAttribute("data-err", String(e && e.message || e)); }
}, 500));</script></body>"""


def _result(
    page: Path, exercise: str = EXERCISE, run: str = RUN, size: tuple[int, int] | None = None
) -> list[str]:
    """What the page reports after drawing and being exercised: ok, or its script errors."""
    assert CHROME is not None
    text = page.read_text()
    assert '<script id="map-data">\nconst D=' in text and "</body>" in text
    text = text.replace(
        '<script id="map-data">\nconst D=', WATCH + '<script id="map-data">\nconst D=', 1
    )
    copy = page.with_name("_smoke.html")
    copy.write_text(text.replace("</body>", run % exercise, 1))
    return _dump(copy, size)


def _dump(copy: Path, size: tuple[int, int] | None = None) -> list[str]:
    """Open the exercised copy headless and read its result; the copy is then removed,
    so a check run on a real output folder leaves nothing behind."""
    assert CHROME is not None
    # Chrome gets a temp folder of its own, removed when it exits, and no session bus:
    # otherwise every launch can leave files in /tmp and leaves a request in the desktop
    # portal, which grows without bound over many test runs. No --user-data-dir: any
    # explicit profile shrinks the page by 56 px at a given --window-size, which the
    # layout checks are measured against.
    try:
        with tempfile.TemporaryDirectory(prefix="chrome-", ignore_cleanup_errors=True) as home:
            env = {**os.environ, "TMPDIR": home, "DBUS_SESSION_BUS_ADDRESS": "disabled:"}
            dom = subprocess.run(
                [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                 *([f"--window-size={size[0]},{size[1]}"] if size else []),
                 "--virtual-time-budget=20000", "--dump-dom", copy.resolve().as_uri()],
                capture_output=True, text=True, timeout=180, check=False, env=env,
            ).stdout  # fmt: skip
    finally:
        copy.unlink(missing_ok=True)
    return re.findall(r'data-(?:ok|err)="[^"]*"', dom)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_every_map_draws_each_mode_and_layer_without_a_script_error(pages: list[Path]) -> None:
    assert sorted(p.parent.name for p in pages) == ["all-destinations", "downtown", "school"]
    for page in pages:
        assert _result(page) == ['data-ok="ok"'], page.parent.name


# Jargon in map text is defined on hover at its first use, as a whole word only.
GLOSS = """
const got = gl("Traffic stress & traffic stress, a stopwatch, a watch-list");
const marked = got.match(/class="gl"/g) || [];
if (marked.length !== 1 || !got.startsWith('<span class="gl" tabindex="0" title="Level of traffic stress'))
  throw new Error("gloss: " + got);
if (!got.includes("&amp; traffic stress,")) throw new Error("not escaped once: " + got);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_map_defines_jargon_on_hover(pages: list[Path]) -> None:
    assert _result(pages[0], GLOSS) == ['data-ok="ok"']


# The page draws its own notes: Chrome on Wayland never shows native title tooltips.
HOVER = """
const el = document.querySelector("label[title]"), note = el.title, tip = $("tip");
el.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
if (tip.hidden || tip.textContent !== note) throw new Error("no note: " + tip.textContent);
if (el.hasAttribute("title")) throw new Error("the native tooltip would show too");
el.dispatchEvent(new MouseEvent("mouseout", {bubbles: true}));
if (!tip.hidden) throw new Error("note stays after the pointer leaves");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_map_draws_its_own_notes_on_hover(pages: list[Path]) -> None:
    assert _result(pages[0], HOVER) == ['data-ok="ok"']


# Switching to the shorter limit shows its own run, with its flows and lists, keeps
# the route model, says the trips are cut, and switching back returns the full run.
LIMIT = """
$("mode").value = "walk"; $("mode").dispatchEvent(new Event("change"));
$("limit").value = ""; $("limit").dispatchEvent(new Event("change"));  // it opens on 5 minutes
const full = run(), sum = r => r.flow.reduce((t, x) => t + x[1], 0);
if ($("limitwrap").style.display === "none") throw new Error("no switch");
if ([...$("limit").options].map(o => o.textContent).join() !== "20 min,5 min" &&
    [...$("limit").options].map(o => o.textContent).join() !== "Every trip,5 min")
  throw new Error("options: " + [...$("limit").options].map(o => o.textContent));
$("limit").value = "5"; $("limit").dispatchEvent(new Event("change"));
const cut = run();
if (cut.id !== full.id + "@5" || cut.preset !== full.preset) throw new Error("run: " + cut.id);
if (!(sum(cut) < sum(full))) throw new Error("flows not cut");
if (!/Trips cut at 5 minutes/.test($("panel").textContent)) throw new Error("no note");
if (cut.screen.length) throw new Error("barriers at the shorter limit");
$("showoverlap").checked = true; draw();
const own = D.overlap.walk || {}, drawn = overlapLayer.getLayers().length, at = own["5"] || [], all = own[""] || [];
if (drawn !== at.length) throw new Error(`overlap drawn ${drawn}, at 5 min ${at.length}`);
if (all.length && JSON.stringify(at) === JSON.stringify(all)) throw new Error("overlap not cut");
$("showoverlap").checked = false;
$("limit").value = ""; $("limit").dispatchEvent(new Event("change"));
if (run().id !== full.id) throw new Error("not back: " + run().id);
$("mode").value = "car"; $("mode").dispatchEvent(new Event("change"));
if (D.runs.some(r => r.mode === "car") && $("limitwrap").style.display !== "none")
  throw new Error("switch shown for driving");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_map_switches_to_a_shorter_time_limit(pages: list[Path]) -> None:
    for page in pages:
        assert _result(page, LIMIT) == ['data-ok="ok"'], page.parent.name


def _linked(page: Path, fragment: str, exercise: str, run: str = RUN) -> list[str]:
    """What the page reports when it is opened by a link ending ``#fragment``."""
    text, mark = page.read_text(), '<script id="map-data">\nconst D='
    assert mark in text
    copy = page.with_name("_linked.html")
    copy.write_text(
        text.replace(
            mark, f"<script>history.replaceState(null,'','#{fragment}');</script>{mark}", 1
        )
    )
    try:
        return _result(copy, exercise, run)
    finally:
        copy.unlink()


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_priority_places_start_on_and_a_link_to_one_opens_it(
    pages: list[Path], tmp_path: Path
) -> None:
    page = pages[0]
    on = 'if (!$("showexposure").checked) throw new Error("off");'
    assert _result(page, on) == ['data-ok="ok"']
    # A link that names its layers shows exactly those.
    off = 'if ($("showexposure").checked) throw new Error("on");'
    assert _linked(page, "0,0,3,walk-broach-2016,,trips", off) == ['data-ok="ok"']
    tag = re.search(r'"tag":"([A-Z][0-9]+)"', page.read_text())
    assert tag is not None
    # The report's link: centre, zoom, run, place.
    on = f'if (!$("showexposure").checked || OPEN !== "{tag[1]}") throw new Error("off");'
    assert _linked(page, f"0,0,3,walk-broach-2016,{tag[1]}", on) == ['data-ok="ok"']


# While one place's pop-up is open, every other place and name tag on its layer fades;
# a zoom, which redraws the tags, keeps them faded, and closing the pop-up restores each style.
FOCUS_ONE = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = true; draw();
const tags = Object.keys(PLACE).filter(k => !k.startsWith("b:"));
if (tags.length < 2) fail("fewer than two places to tell apart: " + tags.length);
const one = tags[0];
const looks = () => { const o = [];
  for (const g of [exposureLayer, badgeLayer]) g.eachLayer(l => { const k = l.options.key; if (!k) return;
    o.push([k, l.setOpacity ? +(l._icon.style.opacity || 1) : l.options.opacity, l.setOpacity ? null : l.options.fillOpacity]); });
  return o; };
const before = JSON.stringify(looks());
// The order lines and circles are painted in, which decides which one a click lands on.
const order = () => { const of = new Map(); exposureLayer.eachLayer(l => { if (l._path) of.set(l._path, l.options.key); });
  return JSON.stringify(["exposure", "cross"].flatMap(p => [...map.getPane(p).querySelectorAll("path")]).map(p => of.get(p))); };
const drawnOrder = order();
if (JSON.parse(drawnOrder).length < 2) fail("no lines drawn in the exposure pane");
// The chosen place's tag is above every other tag; with none chosen, none is raised.
const raised = want => badgeLayer.eachLayer(l => { const up = l.options.zIndexOffset || 0;
  if (up !== (want && l.options.key === want ? 1000 : 0)) fail("tag " + l.options.key + " raised by " + up); });
const faded = when => { const now = looks();
  if (!now.some(([k]) => k !== one)) fail(when + ": nothing else drawn");
  for (const [k, op, fill] of now) {
    if (k === one) { if (op < .9) fail(when + ": the chosen place faded"); continue; }
    if (op > .3 || (fill !== null && fill > .3)) fail(when + ": " + k + " not faded: " + op + "/" + fill); } };
PLACE[one].layer.openPopup(PLACE[one].at);
faded("open");
raised(one);
if (JSON.parse(order()).slice(-1)[0] !== one) fail("the chosen place is not drawn on top");
if (!badgeLayer.getLayers().some(l => l.options.key !== one)) fail("no other tag drawn");
await new Promise(ok => { map.once("zoomend", ok); map.setZoom(map.getZoom() + 1, {animate: false}); });
faded("after a zoom");
// A pop-up opened from a name tag outlives a zoom that redraws the tags, and keeps the fade.
const tag = badgeLayer.getLayers().find(l => l.options.key === one);
if (!tag) fail("no tag for the chosen place");
tag.openPopup();
await new Promise(ok => { map.once("zoomend", ok); map.setZoom(map.getZoom() - 1, {animate: false}); });
if (!map._popup || !map.hasLayer(map._popup) || map._popup._source.options.key !== one) fail("the tag's pop-up closed on a zoom");
faded("after a zoom from a tag");
map.closePopup();
raised("");
if (order() !== drawnOrder) fail("the paint order did not come back: " + order());
// Lines and circles get back exactly the style they had; tags, redrawn at the new zoom, are whole.
const paths = o => JSON.stringify(o.filter(([, , f]) => f !== null));
if (paths(looks()) !== paths(JSON.parse(before))) fail("lines and circles not restored exactly");
if (looks().some(([, op, f]) => f === null && op < 1)) fail("a tag still faded after closing");
// A barrier's marker comes above the others while its pop-up is open, and goes back after.
$("showscreen").checked = true; draw();
const marks = []; screenLayer.eachLayer(l => { if (l.setZIndexOffset) marks.push(l); });
if (marks.length < 2) fail("fewer than two barrier markers");
marks[0].openPopup();
for (const m of marks) if ((m.options.zIndexOffset || 0) !== (m === marks[0] ? 1000 : 0)) fail("barrier marker order while open");
map.closePopup();
if (marks.some(m => m.options.zIndexOffset)) fail("a barrier marker stays raised");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_an_open_place_fades_the_other_places_until_it_closes(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, FOCUS_ONE, RUN_WAITING) == ['data-ok="ok"']


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_check_notices_a_script_error(pages: list[Path], tmp_path: Path) -> None:
    broken = tmp_path / "map.html"
    broken.write_text(pages[0].read_text().replace("</body>", "<script>nope()</script></body>", 1))
    assert any(found.startswith("data-err=") for found in _result(broken))


# Runs in the report once it has loaded: a column's note shows on focus and goes on
# blur, a long table opens and closes, and a closed section opens for a link to it
# and for printing.
REPORT = """
const fail = why => { throw new Error(why); };
const tip = document.getElementById("tip");
const noted = document.querySelector("[data-tip]");
noted.focus();
if (tip.hidden || tip.textContent !== noted.dataset.tip) fail("no note on focus");
noted.blur();
if (!tip.hidden) fail("the note stayed");
const button = document.querySelector("button.more"), rest = document.querySelector("tbody.more");
button.click();
if (rest.hidden || !button.textContent.startsWith("Show the first")) fail("the table did not open");
button.click();
if (!rest.hidden) fail("the table did not close");
const closed = document.querySelector("details[id]");
if (closed.open) fail("a reference section starts open");
location.hash = "#" + closed.id;
window.dispatchEvent(new Event("hashchange"));
if (!closed.open) fail("a link did not open its section");
closed.open = false;
window.dispatchEvent(new Event("beforeprint"));
if (!closed.open) fail("printing did not open the sections");
window.dispatchEvent(new Event("afterprint"));
if (closed.open) fail("the sections stayed open after printing");
"""


def _report_result(page: Path, exercise: str = REPORT) -> list[str]:
    assert CHROME is not None
    text = page.read_text()
    assert "<body>" in text and "</body>" in text
    copy = page.with_name("_smoke.html")
    copy.write_text(
        text.replace("<body>", "<body>" + WATCH, 1).replace("</body>", RUN % exercise, 1)
    )
    return _dump(copy)


def _long_report(folder: Path) -> Path:
    """A made-up report with a column note, a table longer than it opens at, and a fold."""
    table = tables.Table(
        ("Name",), tuple((f"row {i}",) for i in range(9)), (False,), ("A made-up note.",), 5
    )
    blocks: list[tables.Block] = [
        tables.Heading(1, "Made-up report"),
        tables.Heading(2, "First"),
        table,
        tables.Fold(2, "Reference: made-up", (tables.Para("Inside."),)),
    ]
    page = folder / "report.html"
    page.write_text(tables.page(blocks, "Made-up report"))
    return page


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the report in")
def test_the_reports_notes_long_tables_and_folds_work(pages: list[Path], tmp_path: Path) -> None:
    assert _report_result(_long_report(tmp_path)) == ['data-ok="ok"']
    # The demo's own report loads without a script error.
    report = tables.build_report(pages[0].parent.parent)[1]
    assert _report_result(report, "") == ['data-ok="ok"']
    assert _report_result(_long_report(tmp_path), "throw new Error('made-up')") == [
        'data-err="made-up"'
    ]


# The risky intersections layer: drawn when its box is ticked, with a legend entry and popups.
CRASH = (
    EXERCISE
    + BIKING
    + """
const box = $("showcrash");
if (box.parentElement.style.display === "none") throw new Error("crash toggle hidden");
box.checked = true; draw();
if (!map.hasLayer(crashLayer) || crashLayer.getLayers().length !== 2) throw new Error("crash layer");
const key = lg.getContainer().innerHTML;
if (!key.includes("Risky intersections") || !key.includes("The crash model's estimate for each intersection, in bike crashes per 10 years, from crashes recorded in 2014–2026"))
  throw new Error("crash legend: " + key);
const said_refs = [...lg.getContainer().querySelectorAll(".ref")].map(r => r.textContent);
if (said_refs.join() !== "0.2,0.5,1") throw new Error("crash key values: " + said_refs);
const sizes = [...lg.getContainer().querySelectorAll(".ref span")].map(s => parseFloat(s.style.width));
if (!(sizes[0] < sizes[1] && sizes[1] < sizes[2])) throw new Error("crash key sizes: " + sizes);
const [big, small] = crashLayer.getLayers();
if (big.options.base <= small.options.base) throw new Error("top corner not drawn larger");
// By area: a quarter of the largest value draws at half its radius.
if (Math.abs(small.options.base / big.options.base - 0.5) > 0.01) throw new Error("not sized by area");
const deep = c => c.match(/[\\d.]+/g).slice(0, 3).reduce((a, b) => a + +b, 0);
if (deep(big.options.fillColor) >= deep(small.options.fillColor)) throw new Error("top corner not deeper");
// Zoomed out, the circles shrink and the key's swatches with them; zoomed back in,
// both return to their size.  The swatch for 1 matches a circle for 1 at each zoom.
const z = map.getZoom(), at = big.options.radius;
const swatchFor1 = () => parseFloat([...lg.getContainer().querySelectorAll(".ref")].find(r => r.textContent === "1").querySelector("span").style.width);
const circleFor1 = () => 2 * riskyR(1, crashSet("biking")) * big.options.radius / big.options.base;
for (const zoom of [15, 12, z]) {
  map.setZoom(zoom, {animate: false});
  if (Math.abs(swatchFor1() - circleFor1()) > 0.01) throw new Error(`zoom ${zoom}: swatch ${swatchFor1()}, circle ${circleFor1()}`);
}
map.setZoom(12, {animate: false});
if (!(big.options.radius < at)) throw new Error("not shrunk zoomed out");
map.setZoom(z, {animate: false});
if (Math.abs(big.options.radius - at) > 1e-9) throw new Error("not restored");
crashLayer.getLayers()[0].openPopup();
const said = [...document.querySelectorAll(".leaflet-popup-content")].pop().textContent;
// 1.6 expected over the 13 years 2014–2026 is 1.2 per 10 years.
if (!said.includes("Risky intersection, rank 1") || !said.includes("The crash model's estimate for this intersection: 1.2 bike crashes per 10 years (from crashes recorded in 2014–2026)")
    || /forecast|predict/i.test(said) || !said.includes("the crash model on bikesafetyca.org"))
  throw new Error("crash popup: " + said);
box.checked = false; draw();
if (map.hasLayer(crashLayer)) throw new Error("crash layer not removed");
"""
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_crash_forecast_layer_toggles_with_a_legend_and_popups(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    assert '"crash":[]' in text
    points = '[[0.0002,0.0002,1,1.6,2,"Made-up Ave"],[0.0004,0.0004,2,0.4,0,"Made-up St"]]'
    assert '"crashYears":null' in text
    given = f'"crash":{points},"crashYears":[2014,2026]'
    page.with_name("crash.html").write_text(text.replace('"crash":[],"crashYears":null', given, 1))
    assert _result(page.with_name("crash.html"), CRASH) == ['data-ok="ok"']


CRASHES = (
    EXERCISE
    + BIKING
    + """
const box = $("showcrashes");
if (box.parentElement.style.display === "none") throw new Error("crashes toggle hidden");
if ($("crashwrap").style.display !== "none") throw new Error("forecast toggle shown with no forecast");
box.checked = true; draw();
if (!map.hasLayer(crashesLayer) || crashesLayer.getLayers().length !== 2)
  throw new Error("crashes layer");
const legend = lg.getContainer().innerHTML;
if (!legend.includes("Recorded bike crashes (2019–2023)")) throw new Error("crashes legend");
const [minor, worst] = crashesLayer.getLayers();
if (worst.options.radius <= minor.options.radius) throw new Error("killed not drawn larger");
if ([worst, minor].map(l => l.options.fillColor).join() !== "#1a1a1a,#e9c46a") throw new Error("not the crash map's colors");
const rows = [...lg.getContainer().querySelectorAll(".sev")].map(r => r.textContent);
if (rows.join() !== "fatal,complaint of pain") throw new Error("severity key: " + rows);
worst.openPopup();
const shown = [...document.querySelectorAll(".leaflet-popup-content")].pop().textContent;
if (!shown.includes("2 bike crashes here") || !shown.includes("2023: fatal; rider child (under 13)")
    || !shown.includes("2021: serious injury; rider teen (13 to 17)"))
  throw new Error("crashes popup");
box.checked = false; draw();
if (map.hasLayer(crashesLayer)) throw new Error("crashes layer not removed");
"""
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_recorded_crashes_layer_toggles_with_a_legend_and_popups(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    assert '"crashes":[]' in text
    points = (
        '[[0.0002,0.0002,[[2019,"complaint of pain","adult"]]],'
        '[0.0004,0.0004,[[2023,"killed","child (under 13)"],[2021,"severe injury","teen (13 to 17)"]]]]'
    )
    page.with_name("crashes.html").write_text(
        text.replace('"crashes":[]', f'"crashes":{points}', 1)
    )
    assert _result(page.with_name("crashes.html"), CRASHES) == ['data-ok="ok"']


SMALL = (
    EXERCISE
    + BIKING
    + """
$("showcrash").checked = true; draw();
const key = lg.getContainer().innerHTML;
for (const bad of ["under", "or more"]) if (key.includes(bad)) throw new Error("legend: " + key);
const said = [...lg.getContainer().querySelectorAll(".ref")].map(r => r.textContent).join();
if (said !== "0.05,0.1,0.2") throw new Error("key values: " + said);
// The many small corners draw small and pale beside the one with the most.
const [top, ...rest] = crashLayer.getLayers();
if (!rest.every(l => l.options.base <= top.options.base / 2)) throw new Error("small corners not small");
"""
)


# The corners with unusually many crashes: a ring each when the box is ticked, with a
# key entry, a pop-up giving the count beside the usual, and a name of its own in a link.
UNUSUAL = (
    EXERCISE
    + BIKING
    + """
const fail = m => { throw new Error(m); };
const box = $("showunusual");
if (box.parentElement.style.display === "none") fail("unusual toggle hidden");
if (box.checked) fail("unusual corners on before they are asked for");
if ($("crashwrap").style.display !== "none") fail("forecast toggle shown with no forecast");
box.checked = true; box.dispatchEvent(new Event("change"));
if (!map.hasLayer(unusualLayer) || unusualLayer.getLayers().length !== 2) fail("unusual layer");
const key = lg.getContainer().textContent;
if (!key.includes("More crashes than similar intersections") || key.includes("bike-safety-ca") || !key.includes("in 2014–2026")
    || !key.includes("Listed by the crash model, from police reports."))
  fail("unusual key: " + key);
if (!lg.getContainer().querySelector('a[href$="#56-more-crashes-than-similar-corners"]'))
  fail("the key does not link how the corners are picked");
const [far, near] = unusualLayer.getLayers();
if (far.options.radius <= near.options.radius) fail("further above the usual not drawn larger");
if (far.options.fillColor !== "#54278f" || far.options.color !== "#fff") fail("not the crash map's look: " + far.options.fillColor);
if (lg.getContainer().querySelectorAll(".ref").length < 1) fail("no key values");
if (far.options.pane !== "unusual") fail("pane: " + far.options.pane);
const shown = l => { l.openPopup(); return [...document.querySelectorAll(".leaflet-popup-content")].pop().textContent; };
if (!shown(far).includes("5 bike crashes recorded in 2014–2026, where a similar intersection would usually have about 0.2."))
  fail("popup: " + shown(far));
if (!shown(far).includes("Made-up Ave") || !shown(far).includes("Not used in this map's routes or lists"))
  fail("popup notes: " + shown(far));
if (!shown(near).includes("2 bike crashes recorded in 2014–2026, where a similar intersection would usually have fewer than 0.1."))
  fail("small usual: " + shown(near));
if (!location.hash.split(",").pop().split("-").includes("unusual")) fail("address: " + location.hash);
$("helpbtn").click();
if (![...document.querySelectorAll("#help dt")].some(d => d.textContent.trim() === "Stand-out intersections"))
  fail("the help lacks the layer");
$("helpclose").click();
box.checked = false; box.dispatchEvent(new Event("change"));
if (map.hasLayer(unusualLayer)) fail("unusual layer not removed");
if (lg.getContainer().textContent.includes("More crashes than similar intersections")) fail("key entry left behind");
"""
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_unusual_corners_layer_toggles_with_a_key_and_popups(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    assert '"unusual":[]' in text and '"crashYears":null' in text
    # Most extra crashes first, as the page is given them.
    points = '[[0.0002,0.0002,5,0.2,3.1,"Made-up Ave"],[0.0004,0.0004,2,0.04,0.6,"Made-up St"]]'
    given = text.replace('"crashYears":null', '"crashYears":[2014,2026]', 1)
    given = given.replace('"unusual":[]', f'"unusual":{points}', 1)
    page.with_name("unusual.html").write_text(given)
    assert _result(page.with_name("unusual.html"), UNUSUAL) == ['data-ok="ok"']


@pytest.fixture(scope="module")
def marked(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The demo school's map from a run whose forecast, written by hand, marks two
    corners: one whose usual figure is just under 0.05 and one whose is 0.05."""
    folder = tmp_path_factory.mktemp("marked")
    nodes = demo.build().nodes
    inside = nodes[nodes.geometry.within(nodes.union_all().envelope.buffer(-100))]
    there = inside.geometry.to_crs(4326)
    every = list(zip(there.x, there.y, strict=True))
    spots = [every[0], every[-1]]
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(spot[0]), float(spot[1])]},
            "properties": {
                "rank": rank, "streets": streets, "expected_bike_crashes": 2.0,
                "observed_bike_crashes": 3, "background_bike_crashes": usual, "unusual": True,
            },
        }
        for rank, (spot, streets, usual) in enumerate(
            zip(spots, ("Under St", "At St"), (0.0499, 0.05), strict=True), 1
        )
    ]  # fmt: skip
    (folder / "forecast.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features})
    )
    study = dataclasses.replace(
        config.load(DEMO),
        shorter_limits_min=(5.0,),
        map=config.MapStart("bike", 5.0),
        crash_forecast=folder / "forecast.geojson",
    )
    out = folder / "out"
    cli.build(study, out)
    return next(p for p in build_maps(out, offline=True) if p.parent.name == "school")


# The sentence turns at 0.05, on the figure as the forecast gave it.
CUTOFF = (
    EXERCISE
    + BIKING
    + """
const fail = m => { throw new Error(m); };
const said = {};
$("showunusual").checked = true; draw();
for (const l of unusualLayer.getLayers()) { l.openPopup();
  const text = [...document.querySelectorAll(".leaflet-popup-content")].pop().textContent;
  said[text.includes("Under St") ? "under" : "at"] = text; }
if (!said.under.includes("would usually have fewer than 0.1.")) fail("just under 0.05: " + said.under);
if (!said.at.includes("would usually have about 0.1.")) fail("at 0.05: " + said.at);
"""
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_popup_turns_at_the_usual_figure_as_given(marked: Path) -> None:
    assert '"unusual":[[' in marked.read_text()
    assert _result(marked, CUTOFF) == ['data-ok="ok"']


# On a phone with both crash layers, the Layers panel names every layer in full, one to a
# row, and stays within the map above the sheet; the notice a real study's map carries
# goes in the sheet's peek on one line.
BESIDE = """
const flunk = why => { throw new Error(why); };
const at = id => $(id).getBoundingClientRect();
$("laybtn").click();
if (!at("crasheswrap").width || !at("unusualwrap").width) flunk("a crash layer's box is not shown");
if (at("unusualwrap").top < at("crasheswrap").bottom - 1) flunk("the crash layers share a row");
if ($("unusualwrap").textContent.trim() !== "Stand-out intersections") flunk("the layer's name: " + $("unusualwrap").textContent);
const lay = at("layers"), map = at("map"), sheet = at("sheet");
if (lay.right > map.right || lay.left < map.left || lay.bottom > map.bottom) flunk("the layers are past the map");
if (!$("layers").contains(document.elementFromPoint(lay.left + 20, lay.bottom - 8))) flunk("the open layers are under the sheet");
if ($("layers").scrollWidth > $("layers").clientWidth) flunk("a layer's name is cut off");
if (document.documentElement.scrollWidth > innerWidth) flunk("the page is " + document.documentElement.scrollWidth + " px wide");
const notice = document.querySelector("#panel .pwarn").textContent.trim();
if (!notice || /Made-up town/.test(notice)) flunk("the notice a real study's map has: " + notice);
const nb = document.querySelector("#panel .pwarn");
if (nb.scrollWidth > nb.clientWidth || nb.getBoundingClientRect().height > 48) flunk("the notice is cut off, or takes more than two lines");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("width", [320, 390])
def test_a_phone_names_every_layer_in_full(marked: Path, width: int) -> None:
    text = marked.read_text()
    crashes = '[[0.0002,0.0002,[[2023,"killed","child (under 13)"]]]]'
    assert '"crashes":[]' in text and '"unusual":[[' in text
    inner, outer = marked.with_name("_phone.html"), marked.with_name("_frame.html")
    # The notice over the map is a real study's: the draft notice every map has,
    # without the made-up town's own sentence, which only this town's maps carry.
    notice = f'<span class="warn">{SYNTHETIC} {DRAFT}</span>'
    assert text.count(notice) == 1
    text = text.replace(notice, f'<span class="warn">{DRAFT}</span>', 1)
    both = text.replace('"crashes":[]', f'"crashes":{crashes}', 1)
    width_is = f'if (innerWidth !== {width}) throw new Error("the frame is " + innerWidth);'
    inner.write_text(both.replace("</body>", TELL % (width_is + BESIDE), 1))
    outer.write_text(FRAME % (inner.name, width, 700))
    try:
        assert _dump(outer) == ['data-ok="ok"']
    finally:
        inner.unlink()


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_map_without_unusual_corners_hides_their_box(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    hidden = (
        EXERCISE
        + """
if ($("unusualwrap").style.display !== "none") throw new Error("unusual toggle shown with no corners");
"""
    )
    assert _result(page, hidden) == ['data-ok="ok"']


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_small_forecast_values_get_a_truthful_key(pages: list[Path]) -> None:
    """Small values get round key values that one decimal does not hide, and the
    many small corners draw small beside the largest."""
    page = next(p for p in pages if p.parent.name == "school")
    values = [0.01, 0.02, 0.03, 0.04, 0.2]
    points = ",".join(
        f'[0.000{i + 1},0.0002,{i + 1},{v},0,"Made-up St"]' for i, v in enumerate(values)
    )
    text = page.read_text().replace('"crash":[]', f'"crash":[{points}]', 1)
    page.with_name("small.html").write_text(text)
    assert _result(page.with_name("small.html"), SMALL) == ['data-ok="ok"']


OVERLAP = (
    EXERCISE
    + """
let found = false;
for (const mode of [...$("mode").options].map(o => o.value)) {
  $("mode").value = mode; $("mode").dispatchEvent(new Event("change"));
  for (const limit of [...$("limit").options].map(o => o.value)) {
    $("limit").value = limit; $("limit").dispatchEvent(new Event("change"));
    if (overlapOf(run()).length) { found = true; break; }
  }
  if (found) break;
}
if (!found) throw new Error("no run with car overlap in the demo");
// Each mode's view draws its own overlap, and the key names the mode.
for (const mode of [...$("mode").options].map(o => o.value)) {
  $("mode").value = mode; $("mode").dispatchEvent(new Event("change"));
  $("showoverlap").checked = true; draw();
  const own = ((D.overlap[mode] || {})[limitKey(run())] || []).map(x => x[0]).sort().join();
  if (overlapLayer.getLayers().length !== own.split(",").filter(Boolean).length)
    throw new Error(`${mode}: ${overlapLayer.getLayers().length} bands, ${own}`);
  const word = {walk: "walking", bike: "biking"}[mode];
  if (own && word && !lg.getContainer().textContent.includes(`Car and ${word} overlap`))
    throw new Error(`${mode}: key does not name ${word}`);
}
if (JSON.stringify(D.overlap.walk) === JSON.stringify(D.overlap.bike))
  throw new Error("walking and cycling show the same overlap");
for (const mode of [...$("mode").options].map(o => o.value)) {
  $("mode").value = mode; $("mode").dispatchEvent(new Event("change"));
  if (overlapOf(run()).length) break;
}
$("showoverlap").checked = true; $("showflow").checked = true; draw();
const bands = overlapLayer.getLayers(), lines = flowLayer.getLayers();
const painted = [];
for (let o = cv._drawFirst; o; o = o.next) painted.push(o.layer);
const lastBand = Math.max(...bands.map(l => painted.indexOf(l)));
const firstLine = Math.min(...lines.map(l => painted.indexOf(l)));
if (!(lastBand >= 0 && lastBand < firstLine)) throw new Error("overlap painted over trips");
const r = run(), top = Math.max(...r.flow.map(f => f[1]));
const width = new Map(r.flow.map(([i, f]) => [i, 1 + 11 * Math.sqrt(f / top)]));
const [i] = overlapOf(r)[0];
if (Math.abs(bands[0].options.weight - (tripW(width.get(i)) + Math.max(3, 8 * tripK()))) > 1e-9) throw new Error("band width");
$("showflow").checked = false; draw();
if (overlapLayer.getLayers()[0].options.weight !== 1 + Math.max(3, 8 * tripK())) throw new Error("band width without trips");
"""
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_overlap_band_is_painted_beneath_the_trips(pages: list[Path]) -> None:
    for page in pages:
        if '"overlap":{"' in page.read_text():
            assert _result(page, OVERLAP) == ['data-ok="ok"']
            return
    pytest.fail("no demo map has car overlap")


# A destination with no area of its own has no total to take a share of; one
# with an area says "of N ... (P%)".
AREA = """
const r = D.runs.find(x => x.summary && x.summary.within_cap_weight != null);
const none = figures(r);
if (none.includes("<span>of ") || none.includes("%)")) throw new Error("no area: " + none);
r.summary.homes_counted = "in the demo area";
const some = figures(r);
if (!some.includes("<span>of ") || !some.includes("%)")) throw new Error("area: " + some);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_map_gives_a_share_only_for_a_destination_with_an_area(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    assert _result(page, AREA) == ['data-ok="ok"']


# Before anything is clicked: the study's chosen view, and the weighted-trips
# figure explained in the page's one tip box when its term is hovered, gone on
# the wheel or when the pointer leaves.
OPENS = """
if ($("mode").value !== "bike" || $("limit").value !== "5") throw new Error("opened on " + $("mode").value + " " + $("limit").value);
const term = [...document.querySelectorAll("#panel .gl")].find(g => g.textContent.startsWith("Weighted trips"));
if (!term) throw new Error("no weighted-trips term");
term.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
const shown = [...document.querySelectorAll('[role="tooltip"]')].filter(b => !b.hidden && getComputedStyle(b).display !== "none");
if (shown.length !== 1) throw new Error(shown.length + " tips shown");
const box = shown[0];
if (!box.textContent.startsWith("Not a count of trips") || !box.textContent.includes("National Household Travel Survey"))
  throw new Error("tip: " + box.textContent);
dispatchEvent(new WheelEvent("wheel"));
if (!box.hidden) throw new Error("tip stayed open after the wheel");
term.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
term.dispatchEvent(new MouseEvent("mouseout", {bubbles: true}));
if (!box.hidden) throw new Error("tip stayed open after the pointer left");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_map_opens_on_the_studys_view_and_explains_expected_trips(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, OPENS) == ['data-ok="ok"']


# A click on a destination's name in the key opens that destination's name on the map:
# its pop-up, with the link to its own map, where it has one, or else its name tip.
DEST_KEY = """
const rows = [...lg.getContainer().querySelectorAll("[data-dest]")];
if (rows.length !== DEST.length || !rows.length) throw new Error(rows.length + " key rows for " + DEST.length + " marks");
rows.forEach((row, i) => {
  const name = row.textContent;
  row.click();
  if (DEST[i].getPopup()) {
    const said = [...document.querySelectorAll(".leaflet-popup-content")].pop().textContent;
    if (!DEST[i].isPopupOpen() || !said.startsWith(name)) throw new Error("clicked " + name + ", pop-up: " + said);
    return;
  }
  const open = [...document.querySelectorAll(".leaflet-tooltip")].map(t => t.textContent);
  if (!DEST[i].isTooltipOpen() || !open.includes(name)) throw new Error("clicked " + name + ", open: " + open);
});
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_destination_in_the_key_opens_its_name_on_the_map(pages: list[Path]) -> None:
    for page in pages:
        assert _result(page, DEST_KEY) == ['data-ok="ok"'], page.parent.name


# Issue #83: a shorter limit lists its own barriers, worked out for the homes within
# it, never the full limit's; a listed one opens on the map when clicked.
SHORT_BARRIERS = """
const r = run(), full = D.runs.find(x => x.mode === r.mode && x.preset === r.preset && limitKey(x) === "");
if (limitKey(r) === "") throw new Error("the map should open on a shorter limit");
if (!full || !full.screen.length) throw new Error("none");
let checked = 0;
for (const v of D.runs.filter(x => limitKey(x) !== "")) {
  const whole = D.runs.find(x => x.mode === v.mode && x.preset === v.preset && limitKey(x) === "");
  if (!whole.screened) continue;
  checked++;
  if (!v.screened) throw new Error(v.id + " has no barriers of its own");
  const most = Object.fromEntries(whole.screen.map(s => [s.key + "|" + s.label, s.minutes]));
  for (const s of v.screen) {
    const was = most[s.key + "|" + s.label];
    if (was !== undefined && s.minutes > was + 0.11) throw new Error(s.label + " saves more at " + v.limit + " minutes than at the full limit");
  }
  $("mode").value = v.mode; $("mode").dispatchEvent(new Event("change"));
  $("limit").value = String(v.limit); $("limit").dispatchEvent(new Event("change"));
  $("run").value = v.id; $("run").dispatchEvent(new Event("change"));
  if (($("screenwrap").style.display === "none") !== !v.screen.length) throw new Error("the Barriers checkbox does not match " + v.id);
  $("showscreen").checked = true; draw();
  const panel = $("panel").textContent;
  if (panel.includes("full")) throw new Error("the panel speaks of the full limit: " + v.id);
  if (!panel.includes("Barriers count only the homes within it.")) throw new Error("no note on what the barriers count: " + v.id);
  const rows = [...document.querySelectorAll('#panel tr[data-go^="b:"]')];
  if (rows.length !== v.screen.length) throw new Error(rows.length + " rows for " + v.screen.length + " barriers: " + v.id);
  if (rows.length) { rows[0].click(); if (!document.querySelector(".leaflet-popup")) throw new Error("clicking a barrier opened nothing"); }
}
if (!checked) throw new Error("no shorter view was checked");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_shorter_limit_lists_its_own_barriers(pages: list[Path]) -> None:
    with_barriers = 0
    for page in pages:
        found = _result(page, SHORT_BARRIERS)
        assert found in (['data-ok="ok"'], ['data-err="none"']), (page.parent.name, found)
        with_barriers += found == ['data-ok="ok"']
    assert with_barriers, "no demo map has barriers to check"


# A run finished before each limit had its own barriers: its shorter views list
# none, and say where to find them, instead of borrowing the full limit's.
OLD_RUN = """
const v = D.runs.find(x => limitKey(x) !== "" && D.runs.some(f => f.mode === x.mode && f.preset === x.preset && limitKey(f) === "" && f.screen.length));
if (!v) throw new Error("no shorter view beside a full one with barriers");
if (v.screened || v.screen.length) throw new Error("the shorter view has barriers");
$("mode").value = v.mode; $("mode").dispatchEvent(new Event("change"));
$("limit").value = String(v.limit); $("limit").dispatchEvent(new Event("change"));
if ($("screenwrap").style.display !== "none") throw new Error("the Barriers checkbox is offered");
if (!$("panel").textContent.includes("This run did not work barriers out at this limit; choose")) throw new Error("no note");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_run_without_a_limits_barriers_lists_none_there(
    pages: list[Path], tmp_path: Path
) -> None:
    out = tmp_path / "out"
    shutil.copytree(pages[0].parent.parent, out)
    manifest = json.loads((out / "manifest.json").read_text())
    kept = {k: v for k, v in manifest["files"].items() if "limit-" not in k or "screen" not in k}
    assert len(kept) < len(manifest["files"])
    manifest["files"] = kept
    (out / "manifest.json").write_text(json.dumps(manifest))
    for page in build_maps(out, offline=True):
        assert _result(page, OLD_RUN) == ['data-ok="ok"'], page.parent.name


def test_a_barrier_that_helps_only_homes_past_the_limit_is_not_listed(pages: list[Path]) -> None:
    # Walking to the demo school: many places at the full limit, none within 5 minutes.
    run = pages[0].parent.parent / "school" / "walk-broach-2016"
    whole = gpd.read_parquet(run / "screen.parquet")
    near = gpd.read_parquet(run / "limit-5" / "screen.parquet")
    assert len(whole) > 0 and near.empty
    # Cycling there, the 5-minute list counts fewer homes and saves no more in all.
    run = pages[0].parent.parent / "school" / "bike-broach-2011"
    whole = gpd.read_parquet(run / "screen.parquet")
    near = gpd.read_parquet(run / "limit-5" / "screen.parquet")
    assert 0 < len(near) <= len(whole)
    assert near.analyzed_weight.max() < whole.analyzed_weight.max()
    saved = "weighted_generalized_minutes_saved"
    assert near[saved].sum() < whole[saved].sum()
    both = near.merge(whole, on=["treatment", "section_id"], suffixes=("", "_whole"))
    assert len(both) and (both[saved] <= both[f"{saved}_whole"] + 1e-6).all()


# The all-destinations page lists barriers too: each change once, its minutes
# added up over the destinations, each saying what it saves for which.
COMBINED_BARRIERS = """
if (!ALL) throw new Error("none");
const full = D.runs.filter(x => limitKey(x) === "" && x.screen.length);
if (!full.length) throw new Error("the all-destinations page lists no barriers");
for (const r of full) for (const s of r.screen) {
  if (!s.from) throw new Error("no destinations named for " + s.label);
  const parts = s.from.split(", ").map(p => parseFloat(p.match(/([\\d,.]+) min$/)[1].replace(/,/g, "")));
  const sum = parts.reduce((a, b) => a + b, 0);
  if (Math.abs(sum - s.minutes) > 0.05 * parts.length + 0.05) throw new Error(s.label + ": " + s.from + " is not " + s.minutes);
}
// Issue #83: a shorter view adds up the destinations' barriers at that limit, not the full one's.
const short = D.runs.find(x => limitKey(x) !== "" && full.some(f => f.mode === x.mode && f.preset === x.preset));
if (!short) throw new Error("no shorter view to check");
if (!short.screened) throw new Error("the shorter view has no barriers of its own");
const whole = full.find(f => f.mode === short.mode && f.preset === short.preset);
const total = rows => rows.reduce((a, s) => a + s.minutes, 0);
if (total(short.screen) >= total(whole.screen)) throw new Error("the shorter view saves as much as the full one");
$("mode").value = short.mode; $("mode").dispatchEvent(new Event("change"));
$("limit").value = String(short.limit); $("limit").dispatchEvent(new Event("change"));
$("showscreen").checked = true; draw();
if ($("panel").textContent.includes("full")) throw new Error("the panel speaks of the full limit");
if (document.querySelectorAll('#panel tr[data-go^="b:"]').length !== short.screen.length) throw new Error("rows do not match the shorter view's barriers");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_all_destinations_page_adds_up_each_barrier(pages: list[Path]) -> None:
    found = {page.parent.name: _result(page, COMBINED_BARRIERS) for page in pages}
    assert found.pop("all-destinations") == ['data-ok="ok"']
    assert all(v == ['data-err="none"'] for v in found.values()), found


def test_the_report_lists_the_destinations_barriers_together(pages: list[Path]) -> None:
    # Issue #73: the report's all-destinations section has the barriers added up.
    text = tables.build_report(pages[0].parent.parent)[0].read_text()
    together = text.split("## All destinations together", 1)[1].split("\n## ", 1)[0]
    assert "where a change would open new routes" in together
    assert "Saved for each destination" in together
    assert "added up over the destinations that list it" in together


# The Destination menu: every page of the study, this one chosen; picking another opens
# it with the same mode, route model and time limit.
MENU = """
const sel = $("dest"), names = [...sel.options].map(o => o.textContent).join("|");
if (names !== "All destinations|Demo Elementary|Downtown") throw new Error("menu: " + names);
if ($("destwrap").style.display === "none") throw new Error("menu hidden");
if (sel.options[sel.selectedIndex].textContent !== "%s") throw new Error("chosen: " + sel.value);
$("mode").value = "walk"; $("mode").dispatchEvent(new Event("change"));
for (const id of ["showexposure", "showscreen", "showoverlap"]) $(id).checked = true;
$("showcells").checked = false; draw();
sel.selectedIndex = %d; sel.dispatchEvent(new Event("change"));
"""
# Run in the page the menu opened: it is the page asked for, on the mode carried over,
# with the same layers on. A layer the page lacks (car overlap, on the all-destinations
# map) keeps the choice with its checkbox hidden, so it is back on the next page.
ARRIVED = """
if (!location.pathname.endsWith("%s")) throw new Error("opened " + location.pathname);
if (location.hash.includes(",,,,")) throw new Error("the address was not tidied: " + location.hash);
const sel = $("dest");
if (sel.options[sel.selectedIndex].textContent !== "%s") throw new Error("chosen: " + sel.selectedIndex);
if ($("mode").value !== "walk") throw new Error("mode: " + $("mode").value);
const on = [...document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")].filter(b => b.checked).map(b => b.id).join();
if (on !== "showoverlap,showflow,showexposure,showoutline,showscreen") throw new Error("layers: " + on);
if (!location.hash.endsWith(",,trips-risk-barriers-cars-outline")) throw new Error("address: " + location.hash);
if (!overlapOf(run()).length && $("overlapwrap").style.display !== "none") throw new Error("a layer with nothing to show");
"""


def _starting(page: Path, exercise: str, name: str) -> Path:
    """A copy of the page beside it that runs ``exercise`` once drawn, to open another."""
    copy = page.with_name(name)
    # It reports no "ok" of its own: only the page it opens can.
    started = RUN.replace('"data-ok", "ok"', '"data-started", "1"')
    assert started != RUN
    copy.write_text(page.read_text().replace("</body>", started % exercise, 1))
    return copy


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_destination_menu_opens_another_page_on_the_same_mode(pages: list[Path]) -> None:
    by_folder = {p.parent.name: p for p in pages}
    assert (
        '"pages":[{"id":"all-destinations","name":"All destinations","href":"../all-destinations/map.html"}'
        in (by_folder["school"].read_text())
    )
    trips = [
        ("all-destinations", "All destinations", 1, "school", "Demo Elementary"),
        ("school", "Demo Elementary", 2, "downtown", "Downtown"),
        ("downtown", "Downtown", 0, "all-destinations", "All destinations"),
    ]
    for start, chosen, pick, end, shown in trips:
        target = by_folder[end]
        kept = target.read_text()
        try:
            # The page the menu opens checks itself; the starting copy only picks it.
            target.write_text(
                kept.replace("</body>", RUN % (ARRIVED % (f"{end}/map.html", shown)), 1)
            )
            copy = _starting(by_folder[start], MENU % (chosen, pick), "_menu.html")
            assert _dump(copy) == ['data-ok="ok"'], (start, end)
        finally:
            target.write_text(kept)


# A link holds the whole view: where the map is, the run (mode, route model and time
# limit) and the layers that are on. The page it opens holds the same link again, and
# a link pasted over it shows its view without the page loading again.
VIEW_LINK = "39.75700,-104.99000,16,walk-broach-2016@5,,trips-risk-barriers"
VIEW = """
const fail = why => { throw new Error(why); };
const boxes = () => [...document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")].filter(b => b.checked).map(b => b.id).join();
const at = (lat, lng, zoom) => { const c = map.getCenter();
  if (map.getZoom() !== zoom || Math.abs(c.lat - lat) > 1e-4 || Math.abs(c.lng - lng) > 1e-4) fail("view: " + [c.lat, c.lng, map.getZoom()]); };
if (run().id !== "walk-broach-2016@5" || $("mode").value !== "walk" || $("limit").value !== "5") fail("run: " + run().id);
at(39.757, -104.99, 16);
if (boxes() !== "showflow,showexposure,showscreen") fail("layers: " + boxes());
if (!/,16,walk-broach-2016%405,,trips-risk-barriers$/.test(location.hash)) fail("address: " + location.hash);
if ($("copy").textContent !== "Copy link") fail("button: " + $("copy").textContent);
$("showagree").checked = true; $("showflow").checked = false; draw();
if (!location.href.endsWith(",,risk-barriers-agreement")) fail("address after a change: " + location.href);
for (const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) b.checked = false; draw();
if (!location.href.endsWith(",,none")) fail("address with every layer off: " + location.href);
history.replaceState(null, "", "#39.75500,-104.99200,14,bike-broach-2011,,time-outline");
dispatchEvent(new HashChangeEvent("hashchange"));
if (run().id !== "bike-broach-2011" || $("limit").value !== "") fail("pasted run: " + run().id);
at(39.755, -104.992, 14);
if (boxes() !== "showcells,showoutline") fail("pasted layers: " + boxes());
// A run this map lacks: its nearest, the same mode at the same limit, else the same mode.
if (!showRun("walk-no-such-model@5") || $("mode").value !== "walk" || $("limit").value !== "5") fail("same limit: " + $("limit").value);
if (!showRun("bike-no-such-model@7") || $("mode").value !== "bike" || $("limit").value !== "") fail("no such limit: " + $("limit").value);
if (showRun("boat-no-such-model")) fail("a mode the map lacks");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_link_opens_the_same_run_position_and_layers(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _linked(school, VIEW_LINK, VIEW) == ['data-ok="ok"']


# Links made before the layers were in them, and the address the Destination menu used
# to open: each still shows its run, with the layers a map starts with.
OLD_LINK = """
const boxes = [...document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")].filter(b => b.checked).map(b => b.id).join();
if (boxes !== "showflow,showcells,showexposure,showoutline") throw new Error("layers: " + boxes);
if (run().id !== "%s") throw new Error("run: " + run().id);
if (%s) throw new Error("zoom: " + map.getZoom());
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(
    ("fragment", "run", "placed"),
    [
        ("0,0,3", "bike-broach-2011@5", True),  # the study's opening view, where the link says
        ("0,0,3,walk-broach-2016", "walk-broach-2016", True),
        (",,,walk-broach-2016@5", "walk-broach-2016@5", False),
        ("sources", "bike-broach-2011@5", False),  # not a view at all
    ],
)
def test_an_older_link_still_opens_its_view(
    pages: list[Path], fragment: str, run: str, placed: bool
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    zoom = "map.getZoom() !== 3" if placed else "map.getZoom() === 3"
    assert _linked(school, fragment, OLD_LINK % (run, zoom)) == ['data-ok="ok"']


# A phone's screen, which headless Chrome will not open a window as narrow as: the page
# in a frame of that size, telling the page around it what it found.
FRAME = """<!doctype html><meta charset="utf-8"><body style="margin:0">
<iframe src="%s" width="%d" height="%d" style="border:0"></iframe>
<script>addEventListener("message", e => document.body.setAttribute("data-" + e.data[0], e.data[1]));</script>
</body>"""
TELL = """<script>window.addEventListener("load", () => setTimeout(() => {
  try { %s; parent.postMessage(["ok", "ok"], "*"); }
  catch (e) { parent.postMessage(["err", String(e && e.message || e)], "*"); }
}, 500));</script></body>"""
# A phone (spec section 14): two rows of controls at most, each whole on the screen and none
# in a row that scrolls out of sight (bike-safety-ca#194), the map filling the rest of the screen
# with Layers and zoom at the top right and a Key button at the bottom left, and the side
# panel a sheet over the map's foot, peeking with its headline, the notice and a row that
# opens the lists.  Filters, Layers and the key start closed, and open within the screen.
PHONE = """
const fail = why => { throw new Error(why); };
const box = e => e.getBoundingClientRect(), shown = e => !!e && e.getClientRects().length > 0;
if (innerWidth !== %d) fail("the frame is " + innerWidth + " px wide");
$("sheet").style.transition = "none";
if (!$("more").hidden || $("morebtn").getAttribute("aria-expanded") !== "false") fail("Filters starts open");
if ($("morebtn").textContent !== "Filters") fail("the button for the rest reads " + $("morebtn").textContent);
const h1 = document.querySelector("h1"), sw = $("modesw"), word = $("titlemode");
if (word.textContent !== {bike: "Biking", walk: "Walking"}[run().mode] + " routes") fail("the title: " + word.textContent);
if (h1.scrollWidth > h1.clientWidth || word.getClientRects().length > 1 || box(word).right > innerWidth) fail("the title is cut off or broken");
if (box(sw).top < box(h1).bottom || box(sw).top - box(h1).bottom > 12 || box(sw).bottom > box($("destwrap")).top) fail("the switch is not directly under the title");
if (box(sw).width < innerWidth - 30 || shown($("mode"))) fail("the switch is not across the screen");
for (const b of sw.children) if (box(b).height < 44 || b.scrollWidth > b.clientWidth || !shown(b.querySelector("svg"))) fail("a mode is cut off: " + b.textContent);
if (document.querySelector(".legend details").open) fail("the key starts open");
if (shown($("layers")) || $("laybtn").getAttribute("aria-expanded") !== "false") fail("the layers start open");
if (getComputedStyle($("banner")).display !== "none") fail("the banner repeats the panel's title");
// Two rows at most, the destination beside Filters, every control whole on the screen; the map
// runs from under them to the foot of the screen.
const row = [$("destwrap"), $("modewrap"), $("limitwrap"), $("morebtn")].filter(shown);
if (new Set(row.map(e => Math.round(box(e).top / 8))).size > 2) fail("the controls take more than two rows");
if (Math.abs(box($("destwrap")).top - box($("morebtn")).top) > 2) fail("Filters is not beside the destination");
if (box($("destwrap")).width - box($("dest")).width > 2) fail("the destination menu is narrower than its place: " + box($("dest")).width + " of " + box($("destwrap")).width);
for (const e of [...row, ...$("modesw").children]) if (box(e).left < 0 || box(e).right > innerWidth + 0.5) fail((e.id || e.textContent) + " is past the screen's edge");
if (getComputedStyle($("bar")).overflowX !== "visible") fail("the row of controls scrolls");
if (!$("pick").contains($("limitwrap")) || !$("more").contains($("print")) || !$("more").contains($("copy"))) fail("what the row and Filters hold");
const map = box($("map")), sh = box($("sheet"));
if (map.top > 0.22 * innerHeight) fail("the map starts " + Math.round(map.top) + " px down");
if (map.bottom < innerHeight - 1) fail("the map stops " + Math.round(innerHeight - map.bottom) + " px short of the foot");
for (const e of [$("dest"), $("morebtn"), $("laybtn"), document.querySelector(".leaflet-control-zoom-in"), document.querySelector(".legend summary"), $("grip").nextElementSibling.querySelector("#tolists")].filter(Boolean))
  if (box(e).height < 44 - 0.5 && e.id !== "grip") fail((e.id || e.className) + " is " + box(e).height + " px tall");
// Layers, then zoom, at the top right; the key and the credits clear of the sheet.
const lb = box($("laybtn")), zoom = box(document.querySelector(".leaflet-control-zoom"));
if (map.right - zoom.right > 20 || zoom.top - map.top > 20 || Math.abs(lb.top - zoom.top) > 2 || lb.right > zoom.left) fail("Layers then zoom are not one row at the top right");
const key = box(document.querySelector(".legend"));
if (key.left - map.left > 20 || key.bottom > sh.top || sh.top - key.bottom > 60) fail("the Key button is not at the bottom left, over the sheet (" + Math.round(sh.top - key.bottom) + " px)");
if (box(document.querySelector(".leaflet-control-attribution")).bottom > sh.top + 0.5) fail("the credits are under the sheet");
// The sheet's peek: the headline, the whole notice, and the row that opens the lists.
if (Math.abs(sh.height - peekH()) > 1 || sh.bottom < innerHeight - 1) fail("the sheet's peek is " + sh.height + " px at " + sh.bottom);
const warn = document.querySelector("#panel .pwarn");
if (!warn || warn.textContent !== document.querySelector("#titlebar .warn").textContent.trim()) fail("the notice is not in the sheet");
if (shown(document.querySelector("#titlebar .warn"))) fail("the notice is in the header as well");
if (warn.scrollWidth > warn.clientWidth || warn.scrollHeight > warn.clientHeight + 1 || box(warn).bottom > innerHeight) fail("the notice is cut off");
const tl = $("tolists");
const listed = !!$("lists").children.length;
if (listed !== !!tl || tl && (box(tl).bottom > innerHeight || box(tl).top < sh.top)) fail("the row for the lists is not in the peek: " + listed + " " + (tl && [box(tl).top, box(tl).bottom, sh.top, innerHeight]));
if (!/priority place/.test(document.querySelector("#panel .tiles").textContent)) fail("the headline count");
// Filters: the rest, across the screen.
$("morebtn").click();
if ($("more").hidden || !shown($("copy"))) fail("Filters did not open");
if (!/^Route model: the rules for choosing each route/.test($("runnote").textContent)) fail("note: " + $("runnote").textContent);
if (box($("more")).right > innerWidth || box($("more")).left < 0) fail("Filters is past the edge");
$("map").dispatchEvent(new PointerEvent("pointerdown", {bubbles: true}));
if (!$("more").hidden) fail("a press on the map left Filters open");
// Layers: opens under its button, within the map and above the sheet, and closes on a press elsewhere.
$("laybtn").click();
if (!shown($("layers")) || !shown($("flowwrap")) || !shown($("exposurewrap"))) fail("the layers did not open");
const lay = box($("layers"));
if (lay.left < map.left || lay.right > map.right || lay.bottom > map.bottom) fail("the layers are past the map");
if (!$("layers").contains(document.elementFromPoint(lay.left + 20, lay.bottom - 8))) fail("the open layers are under the sheet");
$("map").dispatchEvent(new PointerEvent("pointerdown", {bubbles: true}));
if (shown($("layers"))) fail("a press on the map left the layers open");
for (const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) b.checked = true;
draw();
// The key opens as a sheet across the foot, over the panel's peek.
document.querySelector(".legend summary").click();
const kopen = box(document.querySelector(".legend"));
if (!/Trips: modeled potential trips, not counts/.test(document.querySelector(".legend").textContent)) fail("the key on trips");
if (kopen.bottom < innerHeight - 1 || kopen.left > 1 || kopen.right < innerWidth - 1) fail("the key does not open across the foot");
if (!document.querySelector(".legend").contains(document.elementFromPoint(innerWidth / 2, innerHeight - 10))) fail("the key is under the sheet");
document.querySelector(".legend summary").click();
if (document.querySelector(".legend details").open || box(document.querySelector(".legend")).width > 200) fail("the key did not close");
if (!/Trips on this map are modeled potential trips/.test($("panel").textContent)) fail("the panel on trips");
if (document.documentElement.scrollWidth > innerWidth) fail("the page is " + document.documentElement.scrollWidth + " px wide");
// The row scrolls sideways; nothing else is past the edge.
const past = [...document.querySelectorAll("header *, .legend, #sheet, #panel *")].filter(e => !$("bar").contains(e) || $("more").contains(e)).filter(e => box(e).right > innerWidth + 0.5);
if (past.length || box($("bar")).right > innerWidth + 0.5) fail("past the edge: " + past.map(e => e.id || e.tagName).join());
// The row for the lists raises the sheet at them; a place in a list lowers it and shows the place.
if (listed) {
$("tolists").click();
if (!$("sheet").classList.contains("up") || $("grip").getAttribute("aria-expanded") !== "true") fail("the row did not raise the sheet");
const up = box($("sheet")), lists = box($("lists"));
if (up.top > box($("map")).top + 60) fail("the raised sheet leaves " + Math.round(up.top - map.top) + " px of map");
if (lists.top < up.top || lists.top > up.top + 60) fail("the lists are not at the top of the raised sheet");
const place = document.querySelector("#panel tr[data-go]");
if (place) { place.click();
  if ($("sheet").classList.contains("up")) fail("a place in the list left the sheet raised");
  if (!document.querySelector(".leaflet-popup")) fail("no pop-up for the place"); }
}
// The handle: a tap raises and lowers it, and so does a drag.
$("grip").click(); if (!$("sheet").classList.contains("up")) fail("a tap on the handle did not raise the sheet");
$("grip").click(); if ($("sheet").classList.contains("up")) fail("a tap on the handle did not lower the sheet");
const g = box($("grip")), at = (t, y) => $("grip").dispatchEvent(new PointerEvent(t, {bubbles: true, pointerId: 1, clientX: g.left + 20, clientY: y}));
const trailing = () => $("grip").dispatchEvent(new MouseEvent("click", {bubbles: true, detail: 1}));
at("pointerdown", g.top + 10); at("pointermove", g.top - 150); at("pointerup", g.top - 150); trailing();
if (!$("sheet").classList.contains("up")) fail("a drag up did not raise the sheet");
at("pointerdown", box($("grip")).top + 10); at("pointermove", box($("grip")).top + 300); at("pointerup", box($("grip")).top + 300); trailing();
if ($("sheet").classList.contains("up")) fail("a drag down did not lower the sheet");
// A touch drag may end with no click: the next press of the handle by keyboard still counts.
at("pointerdown", box($("grip")).top + 10); at("pointermove", box($("grip")).top - 150); at("pointerup", box($("grip")).top - 150);
$("grip").click();
if ($("sheet").classList.contains("up")) fail("the first key press after a drag did nothing");
// A fresh tap moments after a touch drag counts too: only the drag's own click is passed over.
const g0 = box($("grip")).top;
at("pointerdown", g0 + 10); at("pointermove", g0 - 150); at("pointerup", g0 - 150);
if (!$("sheet").classList.contains("up")) fail("a drag up did not raise the sheet");
const g1 = box($("grip")).top;
at("pointerdown", g1 + 10); at("pointerup", g1 + 10); trailing();
if ($("sheet").classList.contains("up")) fail("a fresh tap just after a drag did nothing");
// All sources, under the lowered sheet's credits, raises it and puts focus on Sources.
document.querySelector("a.allsrc").click();
if (document.activeElement !== document.querySelector("#sources summary") || document.activeElement.closest("[inert]")) fail("All sources left focus on " + document.activeElement.outerHTML.slice(0, 60));
sheet(false);
// Lowered, the keyboard reaches only what the peek shows; raised, the rest.
const reach = () => [...$("panel").querySelectorAll("a[href],button,summary,[tabindex]")].filter(e => !e.closest("[inert]"));
if (reach().some(e => !e.closest(".ph"))) fail("the lowered sheet lets the keyboard reach " + reach().filter(e => !e.closest(".ph")).map(e => e.id || e.textContent.trim().slice(0, 20)));
sheet(true);
if (!reach().some(e => e.closest("#modeldetails"))) fail("the raised sheet keeps Model details from the keyboard");
sheet(false);
// The layers' help opens under the controls: it covers none of them and fits the screen.
$("laybtn").click(); $("helpbtn").click();
if ($("help").hidden) fail("the help did not open");
if (document.documentElement.scrollWidth > innerWidth) fail("with help open the page is " + document.documentElement.scrollWidth + " px wide");
const helpAt = box($("help"));
for (const c of document.querySelectorAll("header label, header select, header button")) { const at = box(c);
  if (at.width && !$("help").contains(c) && at.bottom > helpAt.top + 1 && at.top < helpAt.bottom - 1) fail("the help covers " + (c.id || c.textContent)); }
if (![...$("help").querySelectorAll("a")].some(a => a.textContent === "How to use this map")) fail("no guide link in the help");
$("helpclose").click();
if (!$("help").hidden) fail("the help did not close");
"""
LONG_NAME = "Saint Bartholomew the Great Elementary and Middle School"


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("width", [320, 360, 390, 760])
def test_the_map_fits_a_phone_and_opens_on_the_map(pages: list[Path], width: int) -> None:
    for page in pages:
        text = page.read_text().replace("Demo Elementary", LONG_NAME)
        assert LONG_NAME in text and "</body>" in text
        inner, outer = page.with_name("_phone.html"), page.with_name("_frame.html")
        inner.write_text(text.replace("</body>", TELL % (PHONE % width), 1))
        outer.write_text(FRAME % (inner.name, width, 700))
        try:
            assert _dump(outer) == ['data-ok="ok"'], page.parent.name
        finally:
            inner.unlink()


# A wide screen opens with More options closed too, so the map has the room.
WIDE = """
if (!$("more").hidden || $("morebtn").getAttribute("aria-expanded") !== "false") throw new Error("the settings start open");
if (getComputedStyle($("banner")).display !== "none") throw new Error("the banner repeats the panel's title");
if (!document.querySelector("#panel h2.pt")) throw new Error("no title in the panel");
const mapTop = () => $("map").getBoundingClientRect().top, closed = mapTop();
$("morebtn").click();
if ($("more").hidden || !$("runnote").offsetParent) throw new Error("the settings did not open");
if (mapTop() !== closed) throw new Error("the open settings push the map down");
$("morebtn").click();
if (!$("more").hidden || $("runnote").offsetParent) throw new Error("the settings did not close");
$("morebtn").click(); $("map").click();
if (!$("more").hidden) throw new Error("a click elsewhere left the settings open");
// The map's own buttons stop a click from bubbling: a press on one closes the settings too.
const zoom = document.querySelector(".leaflet-control-zoom-in");
$("morebtn").click(); zoom.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true})); zoom.click();
if (!$("more").hidden) throw new Error("the zoom button left the settings open");
$("morebtn").click(); $("showflow").dispatchEvent(new PointerEvent("pointerdown", {bubbles: true}));
if (!$("more").hidden) throw new Error("a press in the Layers panel left the settings open");
$("morebtn").click(); document.querySelector(".leaflet-control-zoom-out").focus();
if (!$("more").hidden) throw new Error("focus on the zoom buttons left the settings open");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_wide_screen_opens_with_the_settings_closed(pages: list[Path]) -> None:
    assert _result(pages[0], WIDE) == ['data-ok="ok"']


# The all-destinations banner counts the places instead of naming each: a study with
# many runs its list to lines above the map.  The panel keeps the names, folded away.
ALL_BANNER = """
const n = D.combined.length, sub = $("bsub").textContent;
if (!sub.endsWith(n === 2 ? "the routes to both destinations, added up" : `the routes to all ${n} destinations, added up`)) throw new Error("banner: " + sub);
D.combined = [...D.combined, "A third place"];
if (allOf() !== "the routes to all 3 destinations") throw new Error("three: " + allOf());
D.combined = D.combined.slice(0, n);
for (const name of D.combined) if (sub.includes(name)) throw new Error("the banner names " + name);
const fold = document.querySelector("#panel details.places");
if (!fold || fold.open) throw new Error("the panel's list of places is missing or open");
if (!fold.textContent.includes(D.combined.join(", "))) throw new Error("list: " + fold.textContent);
if (fold.querySelector("summary").textContent !== `The ${n} destinations`) throw new Error("summary");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_all_destinations_banner_counts_its_places(pages: list[Path]) -> None:
    together = next(p for p in pages if p.parent.name == "all-destinations")
    assert _result(together, ALL_BANNER) == ['data-ok="ok"']


# The print view (redesign spec section 17), set as a print sets it: one Letter landscape page
# of 10 by 7.5 in inside its margins; the title and a line of the count and filters; the map at
# about two thirds of the width (a little less beside a long key) with the key and the top
# priorities beside it; the notices,
# sources, this view's address and the date below; no menus, panel or map buttons; nothing
# under 9pt (12px). Run with no layer on and with every layer on.
PRINT = """
const fail = why => { throw new Error(why); }, box = e => e.getBoundingClientRect(), shown = e => !!e && getComputedStyle(e).display !== "none" && e.offsetParent !== null;
const sourcesNote = $("pdata"), sourcesWere = sourcesNote.textContent;
// [every layer on, extra sections in the key (3 is as long as the crash layers make it), the
// number of attendance areas in the sources]; 12 is MANY_SOURCES in test_report.py. Sources over
// three lines print on a page of their own.
// -1 is the two ordinary credits, Streets and Population, that must not push the foot over.
for (const [every, long, areas] of [[false, 0, 0], [false, 0, -1], [false, 0, -2], [true, 0, 0], [true, 3, 12], [true, 3, 45], [true, 16, 0]]) {
  for (const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) b.checked = every && b.parentElement.style.display !== "none";
  draw();
  // Each extra section of the key is as long as a crash layer's on a real study's map.
  const note = '<div class="note">' + "A note on what this layer counts and where it comes from, as long as the real ones. ".repeat(3) + "</div>";
  if (long) lg.getContainer().querySelector(".kb").insertAdjacentHTML("beforeend", Array.from({length: long}, (_, i) => ["Recorded crashes", "Risky intersections", "Unusual corners"][i] || `Another layer ${i}`).map(n => `<b>${n}</b>` + '<div><span class="sw"></span>one kind of mark</div>'.repeat(5) + note).join(""));
  sourcesNote.textContent = sourcesWere;
  // A foot of a fractional height, as a print font gives it: the rounding must not break the page.
  // And a foot made 100px taller (a long notice) beside a key of 16 sections: too much for one page.
  $("pfoot").style.paddingBottom = areas < 0 ? "0.45px" : long === 16 ? "100px" : "";
  // -2 is a short credit in three scripts, which the browser lays out as several runs on one line.
  if (areas === -2) sourcesNote.append(" Example City (بلدية المثال); Example district (עיריית העיר).");
  if (areas === -1) sourcesNote.append(" Streets: © OpenStreetMap contributors (ODbL); Population: US Census Bureau, 2020 Census, Demographic and Housing Characteristics.");
  if (areas > 0) sourcesNote.append(" Streets: © OpenStreetMap contributors (ODbL); Population: US Census Bureau, 2020 Census, Demographic and Housing Characteristics; Home locations: Overture buildings, © OpenStreetMap contributors, Overture Maps Foundation (ODbL); Local sidewalks: Sidewalks (City of Example); " + Array.from({length: areas}, (_, i) => `Attendance area, School ${i + 1}: Example School District`).join("; ") + ".");
  toPrint();
  const below = document.body.classList.contains("keybelow");
  if (long && !document.body.classList.contains("dense")) fail("a long key was not fitted");
  for (const sel of ["#panel", "#laybtn", ".leaflet-control-layers", ".leaflet-control-zoom", ".leaflet-control-container .legend", "#bar"]) if (shown(document.querySelector(sel))) fail(sel + " prints");
  const m = box($("map")), s = box($("pside")), f = box($("pfoot")), b = box($("banner"));
  const part = m.width / (m.width + s.width);
  if ((part > 0.72 || part < (document.body.classList.contains("densest") ? 0.54 : 0.6))) fail("the map is not about two thirds of the width: " + Math.round(m.width) + " and " + Math.round(s.width));
  if (below && box($("pkey")).top < m.bottom) fail("the key below the map overlaps it");
  if (s.left < m.right || s.top > m.top + 1 || s.height > m.height + 1) fail("the key is not beside the map: " + [s.left, m.right, s.height, m.height].map(Math.round));
  // Only the long case may put the whole foot on a second sheet; the first then holds the rest.
  const two = document.body.classList.contains("twopage");
  // Twelve fit on one sheet in some fonts and not in others.
  if (long === 16 && !two) fail("a long key and a tall foot kept the foot on page 1");
  if (two && areas < 0 || two && !areas && long < 16 || two && getComputedStyle($("pfoot")).breakBefore !== "page") fail("a second page: " + [two, areas]);
  const tall = Math.max(two ? 0 : f.bottom, m.bottom, s.bottom, box($("pkey")).bottom) - b.top;
  if (f.top < Math.max(m.bottom, s.bottom) || tall > 7.5 * 96) fail("not one page: " + Math.round(tall) + " px tall " + [b.top, m.top, m.bottom, s.top, s.bottom, f.top, f.bottom, long, every].map(v => typeof v === "number" ? Math.round(v) : v));
  if (tall < 7.5 * 96 - 48 && m.height < 5.6 * 96 - 1) fail("the map leaves the page part empty: " + Math.round(tall) + " px of 720, map " + Math.round(m.height));
  const shownTrips = $("showflow").checked, said = $("pfilters").textContent;
  if (said.includes("modeled potential trips") !== shownTrips) fail("the line does not say whether Trips is on: " + said);
  if (capOf(run()) !== null && !said.includes("longest trip")) fail("the line leaves out the longest trip: " + said);
  if (getComputedStyle($("banner")).borderBottomWidth !== "2px") fail("no 2px rule under the title");
  if (!$("pcount").textContent.includes("priority place") || !$("pfilters").textContent) fail("no line of the count and filters");
  if (!$("pview").textContent.includes(location.href) || !/Printed /.test($("pview").textContent) || !$("pwarn").textContent) fail("the foot's address, date or notice");
  // Sources longer than three lines print on their own page, and the foot says so.
  const own = document.body.classList.contains("srcpage");
  if (areas > 0 && !own || (!areas || areas === -2) && own) fail("the sources' page: " + [own, areas]);
  if (own && (!shown($("psrc")) || shown($("pdata")) || !shown($("psee")) || !$("psrclist").textContent.includes(areas > 0 ? "Example School District" : "") || !two && getComputedStyle($("psrc")).breakBefore !== "page")) fail("the sources are not on a page of their own");
  if (!own && (shown($("psrc")) || !shown($("pdata")) || shown($("psee")))) fail("the sources are not in the foot");
  const rows = $("ptop").querySelectorAll("tr");
  if (rows.length && !shown($("ptop").querySelector("h3"))) fail("the top places have no heading");
  if (below && getComputedStyle($("pkey")).columnCount !== "6") fail("the key below the map is in " + getComputedStyle($("pkey")).columnCount + " columns");
  if ((run().exposure || []).length && rows.length < 2 || rows.length > 6 || [...rows].some(r => r.children.length !== 4)) fail("the top priorities: " + rows.length + " rows");
  for (const e of document.querySelectorAll("#banner *, #pside *, #pkey *, #pfoot *, #psrc *")) if (e.childNodes.length && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && shown(e) && parseFloat(getComputedStyle(e).fontSize) < 11.9) fail("text under 9pt: " + e.outerHTML.slice(0, 60));
  fromPrint();
  if (shown($("pside")) || !shown($("panel")) || document.body.classList.contains("twopage") || document.body.classList.contains("srcpage") || $("pkey").parentElement !== $("pside")) fail("the page did not come back from printing");
}
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 600), (1280, 800), (1280, 1080)])
def test_the_print_view_is_one_landscape_page(pages: list[Path], size: tuple[int, int]) -> None:
    # The window's height changes nothing on paper.
    for name in ("school", "all-destinations"):
        page = next(p for p in pages if p.parent.name == name)
        assert _result(page, PRINT, size=size) == ['data-ok="ok"'], name


# A link that lists its layers shows exactly those, even with a place in it: only a
# link from before the layers were listed opens its place on the layers a map starts with.
PLACE_AND_LAYERS = """
const boxes = [...document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")].filter(b => b.checked).map(b => b.id).join();
if (boxes !== "showflow") throw new Error("layers: " + boxes);
if (!location.hash.endsWith(",walk-broach-2016,,trips")) throw new Error("address: " + location.hash);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_place_in_a_link_does_not_add_to_the_layers_it_lists(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    tag = re.search(r'"tag":"([A-Z][0-9]+)"', school.read_text())
    assert tag is not None
    link = f"0,0,3,walk-broach-2016,{tag[1]},trips"
    assert _linked(school, link, PLACE_AND_LAYERS) == ['data-ok="ok"']


# An older link pasted over an open map, by the browser's own event: its run and
# position, and the layers a map starts with, whatever was ticked before. A fragment
# that is no view changes nothing.
PASTED_OLD_LINK = """
const fail = why => { throw new Error(why); };
const boxes = () => [...document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")].filter(b => b.checked).map(b => b.id).join();
const pasted = async fragment => { const shown = new Promise(done => addEventListener("hashchange", done, {once: true}));
  location.hash = fragment; await shown; };
for (const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) b.checked = b.id === "showexposure";
draw();
if (boxes() !== "showexposure") fail("before: " + boxes());
await pasted("#39.75600,-104.99000,16,walk-broach-2016");
if (run().id !== "walk-broach-2016" || map.getZoom() !== 16) fail("view: " + run().id + " at zoom " + map.getZoom());
if (boxes() !== "showflow,showcells,showexposure,showoutline") fail("layers: " + boxes());
if (!location.hash.endsWith(",16,walk-broach-2016,,trips-time-risk-outline")) fail("address: " + location.hash);
$("showagree").checked = true; draw();
await pasted("#39.75600,-104.99000,15");
if (run().id !== "walk-broach-2016" || map.getZoom() !== 15) fail("position only: " + run().id + " at zoom " + map.getZoom());
if (boxes() !== "showflow,showcells,showexposure,showoutline") fail("position only, layers: " + boxes());
$("showagree").checked = true; draw();
await pasted("#sources");
if (boxes() !== "showagree,showflow,showcells,showexposure,showoutline" || map.getZoom() !== 15) fail("not a view: " + boxes());
if (!location.hash.endsWith(",,trips-time-risk-agreement-outline")) fail("address not tidied: " + location.hash);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_an_older_link_pasted_over_an_open_map_shows_the_starting_layers(
    pages: list[Path],
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    found = _linked(school, VIEW_LINK, PASTED_OLD_LINK, RUN_WAITING)
    assert found == ['data-ok="ok"']


# The same with the map moving between the paste and the browser's report of it, as a
# late resize of the map does on a busy machine: the move writes the old view back into
# the address, and the pasted link must still win.
PASTED_THEN_MOVED = PASTED_OLD_LINK.replace(
    "location.hash = fragment;", 'location.hash = fragment; map.fire("moveend");', 1
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_pasted_link_wins_over_a_move_before_the_browser_reports_it(
    pages: list[Path],
) -> None:
    assert PASTED_THEN_MOVED != PASTED_OLD_LINK
    school = next(p for p in pages if p.parent.name == "school")
    found = _linked(school, VIEW_LINK, PASTED_THEN_MOVED, RUN_WAITING)
    assert found == ['data-ok="ok"']


@pytest.fixture(scope="module")
def compared(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    """The demo town's maps with two route models for walking and one for cycling."""
    out = tmp_path_factory.mktemp("compared")
    study = config.load(DEMO)
    study = dataclasses.replace(
        study,
        presets={**study.presets, "walk": ("broach-2016", "shortest")},
        shorter_limits_min=(5.0,),
    )
    cli.build(study, out)
    return build_maps(out, offline=True)


# The panel gives the headline figures, then the lists of the layers that are on.  The
# figures a run is checked by are in Model details, closed until asked for.
DETAILS = """
const fail = why => { throw new Error(why); };
const details = () => $("modeldetails"), text = () => details().textContent;
const before = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
$("mode").value = "bike"; $("mode").dispatchEvent(new Event("change"));
if (!details() || details().open) fail("Model details is missing or starts open");
if (details().querySelector("summary").textContent !== "Model details") fail("its label");
for (const table of document.querySelectorAll("#panel table")) if (!details().contains(table) && !table.matches(".top")) fail("a table before any layer is on");
if (!document.querySelector("#panel .figs")) fail("no headline figures");
$("showexposure").checked = true; $("showscreen").checked = true; draw();
const rows = [...document.querySelectorAll("#panel tr[data-go]")];
if (!rows.length || !rows.some(r => r.dataset.go.startsWith("b:"))) fail("no results listed");
if (!rows.every(r => before(r, details()))) fail("disclosures ahead of the results");
if (!rows.filter(r => !r.dataset.go.startsWith("b:")).every(r => before(r, document.querySelector("#panel .lead")))) fail("the figures ahead of the priority places");
if (!before(document.querySelector("#panel .lead"), details())) fail("the explanation after Model details");
for (const table of document.querySelectorAll("#panel table"))
  if (!details().contains(table) && !table.querySelector("tr[data-go]")) fail("a table of figures ahead of Model details");
if (!before(details(), $("how"))) fail("Model details after How this map is made");
const r = run();
if (!r.label || r.label === r.preset) fail("no short name for the route model: " + r.label);
for (const said of ["Route model in use: " + r.label, r.title, "How this route model works", "Within 5 minutes",
    "Routes per starting point, on average", "a group of residents counted at one place", "(" + r.summary.decay_curve + ")",
    "one route model for biking"]) if (!text().includes(said)) fail("Model details lacks: " + said);
if (text().includes("under each route model") || text().includes("Model agreement")) fail("a comparison with one model");
if (document.querySelector("#panel > p:last-child").textContent.includes(r.label)) fail("the model is named outside Model details");
details().open = true; details().dispatchEvent(new Event("toggle"));
$("showscreen").checked = false; draw();
if (!details().open) fail("Model details closed itself when the map was drawn again");
"""

# With several route models: the comparison, and what Model agreement compares.
COMPARED = """
const fail = why => { throw new Error(why); };
const details = () => $("modeldetails"), text = () => details().textContent;
const note = el => el.title || el.dataset.tip || "";
$("mode").value = "walk"; $("mode").dispatchEvent(new Event("change"));
if ($("agreewrap").style.display === "none") fail("no Model agreement for two models");
if (!/tested for this way of getting there and longest trip counted.*busiest 10%.*under every model.*only some/.test(note($("agreewrap"))))
  fail("the checkbox's note: " + note($("agreewrap")));
if (!text().includes("Walking under each route model")) fail("no comparison");
const named = [...details().querySelectorAll("tr")].map(t => t.cells[0].textContent);
// Each route model by its short name for readers, not its file name.
for (const model of ["Adults, typical", "Shortest distance"]) if (!named.includes(model)) fail("the comparison lacks " + model);
if (details().querySelectorAll("tr.on").length !== 1) fail("the model in use is not marked");
for (const said of ["Model agreement", "under every route model tested for this way of getting there and longest trip counted",
    "among them under only some", "not which is right"]) if (!text().includes(said)) fail("Model details lacks: " + said);
if (/how sure|safer bet/.test($("panel").textContent)) fail("agreement described as certainty");
$("showagree").checked = true; draw();
const key = document.querySelector(".legend .kb").textContent;
for (const said of ["Model agreement: the busiest 10% of streets with trips", "under every route model tested", "under only some of them",
    "Compares the 2 route models tested for walking within 20 minutes, the longest trip counted."])
  if (!key.includes(said)) fail("the key lacks: " + said);
$("limit").value = "5"; $("limit").dispatchEvent(new Event("change"));
if (run().limit !== 5) fail("not at the shorter limit");
if (!text().includes("Walking under each route model, within 5 minutes")) fail("the comparison does not name the limit");
if ($("agreewrap").style.display === "none") fail("no Model agreement at the shorter limit");
const short = document.querySelector(".legend .kb").textContent;
if (!short.includes("Compares the 2 route models tested for walking within 5 minutes.")) fail("the key at the shorter limit: " + short);
if (short.includes("longest trip counted")) fail("the key speaks of the full limit at a shorter one");
$("mode").value = "bike"; $("mode").dispatchEvent(new Event("change"));
if ($("agreewrap").style.display !== "none") fail("Model agreement offered for one model");
if (!text().includes("one route model for biking") || text().includes("Model agreement")) fail("cycling: " + text());
"""

# Every destination together has no figures of its own, but still names its route model.
DETAILS_ALL = """
const text = $("modeldetails").textContent;
if (!text.includes("Route model in use: " + run().label)) throw new Error("no route model: " + text);
if ($("modeldetails").querySelector("table")) throw new Error("a table of one destination's figures");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_panel_lists_its_disclosures_then_its_results(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, DETAILS) == ['data-ok="ok"']
    together = next(p for p in pages if p.parent.name == "all-destinations")
    assert _result(together, DETAILS_ALL) == ['data-ok="ok"']


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_model_details_compares_route_models_and_explains_agreement(compared: list[Path]) -> None:
    school = next(p for p in compared if p.parent.name == "school")
    assert _result(school, COMPARED) == ['data-ok="ok"']


# Help is its own action: a button lists what each layer shows without turning any on
# or off, by mouse, touch or keyboard, and closes again.  The guide is linked beside it.
HELP = """
const fail = why => { throw new Error(why); };
const help = $("help"), btn = $("helpbtn"), link = $("guidelink");
const boxes = () => [...document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")].filter(b => b.checked).map(b => b.id).join();
if (!help.hidden || btn.getAttribute("aria-expanded") !== "false") fail("the help starts open");
if (link.hidden || !link.closest("header") || link.textContent !== "How to use this map" || link.href !== D.docs.guide)
  fail("no guide link by the controls");
const before = boxes();
$("laybtn").click();  // Layer help is in the Layers panel, which starts closed
btn.focus(); btn.click();
if (help.hidden || btn.getAttribute("aria-expanded") !== "true") fail("the button did not open the help");
if (boxes() !== before) fail("opening the help changed the layers");
const terms = [...help.querySelectorAll("dt")];
const said = name => { const t = terms.find(t => t.textContent.startsWith(name)); return t ? t.nextElementSibling.textContent : fail("the help lacks " + name); };
for (const name of ["Destination", "Getting there by", "Barriers", "Trips", "Travel time"]) said(name);
if (!said("Priority places").includes("places to watch")) fail("the note on risk: " + said("Priority places"));
if (!terms.some(t => t.textContent === "Longest trip") || !terms.some(t => t.textContent.endsWith(" (under More options)"))) fail("settings under More options: " + terms.map(t => t.textContent));
if (terms.some(t => !t.textContent.trim())) fail("a control with no name in the help");
for (const w of document.querySelectorAll("#layers label, #more label"))
  if (w.style.display === "none" && terms.some(t => t.textContent.startsWith(nameOf(w)))) fail("the help lists a control this map lacks: " + nameOf(w));
if (![...help.querySelectorAll("a")].some(a => a.href === D.docs.guide)) fail("no guide link in the help");
const at = help.getBoundingClientRect();
for (const c of document.querySelectorAll("header label, header select, header button")) { const r = c.getBoundingClientRect();
  if (r.width && !help.contains(c) && r.bottom > at.top + 1 && r.top < at.bottom - 1) fail("the help covers " + (c.id || c.textContent)); }
document.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
if (!help.hidden || btn.getAttribute("aria-expanded") !== "false" || document.activeElement !== btn) fail("Escape did not close the help");
if (!$("layers").getClientRects().length) fail("Escape closed the Layers panel along with the help");
btn.click(); $("helpclose").click();
if (!help.hidden || document.activeElement !== btn) fail("Close did not close the help");
// A tap shows no note over the controls; a mouse after it does.
const label = $("exposurewrap"), tip = $("tip");
btn.blur();
if (!tip.hidden) fail("the button's note stays after focus leaves it");
label.dispatchEvent(new PointerEvent("pointerdown", {pointerType: "touch", bubbles: true}));
label.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
if (!tip.hidden) fail("a tap left a note over the controls");
label.dispatchEvent(new PointerEvent("pointerdown", {pointerType: "mouse", bubbles: true}));
label.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
if (tip.hidden) fail("no note for a mouse after a touch");
label.dispatchEvent(new PointerEvent("pointerdown", {pointerType: "touch", bubbles: true}));
if (!tip.hidden) fail("a tap left the note that was showing over the controls");
const term = document.querySelector("#panel .gl");
term.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
if (tip.hidden) fail("a touch stops the notes in the list too");
term.dispatchEvent(new MouseEvent("mouseout", {bubbles: true}));
// An outline's help says whether it limits whose homes count.
const outline = served => { D.outlines = [{name: "School attendance zone", served, rings: []}];
  $("outlinelab").textContent = "School attendance zone"; draw(); btn.click();
  const row = [...help.querySelectorAll("dt")].find(t => t.textContent.startsWith("School attendance zone"));
  const note = row ? row.nextElementSibling.textContent : fail("the help lacks the outline"); $("helpclose").click(); return note; };
if (!outline(true).includes("only homes inside it count")) fail("an outline that limits the homes: " + outline(true));
if (!outline(false).includes("homes outside it still count")) fail("an outline that is only drawn: " + outline(false));
if ($("showoutline").getAttribute("aria-description") !== noteOf($("outlinewrap"))) fail("the outline's description");
// Each control is described for a screen reader, hovered or not.
for (const id of ["showexposure", "showscreen", "showflow", "run", "limit", "copy", "morebtn", "helpbtn"])
  if (!($(id).getAttribute("aria-description") || "").trim()) fail("no description for " + id);
if (!$("showexposure").getAttribute("aria-description").includes("Priority places")) fail("the description of risk");
if (!noteOf($("overlapwrap")).includes("to this map's destination only, not all the traffic")) fail("car overlap: " + noteOf($("overlapwrap")));
"""

# Each list that is on has short help under its first heading, with a link that says
# where it goes; the figures say whose homes they count.
LIST_HELP = """
const fail = why => { throw new Error(why); };
const told = () => [...document.querySelectorAll("#panel a")];
if (told().some(a => /barrier improvements/.test(a.textContent))) fail("help for lists that are off");
$("showscreen").checked = true; draw(); $("alllist").click();
const one = (text, href) => { const found = told().filter(a => a.textContent === text);
  if (found.length !== 1 || found[0].href !== href) fail(text + ": " + found.map(a => a.href)); return found[0]; };
const first = rows => document.querySelector("#panel " + rows);
const ahead = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
const risk = one("How are priorities chosen?", D.docs.risk), barriers = one("How are barrier improvements ranked?", D.docs.barriers);
if (!ahead(risk, first('tr[data-go]:not([data-go^="b:"])')) || !ahead(barriers, first('tr[data-go^="b:"]')) || ahead(barriers, risk))
  fail("help away from its list");
if (!barriers.parentElement.textContent.startsWith("Each change is tried on its own; it is a screen of where to look, not a design or cost."))
  fail("the barrier list's caveat: " + barriers.parentElement.textContent);
if (!$("how").textContent.includes("travel time plus the route model’s extra minutes for traffic stress, crossings and turns"))
  fail("what the barrier score counts");
const reads = told().filter(a => a.textContent === "How to read this list").map(a => a.href);
if (reads.join() !== [D.docs.guide + "#2-where-routes-meet-traffic-danger", D.docs.guide + "#4-barriers"].join()) fail("guide sections: " + reads);
const s = run().summary, panel = $("panel").textContent;
if (!panel.includes(s.homes_counted ? "living " + s.homes_counted + ". Homes elsewhere are left out" : "at every home with a route there")) fail("whose homes count");
if (s.decay_curve && s.decay_curve !== "none" && !panel.includes("The trip lines count nearer homes more")) fail("how trips are weighted");
if (!ahead(risk, document.querySelector("#panel .figs"))) fail("the figures ahead of the priority places");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_help_for_the_layers_is_its_own_action(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, HELP) == ['data-ok="ok"']


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_each_list_has_help_and_the_figures_say_whose_homes_count(pages: list[Path]) -> None:
    for page in pages:
        if page.parent.name != "all-destinations":
            assert _result(page, LIST_HELP) == ['data-ok="ok"'], page.parent.name


def test_the_guide_has_the_sections_the_map_links_to() -> None:
    root = Path(__file__).resolve().parents[1]
    page = (root / "src" / "walkbike_routes" / "report" / "map.html").read_text()
    named = re.search(r"const GUIDE_AT=\{([^}]*)\}", page)
    assert named is not None
    wanted = re.findall(r'"([^"]+)"', named[1])
    guide = (root / "docs" / "using-the-maps.md").read_text()
    # A heading's anchor, as GitHub and Python-Markdown's toc make it.
    anchors = {
        re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-")
        for h in re.findall(r"^#+ (.+)$", guide, flags=re.M)
    }
    # And the ones written out, which keep an older name's links working.
    anchors |= set(re.findall(r'<a id="([^"]+)"></a>', guide))
    assert wanted and set(wanted) <= anchors, (wanted, sorted(anchors))


TINY = (
    EXERCISE
    + BIKING
    + """
for (const id of ["showcrash", "showunusual"]) { $(id).checked = true; $(id).dispatchEvent(new Event("change")); }
const said = [...lg.getContainer().querySelectorAll(".ref")].map(r => r.textContent).join();
if (said !== "0.001,0.002,0.001,0.002") throw new Error("key values: " + said);
"""
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_tiny_values_never_read_zero_in_the_key(pages: list[Path]) -> None:
    """A largest value below 0.005 keeps its figures in both value keys."""
    page = next(p for p in pages if p.parent.name == "school")
    values = [0.001, 0.002, 0.003, 0.004]
    corners = ",".join(
        f'[0.000{i + 1},0.0002,{i + 1},{v},0,"Made-up St"]' for i, v in enumerate(values)
    )
    unusual = ",".join(
        f'[0.000{i + 1},0.0004,1,0,{v},"Made-up St"]' for i, v in enumerate(reversed(values))
    )
    text = page.read_text().replace('"crash":[]', f'"crash":[{corners}]', 1)
    text = text.replace('"unusual":[]', f'"unusual":[{unusual}]', 1)
    page.with_name("tiny.html").write_text(text)
    assert _result(page.with_name("tiny.html"), TINY) == ['data-ok="ok"']


# A shared link reopens what the sharer saw: the place whose pop-up was open, of any
# kind, and the background. Closing the pop-up takes the place out of the address.
OPEN_PLACE = """
const fail = why => { throw new Error(why); };
const slot = i => decodeURIComponent(location.hash.slice(1).split(",")[i + 1] || "");
const shown = async fragment => { const done = new Promise(ok => addEventListener("hashchange", ok, {once: true}));
  location.hash = fragment; await done; };
if (slot(4) !== "%s") fail("the linked place is not in the address: " + location.hash);
if (!map._popup || !map.hasLayer(map._popup)) fail("the linked place's pop-up is not open");
map.closePopup();
if (slot(4) !== "") fail("a closed pop-up stays in the address: " + location.hash);
// A home square and a street: each written while open, and reopened by the link.
for (const [box, group, kind] of [["showcells", cellLayer, "h:"], ["showflow", flowLayer, "e:"]]) {
  $(box).checked = true; draw();
  let one = null; group.eachLayer(l => { if (!one) one = l; });
  if (!one) fail("nothing drawn for " + kind);
  one.openPopup(one.getBounds().getCenter());
  const key = slot(4);
  if (!key.startsWith(kind)) fail("open " + kind + " not written: " + location.hash);
  const link = location.hash;
  map.closePopup();
  await shown(link);
  if (slot(4) !== key) fail("not reopened: " + key);
  let open = null; group.eachLayer(l => { if (l.isPopupOpen()) open = l; });
  if (!open || open.options.key !== key) fail("reopened the wrong place for " + key);
  map.closePopup();
}
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_shared_link_reopens_the_open_place(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    tag = re.search(r'"tag":"([A-Z][0-9]+)"', school.read_text())
    assert tag is not None
    link = f"39.75700,-104.99000,16,walk-broach-2016,{tag[1]},risk"
    found = _linked(school, link, OPEN_PLACE % tag[1], RUN_WAITING)
    assert found == ['data-ok="ok"']


# The background is the link's last part: "osm" opens on the OpenStreetMap tiles, and
# a link without it, as every older one, on the built-in streets.
BACKGROUND = """
const fail = why => { throw new Error(why); };
if (!osm) fail("no tiles on this page");
if (map.hasLayer(osm) !== %s || map.hasLayer(builtin) === %s) fail("background on opening");
if (location.hash.endsWith(",osm") !== %s) fail("address: " + location.hash);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(
    ("fragment", "tiles"),
    [
        ("39.75700,-104.99000,16,walk-broach-2016,,trips,osm", True),
        ("39.75700,-104.99000,16,walk-broach-2016,,trips", False),
        ("39.75700,-104.99000,16,walk-broach-2016", False),
    ],
)
def test_a_shared_link_keeps_the_background(pages: list[Path], fragment: str, tiles: bool) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    online = school.with_name("_online.html")
    text = school.read_text()
    assert text.count(map_module.NO_TILES) == 1
    # Tiles from nowhere, so the test never reaches the internet.
    online.write_text(
        text.replace(map_module.NO_TILES, 'const TILES="file:///nowhere/{z}/{x}/{y}.png";')
    )
    want = "true" if tiles else "false"
    try:
        assert _linked(online, fragment, BACKGROUND % (want, want, want)) == ['data-ok="ok"']
    finally:
        online.unlink()


# Two crash-model rows at one place each reopen their own pop-up, and a pasted link
# alone decides which pop-up is open: none when its place is empty or not on the map.
COINCIDENT = """
const fail = why => { throw new Error(why); };
const slot = i => decodeURIComponent(location.hash.slice(1).split(",")[i + 1] || "");
const shown = async fragment => { const done = new Promise(ok => addEventListener("hashchange", ok, {once: true}));
  location.hash = fragment; await done; };
const openOne = () => { let o = null; crashLayer.eachLayer(l => { if (l.isPopupOpen()) o = l; }); return o; };
const marks = crashLayer.getLayers();
if (marks.length !== 2) fail("marks: " + marks.length);
const second = marks.find(l => /rank 2/.test(l.getPopup().getContent()));
second.openPopup();
const key = slot(4), link = location.hash;
if (!key.startsWith("f:")) fail("not written: " + location.hash);
map.closePopup();
await shown(link);
const back = openOne();
if (!back || !/rank 2/.test(back.getPopup().getContent())) fail("reopened another row for " + key);
const empty = link.replace("," + encodeURIComponent(key) + ",", ",,");
if (empty === link) fail("could not empty the place in " + link);
await shown(empty);
if (openOne() || slot(4) !== "") fail("an empty place kept a pop-up: " + location.hash);
second.openPopup();
await shown(link.replace(encodeURIComponent(key), encodeURIComponent("f:9:9:9")));
if (openOne() || slot(4) !== "") fail("a missing place kept a pop-up: " + location.hash);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_link_names_one_crash_mark_and_nothing_else(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    points = '[[0.0002,0.0002,1,1.6,2,"Made-up Ave"],[0.0002,0.0002,2,0.4,0,"Made-up St"]]'
    given = text.replace(
        '"crash":[],"crashYears":null', f'"crash":{points},"crashYears":[2014,2026]', 1
    )
    assert given != text
    copy = page.with_name("coincident.html")
    copy.write_text(given)
    try:
        link = "0.00020,0.00020,16,bike-broach-2011@5,,corners"
        assert _linked(copy, link, COINCIDENT, RUN_WAITING) == ['data-ok="ok"']
    finally:
        copy.unlink()


# A saved link to a crash mark still opens it after the study is rebuilt with more rows
# elsewhere, sorting ahead of it: the key is the mark's place, not its row number.
REBUILT = """
const fail = why => { throw new Error(why); };
let found = 0;
for (const [group, name] of [[crashLayer, "Made-up St"], [unusualLayer, "Made-up St"], [crashesLayer, "2019"]])
  group.eachLayer(l => { if (l.isPopupOpen()) { found++; if (!l.getPopup().getContent().includes(name)) fail("opened the wrong mark"); } });
if (found !== 1) fail("saved marks reopened: " + found + " at " + location.hash);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(
    ("layer", "key"),
    [
        ("corners", "f:0.0004:0.0004:0"),
        ("unusual", "u:0.0004:0.0004:0"),
        ("crashes", "c:0.0004:0.0004:0"),
    ],
)
def test_a_saved_crash_link_survives_rows_added_elsewhere(
    pages: list[Path], layer: str, key: str
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    new = '[0.0006,0.0006,1,9,9,"New Rd"]'
    forecast = f'[{new},[0.0002,0.0002,2,1.6,2,"Made-up Ave"],[0.0004,0.0004,3,0.4,0,"Made-up St"]]'
    unusual = f'[{new},[0.0004,0.0004,2,0.04,0.6,"Made-up St"]]'
    crashes = '[[0.0006,0.0006,[[2024,"killed","adult"]]],[0.0004,0.0004,[[2019,"complaint of pain","adult"]]]]'
    given = text.replace(
        '"crash":[],"crashYears":null', f'"crash":{forecast},"crashYears":[2014,2026]', 1
    )
    given = given.replace('"unusual":[]', f'"unusual":{unusual}', 1).replace(
        '"crashes":[]', f'"crashes":{crashes}', 1
    )
    assert given.count("New Rd") == 2 and "complaint of pain" in given
    copy = page.with_name("rebuilt.html")
    copy.write_text(given)
    try:
        link = f"0.00040,0.00040,16,bike-broach-2011@5,{key},{layer}"
        assert _linked(copy, link, REBUILT) == ['data-ok="ok"']
    finally:
        copy.unlink()


# A trip figure under half of one reads "fewer than 1" in the map; a true 0 stays 0.
FEW = """
if (few(0.2) !== "fewer than 1" || few(0.36, dec) !== "fewer than 1") throw new Error("fractions");
if (few(0) !== "0" || few(0.6) !== "1" || few(2.46, dec) !== "2.5") throw new Error("others");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_map_shows_part_of_a_trip_as_fewer_than_1(pages: list[Path]) -> None:
    assert _result(pages[0], FEW) == ['data-ok="ok"']


def test_a_street_flow_under_half_of_one_stays_under_half_on_the_page() -> None:
    assert map_module.flow_figure(0.004) == 0.01
    assert map_module.flow_figure(0.499) == 0.49
    assert map_module.flow_figure(0.0) == 0.0
    assert map_module.flow_figure(0.5) == 0.5
    assert map_module.flow_figure(2.456) == 2.46


# Part of one person able to get there reads "fewer than 1", in the panel and Model details.
CAN_GET_THERE = """
for (const r of D.runs) if (r.summary) r.summary.within_cap_weight = 0.2;
draw();
const text = document.body.textContent;
if (!/fewer than 1/.test($("panel").textContent)) throw new Error("panel: " + $("panel").textContent.slice(0, 300));
if (/(^|[^0-9.])0 (people|students|residents)[^,]* can /.test(text)) throw new Error("a 0 count is shown");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_part_of_one_person_able_to_get_there_reads_fewer_than_1(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, CAN_GET_THERE) == ['data-ok="ok"']


# A counted total under half of one reads "fewer than 1" too, never "of 0" (#115).
TINY_TOTAL = """
for (const r of D.runs) if (r.summary) Object.assign(r.summary, {within_cap_weight: 0.2, total_weight: 0.2, homes_counted: "attendance area"});
draw();
const panel = $("panel").textContent;
if (/of 0 /.test(panel)) throw new Error("a 0 total is shown: " + panel.slice(0, 300));
if (!/of fewer than 1 /.test(panel)) throw new Error("panel: " + panel.slice(0, 300));
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_counted_total_under_half_of_one_reads_fewer_than_1(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, TINY_TOTAL) == ['data-ok="ok"']


# Many outlines go by their count: the label and key stay short, the names folded away.
MANY_OUTLINES = """
const fail = why => { throw new Error(why); };
const area = (i, served) => ({name: "Area number " + i + " attendance area", served, rings: []});
const key = () => document.querySelector(".legend");
const show = list => { D.outlines = list; $("outlinelab").textContent = outlineLabel(); $("showoutline").checked = true; draw(); };
show([area(1, true)]);
if ($("outlinelab").textContent !== "Area number 1 attendance area") fail("one: " + $("outlinelab").textContent);
show([1, 2, 3].map(i => area(i, i !== 3)));
if (!key().textContent.includes("Area number 3 attendance area") || key().querySelector("details.names")) fail("three are listed by name");
show([...Array(61).keys()].map(i => area(i, i % 2 === 0)));
if ($("outlinelab").textContent !== "Boundaries (61)") fail("label: " + $("outlinelab").textContent);
const k = key().textContent;
if (!k.includes("Boundary: only homes inside count (31)") || !k.includes("Boundary: drawn for reference (30)")) fail("key: " + k);
const names = key().querySelector("details.names");
if (!names || names.open || !names.textContent.includes("Area number 60 attendance area")) fail("the names are not folded under the key");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_many_outlines_are_counted_not_listed(pages: list[Path]) -> None:
    assert _result(pages[0], MANY_OUTLINES) == ['data-ok="ok"']


# The restyled background: grey streets on white with no yellow, trips on a green ramp
# from few to many, grey area outlines with their names inside, streets beyond every
# trip faded, and street names shortened, thinned by zoom and drawn under the markers.
RESTYLE = """
const fail = why => { throw new Error(why); };
if (getComputedStyle($("map")).backgroundColor !== "rgb(251, 251, 249)") fail("ground");
if (SW.L[1] !== "#dde1e3" || SW.M[1] !== "#a7b0b6" || !(SW.M[0] > SW.L[0])) fail("streets: " + JSON.stringify(SW));
const yellowish = c => { const [r, g, b] = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)); return r > 200 && g > 180 && b < 170; };
if (Object.values(SW).some(([, c]) => yellowish(c))) fail("yellow in the background");
if (tripColour(0) !== "rgb(143,199,161)" || tripColour(1) !== "rgb(18,82,48)") fail("ramp: " + tripColour(0) + " " + tripColour(1));
$("mode").value = "bike"; $("mode").dispatchEvent(new Event("change"));
$("showflow").checked = true; draw();
const r = run(), top = Math.max(...r.flow.map(x => x[1])), drawn = flowLayer.getLayers();
const busiest = drawn.find(l => l.options.key === "e:" + r.flow.find(x => x[1] === top)[0]);
if (busiest.options.color !== "rgb(18,82,48)") fail("busiest trip colour: " + busiest.options.color);
if (drawn.some(l => !l.options.color.startsWith("rgb("))) fail("a trip in the mode colour");
const key = () => document.querySelector(".legend .kb");
const tripsKey = key().innerHTML;
if (!tripsKey.includes("rgb(143,199,161)") || !tripsKey.includes("rgb(18,82,48)") || tripsKey.indexOf(">Few<") > tripsKey.indexOf(">Many<")) fail("trips key");
if (key().textContent.includes("Faded")) fail("faded key with nothing faded");
// Names: Road, Avenue and Expressway shortened as whole words only.
if (shortName("Foothill Expressway") !== "Foothill Expwy" || shortName("Avenue Road") !== "Ave Rd" || shortName("Roadrunner Avenues") !== "Roadrunner Avenues") fail("abbreviations");
// The names lie under every marker.
const z = p => +getComputedStyle(map.getPane(p)).zIndex;
if (!(z("labels") > z("overlayPane") && ["dest", "exposure", "screen", "crashes", "markerPane"].every(p => z(p) > z("labels")))) fail("label pane order");
// Zoomed out, arterials only and each name once; zoomed in, every class.
const shown = () => labs.getLayers().map(m => m.options.icon.options.html);
map.setView(map.getCenter(), 13, {animate: false}); base();
const far = shown(), names = far.map(h => h.replace(/<[^>]+>/g, ""));
if (!far.length || new Set(names).size !== names.length) fail("zoomed out: " + names);
// At city zoom the names stand well apart: only a few arterials.
const pts = labs.getLayers().map(m => map.latLngToContainerPoint(m.getLatLng()));
if (pts.some((p, i) => pts.some((q, j) => j > i && p.distanceTo(q) < CITY_NAME_PX))) fail("names crowd at city zoom");
const arterial = new Set(LABELS.filter(l => l[4] === "M").map(l => shortName(l[0])));
if (names.some(n => !arterial.has(n))) fail("a minor street named at city zoom: " + names);
map.setView(map.getCenter(), 17, {animate: false}); base();
const near = shown().map(h => h.replace(/<[^>]+>/g, ""));
if (!(near.length > far.length) || !near.some(n => !arterial.has(n))) fail("zoomed in: " + near);
if (!document.querySelector(".leaflet-labels-pane .sl") || document.querySelector(".leaflet-marker-pane .sl")) fail("labels outside their pane");
if (getComputedStyle(document.querySelector(".sl span")).color !== "rgb(60, 72, 82)") fail("label colour");
"""

# The same page with the outer streets beyond every trip and an outline with its name.
FADED = """
const fail = why => { throw new Error(why); };
if (!fadedAny) fail("nothing faded");
const faded = lines.filter(([, l]) => l.options.opacity === FADED);
if (FADED !== .35 || faded.length !== 2 || lines.length !== faded.length + Object.keys(SW).filter(k => D.streets[k].length).length) fail("faded lines");
if (!document.querySelector(".legend .kb").textContent.includes("Faded: beyond any modeled trip")) fail("no faded key");
map.setView(map.getCenter(), 17, {animate: false}); base();
if (!document.querySelector(".sl.far")) fail("faded names not faded");
if (OUTLINE_COL !== "#7f8a91") fail("outline colour");
const ring = outlineLayer.getLayers().find(l => l.setStyle);
if (ring.options.weight !== 2.5) fail("outline weight");
const name = document.querySelector(".leaflet-labels-pane .ol span");
if (!name || name.textContent !== "Made-up area" || getComputedStyle(name.parentElement).display === "none") fail("no area name");
map.setView(map.getCenter(), 13, {animate: false}); base();
if (getComputedStyle(name.parentElement).display !== "none") fail("area name at city zoom");
if (document.querySelectorAll(".legend .kb .sw[style*='127, 138, 145'], .legend .kb .sw[style*='#7f8a91']").length !== 1) fail("one outline key entry");
$("showoutline").checked = false; draw();
if (document.querySelector(".ol")) fail("the name stays with the outline off");
"""
FADED_DATA = """<script>
D.streets.l = D.streets.L.splice(0, 40); D.streets.m = D.streets.M.splice(0, 4);
D.labels.forEach((l, i) => { if (i % 2) l[5] = 1; });
const c = D.bounds, mid = [(c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2], d = .004;
D.outlines = [{name: "Made-up area", served: true, at: mid, rings: [[
  [mid[0] - d, mid[1] - d], [mid[0] - d, mid[1] + d], [mid[0] + d, mid[1] + d], [mid[0] + d, mid[1] - d]]]}];
</script>
<script id="map-code">"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_background_is_grey_and_trips_are_green(pages: list[Path]) -> None:
    for page in pages:
        assert _result(page, RESTYLE) == ['data-ok="ok"'], page.parent.name


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_streets_beyond_every_trip_fade_and_areas_carry_their_names(pages: list[Path]) -> None:
    text = pages[0].read_text()
    assert text.count('<script id="map-code">') == 1
    copy = pages[0].with_name("_faded.html")
    copy.write_text(text.replace('<script id="map-code">', FADED_DATA, 1))
    try:
        assert _result(copy, FADED) == ['data-ok="ok"']
    finally:
        copy.unlink()


# Two names written the same once shortened ("Connector Road", "Connector Rd") are one
# name for spacing: only one shows within the repeat distance.
SAME_SHORT = """
const fail = why => { throw new Error(why); };
const c = map.getCenter();
LABELS.length = 0;
LABELS.push(["Connector Road", c.lat, c.lng, 0, "M", 0], ["Connector Rd", c.lat + .001, c.lng, 0, "M", 0]);
for (const zoom of [13, 17]) {
  map.setView(c, zoom, {animate: false}); base();
  const shown = labs.getLayers().map(m => m.options.icon.options.html.replace(/<[^>]+>/g, ""));
  if (shown.join() !== "Connector Rd") fail("zoom " + zoom + ": " + shown);
}
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_names_alike_once_shortened_are_spaced_as_one(pages: list[Path]) -> None:
    assert _result(pages[0], SAME_SHORT) == ['data-ok="ok"']


# A laptop's window: one row of controls, the layers and the key on the map, and the map
# most of the window's height.
LAYOUT = """
const fail = why => { throw new Error(why); };
const box = e => e.getBoundingClientRect(), seen = e => !!e && e.offsetParent !== null;
const apart = (a, b) => { const p = box(a), q = box(b); return p.right <= q.left || q.right <= p.left || p.bottom <= q.top || q.bottom <= p.top; };
// One row, in order: the biking or walking switch, destination, the longest trip, More
// options and the guide, then Copy link and Print at the right.
const row = [$("modesw"), $("dest"), $("limit"), $("morebtn"), $("guidelink"), $("copy"), $("print")].filter(seen);
if (row.length < 6) fail("controls missing from the row: " + row.map(e => e.id));
if (Math.max(...row.map(e => box(e).top)) >= Math.min(...row.map(e => box(e).bottom))) fail("the controls take more than one row");
row.forEach((e, i) => { if (i && box(e).left < box(row[i - 1]).right) fail(e.id + " is out of order"); });
if (innerWidth - box($("print")).right > 40) fail("Print is not at the right");
if (seen($("mode"))) fail("the menu of modes shows beside its switch");
if ($("copy").textContent !== "Copy link" || $("print").textContent !== "Print") fail("the tools' names");
// The draft notice is a badge beside the title, with the made-up town's own sentence.
const badge = document.querySelector(".warn"), h1 = document.querySelector("h1");
if (!seen(badge) || !badge.textContent.includes(%(draft)r) || !badge.textContent.includes(%(synthetic)r)) fail("the notice: " + badge.textContent);
if (!h1.parentElement.contains(badge) || box(badge).top >= box(h1).bottom || box(badge).left < box(h1).right) fail("the notice is not beside the title");
if (getComputedStyle(badge).backgroundColor !== "rgb(251, 238, 191)") fail("the badge's colour");
if (box($("map")).height < 0.85 * innerHeight) fail("the map is " + Math.round(box($("map")).height) + " px of " + innerHeight);
// The switch picks the mode.
const other = [...$("modesw").children].find(b => b.getAttribute("aria-pressed") !== "true");
other.click();
if ($("mode").value !== other.dataset.mode || other.getAttribute("aria-pressed") !== "true" || run().mode !== other.dataset.mode) fail("the switch did not pick " + other.dataset.mode);
// The Layers panel starts closed behind its button, as does the choice of background, so
// they cover little of the map (bsc#223); the button opens the panel and Escape closes it.
const layers = $("layers"), r = run(), lb = $("laybtn"), bg = document.querySelector(".leaflet-control-layers");
if (seen(layers) || !seen(lb) || lb.getAttribute("aria-expanded") !== "false") fail("the layers start open");
if (bg && bg.classList.contains("leaflet-control-layers-expanded")) fail("the choice of background starts open");
if (box($("map")).right - box(lb).right > 20 || box(lb).top - box($("map")).top > 120) fail("the Layers button's place");
lb.click();
if (!seen(layers) || lb.getAttribute("aria-expanded") !== "true") fail("the Layers button did not open the panel");
if (Math.abs(box(lb).right - box(layers).right) > 1 || box(layers).top < box(lb).bottom) fail("the panel is not under its button");
document.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape"}));
if (seen(layers) || document.activeElement !== lb) fail("Escape left the panel open or focus off its button");
lb.click();
// The panel is on the map, top right, and lists the layers this page has and no other.
if (!$("map").contains(layers) || !layers.classList.contains("onmap")) fail("the layers are not on the map");
if (Math.abs(box(layers).width - 280) > 1 || box($("map")).right - box(layers).right > 20 || box(layers).top - box($("map")).top > 180) fail("the panel's place");
const has = {showflow: true, showcells: !ALL, showexposure: r.exposure.length > 0, showoutline: D.outlines.length > 0, showscreen: r.screen.length > 0,
  showcrashes: (D.crashes || []).length > 0, showunusual: (D.unusual || []).length > 0, showcrash: (D.crash || []).length > 0};
const want = Object.keys(has).filter(k => has[k]).join(), shown = [...layers.querySelectorAll("label")].filter(seen).map(w => w.querySelector("input").id).join();
if (shown !== want) fail("layers listed: " + shown + ", not " + want);
if (!shown.includes("showexposure")) fail("this page should have priority places");
if (!seen($("helpbtn")) || !layers.contains($("helpbtn")) || box($("helpbtn")).top < box(layers.querySelector("label:last-of-type")).top) fail("Layer help is not at the foot of the panel");
if (layers.firstElementChild.textContent !== "Layers" || !seen(layers.firstElementChild)) fail("the panel has no heading");
// The key is open, bottom left, and covers nothing: not the background switch, the scale
// bar, the credits, the zoom buttons or the Layers panel.
const key = document.querySelector(".legend"), q = s => document.querySelector(s);
if (!key.querySelector("details").open) fail("the key starts closed");
if (box(key).left - box($("map")).left > 20 || box(key).width > 252) fail("the key's place");
const others = () => [q(".leaflet-control-layers"), q(".leaflet-control-scale"), q(".leaflet-control-attribution"), q(".leaflet-control-zoom"), layers];
for (const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) b.checked = true;
draw();
for (const o of others()) { if (!seen(o)) fail("a control is missing"); if (!apart(key, o)) fail("the key covers " + (o.id || o.className)); }
if (!apart(layers, q(".leaflet-control-layers")) || !apart(layers, q(".leaflet-control-attribution"))) fail("the Layers panel covers a control");
// The site's font, linked; the stack falls back to the device's.
const stack = '"Public Sans", system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
map.setZoom(16, {animate: false});
for (const e of [document.body, $("copy"), $("dest"), key, q(".sl span"), q("#panel h2")])
  if (getComputedStyle(e).fontFamily !== stack) fail("font of " + (e.id || e.className || e.tagName) + ": " + getComputedStyle(e).fontFamily);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (1440, 900)])
def test_a_laptop_gets_one_row_of_controls_and_the_layers_and_key_on_the_map(
    pages: list[Path], size: tuple[int, int]
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    assert text.count(map_module.NO_TILES) == 1
    font = (
        "@font-face{font-family:'Public Sans';font-style:normal;font-weight:400 700;"
        "font-display:swap;src:url(/fonts/public-sans-latin.woff2) format('woff2')}"
    )
    # The font is linked from the site's root and never inside the page.
    assert text.count(font) == 1 and "font/woff" not in text and "data:font" not in text
    tiled = page.with_name("_tiled.html")
    tiled.write_text(
        text.replace(map_module.NO_TILES, 'const TILES="file:///nowhere/{z}/{x}/{y}.png";')
    )
    try:
        exercise = LAYOUT % {"draft": DRAFT, "synthetic": SYNTHETIC}
        assert _result(tiled, exercise, size=size) == ['data-ok="ok"']
    finally:
        tiled.unlink(missing_ok=True)


# The tools stay in the row, at the right, whatever the mode, the limits and the buttons say:
# a long destination's menu gives way to them.
STAYS = """
const fail = why => { throw new Error(why); };
const box = e => e.getBoundingClientRect(), row = ["modesw", "dest", "limit", "morebtn", "guidelink", "copy", "print"].map($);
const check = when => { const seen = row.filter(e => e.offsetParent);
  if (Math.max(...seen.map(e => box(e).top)) >= Math.min(...seen.map(e => box(e).bottom))) fail(when + ": more than one row: " + seen.map(e => e.id + " " + Math.round(box(e).top)));
  seen.forEach((e, i) => { if (i && box(e).left < box(seen[i - 1]).right) fail(when + ": " + e.id + " overlaps"); });
  if (Math.abs(innerWidth - 16 - box($("print")).right) > 1) fail(when + ": Print is not at the right: " + box($("print")).right);
  // Every control, with its label, has its own ground: a press on it reaches it.
  const parts = [$("modewrap"), $("destwrap"), $("limitwrap"), ...row.slice(3)].filter(e => e.offsetParent);
  parts.forEach((e, i) => { if (i && box(e).left < box(parts[i - 1]).right) fail(when + ": " + e.id + " covers " + parts[i - 1].id); });
  for (const e of seen.slice(1)) for (const f of [.1, .5, .95]) { const r = box(e), hit = document.elementFromPoint(r.left + f * r.width, (r.top + r.bottom) / 2);
    if (!hit || !e.contains(hit)) fail(when + ": a press on " + e.id + " reaches " + (hit && (hit.id || hit.tagName))); }
  for (const e of [$("destwrap"), $("copy")]) if (e.scrollWidth > e.clientWidth + 1) fail(when + ": " + e.id + " spills over");
  if (box($("dest")).width < 65) fail(when + ": the destination menu is " + box($("dest")).width + " px"); };
if ($("modesw").children.length !== 3 || !$("guidelink").offsetParent) fail("the fullest row");
for (const b of [...$("modesw").children, $("modesw").children[0]]) {
  b.click();
  for (const o of [...$("limit").options]) { $("limit").value = o.value; $("limit").dispatchEvent(new Event("change")); check(b.dataset.mode + " " + o.textContent); }
  const words = $("copy").textContent;
  for (const w of ["Link copied", "Copy the address from the address bar"]) { $("copy").textContent = w; check(b.dataset.mode + " " + w); }
  $("copy").textContent = words;
}
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("width", [1240, 1280, 1440])
def test_the_tools_keep_their_place_beside_a_long_destination(
    pages: list[Path], width: int
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text().replace("Demo Elementary", LONG_NAME)
    limit = "`${dec(+k)} min`;limitSel.appendChild"
    assert LONG_NAME in text and text.count(limit) == 1
    long = page.with_name("_long.html")
    long.write_text(text.replace(limit, "`12.5 min`;limitSel.appendChild"))
    try:
        assert _result(long, STAYS, size=(width, 800)) == ['data-ok="ok"']
    finally:
        long.unlink(missing_ok=True)


# A small window: the key, opened, still clears the background switch and the open Layers panel.
SMALL_WINDOW = """
const fail = why => { throw new Error(why); };
const box = e => e.getBoundingClientRect(), q = s => document.querySelector(s);
const apart = (a, b) => { const p = box(a), q = box(b); return p.right <= q.left || q.right <= p.left || p.bottom <= q.top || q.bottom <= p.top; };
$("laybtn").click();
if (!$("layers").getClientRects().length) fail("the Layers button did not open the panel");
for (const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]")) b.checked = true;
draw();
const key = q(".legend"), fold = key.querySelector("details");
if (!fold.open) fail("the key starts closed in a " + innerWidth + " x " + innerHeight + " window");
if (box(key).height < 60) fail("the open key shows nothing");
for (const o of [q(".leaflet-control-layers"), q(".leaflet-control-scale"), q(".leaflet-control-attribution"), q(".leaflet-control-zoom"), $("layers")])
  if (!apart(key, o)) fail("the key covers " + (o.id || o.className) + " in a " + innerWidth + " px window");
if (box($("layers")).bottom > box(q(".leaflet-control-attribution")).top) fail("the Layers panel covers the credits");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(800, 600), (900, 490), (900, 700), (1024, 640)])
def test_the_key_clears_the_other_controls_in_a_small_window(
    pages: list[Path], size: tuple[int, int]
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    tiled = page.with_name("_tiled.html")
    tiled.write_text(
        text.replace(map_module.NO_TILES, 'const TILES="file:///nowhere/{z}/{x}/{y}.png";')
    )
    try:
        assert _result(tiled, SMALL_WINDOW, size=size) == ['data-ok="ok"']
    finally:
        tiled.unlink(missing_ok=True)


# Travel time is sand under everything, with the local streets inside it white; names
# never read upside down; and the panel opens with a few priority places and a way to all.
SAND = """
const fail = why => { throw new Error(why); };
$("mode").value = "walk"; $("mode").dispatchEvent(new Event("change"));
$("limit").value = ""; $("limit").dispatchEvent(new Event("change"));
if (!$("showcells").checked) fail("travel time starts off");
const fills = new Set(), solid = [];
cellLayer.eachLayer(l => { fills.add(l.options.fillColor); solid.push(l.options.fillOpacity); });
if (!fills.has("#dccfae") || !fills.has("#ece5d3")) fail("band colours: " + [...fills]);
if ([...fills].some(c => !SEQ.includes(c)) || solid.some(o => o !== 1)) fail("a band that is not sand: " + [...fills]);
const key = document.querySelector(".legend .kb").innerHTML;
if (!key.includes("background:#dccfae") || !key.includes("background:#ece5d3")) fail("the key's swatches");
// White streets lie inside the bands only, above the grey streets and under the trips.
if (!whites.length || whites.some(([k, l]) => l.options.color !== "#fff" || !"PSL".includes(k))) fail("no white streets, or a busy one whitened");
const cells = []; cellLayer.eachLayer(l => cells.push(l.getBounds().pad(.01)));
for (const [, l] of whites) for (const part of l.getLatLngs()) { const m = part[Math.floor(part.length / 2)];
  if (!cells.some(c => c.contains(m))) fail("a white street outside every band"); }
const order = []; for (let o = cv._drawFirst; o; o = o.next) order.push(o.layer);
const at = l => order.indexOf(l), flows = []; flowLayer.eachLayer(l => flows.push(at(l)));
const cellAt = []; cellLayer.eachLayer(l => cellAt.push(at(l)));
const white = whites.map(([, l]) => at(l)), grey = lines.map(([, l]) => at(l));
if (Math.max(...cellAt) > Math.min(...grey) || Math.max(...grey) > Math.min(...white) || Math.max(...white) > Math.min(...flows)) fail("drawn out of order");
$("showcells").checked = false; draw();
if (whites.length) fail("white streets with travel time off");
// Names: every angle comes out between straight up and just short of it the other way.
for (let a = -360; a <= 360; a += .5) { const u = upright(a);
  if (!(u > -95 && u <= 85) || Math.abs(((u - a) % 180 + 180) % 180) > 1e-9) fail("upright(" + a + ") = " + u); }
if (upright(89) !== -91 || upright(-90) !== -90 || upright(-89) !== -89 || upright(84) !== 84) fail("near straight up");
D.labels.forEach((l, i) => { l[3] = [91, 135, 179.5, 265, -135][i % 5]; });
map.setZoom(17, {animate: false}); base();
const turns = [...document.querySelectorAll(".sl span")].map(s => +/rotate\\(([-0-9.]+)deg\\)/.exec(s.style.transform)[1]);
if (!turns.length || turns.some(t => !(t > -95 && t <= 85))) fail("a name upside down: " + turns);
// The panel: the count in one line, one paragraph, the disclosures, then the first few priority places.
const f = run().fix_first, many = f.street + f.crossing, line = document.querySelector("#panel .tiles").textContent;
if (Math.max(f.street, f.crossing) > 3 ? !/^(Top 3|\\d) (street|crossing).* of \\d+ priority places$/.test(line) || !line.includes(` of ${many} `) : line !== `${many} priority place${many === 1 ? "" : "s"}`) fail("the count: " + line);
if (document.querySelectorAll("#panel p.lead").length !== 1) fail("the explanation");
const names = [...document.querySelectorAll("#panel > details > summary")].map(s => s.textContent).join();
if (names !== (ALL ? "The " + D.combined.length + " destinations," : "") + "Model details,How this map is made,Sources") fail("disclosures: " + names);
if (!$("showexposure").checked) fail("priority places start off");
$("showexposure").checked = false; draw();
const top = [...document.querySelectorAll("#panel .top tr[data-go]")];
const pri = run().exposure.filter(x => x.tier === "priority");
if (top.length !== Math.min(3, f.street) + Math.min(3, f.crossing) || document.querySelector("#lists").firstElementChild.textContent !== "Priority places") fail("the top list: " + top.length + " of " + pri.length);
if (document.querySelector("#panel .top").compareDocumentPosition($("modeldetails")) & Node.DOCUMENT_POSITION_PRECEDING) fail("the list is after the disclosures");
const all = $("alllist"), n = run().exposure.filter(x => x.tier === "priority").length;
if (all.textContent !== "Reasons, and places to watch" && !/^Show all \\d+ on the map and in the list$/.test(all.textContent)) fail("the link: " + all.textContent);
top[0].click();
if (!$("showexposure").checked || !document.querySelector(".leaflet-popup")) fail("a top place did not open on the map");
$("showexposure").checked = false; draw(); map.closePopup();
$("alllist").click();
if (!$("showexposure").checked || $("alllist") || document.querySelectorAll('#panel tr[data-go]:not([data-go^="b:"])').length < n) fail("the link did not list every place");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_travel_time_is_sand_names_stay_upright_and_the_panel_leads_with_priorities(
    pages: list[Path],
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    assert _result(page, SAND, size=(1280, 800)) == ['data-ok="ok"']
    joint = next(p for p in pages if p.parent.name == "all-destinations")
    names = 'const names = [...document.querySelectorAll("#panel > details > summary")]'
    start = SAND.index("// The panel:")
    assert names in SAND[start:]
    panel = "const fail = why => { throw new Error(why); };\n" + SAND[start:]
    assert _result(joint, panel, size=(1280, 800)) == ['data-ok="ok"']


# A long figure keeps a gap before its words, and on a phone the base map's folded
# button says it is the base map, apart from the map's own Layers (bike-safety-ca#196).
FIGURES_AND_BASE_MAP = """
const fail = why => { throw new Error(why); };
const fig = document.querySelector("#panel .fig");
if (!fig) fail("no figure in the panel");
fig.querySelector("b").textContent = "1,217,440";  // wider than the column in any font
fig.querySelector("span").textContent = "residents can cycle there within 10 min";
// The digits as drawn, which can spill past a box squeezed narrower than they are.
const digits = document.createRange();
digits.selectNodeContents(fig.querySelector("b"));
const b = digits.getBoundingClientRect(), w = fig.querySelector("span").getBoundingClientRect();
if (w.left - b.right < 9) fail("the figure runs into its words: " + (w.left - b.right) + " px");
if (fig.querySelector("b").scrollWidth > fig.querySelector("b").clientWidth) fail("the figure is wider than its column");
const toggle = document.querySelector(".leaflet-control-layers-toggle");
if (innerWidth <= 760) {
  if (!toggle || toggle.textContent !== "Base map" || toggle.getAttribute("aria-label") !== "Base map") fail("the base map's button: " + (toggle && toggle.textContent));
  if (toggle.getBoundingClientRect().height < 44 - 0.5) fail("the base map's button is too small to press");
  if ($("laybtn").textContent.trim() !== "Layers") fail("the map's own button: " + $("laybtn").textContent);
}
"""


@pytest.mark.parametrize("width", [390, 1280])
def test_a_long_figure_has_room_and_the_base_map_button_says_so(
    pages: list[Path], width: int
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    text = school.read_text()
    assert text.count(map_module.NO_TILES) == 1
    # Tiles from nowhere, so the base map's switch is there but the test never reaches the internet.
    text = text.replace(map_module.NO_TILES, 'const TILES="file:///nowhere/{z}/{x}/{y}.png";')
    inner, outer = school.with_name("_figs.html"), school.with_name("_figs_frame.html")
    inner.write_text(text.replace("</body>", TELL % FIGURES_AND_BASE_MAP, 1))
    outer.write_text(FRAME % (inner.name, width, 800))
    try:
        assert _dump(outer) == ['data-ok="ok"']
    finally:
        inner.unlink()


# A window that crosses the phone's width takes that width's arrangement, either way.
RESIZE_FRAME = """<!doctype html><meta charset="utf-8"><body style="margin:0">
<iframe src="%s" width="%d" height="700" style="border:0"></iframe>
<script>addEventListener("message", e => {
  if (e.data[0] === "resize") { document.querySelector("iframe").width = e.data[1];
    setTimeout(() => document.querySelector("iframe").contentWindow.postMessage("resized", "*"), 300); }
  else document.body.setAttribute("data-" + e.data[0], e.data[1]); });</script>
</body>"""
RESIZE = r"""<script>window.addEventListener("load", () => setTimeout(async () => {
  const width = w => new Promise(done => { addEventListener("message", function once(e) {
    if (e.data === "resized") { removeEventListener("message", once);
      // Headless Chrome fires no resize event in a frame under virtual time: send the one a browser would.
      dispatchEvent(new Event("resize")); setTimeout(done, 200); } }); parent.postMessage(["resize", w], "*"); });
  const box = e => e.getBoundingClientRect();
  const zoomAt = () => { const z = box(document.querySelector(".leaflet-control-zoom")), m = box($("map")); return z.left - m.left < 20 ? "left" : "right"; };
  const wide = where => {
    if (!$("map").contains($("laybtn")) || !$("laybtn").getClientRects().length || $("layers").getClientRects().length || !$("layers").classList.contains("onmap")) throw new Error(where + ": no Layers button, or the layers open");
    if (box(document.querySelector(".legend")).left - box($("map")).left > 20) throw new Error(where + ": the key is not at the left");
    if (!document.querySelector(".legend details").open) throw new Error(where + ": the key is closed");
    if ($("more").contains($("print")) || $("more").contains($("copy")) || $("morebtn").textContent !== "More options") throw new Error(where + ": Copy link or Print under More options");
    if (!$("helpbtn").classList.contains("link")) throw new Error(where + ": Layer help is a button");
    if (zoomAt() !== "left" || getComputedStyle($("sheet")).display !== "contents") throw new Error(where + ": the zoom or the panel");
    if ($("pick").contains($("limitwrap")) !== true || $("tools").lastElementChild !== $("print")) throw new Error(where + ": the row's order"); };
  const narrow = where => {
    if (!$("map").contains($("laybtn")) || !$("laybtn").getClientRects().length || $("layers").getClientRects().length) throw new Error(where + ": no Layers button, or the layers open");
    if (box(document.querySelector(".legend")).left - box($("map")).left > 20) throw new Error(where + ": the key is not at the left");
    if (document.querySelector(".legend details").open) throw new Error(where + ": the key is open");
    if (!$("pick").contains($("limitwrap")) || !$("more").contains($("print")) || $("morebtn").textContent !== "Filters") throw new Error(where + ": Longest trip under Filters, or Print outside it");
    if (zoomAt() !== "right" || getComputedStyle($("sheet")).position !== "absolute" || $("sheet").classList.contains("up")) throw new Error(where + ": the zoom or the sheet");
    if ($("layers").firstElementChild.nextElementSibling !== $("flowwrap")) throw new Error(where + ": the layers' order"); };
  try {
    // A place's pop-up is open, and named in the link: crossing the width keeps both.
    $("alllist").click();
    const row = document.querySelector('#panel tr[data-go^="S"]'), tag = row.dataset.go; row.click();
    const kept = where => { if (!document.querySelector(".leaflet-popup") || decodeURIComponent(location.hash.split(",")[5] || "") !== tag)
      throw new Error(where + ": the open place was lost: " + location.hash); };
    $("helpbtn").click(); $("helpclose").focus();
    // Rebuilding the help keeps a reader's place in it, so Enter still closes it (#126).
    const held = where => { if (document.activeElement !== $("helpclose")) throw new Error(where + ": focus left Close for " + (document.activeElement && (document.activeElement.id || document.activeElement.tagName))); };
    const keyed = where => { if (!document.querySelector(".legend .kb b")) throw new Error(where + ": the key is empty"); };
    const helps = where => { const dt = [...$("help").querySelectorAll("dt")].find(d => d.textContent.startsWith("Longest trip"));
      if (!dt || /\(under (More options|Filters)\)$/.test(dt.textContent) !== $("more").contains($("limitwrap"))) throw new Error(where + ": the help says " + (dt && dt.textContent)); };
    const fits = where => { const b = document.querySelector(".leaflet-popup").getBoundingClientRect();
      if (b.width > innerWidth - 20) throw new Error(where + ": the pop-up is " + Math.round(b.width) + " px wide in " + innerWidth); };
    const topics = () => [...$("help").querySelectorAll("dt")].map(d => d.textContent.replace(/ \(under [^)]*\)$/, "")).sort().join("|");
    let first = null;
    const same = where => { if (first === null) first = topics(); else if (topics() !== first) throw new Error(where + ": the help's topics changed: " + topics()); };
    const all = where => { kept(where); keyed(where); helps(where); fits(where); held(where); same(where); };
    all("opened"); (%s)("opened");
    await width(%d); (%s)("resized"); all("resized");
    await width(%d); (%s)("resized back"); all("resized back");
    $("helpclose").click();
    if (!document.activeElement || document.activeElement === document.body || !document.activeElement.getClientRects().length) throw new Error("closing the help left focus nowhere in view");
    draw(); parent.postMessage(["ok", "ok"], "*");
  } catch (e) { parent.postMessage(["err", String(e && e.stack || e).replace(/file:[^)]*\//g, "").slice(0, 300)], "*"); }
}, 500));</script></body>"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("start", ["wide", "narrow"])
def test_a_window_that_crosses_the_phone_width_rearranges_the_controls(
    pages: list[Path], start: str
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    first, second = (1280, 390) if start == "wide" else (390, 1280)
    a, b = ("wide", "narrow") if start == "wide" else ("narrow", "wide")
    inner, outer = page.with_name("_resize.html"), page.with_name("_frame.html")
    inner.write_text(page.read_text().replace("</body>", RESIZE % (a, second, b, first, a), 1))
    outer.write_text(RESIZE_FRAME % (inner.name, first))
    try:
        assert _dump(outer, (1300, 720)) == ['data-ok="ok"']
    finally:
        inner.unlink()


# A short phone screen, either way up, keeps the row for the lists and the map's buttons in
# reach, with the layers closed and open; the layers' help scrolls in its own box and leaves
# the map some room.
SHORT = """
const fail = why => { throw new Error(why); }, box = e => e.getBoundingClientRect();
$("sheet").style.transition = "none";
const sh = box($("sheet")), tl = $("tolists");
// The first view fits the study area into the map left above the measured peek.
const bb = L_.latLngBounds(D.bounds), lo = map.latLngToContainerPoint(bb.getSouthWest()), hi = map.latLngToContainerPoint(bb.getNorthEast());
if (lo.y > sh.top - box($("map")).top + 1 || hi.y < -1) fail("the first view runs under the sheet: " + [hi.y, lo.y, sh.top - box($("map")).top]);
if (tl && (box(tl).top < sh.top || box(tl).bottom > innerHeight + 0.5)) fail("the row for the lists is cut: " + [box(tl).top, box(tl).bottom, sh.top, innerHeight]);
const hit = sel => { const e = document.querySelector(sel), b = box(e); return e.contains(document.elementFromPoint((b.left + b.right) / 2, (b.top + b.bottom) / 2)); };
for (const state of ["closed", "open"]) {
  for (const sel of [".leaflet-control-zoom-in", ".leaflet-control-zoom-out", "#laybtn"]) if (!hit(sel)) fail(sel + " is covered with the layers " + state);
  if (state === "closed") $("laybtn").click(); }
const lb2 = box($("layers"));
if (lb2.bottom > innerHeight || !$("layers").contains(document.elementFromPoint(lb2.left + 20, lb2.bottom - 8))) fail("the open layers run under the sheet or off the screen");
$("helpbtn").click();
const help = box($("help"));
if (help.bottom > innerHeight || $("map").clientHeight < 40) fail("the help ends at " + help.bottom + " and leaves " + $("map").clientHeight + " px of map");
if ($("help").scrollHeight > $("help").clientHeight + 1 && getComputedStyle($("help")).overflowY !== "auto") fail("the help cannot scroll");
// With the help open and the layers closed, some map is still free to touch above the sheet.
$("laybtn").click();
const mp = box($("map")), top2 = box($("sheet")).top;
if (top2 - mp.top < 60) fail("the help leaves " + Math.round(top2 - mp.top) + " px of map above the sheet");
let free = 0;
for (let x = mp.left + 4; x < mp.right; x += 16) for (let y = mp.top + 4; y < top2; y += 8) {
  const e = document.elementFromPoint(x, y); if (e && e.closest(".leaflet-container") && !e.closest(".leaflet-control")) free++; }
if (free < 20) fail("only " + free + " points of map are free to touch beside the help");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(568, 320), (320, 568)])
def test_a_short_phone_screen_keeps_the_lists_and_buttons_in_reach(
    pages: list[Path], size: tuple[int, int]
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    inner, outer = page.with_name("_short.html"), page.with_name("_frame.html")
    inner.write_text(page.read_text().replace("</body>", TELL % SHORT, 1))
    outer.write_text(FRAME % (inner.name, *size))
    try:
        assert _dump(outer) == ['data-ok="ok"']
    finally:
        inner.unlink()


# A phone turned on its side keeps an open pop-up clear of the sheet's new peek.
ROTATE_FRAME = """<!doctype html><meta charset="utf-8"><body style="margin:0">
<iframe src="%s" width="%d" height="%d" style="border:0"></iframe>
<script>addEventListener("message", e => {
  if (e.data[0] === "size") { const f = document.querySelector("iframe"); f.width = e.data[1]; f.height = e.data[2];
    setTimeout(() => f.contentWindow.postMessage("resized", "*"), 300); }
  else document.body.setAttribute("data-" + e.data[0], e.data[1]); });</script>
</body>"""
ROTATE = r"""<script>window.addEventListener("load", () => setTimeout(async () => {
  try {
    $("sheet").style.transition = "none";
    EVERY_PLACE = true; $("showexposure").checked = true; draw();
    const p = PLACE[run().exposure[0].tag], at = p.at || p.box.getCenter(), h = $("map").clientHeight;
    map.setView(at, 16, {animate: false}); map.panBy(NARROW ? [0, h / 2 - (h - peekH() - 15)] : [-150, 0], {animate: false});
    __TALL__p.layer.openPopup(at);
    await new Promise(done => { addEventListener("message", e => { if (e.data === "resized") { dispatchEvent(new Event("resize")); setTimeout(done, 300); } });
      parent.postMessage(["size", __TO__], "*"); });
    const pop = document.querySelector(".leaflet-popup").getBoundingClientRect(), sheet = $("sheet").getBoundingClientRect(), mb = $("map").getBoundingClientRect();
    if (pop.left < mb.left - 1 || pop.right > mb.right + 1 || pop.top < mb.top - 1) throw new Error("the pop-up runs past the map: " + [pop.left, pop.right, pop.top, mb.left, mb.right, mb.top].map(Math.round));
    const x = document.querySelector(".leaflet-popup-close-button"), xb = x.getBoundingClientRect();
    if (!x.contains(document.elementFromPoint((xb.left + xb.right) / 2, (xb.top + xb.bottom) / 2))) throw new Error("the pop-up's close button is covered");
    // Closing the pop-up brings the peek back, with its row for the lists.
    const peek0 = peekH(); x.click(); await new Promise(done => setTimeout(done, 400));
    if (NARROW && $("tolists")) { const tl = $("tolists").getBoundingClientRect();
      if (!$("tolists").contains(document.elementFromPoint(tl.left + 20, (tl.top + tl.bottom) / 2))) throw new Error("the peek stays at " + peekH() + " px (was " + peek0 + ") after the pop-up closed"); }
    if (pop.bottom > sheet.top + 1) throw new Error("the sheet covers " + Math.round(pop.bottom - sheet.top) + " px of the pop-up: " + [innerWidth, innerHeight, pop.top, pop.bottom, sheet.top, $("map").clientHeight, peekH(), NARROW].map(v => typeof v === "number" ? Math.round(v) : v));
    parent.postMessage(["ok", "ok"], "*");
  } catch (e) { parent.postMessage(["err", String(e && e.message || e)], "*"); }
}, 500));</script></body>"""


# Also a wide window narrowed to a phone with a pop-up open right of the centre (sizes: from, to).
@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(
    "sizes",
    [((390, 700), (700, 390)), ((390, 700), (568, 320)), ((1280, 800), (390, 700))],
)
def test_a_phone_turned_on_its_side_keeps_the_open_popup_clear_of_the_sheet(
    pages: list[Path], sizes: tuple[tuple[int, int], tuple[int, int]]
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    inner, outer = page.with_name("_rotate.html"), page.with_name("_frame.html")
    script = ROTATE.replace("__TO__", f"{sizes[1][0]}, {sizes[1][1]}").replace("__TALL__", "")
    inner.write_text(page.read_text().replace("</body>", script, 1))
    outer.write_text(ROTATE_FRAME % (inner.name, *sizes[0]))
    try:
        assert _dump(outer, (1300, 820)) == ['data-ok="ok"']
    finally:
        inner.unlink()


# A pop-up too tall for the room between the map's top-right buttons (here with Base map
# under Layers) and the peek scrolls in a shorter box: its close button and its contents stay
# clear of both.
TALL_POPUP = (
    "p.layer.getPopup().setContent('<div class=\"pop\"><b>A tall pop-up</b>' + "
    'Array.from({length: 30}, (_, i) => "<div>School " + (i + 1) + ": 4 trips</div>").join("") + "</div>");'
)


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_tall_popup_narrowed_to_a_phone_keeps_clear_of_the_buttons_and_the_sheet(
    pages: list[Path],
) -> None:
    page = next(p for p in pages if p.parent.name == "school")
    text = page.read_text()
    assert text.count(map_module.NO_TILES) == 1
    text = text.replace(map_module.NO_TILES, 'const TILES="file:///nowhere/{z}/{x}/{y}.png";')
    inner, outer = page.with_name("_tall.html"), page.with_name("_tallframe.html")
    script = ROTATE.replace("__TO__", "320, 568").replace("__TALL__", TALL_POPUP)
    close = 'const x = document.querySelector(".leaflet-popup-close-button")'
    assert script.count(close) == 1
    script = script.replace(
        close,
        'if (!document.querySelector(".leaflet-control-layers-toggle")) throw new Error("no Base map button");'
        ' const c = document.querySelector(".leaflet-popup-content").getBoundingClientRect();'
        ' if (c.bottom > sheet.top + 1) throw new Error("the sheet covers " + Math.round(c.bottom - sheet.top) + " px of the pop-up\'s contents");'
        " " + close,
    )
    inner.write_text(text.replace("</body>", script, 1))
    outer.write_text(ROTATE_FRAME % (inner.name, 1280, 800))
    try:
        assert _dump(outer, (1300, 820)) == ['data-ok="ok"']
    finally:
        inner.unlink()


# The danger layer: crimson and pink lines on a white casing, between
# the trips and the destinations; rank-only pills beside a dot, clear of each other.
DANGER = """
const fail = why => { throw new Error(why); };
$("mode").value = "walk"; $("mode").dispatchEvent(new Event("change"));
$("limit").value = ""; $("limit").dispatchEvent(new Event("change"));
EVERY_PLACE = true; $("showexposure").checked = true; draw();
const r = run(), cols = new Set(), cases = [];
const widths = new Map();
exposureLayer.eachLayer(l => { if (l.options.pane === "exposure" && l.getLatLngs) { cols.add(l.options.color + "/" + l.options.opacity); widths.set(l.options.key, l.options.weight); } });
exposureLayer.eachLayer(l => { if (l.options.pane === "dcase") cases.push(l.options); });
if (r.exposure.some(e => e.lines.length) && !cases.length) fail("no casing under the lines");
if (cases.some(o => o.color !== "#fff" || Math.abs(o.weight - widths.get(o.key) - 3) > 1e-9)) fail("the casing is not 1.5px of white each side");
for (const c of cols) if (!["#a8124f/1", "#e07ba4/1"].includes(c)) fail("a danger line drawn as " + c);
const z = p => +map.getPane(p).style.zIndex;
if (!(z("bounds") < z("dcase") && z("dcase") < z("exposure") && z("exposure") < z("dest") && z("dest") < z("dlabels"))) fail("draw order: " + ["dcase", "exposure", "dest", "dlabels"].map(z));
if (z("exposure") <= 400) fail("the danger lines are under the trips");
// At the zoom where every label shows, Main Street's places crowd together.
map.setView(PLACE[r.exposure[0].tag].at, BADGE_ZOOM, {animate: false}); badges();
const pills = [...document.querySelectorAll(".leaflet-dlabels-pane .dk .tm")];
const placed = BADGES.filter(([e]) => true).length;
if (pills.length !== placed) fail("labels: " + pills.length + " of " + placed);
for (const p of pills) {
  const s = getComputedStyle(p), e = r.exposure.find(x => x.tag === p.textContent);
  if (!e || p.textContent.includes("!")) fail("a label reads " + p.textContent);
  const want = e.tier === "priority" ? ["rgb(168, 18, 79)", "rgb(255, 255, 255)"] : ["rgb(255, 255, 255)", "rgb(168, 18, 79)"];
  if (s.backgroundColor !== want[0] || s.color !== want[1]) fail(e.tag + " is " + s.backgroundColor + " on " + s.color);
  if (s.fontSize !== "12px" || s.fontWeight !== "700" || !s.boxShadow.includes("1.3px") || e.tier !== "priority" && !s.boxShadow.includes("rgb(224, 123, 164)")) fail(e.tag + "'s type or outline: " + s.fontSize + " " + s.fontWeight + " " + s.boxShadow);
  const mark = p.parentElement.querySelector("svg"), dot = mark.querySelector("circle"), leader = mark.querySelector("line");
  // A dot on a street; a crossing's own circle is its mark, and a dot would make it look hollow.
  if (e.spots.length ? dot : !dot || dot.getAttribute("fill") !== "#fff") fail(e.tag + "'s dot");
  if (!leader || leader.getAttribute("stroke-width") !== "1") fail(e.tag + " has no leader");
}
// Clear of each other and of the other places' dots.
const boxes = pills.map(p => p.getBoundingClientRect()), dots = pills.map(p => { const b = p.parentElement.querySelector("svg").getBoundingClientRect(); return {left: b.left - 3, right: b.left + 3, top: b.top - 3, bottom: b.top + 3}; });
const hit = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
boxes.forEach((a, i) => { boxes.forEach((b, j) => { if (j > i && hit(a, b)) fail(pills[i].textContent + " covers " + pills[j].textContent); });
  dots.forEach((d, j) => { if (j !== i && hit(a, d)) fail(pills[i].textContent + " covers the place of " + pills[j].textContent); }); });
// Clear of every crossing circle as painted, but its own.
const origin = $("map").getBoundingClientRect();
exposureLayer.eachLayer(l => { if (!l.getRadius) return; const c = map.latLngToContainerPoint(l.getLatLng()), x = c.x + origin.left, y = c.y + origin.top;
  pills.forEach((p, i) => { const b = boxes[i], own = dots[i], ox = (own.left + own.right) / 2, oy = (own.top + own.bottom) / 2;
    if (Math.hypot(x - ox, y - oy) < 1) return;
    if (Math.hypot(Math.max(b.left - x, 0, x - b.right), Math.max(b.top - y, 0, y - b.bottom)) < l.getRadius() + .6) fail(p.textContent + " covers a crossing circle of " + l.options.key); }); });
// Barriers keep their own numbered pills.
$("showscreen").checked = true; draw();
for (const s of document.querySelectorAll(".leaflet-screen-pane .rk span")) { const c = getComputedStyle(s);
  if (c.height !== "16px" || c.fontWeight !== "700" || c.color !== "rgb(255, 255, 255)") fail("a barrier's number is " + c.height + " " + c.fontWeight + " " + c.color); }
if (screenOf(r).length && !document.querySelector(".leaflet-screen-pane .rk span")) fail("no barrier numbers");
$("showscreen").checked = false; draw();
if (r.exposure.length > 10 && !pills.some(p => Math.abs(parseFloat(p.style.left)) > 12 || Math.abs(parseFloat(p.style.top)) > 12)) fail("no label had to move: the crowd is not exercised");
if (pills.some(p => p.dataset.bad !== "0")) fail("no clear place for " + pills.filter(p => p.dataset.bad !== "0").map(p => p.textContent));
// The key: Priority and Watch, each with its pill.
const rows = [...document.querySelectorAll(".legend .kb div")].filter(d => d.querySelector(".tm"));
const words = rows.map(d => d.textContent.replace(d.querySelector(".tm").textContent, "").trim());
if (words.join() !== "Priority,Watch" || !rows[0].querySelector(".tm.pri") || !rows[1].querySelector(".tm.wat")) fail("the key: " + words);
// The panel's list uses the same pills.
if (!document.querySelector("#panel .tm.pri") || [...document.querySelectorAll("#panel .tm")].some(t => t.textContent.includes("!"))) fail("the panel's labels");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_danger_layer_is_crimson_and_pink_with_labels_set_clear(pages: list[Path]) -> None:
    for page in pages:
        if page.parent.name != "downtown":
            assert _result(page, DANGER, size=(1280, 800)) == ['data-ok="ok"'], page.parent.name


# A danger street is as wide as a trip line carrying its people, a crossing's circle grows
# with its people, both follow the zoom, and an open place keeps its number and its width.
DANGER_SIZES = """
const fail = why => { throw new Error(why); }, close = (a, b) => Math.abs(a - b) < 1e-6;
$("mode").value = "walk"; $("mode").dispatchEvent(new Event("change"));
// The demo has few places, and no crossing here: made-up ones, of both tiers, one far down its list.
const e0 = run().exposure[0], [la, lo] = e0.lines[0][0], made = (rank, tier, count, d) => ({...e0, kind: "crossing", tag: "C" + rank, rank, tier, count, lines: [], spots: [[la + d, lo + d]]});
run().exposure = [{...e0, tier: "priority"}, ...run().exposure.slice(1), made(1, "priority", 50, .002), made(2, "watch", 40, .0022), made(12, "watch", 10, .004)];
$("showexposure").checked = true; draw();
EVERY_PLACE = true; draw();
const r = run(), top = Math.max(...r.flow.map(x => x[1])), at = map.getCenter();
if (r.exposure.some(e => typeof e.count !== "number")) fail("people not a number");
const crossings = r.exposure.filter(e => e.spots.length), most = Math.max(...crossings.map(e => e.count));
const layers = () => exposureLayer.getLayers().filter(l => l.options.pane === "exposure"), first = layers();
const spot = {12: .48, 13: .62, 14: .8, 15: .95, 16: 1};
for (const z of [12, 13, 14, 15, 16]) { map.setView(at, z, {animate: false});
  if (layers().some((l, i) => l !== first[i])) fail("the layer was drawn anew at zoom " + z);
  for (const l of first) { const e = r.exposure.find(x => x.tag === l.options.key), pri = e.tier === "priority";
    if (l.getRadius) { const want = Math.max(2.6, (5 + 6 * Math.sqrt(e.count / most)) * spot[z] * (pri ? 1 : .8)); if (!close(l.getRadius(), want)) fail(e.tag + " radius " + l.getRadius() + ", not " + want);
      if ((l.options.fillColor === "#fff") === pri) fail(e.tag + ": hollow is for watch"); }
    else { const w = tripW(1 + 11 * Math.sqrt(Math.min(1, e.count / top))), want = pri ? Math.max(2.4, w * 1.05) : Math.max(1.6, w * .7); if (!close(l.options.weight, want)) fail(e.tag + " width " + l.options.weight + ", not " + want); } }
  const tags = new Set(badgeLayer.getLayers().map(l => l.options.key)), shown = z < 14 ? 5 : z === 14 ? 10 : Infinity;
  for (const e of r.exposure) if (tags.has(e.tag) !== (e.rank <= shown)) fail(e.tag + "'s number at zoom " + z); }
if (flowLayer.getLayers().some(l => l.options.opacity !== .5)) fail("trips not stepped back");
// A place whose number is hidden at this zoom shows it while open, at its own width.
map.setView(at, 13, {animate: false});
const low = r.exposure.find(e => e.rank > 5), mark = PLACE[low.tag].layer, tagged = () => badgeLayer.getLayers().some(l => l.options.key === low.tag);
const size = () => mark.getRadius ? mark.getRadius() : mark.options.weight, was = size();
mark.openPopup(PLACE[low.tag].at);
if (!tagged() || size() !== was || mark.options.opacity !== 1) fail("the open place");
if (!first.some(l => l !== mark && l.options.opacity < 1)) fail("the others did not fade");
map.closePopup(); await new Promise(f => setTimeout(f, 50));
if (tagged() || size() !== was || first.some(l => l.options.opacity !== 1)) fail("not as before once closed");
// Presses go where the browser sends them, by what is under the point.
const box = $("map").getBoundingClientRect();
// A place on the map, as opening a pop-up may move the map; the last pop-up fades out first.
const press = async where => { map.closePopup(); await new Promise(f => setTimeout(f, 400)); const q = map.latLngToContainerPoint(where), x = box.left + q.x, y = box.top + q.y; document.elementFromPoint(x, y).dispatchEvent(new MouseEvent("click", {clientX: x, clientY: y, bubbles: true})); return FOCUS || (map._popup && map.hasLayer(map._popup) && map._popup._source.options.key); };
// One street, one crossing and one trip line, alone on the map, each apart from the others.
for (const b of ["showflow", "showcells", "showscreen", "showoverlap", "showagree"]) $(b).checked = false;
draw(); map.setView(at, 13, {animate: false}); badgeLayer.clearLayers(); BADGES.length = 0;
const by = d => map.containerPointToLatLng(map.latLngToContainerPoint(at).add(d)), row = (dy, x0, x1) => [by([x0, dy]), by([x1, dy])].map(q => [q.lat, q.lng]);
exposureLayer.clearLayers(); flowLayer.clearLayers();
for (const g of [cellLayer, overlapLayer, agreeLayer]) g.clearLayers();
for (const l of [...labs.getLayers(), ...DEST]) l.remove(); entranceLayer.remove();
const pane = {pane: "exposure"}, says = l => l.bindPopup("x");
says(L_.polyline(row(0, -60, 60), {...pane, key: "S1", weight: 1.6})).addTo(exposureLayer);
says(L_.circleMarker(by([0, 60]), {...pane, key: "C1", radius: 3.6, weight: 1.6, fillOpacity: 1})).addTo(exposureLayer);
says(L_.polyline(row(70, -60, 60), {renderer: cv, key: "e:1", weight: 2})).addTo(flowLayer);
for (const k of ["S1", "C1"]) PLACE[k] = PLACE[k] || {};
const said = {"3 px off a danger street": [[30, 3], "S1"], "on the trip line by a crossing": [[0, 70], "e:1"], "nearer the crossing": [[0, 66], "C1"], "on the crossing": [[0, 60], "C1"], "nothing in reach": [[0, 30], null]};
for (const v of Object.values(said)) v[0] = by(v[0]);
const barrier = by([20, -56]), dotted = row(-60, -60, 60);
for (const [what, [where, want]] of Object.entries(said)) { const got = await press(where) || null; if (got !== want) fail(what + " opened " + got); }
// A finger reaches a crossing before the line under it, but always the nearer of two crossings.
const finger = FINGER; FINGER = 4;
if (await press(by([0, 66])) !== "C1" || await press(by([30, 1])) !== "S1") fail("a finger near one mark");
const pair = [[-5, "C5"], [7, "C7"]].map(([x, key]) => { PLACE[key] = {}; return says(L_.circleMarker(by([x, 120]), {...pane, key, radius: 2.6, weight: 1.6, fillOpacity: 1})); });
const between = by([0, 120]);
for (const order of [pair, [...pair].reverse()]) { for (const l of pair) l.remove(); for (const l of pair) exposureLayer.removeLayer(l); for (const l of order) l.addTo(exposureLayer);
  if (await press(between) !== "C5") fail("a finger opened the farther crossing"); }
FINGER = finger;
// A barrier's dotted line is as easy to press.
says(L_.polyline(dotted, {pane: "screen", key: "b:x", weight: 2.5})).addTo(screenLayer); PLACE["b:x"] = {};
if (await press(barrier) !== "b:x") fail("beside a barrier line");
map.closePopup(); draw(); $("showflow").checked = true; draw();
map.closePopup(); $("showexposure").checked = false; draw();
if (flowLayer.getLayers().some(l => l.options.opacity !== .85)) fail("trips still faint");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_danger_places_are_sized_by_their_people_at_every_zoom(pages: list[Path]) -> None:
    page = next(p for p in pages if p.parent.name == "all-destinations")
    assert _result(page, DANGER_SIZES, RUN_WAITING, size=(1280, 800)) == ['data-ok="ok"']


# Trip lines narrow as the map zooms out, by how crowded the whole run is, without being
# drawn anew; what is drawn on them, the marks and the key keep step.
WIDTHS = """
const fail = why => { throw new Error(why); }, close = (a, b) => Math.abs(a - b) < 1e-6;
for (const b of ["showflow", "showoverlap", "showagree", "showoutline"]) $(b).checked = true;
draw(); const r = run(), at = map.getCenter(), top = Math.max(...r.flow.map(x => x[1])), full = new Map(r.flow.map(([i, f]) => [i, 1 + 11 * Math.sqrt(f / top)]));
// The rule, worked out here for a crowded and an open run.
const lat = D.edges.g[0][0][0], real = CROWD;
for (const crowd of [real, 60000, 1]) for (const z of [12, 14, 16]) { map.setView(at, z, {animate: false}); CROWD = crowd;
  const mpp = 40075016.7 * Math.cos(lat * Math.PI / 180) / (256 * 2 ** z), k = Math.min(1, Math.max(.22, 90000 / (mpp * crowd)));
  for (const t of [0, .3, 1]) { const w = 1 + 11 * t; if (!close(tripW(w), Math.max(.75, w * (k === 1 ? 1 : k + (1 - k) * t * .55)))) fail("width at " + z + " for " + t); } }
CROWD = real;
// Two streets in one square kilometer, 100 m and 300 m, and one alone in another: by hand.
const saved = D.edges.g, line = (la, lo, m) => [[la, lo], [la + m / 111200, lo]];
D.edges.g = [line(.001, .001, 100), line(.001, .002, 300), line(.021, .001, 200)];
const crowd = crowding(new Map([[0, 2], [1, 4], [2, 1]])); D.edges.g = saved;
if (Math.abs(crowd - 1400) > 1e-6) fail("crowding " + crowd);
CROWD = 60000;  // as crowded as a city, so every rule below is at work
const flows = flowLayer.getLayers();
for (const z of [12, 13, 14, 15, 16]) { map.setView(at, z, {animate: false});
  if (flowLayer.getLayers().some((l, i) => l !== flows[i])) fail("drawn anew at zoom " + z);
  const width = new Map(flows.map(l => [l.options.key, l.options.weight]));
  for (const [i, w] of full) if (!close(width.get("e:" + i), tripW(w))) fail("trip line at zoom " + z);
  overlapLayer.eachLayer(l => { if (l.options.weight < (width.get(l.options.key) || 1) + 3 - 1e-9) fail("the band hides behind its trips at zoom " + z); });
  agreeLayer.eachLayer(l => { const w = full.get(+l.options.key.slice(2)) || 1; if (!close(l.options.weight, Math.max(2, 7 * tripW(w) / w))) fail("agreement at zoom " + z); });
  const text = document.querySelector(".legend .kb").textContent, on = map.hasLayer(entranceLayer);
  if (on !== (D.entrances.length > 0 && z >= 14) || text.includes("entrance") !== on) fail("entrances at zoom " + z);
  const f = Math.max(.45, Math.min(1, 1 - .2 * (15 - z)));
  if (DEST.some(l => l.getRadius && !close(l.getRadius(), 9 * f))) fail("destinations at zoom " + z);
  if (outlineLayer.getLayers().some(l => l.setStyle && !close(l.options.weight, Math.max(.7, 2.5 * f * f)))) fail("outlines at zoom " + z);
  const many = [...document.querySelectorAll(".legend .kb .sw")][1]; if (Math.abs(parseFloat(many.style.height) - tripW(12)) > .01) fail("the key's widest line at zoom " + z);
  // Every other line in the key keeps step with the map's.
  const seen = (label, want) => { const row = [...document.querySelectorAll(".legend .kb div")].find(d => d.textContent.trim() === label); if (row && Math.abs(parseFloat(row.querySelector(".sw").style.height) - want) > .01) fail(label + " in the key at zoom " + z); return !!row; };
  if (D.agreement[r.agree || r.mode] && !(seen("under every route model tested", agreeW(12)) && seen("under only some of them", agreeW(12)))) fail("no agreement in the key");
  if (overlapLayer.getLayers().length && !Object.keys(OVERLAP).some(t => seen(t, bandW(0)))) fail("no overlap in the key"); }
// Moving the map changes no line.
const before = flows.map(l => l.options.weight).join(); map.panBy([300, 200], {animate: false});
if (flows.map(l => l.options.weight).join() !== before) fail("a move changed the lines");
// A press a little off a thin line opens the line nearest it.
for (const b of ["showoverlap", "showagree"]) $(b).checked = false; draw();
const lines = flowLayer.getLayers(), thin = lines.find(l => l.options.weight < 3 && map.getBounds().contains(l.getBounds().getCenter()) && l._parts.length);
const q = thin._parts[0], mid = L_.point((q[0].x + q[1].x) / 2 + 4, (q[0].y + q[1].y) / 2 + 3), by = l => { const n = l.closestLayerPoint(mid); return n ? Math.max(0, n.distance - l.options.weight / 2) : Infinity; };
const view = map.layerPointToContainerPoint(mid), frame = $("map").getBoundingClientRect();
cv._container.dispatchEvent(new MouseEvent("click", {clientX: frame.left + view.x, clientY: frame.top + view.y, bubbles: true}));
const got = map._popup && map.hasLayer(map._popup) && map._popup._source;
if (!got || by(got) > Math.min(...lines.map(by)) + 1.5) fail("a press beside a thin line opened " + (got && got.options.key));
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_lines_and_marks_narrow_with_the_zoom_and_the_key_follows(pages: list[Path]) -> None:
    for page in pages:
        assert _result(page, WIDTHS) == ['data-ok="ok"'], page.parent.name


# Names sit beside their street, never on each other, an area's name or a destination.
NAMES_BESIDE = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = false; draw();  // a danger line may move a name off its first spot
$("showflow").checked = true; $("showoutline").checked = true; draw();
// A name's box on screen: its center, turn and half sizes, read from the page.
const box = e => { const b = e.getBoundingClientRect(), a = +(/rotate\\((-?[\\d.]+)deg/.exec(e.style.transform) || [0, 0])[1] * Math.PI / 180;
  return {x: (b.left + b.right) / 2, y: (b.top + b.bottom) / 2, c: Math.cos(a), s: Math.sin(a), hw: e.offsetWidth / 2, hh: e.offsetHeight / 2, say: e.textContent, deg: a * 180 / Math.PI}; };
const corners = q => [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([i, j]) => [q.x + i * q.hw * q.c - j * q.hh * q.s, q.y + i * q.hw * q.s + j * q.hh * q.c]);
const apart = (p, q) => [p, q].some(m => [[m.c, m.s], [-m.s, m.c]].some(([x, y]) => { const [a, b] = [p, q].map(t => corners(t).map(v => v[0] * x + v[1] * y)); return Math.max(...a) <= Math.min(...b) || Math.max(...b) <= Math.min(...a); }));
let count = 0;
for (const z of [13, 14, 15, 16, 17]) { map.setView(map.getCenter(), z, {animate: false});
  const all = [...document.querySelectorAll(".sl span")].map(box); count += all.length;
  all.forEach((p, i) => { if (p.deg > 85.01 || p.deg < -95) fail(p.say + " upside down"); all.forEach((q, j) => { if (j > i && !apart(p, q)) fail("zoom " + z + ": " + p.say + " on " + q.say); }); });
  if (z >= AREA_NAME_ZOOM) for (const q of [...document.querySelectorAll(".ol span")].map(box)) for (const p of all) if (!apart(p, q)) fail(p.say + " on the area " + q.say);
  const m = $("map").getBoundingClientRect();
  for (const l of DEST) if (l.getRadius) { const c = map.latLngToContainerPoint(l.getLatLng()), h = l.getRadius() / Math.SQRT2, q = {x: c.x + m.left, y: c.y + m.top, c: 1, s: 0, hw: h, hh: h}; for (const p of all) if (!apart(p, q)) fail(p.say + " on a destination"); } }
if (!count) fail("no names at all");
// One level street alone: its name goes 7.5 px above the painted edge, and further with a wider line.
const c = map.getCenter(); LABELS.length = 0; LABELS.push(["Alone Road", c.lat, c.lng, 0, "M", 0]);
for (const k in STREETS) STREETS[k] = []; D.edges.g = [[[c.lat, c.lng - .01], [c.lat, c.lng + .01]]]; LINE_INDEX = null;
for (const o of D.places || [D.outline]) { delete o.point; o.rings = []; }
$("showoutline").checked = false; outlineLayer.remove();
const above = w => { LINE_W = new Map([[0, w]]); names(); const ms = labs.getLayers(); if (ms.length !== 1) fail(ms.length + " names"); return map.latLngToContainerPoint(c).y - map.latLngToContainerPoint(ms[0].getLatLng()).y; };
if (Math.abs(above(4) - 9.5) > 1.01 || Math.abs(above(12) - 13.5) > 1.01) fail("not beside: " + above(4) + ", " + above(12));
// A second street just above it, the same way: the name goes below instead.
D.edges.g.push(D.edges.g[0].map(([la, lo]) => [map.containerPointToLatLng(map.latLngToContainerPoint([la, lo]).subtract([0, 16])).lat, lo])); LINE_INDEX = null;
LINE_W = new Map([[0, 4], [1, 12]]); names();
const ms = labs.getLayers(); if (ms.length !== 1 || map.latLngToContainerPoint(ms[0].getLatLng()).y <= map.latLngToContainerPoint(c).y) fail("not below");
// A drag keeps a name that stays: the same mark, in the same place.
map.panBy([20, 10], {animate: false}); if (labs.getLayers()[0] !== ms[0]) fail("a drag made the name again");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_street_names_sit_beside_their_street_and_clear_of_each_other(pages: list[Path]) -> None:
    for page in pages:
        assert _result(page, NAMES_BESIDE, size=(1280, 800)) == ['data-ok="ok"'], page.parent.name


# On the all-destinations map, each destination's pop-up links to its own map, keeping
# the mode, route model and layers as the Destination menu does; its row in the key opens
# that pop-up, by click or by keyboard (#94).
DEST_LINKS = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = true; draw();
const want = Object.fromEntries(PAGES.filter(p => p.href).map(p => [p.id, p.href]));
if (D.places.length !== 2) fail("places: " + D.places.length);
D.places.forEach((o, i) => {
  if (!want[o.id]) fail("no page for " + o.id);
  DEST[i].openPopup();
  const a = [...document.querySelectorAll(".leaflet-popup-content a")].pop();
  if (!a || a.textContent !== "Open this destination’s map") fail("link: " + (a && a.textContent));
  if (a.getAttribute("href") !== pageLink(PAGES.find(p => p.id === o.id))) fail("href: " + a.getAttribute("href"));
  if (!a.getAttribute("href").startsWith(want[o.id] + "#" + WORD[run().mode] + ",,,," + encodeURIComponent(run().id) + ",,")) fail("not kept: " + a.getAttribute("href"));
  map.closePopup();
});
const rows = [...document.querySelectorAll(".legend [data-dest]")];
if (rows.length !== 2 || rows.some(r => r.tabIndex !== 0)) fail("key rows: " + rows.map(r => r.tabIndex));
rows[1].focus();
rows[1].dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true}));
const open = [...document.querySelectorAll(".leaflet-popup-content")].pop();
if (!open || !open.textContent.startsWith(D.places[1].name)) fail("Enter on the key row: " + (open && open.textContent));
"""

# An open pop-up's link follows the view: a layer turned on while it is open is carried
# over too (MAP-LINKS-01).
DEST_LINK_FOLLOWS = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = false; draw();
document.querySelector(".legend [data-dest]").click();
const link = () => [...document.querySelectorAll(".leaflet-popup-content a")].pop();
const before = link().getAttribute("href");
if (before.includes("risk")) fail("risk on already: " + before);
$("showexposure").checked = true; draw();
const page = PAGES.find(p => p.href && before.startsWith(p.href + "#"));
if (!DEST[0].isPopupOpen()) fail("the pop-up closed");
if (link().getAttribute("href") !== pageLink(page) || !link().getAttribute("href").includes("risk")) fail("stale: " + link().getAttribute("href"));
"""

# The site bar is the host's: links there are left alone, whatever their attributes,
# and the map draws without error (MAP-LINKS-03).
HOST_BAR = """
const fail = why => { throw new Error(why); };
const bar = [...document.querySelectorAll("#site-bar a")];
if (bar.length !== 2) fail("bar links: " + bar.length);
const keep = () => bar.map(a => a.getAttribute("href")).join();
const was = keep();
$("showexposure").checked = true; draw();
document.querySelector(".legend [data-dest]").click();
bar[0].addEventListener("click", e => e.preventDefault());
bar[0].click();
if (keep() !== was) fail("the site bar changed: " + keep());
if (!document.querySelector(".leaflet-popup-content a[data-dest-page]")) fail("no pop-up link");
"""

# A destination's own map has no pop-up on its mark: it is already that map.
OWN_MARK = """
if (DEST.some(m => m.getPopup())) throw new Error("a pop-up on a destination's own map");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_destination_on_the_joint_map_links_to_its_own_map(pages: list[Path]) -> None:
    by_folder = {p.parent.name: p for p in pages}
    assert _result(by_folder["all-destinations"], DEST_LINKS) == ['data-ok="ok"']
    assert _result(by_folder["all-destinations"], DEST_LINK_FOLLOWS) == ['data-ok="ok"']
    joint = by_folder["all-destinations"]
    page = joint.read_text()
    assert page.count('<div id="site-bar"></div>') == 1
    hosted = joint.with_name("hosted.html")
    links = '<a href="/about/" data-page="1">About</a><a href="/how/" data-page="how">How</a>'
    hosted.write_text(
        page.replace('<div id="site-bar"></div>', f'<div id="site-bar">{links}</div>')
    )
    try:
        assert _result(hosted, HOST_BAR) == ['data-ok="ok"']
    finally:
        hosted.unlink()
    assert _result(by_folder["school"], OWN_MARK) == ['data-ok="ok"']


# The panel's list rows take focus, and Enter or Space shows the place as a click does;
# a key on something inside a row is left alone (#94).
ROW_KEYS = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = true; $("showscreen").checked = true; draw();
const rows = [...document.querySelectorAll("#panel tr[data-go]")];
if (!rows.length || rows.some(r => r.tabIndex !== 0)) fail("rows: " + rows.length);
let clicks = 0;
$("panel").addEventListener("click", ev => { if (ev.target.closest("tr[data-go]")) clicks++; });
const press = (el, key) => { const ev = new KeyboardEvent("keydown", {key, bubbles: true, cancelable: true}); el.dispatchEvent(ev); return ev.defaultPrevented; };
if (!press(rows[0], "Enter") || clicks !== 1) fail("Enter: " + clicks);
if (!press(rows.at(-1), " ") || clicks !== 2) fail("Space: " + clicks);
if (press(rows[0], "a") || clicks !== 2) fail("another key acted");
const inner = rows[0].querySelector("td");
if (press(inner, "Enter") || clicks !== 2) fail("a key inside the row acted");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_list_rows_work_from_the_keyboard(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, ROW_KEYS) == ['data-ok="ok"']


# Long lists open with a line that jumps to each list; short ones do without (#94).
JUMP = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = true; $("showscreen").checked = true; draw();
if ($("alllist")) $("alllist").click();
const heads = [...document.querySelectorAll("#lists h3,#barriers h2")];
const jumps = [...document.querySelectorAll("#lists .jump [data-jump]")];
if (%s) {
  if (heads.length < 2 || jumps.length !== heads.length) fail("jumps " + jumps.length + " for " + heads.length);
  jumps.forEach((b, i) => { if (b.dataset.jump !== heads[i].id || !b.textContent.split(": ").every(w => heads[i].textContent.includes(w))) fail(b.textContent + " / " + heads[i].textContent); });
  jumps.at(-1).click();
  if (document.activeElement !== heads.at(-1)) fail("focus: " + document.activeElement.outerHTML.slice(0, 80));
  if (!$("tolists") || $("tolists").textContent !== $("lplaces").textContent) fail("peek: " + ($("tolists") || {}).textContent);
} else if (jumps.length) fail("a jump line on short lists");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_long_lists_open_with_a_jump_line(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    page = school.read_text()
    assert page.count("JUMP_ROWS=20") == 1
    # The demo's lists are a few dozen rows; the bar is moved either side of them.
    for bar, jumps in (("0", "true"), ("9999", "false")):
        copy = school.with_name(f"rows{bar}.html")
        copy.write_text(page.replace("JUMP_ROWS=20", f"JUMP_ROWS={bar}"))
        try:
            assert _result(copy, JUMP % jumps) == ['data-ok="ok"'], bar
        finally:
            copy.unlink()


def test_the_background_choice_is_named_as_on_the_crash_map() -> None:
    page = (Path(map_module.__file__).parent / "map.html").read_text()
    assert '"OpenStreetMap":osm' in page and "need the internet" not in page


# The jump line counts rows, not words in a place's name: a label reading "data-go="
# leaves a list at the bar without one (MAP-LINKS-02).
JUMP_LABEL = """
const fail = why => { throw new Error(why); };
$("showexposure").checked = true; $("showscreen").checked = true; draw();
window.JR = document.querySelectorAll("#panel tr[data-go]").length;
draw();
if (document.querySelector("#lists .jump")) fail("a jump line at the bar");
run().exposure[0].label = "Demo data-go= Lane"; draw();
if (!document.body.textContent.includes("Demo data-go= Lane")) fail("label not shown");
if (document.querySelector("#lists .jump")) fail("the label counted as a row");
window.JR -= 1; draw();
if (!document.querySelector("#lists .jump")) fail("no jump line one row over the bar");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_jump_line_counts_rows_not_label_text(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    page = school.read_text()
    bar = ".length>JUMP_ROWS"
    assert page.count(bar) == 1
    copy = school.with_name("bar.html")
    copy.write_text(page.replace(bar, ".length>(window.JR??JUMP_ROWS)"))
    try:
        assert _result(copy, JUMP_LABEL) == ['data-ok="ok"']
    finally:
        copy.unlink()


# More options holds the route model, the comparisons and the model's note.  A map with
# none of those to show (the all-destinations map) has only the note, which the title
# says already: a wide screen leaves the button out, and the box stays closed.  A
# phone's Filters also holds the guide, Copy link and Print, so it stays there.
MORE_BUTTON = """
const fail = why => { throw new Error(why); };
const shown = id => $(id).style.display !== "none";
const any = ["runwrap", "agreewrap", "overlapwrap"].some(shown);
const btn = $("morebtn"), wide = !NARROW;
if (wide && btn.hidden === any) fail("button hidden " + btn.hidden + " with settings " + any);
if (!wide && (btn.hidden || btn.textContent !== "Filters")) fail("a phone's Filters: " + btn.hidden + " " + btn.textContent);
if (%s !== any) fail("settings under the button: " + any);
showMore(true); draw();
if (btn.hidden && !$("more").hidden) fail("the box stays open under a hidden button");
showMore(false);
$("helpbtn").click();
if (wide && !any && $("help").textContent.includes("(under ")) fail("help names a hidden button: " + $("help").textContent);
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 800)])
def test_more_options_shows_only_when_it_holds_a_setting(
    pages: list[Path], size: tuple[int, int]
) -> None:
    by_folder = {p.parent.name: p for p in pages}
    for folder, settings in (("all-destinations", "false"), ("school", "true")):
        assert _result(by_folder[folder], MORE_BUTTON % settings, size=size) == ['data-ok="ok"'], (
            folder,
            size,
        )


# With both danger lists, a link under Along streets jumps past a long list to the
# crossings, and one at the crossings goes back; each moves focus to the heading and
# scrolls the panel (a phone's raised sheet too).  A single list has neither.
HOP = """
const fail = why => { throw new Error(why); };
$("alllist").click();
if (NARROW) sheet(true);
const r = run(), kinds = new Set(r.exposure.map(x => x.kind));
if (!kinds.has("street") || !kinds.has("crossing")) fail("the demo needs both lists: " + [...kinds]);
const hops = [...document.querySelectorAll("#lists .hop button[data-jump]")];
if (hops.length !== 2) fail("links: " + hops.length);
const [down, up] = hops, nc = (r.fix_first || {}).crossing || 0;
const want = nc ? `Jump to the ${nc} priority crossing${nc === 1 ? "" : "s"}` : "Jump to the crossings";
if (down.textContent !== want || up.textContent !== "Back to streets") fail("text: " + down.textContent + " / " + up.textContent);
if (down.closest("h2,table") || $("lstreet").nextElementSibling !== down.parentElement) fail("the jump is not under Along streets");
if ($("lcrossing").nextElementSibling !== up.parentElement) fail("the way back is not under Crossings");
// Room to scroll: the panel is made short enough that the crossings start below it.
$("panel").style.maxHeight = "200px"; $("panel").style.overflowY = "auto"; $("panel").scrollTop = 0;
const top = el => el.getBoundingClientRect().top - $("panel").getBoundingClientRect().top;
down.focus(); down.click();
if (document.activeElement !== $("lcrossing")) fail("focus: " + document.activeElement.outerHTML.slice(0, 60));
if (Math.abs(top($("lcrossing"))) > 2) fail("the crossings are not at the top of the panel: " + top($("lcrossing")));
const press = new KeyboardEvent("keydown", {key: "Enter", bubbles: true}); up.dispatchEvent(press); up.click();
if (document.activeElement !== $("lstreet")) fail("back: " + document.activeElement.outerHTML.slice(0, 60));
$("panel").style.maxHeight = ""; $("panel").style.overflowY = "";
toPrint();
if (getComputedStyle($("sheet")).display !== "none") fail("the links print");
fromPrint();
r.exposure = r.exposure.filter(x => x.kind === "street"); draw();
if (document.querySelector("#lists .hop")) fail("a link with one list");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 800)])
def test_a_long_street_list_links_to_the_crossings(
    pages: list[Path], size: tuple[int, int]
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, HOP, size=size) == ['data-ok="ok"']


# On the joint map each name under "The N destinations" opens that destination's map,
# on the same view as the Destination menu, kept in step as the layers change; the
# menu's name shows beside it on a wide screen.  A destination's own map has no list.
NAME_LINKS = """
const fail = why => { throw new Error(why); };
const links = () => [...document.querySelectorAll("#panel details.places a[data-dest-page]")];
const pages = PAGES.filter(p => p.href && p.id !== "all-destinations");
if (links().length !== D.combined.length || links().length !== pages.length) fail("links: " + links().length);
links().forEach((a, i) => { const p = PAGES[+a.dataset.destPage];
  if (a.textContent !== D.combined[i] || p.name !== D.combined[i]) fail("name: " + a.textContent + " / " + p.name);
  if (a.getAttribute("href") !== pageLink(p)) fail("href: " + a.getAttribute("href")); });
const before = links()[0].getAttribute("href");
$("showexposure").checked = !$("showexposure").checked; draw();
if (links()[0].getAttribute("href") === before || links()[0].getAttribute("href") !== pageLink(PAGES[+links()[0].dataset.destPage])) fail("stale: " + links()[0].getAttribute("href"));
if (!$("panel").querySelector("details.places").textContent.includes(D.combined.join(", "))) fail("the names read apart");
// Two destinations may share a name: each link still goes by its own id (MN-01).
if (D.combined_ids.length !== D.combined.length) fail("ids: " + D.combined_ids);
const was = [...D.combined];
D.combined = D.combined.map(() => "Central"); draw();
if (links().length !== D.combined.length) fail("shared names: " + links().length + " links");
links().forEach((a, i) => { if (PAGES[+a.dataset.destPage].id !== D.combined_ids[i]) fail("shared name " + i + " opens " + PAGES[+a.dataset.destPage].id); });
D.combined = was; draw();
const lab = $("destwrap").querySelector(".lab");
if (lab.classList.contains("vh") || lab.getBoundingClientRect().width < 20 || lab.textContent !== "Destination") fail("the menu's name is hidden");
const [b, l] = [$("dest").getBoundingClientRect(), lab.getBoundingClientRect()];
if (Math.abs((b.top + b.bottom) / 2 - (l.top + l.bottom) / 2) > 4) fail("the name is not beside the menu");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_joint_map_names_each_destination_with_a_link_to_its_map(
    pages: list[Path],
) -> None:
    by_folder = {p.parent.name: p for p in pages}
    assert _result(by_folder["all-destinations"], NAME_LINKS, size=(1280, 800)) == ['data-ok="ok"']
    own = 'if (document.querySelector("#panel a[data-dest-page]")) throw new Error("links on its own map");'
    assert _result(by_folder["school"], own) == ['data-ok="ok"']


# A hosting site may give a link to its own map of recorded crashes, in its slot
# (docs/site-export.md): each danger place's pop-up then links there, a crossing on its
# point and a street on its stretch, and a place outside the map's area to the whole
# map, as the panel does.  Each link says the crashes are another source than the
# trips.  With no block, or one that does not read, there are no links.
CRASH_LINKS = """
const fail = why => { throw new Error(why); };
EVERY_PLACE = true;
$("showexposure").checked = true; draw();
const r = run(), want = %s;
const pop = kind => { const e = r.exposure.find(x => x.kind === kind); if (!e) fail("no " + kind);
  map.closePopup(); PLACE[e.tag].layer.openPopup(); const p = map._popup.getElement(); return [e, p.querySelector(".cm a"), p]; };
const panel = document.querySelector("#crashlink a");
if (want === "none") {
  if (panel || document.querySelector(".cm")) fail("a link without a host block");
  for (const k of ["street", "crossing"]) if (pop(k)[1]) fail("a pop-up link without a host block");
} else {
  if (!panel || panel.getAttribute("href") !== "/city/crashes/" || !panel.textContent.includes("Example crash map")) fail("panel: " + (panel && panel.outerHTML));
  for (const k of ["street", "crossing"]) {
    const [e, a, p] = pop(k);
    if (!a) fail("no link for " + k);
    if (!p.textContent.includes("No crash on record does not make a place safe") || !p.textContent.includes("modeled potential trips")) fail("note: " + p.textContent);
    if (want === "outside") {
      if (a.getAttribute("href") !== "/city/crashes/" || !a.textContent.startsWith("Outside")) fail("outside: " + a.outerHTML);
      continue; }
    const m = /^\\/city\\/crashes\\/#(-?[0-9.]+),(-?[0-9.]+),([0-9]+)$/.exec(a.getAttribute("href"));
    if (!m) fail("href: " + a.getAttribute("href"));
    const box = L_.latLngBounds([...e.lines.flat(), ...e.spots]);
    if (!box.pad(.01).contains([+m[1], +m[2]])) fail(k + " link is not on its place: " + m.slice(1));
    if (k === "crossing" ? +m[3] !== 18 : (+m[3] < 13 || +m[3] > 17)) fail(k + " zoom " + m[3]);
    if (a.getAttribute("target")) fail("the link leaves the tab, so Back cannot return");
    if (!a.textContent.includes(k === "street" ? "along this street" : "at this crossing")) fail("words: " + a.textContent);
  }
  // A street's zoom is the stretch's own, whatever the size of this map (CML-02).
  if (want === "place") { const c = map.getCenter(), long = {kind: "street", lines: [[[c.lat, c.lng], [c.lat + 0.002, c.lng + 0.004]]], spots: []};
    const href = () => /href="([^"]*)"/.exec(crashLink(long))[1], was = href();
    $("map").style.flex = "none"; $("map").style.width = "200px"; map.invalidateSize({animate: false}); if ($("map").clientWidth > 220) fail("map not narrowed"); draw();
    if (href() !== was) fail("the street's link follows the window: " + was + " / " + href());
    $("map").style.flex = ""; $("map").style.width = ""; map.invalidateSize({animate: false}); draw(); pop("street"); }
  // A street opens at the closest zoom, 13 to 17, at which its padded stretch fits this window (CML-02).
  if (want === "place") for (let d = 0.001; d < 0.05; d *= 1.15) {
    const c = map.getCenter(), e = {kind: "street", lines: [[[c.lat, c.lng], [c.lat + d, c.lng + d]]], spots: []};
    const z = +/,([0-9]+)"/.exec(crashLink(e))[1], P = ll => L_.CRS.EPSG3857.latLngToPoint(L_.latLng(ll), 0);
    const span = Math.max(Math.abs(P(e.lines[0][1]).x - P(e.lines[0][0]).x) * 1.4 / (innerWidth - 40), Math.abs(P(e.lines[0][1]).y - P(e.lines[0][0]).y) * 1.4 / (innerHeight - 120));
    const fits = k => span * 2 ** k <= 1;
    if (z > 13 && !fits(z)) fail("a street of " + d + " degrees does not fit at zoom " + z);
    if (z < 17 && fits(z + 1)) fail("a street of " + d + " degrees opens further out than it needs: " + z);
  }
  // Back comes to the same view: the address holds the open place.
  if (!location.hash.split(",")[5]) fail("the address does not hold the open place: " + location.hash);
}
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(
    ("block", "want"),
    [
        (
            '{"crash_map":{"area":"/city/crashes/","place":"/city/crashes/#{lat},{lng},{zoom}","label":"Example crash map"}}',
            "place",
        ),
        (
            '{"crash_map":{"area":"/city/crashes/","place":"/city/crashes/#{lat},{lng},{zoom}","label":"Example crash map","covers":[[0,0],[1,1]]}}',
            "outside",
        ),
        (None, "none"),
        ("{not json", "none"),
        ('{"crash_map":{"area":"javascript:alert(1)","label":"x"}}', "none"),
        # Read as the browser reads them (CML-01): a tab inside the scheme is dropped, and
        # a bad place address leaves out the whole map's links too.
        ('{"crash_map":{"area":"java\\tscript:alert(1)","label":"x"}}', "none"),
        (
            '{"crash_map":{"area":"/city/crashes/","place":"javascript:go({lat})","label":"x"}}',
            "none",
        ),
        (
            '{"crash_map":{"area":"/city/crashes/","place":"data:text/html,{lat}","label":"x"}}',
            "none",
        ),
        # A place address that reads only with whole numbers: a latitude in the port.
        (
            '{"crash_map":{"area":"/city/crashes/","place":"http://example.test:{lat}/","label":"x"}}',
            "none",
        ),
    ],
)
def test_a_host_may_link_each_place_to_its_crash_map(
    pages: list[Path], block: str | None, want: str
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    page = school.read_text()
    hosted = school.with_name("_crash_host.html")
    slot = (
        f'<div id="site-bar"><script type="application/json" id="host-links">{block}</script></div>'
        if block is not None
        else '<div id="site-bar"></div>'
    )
    hosted.write_text(page.replace('<div id="site-bar"></div>', slot, 1))
    try:
        assert _result(hosted, CRASH_LINKS % json.dumps(want)) == ['data-ok="ok"'], want
        if want == "place":  # a narrow window, where a street needs a lower zoom (CML-02)
            assert _result(hosted, CRASH_LINKS % json.dumps(want), size=(500, 700)) == [
                'data-ok="ok"'
            ]
    finally:
        hosted.unlink(missing_ok=True)


# A host may also give its crash map's own pop-ups, in a file it writes beside the map
# (docs/site-export.md, "Links to a crash map"). Once it reads, the three crash layers are
# drawn from it, each pop-up in its words and ending with a link to that spot on the crash
# map; otherwise the study's own layers stay. Made-up values, as in bike-safety-ca's plan.
POPS_FILE = {
    "format": 1,
    "crash_map": "crash-map.html",
    "link_words": "See this on the crash map",
    "years": "2015–2024",
    "per": "per 10 years",
    "severities": [
        "fatal",
        "serious injury",
        "other visible injury",
        "complaint of pain",
        "no injury recorded",
    ],
    "standout": [
        {
            "at": [0.0003, 0.0003],
            "kind": "standout",
            "tier": "very",
            "x": 2.5,
            "head": "More crashes than similar intersections, 1 of 12",
            "title": "Elm Street / Main Street",
            "tag": "On the boundary with Westfield",
            "lines": [
                "6 bike crashes recorded in 2015–2024.",
                "Also rank 2 among the risky intersections.",
            ],
            "link": "crash-map.html?view=unusual&corner=0.00030,0.00030",
        },
        {
            "at": [0.0005, 0.0005],
            "kind": "standout",
            "tier": "few",
            "x": 0.4,
            "head": "More crashes than similar intersections, 12 of 12",
            "title": "<img src=x onerror=\"document.body.dataset.err='escaped'\">",
            "tag": None,
            "lines": ["Only 2 crashes: too few to be sure. One was serious."],
            "link": "javascript:alert(1)",
        },
        {
            "at": [0.0007, 0.0007],
            "kind": "changed",
            "head": "Changed corner, still watching",
            "title": "Birch Lane / Main Street",
            "tag": None,
            "lines": ["Changed, still watching: Main Street: curb extensions, August 2025."],
            "link": "crash-map.html?corner=0.00070,0.00070&open=1",
        },
        {"at": "nowhere", "kind": "standout", "title": "No place"},
    ],
    "risky": [
        {
            "at": [0.0002, 0.0006],
            "kind": "risky",
            "rank": 1,
            "e": 4.2,
            "head": "Rank 1 of the model's top 20",
            "title": "Pine Road / Main Street",
            "tag": None,
            "lines": [
                "Expected at an intersection like this: about 4.2 bike crashes per 10 years."
            ],
            "link": "crash-map.html?view=risk&corner=0.00020,0.00060",
        },
        {
            "at": [0.0006, 0.0002],
            "kind": "risky",
            "rank": None,
            "e": 0.8,
            "head": None,
            "title": "Ash Street / First Street",
            "tag": None,
            "lines": [
                "Expected at an intersection like this: about 0.8 bike crashes per 10 years."
            ],
            "link": "crash-map.html?view=risk&corner=0.00060,0.00020",
        },
    ],
    "crashes": [
        {
            "at": [0.0003, 0.0003],
            "kind": "crashes",
            "n": 2,
            "worst": "serious injury",
            "title": "Elm Street / Main Street",
            "lines": [
                "2 bike crashes, 2016–2021; 1 after dark",
                "complaint of pain: 1; serious injury: 1",
            ],
            "table": [[2, "car turning left"]],
            "more": [
                {
                    "lead": "More crashes than similar intersections, number 1:",
                    "text": "6 bike crashes.",
                }
            ],
            "link": "crash-map.html?corner=0.00030,0.00030&open=1",
        },
        {
            "at": [0.0001, 0.0001],
            "kind": "crashes",
            "n": 1,
            "worst": "complaint of pain",
            "title": "Main Street",
            "lines": ["Mar 2019, 3 pm"],
            "link": "crash-map.html?crash=ab12cd34",
        },
    ],
}

POPS = """
const fail = why => { throw new Error(why); };
const file = %s, want = %s, asked = [];
const reply = want === "other" ? {...file, format: 2} : file;
window.fetch = async u => { asked.push(String(u)); if (want === "missing") return {ok: false, json: async () => null}; return {ok: true, url: new URL("../moved/crash-map-popups.json", location.href).href, json: async () => reply}; };
const wait = () => new Promise(r => setTimeout(r, 50));
const sizes = () => [crashLayer, unusualLayer, crashesLayer].map(g => g.getLayers().filter(l => l.options.key).length).join();
modeSel.value = "bike"; modeSel.dispatchEvent(new Event("change"));
const own = sizes();
if (asked.length) fail("fetched before a crash layer was shown");
$("showunusual").checked = true; draw(); await wait(); await wait();
$("showcrash").checked = true; draw(); await wait();
const popText = (g, pick) => { map.closePopup(); const l = g.getLayers().find(pick); if (!l) fail("no mark"); l.openPopup(); return map._popup.getElement(); };
if (want === "none") { if (asked.length) fail("fetched with no address: " + asked); }
else if (asked.length !== 1 || asked[0] !== new URL("../crash-map-popups.json", location.href).href) fail("asked: " + asked);
if (want !== "drawn") {
  if (sizes() !== own) fail("own layers changed: " + own + " / " + sizes());
  if (document.querySelector(".cmf")) fail("a crash map link with no file");
  const p = popText(unusualLayer, () => true); if (!p.textContent.includes("A stand-out intersection")) fail("own pop-up: " + p.textContent);
} else {
  if (sizes() !== "2,3,2") fail("drawn from the file: " + sizes());
  const base = new URL("../moved/crash-map-popups.json", location.href);
  // The largest stand-out corner: its heading, name, tag, lines and link, in that order.
  let p = popText(unusualLayer, l => l.options.mark === "very");
  const t = p.textContent;
  for (const w of ["More crashes than similar intersections, 1 of 12", "Elm Street / Main Street", "On the boundary with Westfield", "Also rank 2 among the risky intersections.", "See this on the crash map"])
    if (!t.includes(w)) fail("stand-out pop-up lacks " + w + ": " + t);
  if (t.includes("A stand-out intersection")) fail("own words in the file's pop-up");
  if (!(t.indexOf("1 of 12") < t.indexOf("Elm Street") && t.indexOf("Westfield") < t.indexOf("6 bike crashes") && t.indexOf("Also rank") < t.indexOf("See this"))) fail("order: " + t);
  const a = p.querySelector(".cmf a");
  if (a.href !== new URL("crash-map.html?view=unusual&corner=0.00030,0.00030", base).href) fail("href: " + a.href);
  if (a.getAttribute("target")) fail("the link leaves the tab");
  if (a.getBoundingClientRect().height < 44) fail("link too small to tap: " + a.getBoundingClientRect().height);
  if (!decodeURIComponent(location.hash.split(",")[5]).startsWith("S:")) fail("the address does not hold the open mark: " + location.hash);
  // Words are text, and a link that is not a web address is left out.
  p = popText(unusualLayer, l => l.options.mark === "few");
  if (!p.querySelector("h3").textContent.startsWith("<img") || p.querySelector("img")) fail("title not escaped");
  if (p.querySelector(".cmf")) fail("a javascript: link was kept");
  if (!p.textContent.includes("too few to be sure")) fail("few: " + p.textContent);
  const [big, few] = ["very", "few"].map(k => unusualLayer.getLayers().find(l => l.options.mark === k));
  if (few.options.fillColor !== "#bcb4dd" || big.options.fillColor !== "#54278f") fail("a corner too few to be sure looks like the rest");
  const ch = unusualLayer.getLayers().find(l => l.options.mark === "changed");
  if (!ch.options.dashArray) fail("changed corner not dashed");
  p = popText(unusualLayer, l => l === ch);
  if (!p.textContent.includes("Changed corner, still watching") || !p.textContent.includes("curb extensions, August 2025")) fail("changed: " + p.textContent);
  // Risky intersections: the ranked one outlined and larger.
  const [r1, r2] = crashLayer.getLayers();
  if (r1.options.mark !== "ranked" || r2.options.mark || r1.options.base <= r2.options.base) fail("risky marks");
  p = popText(crashLayer, l => l === r1);
  if (!p.textContent.includes("Rank 1 of the model's top 20")) fail("risky: " + p.textContent);
  if (p.querySelector(".cmf a").href !== new URL("crash-map.html?view=risk&corner=0.00020,0.00060", base).href) fail("risky link");
  // An intersection's crashes: its lines, its table with counts on the right, then its bold lead.
  const quiet = lg.getContainer().textContent;
  $("showcrashes").checked = true; draw();
  // Over crashes: the listed risky intersection alone, in a square frame, and double rings.
  if (sizes() !== "1,3,2" || crashLayer.getLayers()[1].options.color !== "#1f4f96" || !(crashLayer.getLayers()[0] instanceof Square)) fail("over crashes: " + sizes());
  if (unusualLayer.getLayers().find(l => l.options.mark === "very").options.weight !== 8) fail("no double ring");
  p = popText(crashesLayer, l => l.options.radius > crashesLayer.getLayers()[0].options.radius - 1 && l.getLatLng().lat === 0.0003);
  const cells = [...p.querySelectorAll("td")].map(c => c.textContent).join("|");
  if (cells !== "car turning left|2" || !p.querySelector("td.n")) fail("table: " + cells);
  if (p.querySelector("b").textContent !== "More crashes than similar intersections, number 1:") fail("lead");
  const worst = crashesLayer.getLayers().find(l => l.getLatLng().lat === 0.0003), minor = crashesLayer.getLayers().find(l => l.getLatLng().lat === 0.0001);
  if (worst.options.fillColor !== SEV[1][1] || minor.options.fillColor !== SEV[3][1]) fail("severity colors");
  // The key's years, figures and severities are the file's.
  const key = quiet + lg.getContainer().textContent;
  for (const w of ["estimate for each intersection, in bike crashes per 10 years", "2015–2024", "Light purple", "Dashed gray", "Outlined", "serious injury", "complaint of pain"])
    if (!key.includes(w)) fail("key lacks " + w + ": " + key);
  // A link to a mark of the file, followed before the file has come, opens it once it does.
  const k = few.options.key; map.closePopup(); POPS.biking = {state: "idle", url: POPS.biking.url};
  showLinked({at: null, run: "", place: k, layers: ["unusual"], bg: ""});
  if (POPS_WANT?.key !== k) fail("the link's mark is not kept: " + POPS_WANT);
  await wait();
  if (!map._popup || map._popup._source.options.key !== k || !map.hasLayer(map._popup)) fail("the linked mark did not open");
}
// Never bike crashes in Walking: nothing drawn, and a line that says so.  Back in Biking the boxes are as they were.
const there = sizes(); modeSel.value = "walk"; modeSel.dispatchEvent(new Event("change"));
if (sizes() !== "0,0,0" || map._popup?.isOpen()) fail("bike crashes in Walking: " + sizes());
if (!$("crashnote").textContent.includes("no pedestrian crash records")) fail("nothing said: " + $("crashnote").textContent);
if (!$("showunusual").checked) fail("a box lost its tick");
modeSel.value = "bike"; modeSel.dispatchEvent(new Event("change"));
if (sizes() !== there || $("crashnote").textContent) fail("not back in Biking: " + sizes());
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("want", ["drawn", "other", "missing", "none"])
def test_a_host_may_give_its_crash_maps_popups(pages: list[Path], want: str) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    text = school.read_text()
    own = (
        '"crash":[[0.0002,0.0002,1,1.6,2,"Made-up Ave"]],"crashYears":[2014,2026]',
        '"unusual":[[0.0002,0.0002,5,0.2,3.1,"Made-up Ave"]]',
        '"crashes":[[0.0002,0.0002,[[2019,"complaint of pain","adult"]]]]',
    )
    for old, new in zip(
        ('"crash":[],"crashYears":null', '"unusual":[]', '"crashes":[]'), own, strict=True
    ):
        assert old in text
        text = text.replace(old, new, 1)
    link = ',"popups":"../crash-map-popups.json"' if want != "none" else ""
    block = f'{{"crash_map":{{"area":"/city/crashes/","label":"Example crash map"{link}}}}}'
    slot = (
        f'<div id="site-bar"><script type="application/json" id="host-links">{block}</script></div>'
    )
    hosted = school.with_name("_pops_host.html")
    hosted.write_text(text.replace('<div id="site-bar"></div>', slot, 1))
    exercise = POPS % (json.dumps(POPS_FILE), json.dumps(want))
    assert _result(hosted, exercise, RUN_WAITING) == ['data-ok="ok"'], want


PHONE_LINK = """
const top = $("crashlinktop"), low = $("crashlink"), lists = $("lists");
const seen = e => e && getComputedStyle(e).display !== "none";
if (%s) {
  if (!seen(top) || seen(low)) fail("a phone shows the link by the summary only");
  if (!(top.compareDocumentPosition(lists) & Node.DOCUMENT_POSITION_FOLLOWING)) fail("the link is not before the lists");
  if (top.querySelector("a").getAttribute("href") !== "/city/crashes/") fail("href");
  if (!top.textContent.includes("No crash on record does not make a place safe") || !top.textContent.includes("modeled potential trips")) fail("note: " + top.textContent);
} else if (seen(top) || !seen(low)) fail("a wide screen keeps the link below the lists");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(("size", "phone"), [((390, 800), True), ((1280, 800), False)])
def test_a_phone_shows_the_crash_map_link_by_the_summary(
    pages: list[Path], size: tuple[int, int], phone: bool
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    block = '{"crash_map":{"area":"/city/crashes/","label":"Example crash map"}}'
    slot = (
        f'<div id="site-bar"><script type="application/json" id="host-links">{block}</script></div>'
    )
    hosted = school.with_name("_phone_link.html")
    hosted.write_text(school.read_text().replace('<div id="site-bar"></div>', slot, 1))
    exercise = "const fail = why => { throw new Error(why); };" + PHONE_LINK % json.dumps(phone)
    assert _result(hosted, exercise, size=size) == ['data-ok="ok"']


# One switch, the same as on the site's crash map: biking first, whatever the study's order.
SWITCH = r"""
const fail = why => { throw new Error(why); };
const sw = $("modesw"), all = [...sw.children], rgb = h => { const e = document.createElement("i"); e.style.color = h; return e.style.color; };
const want = {bike: ["Biking", "#0b6560"], walk: ["Walking", "#7d4304"], car: ["Driving", "#2f4b7c"]};
if (all.map(b => b.textContent).join() !== "Biking,Walking,Driving".split(",").slice(0, all.length).join() || all.length < 2) fail("order: " + all.map(b => b.textContent));
if ([...$("mode").options].map(o => o.value).join() !== ["walk", "bike", "car"].slice(0, all.length).join()) fail("the study's own order changed");
if (!sw.getAttribute("aria-label") || sw.getAttribute("role") !== "group") fail("the switch has no name");
for (const b of all) {
  b.focus(); b.click();
  const m = b.dataset.mode, [name, color] = want[m];
  if (run().mode !== m || all.filter(x => x.getAttribute("aria-pressed") === "true").join() !== [b].join() || b.getAttribute("aria-pressed") !== "true") fail("not chosen: " + m);
  if (document.activeElement !== b) fail("the focus was lost: " + m);
  if (getComputedStyle(b).backgroundColor !== rgb(color) || getComputedStyle(sw).borderTopColor !== rgb(color) || modeColour(m) !== color) fail("color: " + m);
  if (!b.querySelector("svg[aria-hidden=true]")) fail("no picture: " + m);
  if (!document.querySelector("h1").textContent.startsWith(name + " routes: ") || !document.querySelector("h1 svg")) fail("title: " + document.querySelector("h1").textContent);
  if (!location.hash.startsWith("#" + name.toLowerCase() + ",")) fail("address: " + location.hash);
  if (!document.querySelector("#panel h2.pt").textContent.startsWith(name + " to ")) fail("panel: " + document.querySelector("#panel h2.pt").textContent);
}
if (/cycl/i.test(document.querySelector("header").textContent + $("modewrap").title)) fail("cycling in the header");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_one_switch_picks_biking_or_walking(pages: list[Path]) -> None:
    for page in pages:
        assert _result(page, SWITCH) == ['data-ok="ok"'], page.parent.name


# What each address opens: a mode in a word, alone or before a position; an older link, with
# no word; and, where a word and a named run differ, the run.  The study opens on bike at 5.
ADDRESSES = [
    ("walking", "walk-broach-2016@5", None),
    ("biking", "bike-broach-2011@5", None),
    ("walking,39.75700,-104.99000,16", "walk-broach-2016@5", 16),
    ("39.75700,-104.99000,16", "bike-broach-2011@5", 16),
    ("39.75700,-104.99000,16,walk-broach-2016", "walk-broach-2016", 16),
    ("biking,39.75700,-104.99000,16,walk-broach-2016,,trips", "walk-broach-2016", 16),
    ("flying", "bike-broach-2011@5", None),
]
OPENED = """
const fail = why => { throw new Error(why); };
const check = when => { if (run().id !== %(run)s) fail(when + " run: " + run().id);
  const zoom = %(zoom)s, c = map.getCenter(); if (zoom && (map.getZoom() !== zoom || Math.abs(c.lat - 39.757) > 1e-4 || Math.abs(c.lng + 104.99) > 1e-4)) fail(when + " view: " + [c.lat, c.lng, map.getZoom()]); };
check("opened");
// The address it writes opens the same view again.
const link = location.hash; if (!/^#(biking|walking),-?[0-9.]+,-?[0-9.]+,/.test(link)) fail("address: " + link);
$("mode").value = run().mode === "walk" ? "bike" : "walk"; $("mode").dispatchEvent(new Event("change"));
history.replaceState(null, "", link); dispatchEvent(new HashChangeEvent("hashchange"));
// A map settles on whole pixels, so its center may move by a hair.
const rest = h => h.split(",").filter((x, i) => i !== 1 && i !== 2).join();
check("reopened"); if (rest(location.hash) !== rest(link)) fail("changed: " + location.hash + " from " + link);
// A word alone, pasted over the view, changes the mode and leaves the place; the mode on show keeps its limit.
$("limit").value = ""; $("limit").dispatchEvent(new Event("change")); const kept = run().id, zoom = map.getZoom();
history.replaceState(null, "", "#" + WORD[run().mode]); dispatchEvent(new HashChangeEvent("hashchange"));
if (run().id !== kept) fail("the same mode's limit was lost: " + run().id);
const other = run().mode === "walk" ? "bike" : "walk";
history.replaceState(null, "", "#" + WORD[other]); dispatchEvent(new HashChangeEvent("hashchange"));
if (run().mode !== other || map.getZoom() !== zoom) fail("a pasted word: " + run().id + " at " + map.getZoom());
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize(("fragment", "run", "zoom"), ADDRESSES)
def test_an_address_may_start_with_the_mode(
    pages: list[Path], fragment: str, run: str, zoom: int | None
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    exercise = OPENED % {"run": json.dumps(run), "zoom": json.dumps(zoom)}
    assert _linked(school, fragment, exercise) == ['data-ok="ok"']


# A host whose crash map knows the modes writes {mode} in its addresses; any other's are as written.
PASSED = """
const fail = why => { throw new Error(why); };
const passes = %s;
for (const b of [...$("modesw").children]) {
  b.click(); const word = passes ? (b.dataset.mode === "walk" ? "walking" : "biking") : "";
  const area = document.querySelector("#panel a[data-crash=area]").getAttribute("href");
  if (area !== "/city/crashes/" + (word && "#" + word)) fail(b.dataset.mode + " area: " + area);
  if (b.dataset.mode === "car") continue; // no danger places when driving
  $("limit").value = ""; $("limit").dispatchEvent(new Event("change")); $("showexposure").checked = EVERY_PLACE = true; draw();
  const p = PLACE[run().exposure[0].tag];
  p.layer.openPopup(p.at || p.box.getCenter());
  const place = map._popup.getElement().querySelector("a[data-crash=place]").getAttribute("href"); // the last one may still be fading
  if (!new RegExp("^/city/crashes/#" + (word && word + ",") + "-?[0-9.]+,-?[0-9.]+,[0-9]+$").test(place)) fail(b.dataset.mode + " place: " + place);
  map.closePopup();
}
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("passes", [True, False])
def test_links_to_a_crash_map_pass_the_mode_on_where_the_host_asks(
    pages: list[Path], passes: bool
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    area = "/city/crashes/" + ("#{mode}" if passes else "")
    place = "/city/crashes/#" + ("{mode}," if passes else "") + "{lat},{lng},{zoom}"
    block = json.dumps({"crash_map": {"area": area, "place": place}})
    slot = (
        f'<div id="site-bar"><script type="application/json" id="host-links">{block}</script></div>'
    )
    hosted = school.with_name("_mode_host.html")
    hosted.write_text(school.read_text().replace('<div id="site-bar"></div>', slot, 1))
    assert _result(hosted, PASSED % json.dumps(passes)) == ['data-ok="ok"']


# The panel: the priority places straight after the tiles, a few of them until the reader asks for
# them all.  The choice lasts through a change of mode, longest trip or layers, and folds back.
FEW_THEN_ALL = """
const fail = why => { throw new Error(why); };
const pick = (id, v) => { $(id).value = v; $(id).dispatchEvent(new Event("change")); };
pick("mode", "walk"); pick("limit", "");
const rows = () => [...document.querySelectorAll("#lists tr[data-go]")];
const order = ["h2.pt", ".tiles", ".not", "#lists", ".lead", "#barriers", "#modeldetails", "#how", "#sources"].map(s => document.querySelector("#panel " + s));
if (order.some(e => !e)) fail("missing: " + order.map(e => e && e.className));
for (let i = 1; i < order.length; i++) if (!(order[i - 1].compareDocumentPosition(order[i]) & Node.DOCUMENT_POSITION_FOLLOWING)) fail("order at " + i);
if (document.querySelector("#panel .not").textContent !== "These are modeled trips, not counts.") fail("the short line");
if (!$("showexposure").checked || rows().length > 6 || !rows().length || rows().some(r => !r.closest(".top"))) fail("opens with " + rows().length + " rows");
if (NARROW) sheet(true);  // lowered, the lists are out of reach
$("alllist").click();
if (rows().length !== run().exposure.length || document.activeElement !== $("lplaces")) fail("the full list: " + rows().length);
if (!rows().some(r => r.querySelector(".note"))) fail("no reasons");
if ([...document.querySelectorAll("#panel h2,#panel h3")].map(h => h.tagName).join() !== "H2,H2" + ",H3".repeat(new Set(run().exposure.map(x => x.kind)).size) + ($("modeldetails").querySelector("h2") ? ",H2" : "")) fail("headings");
pick("mode", "bike"); if (!$("fewlist")) fail("lost on a change of mode");
pick("limit", "5"); if (!$("fewlist")) fail("lost on a change of longest trip");
$("showexposure").checked = false; $("showexposure").dispatchEvent(new Event("change"));
if (!$("fewlist") || rows().length !== run().exposure.length) fail("lost with the layer off");
rows()[0].click();
if (!$("showexposure").checked || !document.querySelector(".leaflet-popup")) fail("a row did not turn the layer on");
$("showexposure").checked = false; draw(); $("fewlist").click();
if (!$("alllist") || rows().length > 6 || $("showexposure").checked) fail("did not fold back");
"""


# No priority place: said at the top, with the next longer trip that has one, or that none has.
# A route model whose lists were never made is not said to have none.
NONE_HERE = """
const fail = why => { throw new Error(why); };
const pick = (id, v) => { $(id).value = v; $(id).dispatchEvent(new Event("change")); };
pick("mode", "walk"); pick("limit", "5");
const short = run(), full = D.runs.find(r => r.mode === "walk" && r.preset === short.preset && limitKey(r) === "");
if (!full.exposure.length) fail("the demo needs places at the full limit");
const n = full.fix_first.street + full.fix_first.crossing; if (!n) fail("the demo needs a priority place");
const watch = full.exposure.map(x => ({...x, tier: "watch"}));
const none = {street: 0, crossing: 0};
short.exposure = watch; short.fix_first = none; short.judged = true; draw();
if ($("lplaces").textContent !== "No priority places within 5 minutes") fail("heading: " + $("lplaces").textContent);
if ($("tolists").textContent !== $("lplaces").textContent) fail("a phone's row: " + $("tolists").textContent);
if ($("alllist").textContent !== "All the places to watch") fail("no way to the places to watch");
if ($("longer").textContent !== `Show 20 minutes: ${n} priority place${n === 1 ? "" : "s"}`) fail("button: " + $("longer").textContent);
$("longer").click();
if ($("limit").value !== "" || run() !== full || $("longer") || !document.querySelector("#lists .top") || document.activeElement !== $("lplaces")) fail("the button did not show the longer trips");
// The button says what the full list adds: with every priority place named already, not a count of them.
const link = (n, m) => { const r = run(), one = full.exposure[0];
  r.exposure = [...Array(n + m)].map((_, i) => ({...one, tag: "S" + (i + 1), rank: i + 1, kind: "street", tier: i < n ? "priority" : "watch"}));
  r.fix_first = {street: n, crossing: 0}; draw(); return $("alllist").textContent; };
const lists = [run().exposure, run().fix_first];
for (const [n, m, want] of [[1, 2, "Reasons, and places to watch"], [3, 0, "The reasons"], [6, 0, "Show all 6 on the map and in the list"], [0, 2, "All the places to watch"]])
  if (link(n, m) !== want) fail(`${n} and ${m}: ` + $("alllist").textContent);
[run().exposure, run().fix_first] = lists; draw();
const kept = [full.exposure, full.fix_first];
full.exposure = watch; full.fix_first = none; pick("limit", "5");
if ($("longer") || !$("lists").textContent.includes("A longer trip length has none either.") || !$("lists").textContent.includes("places to watch")) fail("none at any length: " + $("lists").textContent);
short.exposure = []; draw();
if (!$("lists").textContent.includes("No priority places within 5 minutes") || $("alllist")) fail("judged and empty: " + $("lists").textContent);
// Never worked out for this view: no claim that there are none.
short.judged = false; draw();
if (/No priority/.test($("panel").textContent)) fail("claims none for lists never made");
[full.exposure, full.fix_first] = kept;
"""


# One line each, seen without hovering: why driving is there, and what the two comparisons show.
PLAIN_LINES = """
const fail = why => { throw new Error(why); };
const pick = (id, v) => { $(id).value = v; $(id).dispatchEvent(new Event("change")); };
if (document.querySelector("#panel .drive")) fail("the driving line on " + run().mode);
$("morebtn").click();
for (const k of ["agree", "overlap"]) for (const m of ["walk", "bike", "car"]) {
  pick("mode", m); const sub = $(k + "sub"), on = $(k + "wrap").style.display !== "none";
  if ($("show" + k).getAttribute("aria-describedby") !== sub.id || !sub.textContent.startsWith("Shows ")) fail(k + " is not tied to its line");
  if ((sub.getClientRects().length > 0) !== on) fail(k + "'s line without its checkbox, or the other way, on " + m); }
if ($("overlapwrap").style.display === "none") fail("the demo should compare car trips");
const line = document.querySelector("#panel .drive");
if (!line || !line.getClientRects().length || !/Modeled car trips to this destination.*Not all traffic/.test(line.textContent)) fail("driving: " + (line && line.textContent));
if (/No priority/.test($("panel").textContent)) fail("driving is said to have no priority places");
if (NARROW && line.getBoundingClientRect().bottom > innerHeight) fail("the driving line is below the lowered sheet");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 844)])
def test_the_panel_opens_with_a_few_priority_places_and_keeps_the_readers_choice(
    pages: list[Path], size: tuple[int, int]
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, FEW_THEN_ALL, size=size) == ['data-ok="ok"']


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_a_view_with_no_priority_places_says_so_and_offers_longer_trips(pages: list[Path]) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, NONE_HERE) == ['data-ok="ok"']


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 844)])
def test_driving_and_the_comparisons_say_what_they_show(
    compared: list[Path], size: tuple[int, int]
) -> None:
    school = next(p for p in compared if p.parent.name == "school")
    assert _result(school, PLAIN_LINES, size=size) == ['data-ok="ok"']


# Filters (More options on a wide screen) fits above the bottom of the window and scrolls.
FILTERS = """
modeSel.value = "walk"; modeSel.dispatchEvent(new Event("change")); $("morebtn").click();
const more = $("more"), last = [...more.querySelectorAll("button, a, label, .sub")].filter(e => e.offsetParent).pop();
for (const id of ["agreesub", "overlapsub"]) if (!$(id).offsetParent) throw new Error("hidden: " + id);
if (NARROW && !more.contains($("print"))) throw new Error("Print is not under Filters");
const box = more.getBoundingClientRect();
if (box.bottom > innerHeight) throw new Error("the box runs past the screen: " + box.bottom + " of " + innerHeight);
const style = getComputedStyle(more);
if (more.scrollHeight > more.clientHeight + 1 && style.overflowY !== "auto") throw new Error("it cannot be scrolled");
more.scrollTop = more.scrollHeight;
const r = last.getBoundingClientRect();
if (r.top < box.top || r.bottom > box.bottom) throw new Error("cut off: " + last.id + " " + [r.top, r.bottom, box.top, box.bottom]);
const hit = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
if (!last.contains(hit)) throw new Error("covered: " + last.id + " by " + (hit && (hit.id || hit.className || hit.tagName)));
if (NARROW && $("print").getBoundingClientRect().height < 44) throw new Error("Print shrank");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(568, 320), (640, 360), (320, 568), (1280, 300)])
def test_everything_under_filters_can_be_reached_on_a_short_screen(
    compared: list[Path], size: tuple[int, int]
) -> None:
    page = next(p for p in compared if p.parent.name == "school")
    inner, outer = page.with_name("_filters.html"), page.with_name("_filters_frame.html")
    inner.write_text(page.read_text().replace("</body>", TELL % FILTERS, 1))
    outer.write_text(FRAME % (inner.name, *size))
    try:
        assert _dump(outer) == ['data-ok="ok"']
    finally:
        inner.unlink()


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_layer_has_one_name_everywhere(pages: list[Path]) -> None:
    exercise = """
const fail = why => { throw new Error(why); };
$("limit").value = ""; $("limit").dispatchEvent(new Event("change")); $("helpbtn").click();
if (nameOf($("exposurewrap")) !== "Priority places") fail("checkbox: " + nameOf($("exposurewrap")));
if (![...document.querySelectorAll(".legend .kb b")].some(b => b.textContent === "Priority places")) fail("key");
if ($("lplaces").textContent !== "Priority places") fail("panel");
toPrint();
if (!document.querySelector("#ptop h3") || $("ptop").querySelector("h3").textContent !== "Priority places") fail("print");
if (!$("pfilters").textContent.includes("priority places")) fail("print's layers: " + $("pfilters").textContent);
fromPrint();
const said = [document.body.innerText, ...[...document.querySelectorAll("[title]")].map(e => e.title)].join(" ");
if (/where routes meet traffic danger|top priorit/i.test(said)) fail("an old name");
"""
    for page in pages:
        assert _result(page, exercise) == ['data-ok="ok"'], page.parent.name


def test_only_the_main_route_models_lists_are_marked_as_made(compared: list[Path]) -> None:
    school = next(p for p in compared if p.parent.name == "school")
    data = school.read_text().split("const D=", 1)[1]
    runs = json.JSONDecoder().raw_decode(data)[0]["runs"]
    made = {(r["mode"], r["main"]) for r in runs if r["judged"]}
    assert made == {("walk", True), ("bike", True)}
    assert all(r["judged"] for r in runs if r["exposure"])


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_first_places_are_the_first_of_each_kind_in_site_json(pages: list[Path]) -> None:
    out = pages[0].parent.parent
    joint = next(p for p in pages if p.parent.name == "all-destinations")
    listed = site_export.priority(out, map_module.read_summary(out), scoring.score(out))
    of = {m: [p["tag"] for p in listed if p["mode"] == m] for m in ("walk", "bike")}
    # The first three streets and the first three crossings: site.json has each kind in its rank's order.
    want = {m: [t for k in "SC" for t in [x for x in of[m] if x[0] == k][:3]] for m in of}
    assert all(want.values())
    exercise = (
        "const want = "
        + json.dumps(want)
        + """;
const fail = why => { throw new Error(why); };
const tags = () => [...document.querySelectorAll("#lists .top tr[data-go]")].map(r => r.dataset.go).join();
for (const m of ["walk", "bike"]) { showRun(D.runs.find(r => r.mode === m && r.main && limitKey(r) === "").id); draw();
  if (tags() !== want[m].join()) fail(m + ": " + tags() + " for " + want[m]);
  const shown = document.createElement("div"); shown.innerHTML = printTop(run());
  if ([...shown.querySelectorAll(".tm")].map(t => t.textContent).join() !== want[m].join()) fail("print, " + m); }
"""
    )
    assert _result(joint, exercise) == ['data-ok="ok"']


# Barriers are one list, the biggest total saving first; a place listed for two kinds of change is one
# row, matched on its section or junction, and its figures are never added up.
ONE_LIST = """
const fail = why => { throw new Error(why); };
const r = run(), at = [39.756, -104.99];
const make = (id, key, treatment, rank, minutes, helped_text, more) => ({id, key, treatment, rank, minutes, helped_text, helped: +helped_text, counted: 400,
  counted_text: "400", share: 5, label: "Elm Street and Oak Avenue", miles: null, per_mile: null, part: "", from: "", helps: [], today_text: null, lines: [], points: [at], ...more});
r.flow_words = "weighted trips by residents";
r.screen = [make("J1", "crosswalk", "marked crosswalk", 1, 10, "20"), make("J1", "signal", "signal or crossing beacon", 1, 40, "30"),
  make("J2", "signal", "signal or crossing beacon", 2, 5, "1", {helps: ["A", "B", "C", "D"]}),
  make("W1", "sidewalk", "sidewalk", 1, 80, "60", {label: "Main Street", miles: 1.3, per_mile: 61, helps: ["A", "B"]})];
$("showscreen").checked = true; draw();
const rows = [...document.querySelectorAll('#panel tr[data-go^="b:"]')], say = i => rows[i].children[1].textContent;
if (rows.length !== 3 || document.querySelectorAll("#barriers table").length !== 1) fail(rows.length + " rows");
if (rows.map(x => x.dataset.go).join() !== "b:sidewalk:1,b:signal:1,b:signal:2") fail("order: " + rows.map(x => x.dataset.go));
if (!say(0).includes("Add a sidewalk, 1.30 miles.") || !say(0).includes("Helps about 60 modeled trips to A and B")) fail(say(0));
if (!say(1).includes("Add a signal or crossing beacon, or a marked crosswalk.") || !say(1).includes("Helps about 30 modeled trips")) fail(say(1));
if (!say(2).includes("Helps about 1 modeled trip to A, B and 2 more")) fail(say(2));
const bars = rows.map(x => x.querySelector('.bar[role="img"]'));
if (bars.map(b => b.firstChild.style.width).join() !== "100%,50%,6.3%" && bars.map(b => parseFloat(b.firstChild.style.width)).join() !== "100,50,6.3") fail("bars");
if (!bars[1].getAttribute("aria-label").includes("50% of the largest")) fail("the bar's words");
if (/saved per mile|sections\\)|50 weighted/.test($("barriers").textContent)) fail("figures left in the row");
if ([...document.querySelectorAll(".rk span")].map(x => x.textContent).sort().join() !== "1,2,3") fail("the marks' numbers");
// Links made when each kind had its own list: either tag opens the one place.
for (const tag of ["b:crosswalk:1", "b:signal:1"]) { showLinked({layers: ["barriers"], place: tag});
  const pop = document.querySelector(".leaflet-popup .pop").textContent;
  if (!pop.startsWith("2. Elm Street") || !pop.includes("saves 40 ") || !pop.includes("saves 10 ") || !pop.includes("do not add up")) fail(tag + ": " + pop); }
if (!document.querySelector(".legend .kb").textContent.includes("Two-color number: either change")) fail("the key");
// The key, on the screen and in print, shows a number of each mark's style, from the list.
const styles = box => [...document.querySelectorAll(box + " .rn")].map(x => x.textContent + ":" + (x.style.background.includes("gradient") ? "two" : "one")).join();
if (styles(".legend .kb") !== "3:one,1:one,2:two") fail("the key's numbers: " + styles(".legend .kb"));
toPrint(); if (styles("#pkey") !== "3:one,1:one,2:two") fail("the print key's numbers: " + styles("#pkey")); fromPrint();
// Savings that print the same still sort by the whole figure, across kinds and within a place.
const listed = r.screen;
r.screen = [make("J7", "crosswalk", "marked crosswalk", 1, 10.012, "9"), make("J8", "crosswalk", "marked crosswalk", 2, 10.01, "20"),
  make("J8", "signal", "signal or crossing beacon", 1, 10.04, "30"), make("J9", "signal", "signal or crossing beacon", 2, 10.03, "8")];
draw();
const near = [...document.querySelectorAll('#panel tr[data-go^="b:"]')];
if (near.map(x => x.dataset.go).join() !== "b:signal:1,b:signal:2,b:crosswalk:1") fail("near ties: " + near.map(x => x.dataset.go));
if (!near[0].textContent.includes("Helps about 30 ")) fail("the smaller change's trips: " + near[0].textContent);
r.screen = listed; draw();
r.flow_words = "residents"; draw();
if (!document.querySelector("#barriers tr[data-go]").textContent.includes("Helps about 60 residents")) fail("the study's own unit");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 844)])
def test_barriers_are_one_list_with_each_place_once(
    pages: list[Path], size: tuple[int, int]
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, ONE_LIST, size=size) == ['data-ok="ok"']


# The map opens on the short list's places alone: the first three streets and the first three crossings.
# Made-up places, streets and crossings by turns; ``places(run, 0, 4, 2)`` has that many priority
# streets and crossings, then places to watch.
MADE_PLACES = """
const fail = why => { throw new Error(why); };
const pick = (id, v) => { $(id).value = v; $(id).dispatchEvent(new Event("change")); };
const model = D.runs.find(r => r.exposure.length).exposure[0], [la, lo] = D.runs.find(r => r.exposure.length).exposure.flatMap(e => [...e.lines.flat(), ...e.spots])[0];
const places = (r, streets, crossings, watch) => { r.judged = true; const n = {street: 0, crossing: 0}, left = {street: streets, crossing: crossings};
  const add = (kind, tier) => { const i = n.street + n.crossing, street = kind === "street", a = la + (i % 4) * .002, b = lo + Math.floor(i / 4) * .003, rank = ++n[kind];
    return {...model, kind, tag: (street ? "S" : "C") + rank, rank, tier, count: 50 - i, label: "Place " + (i + 1),
      lines: street ? [[[a, b], [a, b + .001]]] : [], spots: street ? [] : [[a, b]]}; };
  r.exposure = []; while (left.street + left.crossing) for (const k of ["street", "crossing"]) if (left[k]) { left[k]--; r.exposure.push(add(k, "priority")); }
  for (let i = 0; i < watch; i++) r.exposure.push(add(i % 2 ? "crossing" : "street", "watch"));
  r.fix_first = {street: streets, crossing: crossings}; };
for (const r of D.runs) if (r.mode !== "car") r.mode === "walk" ? places(r, 6, 6, 4) : places(r, 5, 4, 4);
const SIX = "S1,S2,S3,C1,C2,C3", sorted = a => [...a].sort().join(), full = () => sorted(run().exposure.map(e => e.tag));
const drawn = () => sorted(new Set(exposureLayer.getLayers().map(l => l.options.key))), tagged = () => sorted(new Set(badgeLayer.getLayers().map(l => l.options.key)));
const top6 = sorted(SIX.split(",")), listed = () => [...document.querySelectorAll("#lists tr[data-go]")].map(r => r.dataset.go).join();
const headline = () => document.querySelector("#panel .tiles").textContent, key = () => document.querySelector(".legend .kb").textContent;
showLinked({layers: null, place: "", drawn: ""}); pick("mode", "walk"); pick("limit", "");
if (NARROW) sheet(true);
"""

OPENS_SHORT = """
if (listed() !== SIX || drawn() !== top6) fail("listed " + listed() + ", drawn " + drawn());
for (const z of [11, 13, 14, 16]) { map.setView([la, lo], z, {animate: false}); if (tagged() !== top6) fail("labels at zoom " + z + ": " + tagged()); }
for (const l of exposureLayer.getLayers()) if (l.options.pane === "exposure") { const e = run().exposure.find(x => x.tag === l.options.key);
  if (l.options.opacity !== 1 && !l.getRadius) fail(e.tag + " is faint"); if (l.getRadius && l.options.fillColor !== TIER_COL.priority) fail(e.tag + " is not filled"); }
if (flowLayer.getLayers().some(l => l.options.opacity !== .5)) fail("the trips changed strength");
"""

ONE_CHOICE = """
const said = () => $("placessaid").textContent, both = on => { if (drawn() !== (on ? full() : top6) || (on ? sorted(listed().split(",")) !== full() : listed() !== SIX)) fail("not one choice: " + listed() + " / " + drawn()); };
if ($("alllist").textContent !== "Show all 12 on the map and in the list") fail($("alllist").textContent);
const b = $("placesall"); if (b.previousElementSibling !== $("exposurewrap") || b.tagName !== "BUTTON" || b.hidden || b.textContent !== "Show all 12") fail("in Layers: " + b.textContent);
if ($("placessaid").getAttribute("role") !== "status" || $("placessaid").closest("[hidden],[inert]")) fail("not announced");
$("alllist").click(); both(true);
if (!/all 12 priority places and 4 places to watch/.test(said()) || document.activeElement !== $("lplaces")) fail("said: " + said());
if ($("fewlist").textContent !== "Show only the top places" || b.textContent !== "Show only the top places") fail("the way back: " + b.textContent);
pick("mode", "bike"); both(true); pick("limit", "5"); both(true); pick("limit", ""); pick("mode", "walk");
$("showcells").click(); both(true); $("showexposure").click(); $("showexposure").click(); both(true);
$("fewlist").click(); both(false); if (!/top 3 streets and top 3 crossings of 12 priority places/.test(said())) fail("said: " + said());
pick("mode", "bike"); both(false); if (b.textContent !== "Show all 9") fail(b.textContent); pick("mode", "walk");
// From Layers, with the phone's sheet down: the button is in reach, keeps the focus and turns its layer on.
sheet(false); showLayersBox(true); $("showexposure").click(); b.focus();
if (document.activeElement !== b || b.getBoundingClientRect().height < 24) fail("the button is out of reach");
b.click(); both(true); if (!$("showexposure").checked || document.activeElement !== b) fail("the layer, or the focus");
b.click(); both(false);
// With the layer off, going back changes the list alone, and says so.
for (const back of ["fewlist", "placesall"]) { showEvery(true); $("showexposure").click(); $(back).click();
  if (drawn() || listed() !== SIX || said() !== "The list shows top 3 streets and top 3 crossings of 12 priority places.") fail(back + " with the layer off: " + said());
  $("showexposure").click(); }
places(run(), 1, 2, 0); draw(); if (!b.hidden) fail("a button that would change nothing");
places(run(), 1, 2, 2); draw(); if (b.hidden || b.textContent !== "Show the places to watch") fail(b.textContent);
"""

# A kind with fewer than three shows those, without a heading where it has none, and the other kind does
# not take its room.
FEWER = """
const heads = () => [...document.querySelectorAll("#lists h3")].map(h => h.textContent).join();
for (const [st, cr, want, line, titles] of [[6, 5, "S1,S2,S3,C1,C2,C3", "Top 3 streets and top 3 crossings of 11 priority places", "Along streets,Crossings"],
  [0, 6, "C1,C2,C3", "Top 3 crossings of 6 priority places", "Crossings"], [1, 9, "S1,C1,C2,C3", "1 street and top 3 crossings of 10 priority places", "Along streets,Crossings"],
  [7, 2, "S1,S2,S3,C1,C2", "Top 3 streets and 2 crossings of 9 priority places", "Along streets,Crossings"], [2, 0, "S1,S2", "2 priority places", "Along streets"]]) {
  places(run(), st, cr, 3); draw();
  if (listed() !== want || drawn() !== sorted(want.split(",")) || tagged() !== drawn()) fail(st + " and " + cr + ": " + listed() + " / " + drawn());
  if (headline() !== line || heads() !== titles) fail(headline() + " / " + heads());
  if (!st && /S: along/.test(key())) fail("the key names streets that are not there");
  toPrint(); const got = [...$("ptop").querySelectorAll(".tm")].map(t => t.textContent).join(); fromPrint(); if (got !== want) fail("print: " + got); }
"""

ONE_LINE = """
if (headline() !== "Top 3 streets and top 3 crossings of 12 priority places") fail(headline());
sheet(false); if (document.querySelector("#panel .tiles").inert || !document.querySelector("#panel .tiles").getClientRects().length) fail("not in the lowered sheet");
$("placesall").click(); if (headline() !== "12 priority places: 6 streets, 6 crossings") fail(headline());
places(run(), 1, 0, 2); draw(); if (headline() !== "1 priority place") fail(headline());
$("placesall").click(); if (headline() !== "1 priority place") fail(headline());
places(run(), 3, 3, 2); draw(); if (headline() !== "6 priority places") fail(headline());
"""

KEY_DRAWN = """
if (/Watch|hollow|zoom in/.test(key()) || !/Priority/.test(key()) || !/S: along/.test(key()) || !/C: a crossing\\./.test(key())) fail("short: " + key());
$("placesall").click(); if (!/Watch/.test(key()) || !/hollow for watch/.test(key()) || !/zoom in/.test(key())) fail("full: " + key());
$("placesall").click(); places(run(), 1, 0, 0); draw(); if (/C: a crossing/.test(key())) fail("a crossing that is not there: " + key());
"""

NONE_DRAWN = """
places(run(), 0, 0, 4); draw();
if (drawn() || tagged() || /Priority places/.test(key())) fail("drawn: " + drawn());
if (!/^No priority places/.test($("lplaces").textContent) || $("alllist").textContent !== "All the places to watch") fail($("lists").textContent);
toPrint(); if ($("ptop").textContent || /priority places|to watch/.test($("pfilters").textContent)) fail("print: " + $("ptop").textContent + $("pfilters").textContent); fromPrint();
$("alllist").click(); if (drawn() !== full() || !/Watch/.test(key()) || headline() !== "0 priority places") fail("the places to watch: " + drawn());
$("fewlist").click(); if (drawn()) fail("still drawn");
"""

LINKS = """
const open = () => map._popup && map.hasLayer(map._popup) ? map._popup._source.options.key : "", hash = () => location.hash, go = h => showLinked(linked(h));
const old = place => "#walking," + [la, lo, 12, encodeURIComponent(run().id), place, "trips-risk"].join();
for (const [tag, kind] of [["C5", "priority"], ["S8", "watch"]]) { go(old(tag));
  if (drawn() !== sorted([...SIX.split(","), tag]) || !tagged().split(",").includes(tag) || open() !== tag || EVERY_PLACE || listed() !== SIX) fail(kind + ": " + drawn() + " open " + open());
  if (/Watch/.test(key()) !== (kind === "watch")) fail("the key for " + tag);
  if (hash().split(",").length !== 7) fail("more in the address than needed: " + hash());
  // Closed, the place stays, and stays in the address without opening again.
  map.closePopup(); const h = hash(); if (drawn() !== sorted([...SIX.split(","), tag])) fail("gone once closed");
  go(old("")); if (drawn() !== top6) fail("an old link: " + drawn());
  go(h); if (drawn() !== sorted([...SIX.split(","), tag]) || open()) fail("not as copied: " + h); }
// The place is one of this view's: another view does not draw its namesake.
pick("mode", "bike"); if (drawn() !== top6) fail("a namesake: " + drawn()); pick("mode", "walk");
go(old("S1")); if (drawn() !== top6 || open() !== "S1") fail("one of the six: " + drawn());
go(old("C5").replace("trips-risk", "trips")); if (drawn() || open()) fail("a link without the layer");
go(old("C5")); $("placesall").click(); $("placesall").click(); if (drawn() !== top6) fail("not the top places again: " + drawn());
$("placesall").click(); const all = hash(); if (!all.endsWith(",,all")) fail("the address: " + all);
go(old("")); if (EVERY_PLACE) fail("an old link opens on every place");
go(all); if (drawn() !== full()) fail("the full state is lost: " + drawn());
if (!pageLink({href: "x.html"}).endsWith(",,all")) fail("the menu: " + pageLink({href: "x.html"}));
if (new URL(pageLink({href: "x.html"}), "http://a.test/").hash.split(",")[5] !== "") fail("the parts moved");
$("placesall").click(); if (pageLink({href: "x.html"}).endsWith("all") || hash().endsWith("all")) fail("still says all");
"""

PRINTS = """
const shown = () => [...$("ptop").querySelectorAll(".tm")].map(t => t.textContent).join(), head = () => $("ptop").querySelector("h3").textContent;
toPrint(); if (shown() !== SIX || drawn() !== top6 || head() !== "Priority places" || !$("pcount").textContent.includes("Top 3 streets and top 3 crossings of 12 priority places")) fail("short: " + head() + " " + shown() + " " + $("pcount").textContent);
if (!$("pfilters").textContent.includes("priority places: top 3 streets and top 3 crossings") || /to watch/.test($("pfilters").textContent + $("pkey").textContent + head())) fail("short, words: " + $("pfilters").textContent); fromPrint();
if (drawn() !== top6) fail("after print");
showLinked({layers: null, place: "C5", drawn: ""}); toPrint();
if (shown() !== SIX + ",C5" || !$("pfilters").textContent.includes("top 3 streets and top 3 crossings, and C5") || !$("pview").textContent.endsWith(",C5")) fail("a linked place: " + shown() + $("pview").textContent); fromPrint();
$("placesall").click(); toPrint();
if (drawn() !== full() || shown() !== SIX || head() !== "Top 3 streets and top 3 crossings of 12 priority places" || !$("pfilters").textContent.includes("priority places, and places to watch") || !$("pview").textContent.endsWith(",all")) fail("full: " + head()); fromPrint();
if (drawn() !== full()) fail("after print, full");
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 844)])
@pytest.mark.parametrize(
    "exercise",
    [
        pytest.param(OPENS_SHORT, id="opens-short"),
        pytest.param(ONE_CHOICE, id="one-choice"),
        pytest.param(FEWER, id="fewer-of-a-kind"),
        pytest.param(ONE_LINE, id="one-line"),
        pytest.param(KEY_DRAWN, id="key"),
        pytest.param(NONE_DRAWN, id="none"),
        pytest.param(LINKS, id="links"),
        pytest.param(PRINTS, id="print"),
    ],
)
def test_the_map_draws_the_short_list_until_asked_for_every_place(
    pages: list[Path], exercise: str, size: tuple[int, int]
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    assert _result(school, MADE_PLACES + exercise, size=size) == ['data-ok="ok"']


def test_older_links_to_the_priority_places_headings_still_work() -> None:
    root = Path(__file__).resolve().parents[1]
    was, now = (
        "where-routes-meet-traffic-danger",
        "riority places: where routes meet traffic danger",
    )
    for name, anchor in (
        ("docs/using-the-maps.md", "2-" + was),
        ("docs/assumptions.md", was),
        ("README.md", was),
    ):
        text = (root / name).read_text()
        assert f'<a id="{anchor}"></a>' in text, name
        assert re.search(rf"^#+ (2\. )?P{now}$", text, flags=re.M), name


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
def test_the_page_leaves_a_hosts_own_names_alone(pages: list[Path], tmp_path: Path) -> None:
    # A site bar's script may use any name the map does not declare, such as one of an element's.
    school = next(p for p in pages if p.parent.name == "school")
    host = '<button id="menuExtra"></button><script>const more=$HOST;</script>'
    copy = tmp_path / "map.html"
    copy.write_text(
        school.read_text().replace(
            "<header>",
            host.replace("$HOST", 'document.getElementById("menuExtra")') + "<header>",
            1,
        )
    )
    exercise = """
if (more.id !== "menuExtra" || !document.querySelector("#panel .tiles")) throw new Error("the map took a host's name");
"""
    assert _result(copy, exercise) == ['data-ok="ok"']


# A host with a file for each way of getting there, and its lists: replies come when the test lets them.
BY_WAY = """
const fail = why => { throw new Error(why); };
const file = %s, asked = [], give = {};
const as = (words, title) => ({...file, years: words, standout: file.standout.slice(0, 1).map(m => ({...m, title})), risky: [], crashes: file.crashes});
window.fetch = u => { const n = new URL(u).pathname.split("/").pop(); asked.push(n); return new Promise((ok, no) => { give[n] = f => f ? ok({ok: true, url: String(u), json: async () => f}) : no(new Error("lost")); }); };
wantLists();
const wait = () => new Promise(r => setTimeout(r, 30));
const go = m => { modeSel.value = m; modeSel.dispatchEvent(new Event("change")); };
const n = g => g.getLayers().filter(l => l.options.key).length, sizes = () => [crashLayer, unusualLayer, crashesLayer].map(n).join();
const names = () => ["showcrashes", "showunusual", "showcrash"].map(i => $(i).parentElement.textContent.trim()).join();
const B = "crash-map-popups.json", W = "crash-map-popups-walking.json", L = "crash-map-lists.json";
go("bike"); if (asked.join() !== L) fail("asked early: " + asked);
$("showunusual").click(); if (asked.at(-1) !== B || asked.length !== 2) fail("asked: " + asked);
// Walking is chosen before the biking file comes: its late reply draws nothing here.
go("walk"); if (asked.at(-1) !== W || asked.length !== 3) fail("asked: " + asked);
if (names() !== "Recorded pedestrian crashes,Stand-out intersections,Risky intersections" || !$("crasheswrap").title.startsWith("Pedestrian crashes")) fail(names() + $("crasheswrap").title);
give[B](as("2001–2002", "Biking corner")); await wait();
if (sizes() !== "0,0,0") fail("a late biking reply was drawn in Walking");
give[W](as("2003–2004", "Walking corner")); await wait();
if (sizes() !== "0,1,2") fail("walking marks: " + sizes());
unusualLayer.getLayers()[0].openPopup();
if (!map._popup.getElement().textContent.includes("Walking corner")) fail("words: " + map._popup.getElement().textContent);
const key = () => lg.getContainer().textContent;
if (!key().includes("more pedestrian crashes on record in 2003–2004") || !key().includes("more people may walk through") || key().includes("How these intersections are picked")) fail("key: " + key());
go("bike");
if (map._popup.isOpen()) fail("a pop-up of the other way stayed open");
if (!key().includes("more bike crashes on record in 2001–2002") || asked.length !== 3) fail("biking key, or asked again: " + key());
if (!$("showunusual").checked || !names().startsWith("Recorded bike crashes")) fail("boxes: " + names());
// An empty list is said, not left as a box that does nothing.
$("showcrash").click(); if ($("crashnote").textContent !== "None on record for biking: risky intersections.") fail($("crashnote").textContent);
$("showcrash").click(); if ($("crashnote").textContent) fail("note stays: " + $("crashnote").textContent);
// The serious injury's dot is smaller than the smallest crossing, at every zoom, and under it.
$("showcrashes").click(); $("showexposure").checked = true; draw();
const at = $("showexposure").checked && DSPOTS.length; if (!at) fail("no crossing drawn to compare");
// Priority crossings are diamonds while the dots are drawn, circles without them, and the key says so.
const gems = () => exposureLayer.getLayers().filter(l => l.options.pane === "cross" && l.options.fillColor === TIER_COL.priority).map(l => l instanceof Diamond);
if (!gems().length || gems().includes(false) || !key().includes("Priority crossing, a diamond")) fail("not diamonds over crashes: " + gems());
$("showcrashes").click(); if (gems().includes(true) || key().includes("diamond")) fail("diamonds with no crashes drawn");
$("showcrashes").click();
// The key names both of the yellow dots, entrances and complaints of pain, where both are drawn.
map.setZoom(15, {animate: false}); if (!D.entrances.length) { D.entrances.push([0, 0]); draw(); }
if (!key().includes("entrance") || !key().includes("complaint of pain")) fail("the key lacks a yellow dot: " + key());
for (const z of [12, 14, 17]) { map.setZoom(z, {animate: false}); const dot = crashesLayer.getLayers().find(l => l.options.sev === 1);
  if (!(dot.getRadius() + dot.options.weight / 2 < Math.min(...DSPOTS.map(([, f]) => f())))) fail("a serious injury as big as a crossing at " + z); }
const z = p => +getComputedStyle(map.getPane(p)).zIndex; if (!(z("cross") > z("crashes"))) fail("a crash over a crossing");
// A severity this map does not know has no color of the known ones.
if (sevAt("grave") !== SEV.length - 1 || popMarks({...file, url: location.href, crashes: [{at: [0, 0], worst: "grave"}]}).crashes[0].name !== "grave") fail("a color was guessed");
// The lists: a line on the place, for this way alone, with the nearest corner of a crossing.
const c = run().exposure.find(e => e.kind !== "street" && shortList(run()).includes(e)), [la, lo] = c.spots[0], up = m => la + m / 110574;
const corner = (m, title, n, page) => ({at: [up(m), lo], title, n, few: n < 3, page});
give[L]({format: 1, biking: {years: "2001–2002", standout: [corner(28, "Far", 9, null), corner(4, "Near", 2, "corner/near/")], risky: []}, walking: {years: "2003–2004", standout: [corner(31, "Beyond", 5, null)], risky: []}}); await wait();
const row = () => $("panel").querySelector(`tr[data-go="${c.tag}"] .stand`);
if (!row() || row().textContent !== "Also a stand-out intersection for biking: 2 crashes on record, too few to be sure") fail("row: " + row()?.textContent);
if (!row().querySelector("a").href.endsWith("/corner/near/")) fail("link: " + row().innerHTML);
if (!$("panel").textContent.includes("They are not used in this map's routes or lists")) fail("no caution");
PLACE[c.tag].layer.openPopup(); if (!map._popup.getElement().querySelector(".stand a")) fail("the pop-up lacks the line");
// The lists come late: a place opened by its label, and any other pop-up, stay open and in the address.
const late = async () => { delete LISTS.biking; wantLists(); await wait(); };
const some = {format: 1, biking: {years: "", standout: [corner(28, "Far", 9, null), corner(4, "Near", 7, null)]}};
map.closePopup(); await late(); badgeLayer.getLayers().find(l => l.options.key === c.tag).openPopup(); const held = map._popup;
give[L](some); await wait();
if (!held.isOpen() || map._popup !== held || OPEN !== c.tag || !location.hash.includes("," + c.tag + ",")) fail("a late list closed the open place: " + location.hash);
if (!held.getElement().querySelector(".stand")?.textContent.includes("7 crashes") || !row().textContent.includes("7 crashes")) fail("a late list did not add its line");
$("showflow").checked = true; draw(); await late(); const trip = flowLayer.getLayers()[0]; trip.openPopup(); const words = map._popup.getElement().textContent;
give[L](some); await wait(); if (!trip.isPopupOpen() || map._popup.getElement().textContent !== words) fail("a late list closed a street's pop-up");
map.closePopup();
const line = {kind: "street", spots: [], lines: [[[la, lo - .001], [la, lo + .001]]]};
const says = (e, full, want) => { const d = document.createElement("div"); d.innerHTML = standLine(e, full); if (d.textContent !== want) fail(`${JSON.stringify(d.textContent)} is not ${JSON.stringify(want)}`); };
if (standLine(line, true).match(/<li>/g).length !== 2 || !standLine(line).includes("Passes 2 stand-out intersections for biking")) fail("street: " + standLine(line, true));
// The risky list: alone, with the stand-outs, and on both lists, where an intersection counts once.
const risk = (m, title, n, rank = 1, page = null) => ({at: [up(m), lo], title, n, rank, page});
const lists = async (standout, risky) => { map.closePopup(); await late(); give[L]({format: 1, biking: {years: "2001–2002", standout, risky}}); await wait(); };
const note = () => [...$("panel").querySelectorAll("p.note")].map(p => p.textContent).find(t => t.includes("not used in this map's routes or lists")) || "";
await lists([], [risk(4, "Near", 6), risk(2, "Unlisted", 3, null)]);
if (row()?.textContent !== "Also on the city's list of risky intersections for biking: 6 crashes on record") fail("risky row: " + row()?.textContent);
if (!note().includes("on the city's list") || note().includes("Stand-out") || !note().includes("2001–2002")) fail("risky note: " + note());
says(line, false, "Passes a risky intersection for biking: 6 crashes on record");
says(line, true, "Passes a risky intersection for biking:Near (risky): 6 crashes on record");
await lists([corner(4, "Near", 2, null)], [risk(4, "Near", 2, 1, "corner/near/"), risk(9, "Far", 0)]);
if (row()?.textContent !== "Also a stand-out and risky intersection for biking: 2 crashes on record, too few to be sure" || !row().querySelector("a")) fail("both: " + row()?.outerHTML);
if (!note().includes("on the city's list") || !note().includes("Stand-out")) fail("note for both: " + note());
says(line, false, "Passes 2 stand-out or risky intersections for biking, 1 on both lists");
says(line, true, "Passes 2 stand-out or risky intersections for biking, 1 on both lists:Near (stand-out and risky): 2 crashes on record, too few to be sureFar (risky): no crashes on record");
await lists([corner(4, "A", 5, null), corner(-6, "B", 5, null)], [risk(8, "C", 5), risk(-10, "D", 5), risk(12, "E", 5), risk(31, "Beyond", 5)]);
says(line, false, "Passes 2 stand-out and 3 risky intersections for biking");
// A long list of them scrolls inside a pop-up no taller than the map.
const road = run().exposure.find(e => e.kind === "street" && e.lines.length);
if (road) { const [a, b] = road.lines[0][0]; await lists([], Array.from({length: 40}, (_, i) => ({at: [a + i / 1e7, b], title: "Corner " + i, n: 1, rank: i + 1, page: null})));
  if (!PLACE[road.tag]) { NAMED = {run: run().id, tag: road.tag}; draw(); }
  PLACE[road.tag].layer.openPopup(); await wait(); const box = map._popup.getElement();
  if (box.querySelectorAll(".stand li").length !== 40 || box.offsetHeight > $("map").clientHeight) fail("a pop-up taller than the map: " + box.offsetHeight);
  // Left open while a wide map gets shorter, it is fitted again: its last name can be reached, and it keeps its place in the address.
  if (!NARROW) { const el = $("map"), tall = el.style.height, held = map._popup; el.style.height = "360px"; map.invalidateSize({animate: false}); await wait();
    const m = el.getBoundingClientRect(), b = held.getElement().getBoundingClientRect(), inside = held.getElement().querySelector(".leaflet-popup-content");
    if (map._popup !== held || !held.isOpen() || b.top < m.top || b.bottom > m.bottom) fail(`after a resize the pop-up is at ${b.top} to ${b.bottom} of ${m.top} to ${m.bottom}`);
    inside.scrollTop = 1e6; const last = inside.lastElementChild.getBoundingClientRect(); if (inside.scrollHeight <= inside.clientHeight || last.bottom > m.bottom + 1) fail("the end of the pop-up is out of reach: " + last.bottom);
    if (OPEN !== road.tag || !location.hash.includes("," + road.tag + ",")) fail("the resize lost the place: " + location.hash);
    el.style.height = tall; map.invalidateSize({animate: false}); await wait(); } }
else fail("no street to try");
await lists([corner(4, "A", 5, null)], [risk(8, "C", 5)]);
says(line, false, "Passes 1 stand-out and 1 risky intersection for biking");
await lists([corner(4, "A", 5, null), corner(-6, "B", 5, null)], [risk(4, "A", 5), risk(-6, "B", 5)]);
says(line, false, "Passes 2 stand-out or risky intersections for biking, all on both lists");
go("walk"); if ($("panel").querySelector(".stand")) fail("a corner 31 m off, or of the other way, is named");
// A link's mark lapses when the reader switches: the two files may have marks of the same key.
go("bike"); const same = crashesLayer.getLayers()[0].options.key;
for (const order of [[B, W], [W, B]]) { map.closePopup(); for (const w of ["biking", "walking"]) POPS[w] = {state: "idle", url: POPS[w].url};
  go("bike"); showLinked({at: null, run: "", place: same, layers: ["crashes"], bg: ""}); if (POPS_WANT?.key !== same) fail("the link's mark is not kept");
  go("walk"); for (const f of order) { give[f](as("2005", "Corner")); await wait(); }
  if (map._popup?.isOpen() || location.hash.includes(encodeURIComponent(same))) fail("a biking link opened a walking crash: " + order);
  if (!crashesLayer.getLayers().some(l => l.options.key === same)) fail("no mark of the same key to mistake"); }
// In one way, whatever opens while the file is on its way stays open and in the address: a newer
// link's place, one clicked by its label, a street.  A link followed by nothing else still opens its mark.
go("bike"); $("showflow").checked = true; draw();
const street = () => flowLayer.getLayers()[0];
for (const [what, open, held] of [
  ["a newer link", () => showLinked({at: null, run: "", place: c.tag, layers: ["risk", "crashes", "trips"], bg: ""}), c.tag],
  ["a label", () => badgeLayer.getLayers().find(l => l.options.key === c.tag).openPopup(), c.tag],
  ["a street", () => street().openPopup(), street().options.key],
  ["nothing", () => {}, same]]) {
  map.closePopup(); POPS.biking = {state: "idle", url: POPS.biking.url};
  showLinked({at: null, run: "", place: same, layers: ["risk", "crashes", "trips"], bg: ""}); if (POPS_WANT?.key !== same) fail("not waiting before " + what);
  open(); give[B](as("2005", "Corner")); await wait();
  if (!map._popup.isOpen() || OPEN !== held || !location.hash.includes("," + encodeURIComponent(held) + ",")) fail(what + " did not stay open: " + OPEN + " " + location.hash); }
go("walk");
// Over crashes only listed risky intersections are drawn, even where none is listed.
POPS.walking.marks = popMarks({...file, url: location.href, risky: [{at: [0, 0], rank: null, e: 1}]}); CRASH_DRAWN = ""; $("showcrashes").checked = $("showcrash").checked = true; draw();
if (n(crashLayer) || !key().includes("None here is on the city’s list")) fail("an unlisted risky circle over crashes: " + n(crashLayer));
$("showcrashes").checked = false; draw(); if (n(crashLayer) !== 1 || key().includes("None here")) fail("the unlisted circle is gone with crashes off");
// A file that does not come leaves nothing drawn, and says so.
POPS.walking = {state: "idle", url: POPS.walking.url}; draw(); give[W](null); await wait();
if (sizes() !== "0,0,0" || $("crashnote").textContent !== "The pedestrian crash records did not load, so none are drawn.") fail(sizes() + $("crashnote").textContent);
// Driving has no crash map: no boxes, no marks, no line.
const real = run().mode; run().mode = "car"; draw();
if (["crasheswrap", "unusualwrap", "crashwrap", "crashnote"].some(i => $(i).style.display !== "none") || sizes() !== "0,0,0") fail("crash boxes in Driving");
run().mode = real; draw();
"""


@pytest.mark.skipif(CHROME is None, reason="no Chrome or Chromium to open the map in")
@pytest.mark.parametrize("size", [(1280, 800), (390, 844)])
def test_the_crash_layers_follow_the_way_of_getting_there(
    pages: list[Path], size: tuple[int, int]
) -> None:
    school = next(p for p in pages if p.parent.name == "school")
    crash_map = {
        "area": "/city/crashes/",
        "popups": "../crash-map-popups.json",
        "popups_by_mode": {
            "biking": "../crash-map-popups.json",
            "walking": "../crash-map-popups-walking.json",
        },
        "lists": "../crash-map-lists.json",
    }
    block = json.dumps({"crash_map": crash_map})
    slot = (
        f'<div id="site-bar"><script type="application/json" id="host-links">{block}</script></div>'
    )
    hosted = school.with_name(f"_way_host_{size[0]}.html")
    hosted.write_text(school.read_text().replace('<div id="site-bar"></div>', slot, 1))
    exercise = BY_WAY % json.dumps(POPS_FILE)
    assert _result(hosted, exercise, RUN_WAITING, size=size) == ['data-ok="ok"']
