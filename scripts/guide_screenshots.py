"""Retake the screenshots in docs/using-the-maps.md from the made-up demo town.

    uv run --locked python scripts/guide_screenshots.py

Needs Chrome or Chromium. Each layer gets two pictures: the controls with its
checkbox boxed, and the map with that layer on. One more is of the map on a
phone's screen. Run it again after the map
page changes, look at the pictures, check the places and figures the guide
quotes from them, and commit them.
"""

from __future__ import annotations

import dataclasses
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from walkbike_routes import __main__ as cli
from walkbike_routes import config
from walkbike_routes.report.map import build_maps

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs" / "images" / "guide"
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
SIZE = (1300, 900)

# Runs once the page has drawn: pick the view, tick only the named layers.
VIEW = """
const pick=(id,v)=>{const s=$(id);if(s&&[...s.options].some(o=>o.value===v)){s.value=v;s.dispatchEvent(new Event("change"));}};
pick("mode",%(mode)r);pick("limit",%(limit)r);showMore(%(more)s);
for(const b of document.querySelectorAll(":is(#layers,#more) input[type=checkbox]"))b.checked=%(on)r.includes(b.id);
draw();
"""
# Then, for a picture of the map: show a list row's place, as a click on it does.
# ``%s`` picks the row: the first of a kind, such as ``^="b:"`` for a barrier place, or the
# first of all with "".
ROW = "const row=document.querySelector('#panel tr[data-go%s]');if(row)row.click();"
# Or open Model details, as a click on it does.
DETAILS = 'document.querySelector("#modeldetails").open=true;'
# Or, for a picture of the controls alone: nothing but the row of controls (with More
# options under it when open), or the Layers panel when the control is one of its layers,
# with that control boxed.
BAR = """
const b=$(%(box)r),inLayers=!!(b&&b.closest("#layers")),css=document.createElement("style");
if(inLayers)document.body.prepend($("layers"));
css.textContent=(inLayers?"body>*:not(#layers){display:none!important}#layers{position:static!important;max-height:none!important;margin:8px;box-shadow:none}"
  :"body>*:not(header),#help,#titlebar{display:none!important}header{border:0;align-self:flex-start}#bar{width:max-content;flex-wrap:nowrap}")+
  "#%(box)s{outline:3px solid #c8102e;outline-offset:3px;border-radius:4px}";
document.head.append(css);
if(!$("more").hidden)showMore(true);
const rs=[inLayers?$("layers"):document.querySelector("header"),$("more")].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect());
document.body.setAttribute("data-size",Math.ceil(Math.max(...rs.map(r=>r.right)))+"x"+Math.ceil(Math.max(...rs.map(r=>r.bottom))));
"""


# The button for the settings fewer readers need, and the settings it opens.
MORE = ("morebtn", "runwrap", "agreewrap", "overlapwrap")
# A phone's screen. Headless Chrome will not open a window this narrow, so the page is
# shown in a frame of this size.
PHONE = (390, 700)
FRAME = (
    "<!doctype html><body style='margin:0;background:#fff'><iframe src='%s' width='%d' "
    "height='%d' style='border:1px solid #999;display:block;margin:8px auto'></iframe></body>"
)
# A close-up's window is only as big as the controls, which would lay the page out for a
# phone and leave the map no room; the page is drawn in a frame of a computer's screen
# instead, and the window shows its top left corner, where the controls are.
DESK = (
    "<!doctype html><body style='margin:0;overflow:hidden'><iframe src='%s' width='%d' "
    "height='%d' style='border:0;display:block'></iframe></body>"
)


@dataclasses.dataclass(frozen=True)
class Shot:
    name: str
    page: str  # the destination's folder
    on: tuple[str, ...]  # the layers' checkboxes
    box: str = ""  # the control to box in the close-up; "" for no close-up
    mode: str = "walk"
    limit: str = ""  # "" for the full limit
    row: str | None = None  # show the first listed place whose tag starts so ("" for any)
    details: bool = False  # open Model details in the list
    whole: bool = True  # take the picture of the map too
    phone: bool = False  # the map's picture is of a phone's screen


SHOTS = (
    Shot("destination", "all-destinations", ("showflow",), box="destwrap"),
    Shot("reading", "school", ("showflow", "showcells", "showoutline"), box="none"),
    Shot("more", "school", ("showflow", "showcells", "showoutline"), box="morebtn",
         whole=False),
    Shot("limit", "school", ("showflow", "showcells", "showoutline"), box="limitwrap", limit="10"),
    Shot("risk", "school", ("showflow", "showexposure", "showoutline"), box="exposurewrap", row=""),
    Shot("car-overlap", "school", ("showflow", "showoverlap", "showoutline"), box="overlapwrap"),
    Shot("barriers", "school", ("showflow", "showscreen", "showoutline"), box="screenwrap", row='^="b:"'),
    Shot("agreement", "school", ("showagree", "showoutline"), box="agreewrap",
         details=True),
    Shot("all-destinations", "all-destinations", ("showflow", "showscreen"), row='^="b:"'),
    Shot("share", "school", ("showflow", "showexposure", "showoutline"), box="copy",
         whole=False),
    Shot("phone", "school", ("showflow", "showexposure", "showoutline"), phone=True),
)  # fmt: skip


def _chrome(
    browser: str, page: Path, script: str, *args: str, phone: bool = False, desk: bool = False
) -> str:
    """Open a copy of ``page`` that runs ``script`` after its own; return Chrome's output.
    With ``phone``, the copy is shown in a frame the size of a phone's screen; with ``desk``,
    in a frame the size of a computer's, whatever the window's size."""
    copy, frame = page.with_name("_shot.html"), page.with_name("_frame.html")
    added = f"<script>try{{{script}}}catch(e){{document.body.setAttribute('data-err',String(e))}}</script></body>"
    copy.write_text(page.read_text().replace("</body>", added, 1))
    frame.write_text(FRAME % (copy.name, *PHONE) if phone else DESK % (copy.name, *SIZE))
    # Chrome gets a temp folder of its own, removed when it exits, and no session bus:
    # otherwise every launch can leave files in /tmp and leaves a request in the desktop
    # portal, which grows without bound. No --user-data-dir: any explicit profile shrinks
    # the page by 56 px at a given --window-size, so the pictures would change.
    try:
        with tempfile.TemporaryDirectory(prefix="chrome-", ignore_cleanup_errors=True) as home:
            env = {**os.environ, "TMPDIR": home, "DBUS_SESSION_BUS_ADDRESS": "disabled:"}
            done = subprocess.run(
                [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                 "--virtual-time-budget=8000", *args, (frame if phone or desk else copy).as_uri()],
                check=True, capture_output=True, text=True, timeout=120, env=env,
            )  # fmt: skip
    finally:
        copy.unlink()
        frame.unlink()
    return done.stdout


def main() -> None:
    browser = next((found for name in BROWSERS if (found := shutil.which(name))), None)
    if browser is None:
        raise SystemExit("no Chrome or Chromium to take the screenshots with")
    IMAGES.mkdir(parents=True, exist_ok=True)
    study = config.load(ROOT / "config" / "demo.yaml")
    # Two route models and a shorter limit, so every menu and layer has something to show.
    study = dataclasses.replace(
        study,
        presets={**study.presets, "walk": ("broach-2016", "shortest")},
        shorter_limits_min=(10.0,),
    )
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        cli.build(study, out)
        build_maps(out, offline=True)
        for shot in SHOTS:
            page = out / shot.page / "map.html"
            # More options starts closed: open it for the close-ups of the settings behind it.
            chosen = {"mode": shot.mode, "limit": shot.limit, "on": list(shot.on)}
            view = VIEW % {**chosen, "more": "false"}
            whole = IMAGES / f"{shot.name}.png"
            size = (PHONE[0] + 110, PHONE[1] + 18) if shot.phone else SIZE
            if shot.whole:
                _chrome(browser, page, view + (ROW % shot.row if shot.row is not None else "") + (DETAILS if shot.details else ""),
                        f"--window-size={size[0]},{size[1]}", f"--screenshot={whole}",
                        phone=shot.phone)  # fmt: skip
                print(whole.relative_to(ROOT))
            if not shot.box:
                continue
            more = "true" if shot.box in MORE else "false"
            bar = VIEW % {**chosen, "more": more} + BAR % {"box": shot.box}
            dom = _chrome(browser, page, bar, "--dump-dom")
            if failed := re.search(r'data-err="([^"]*)"', dom):
                raise SystemExit(f"{shot.name}: {failed[1]}")
            found = re.search(r'data-size="(\d+)x(\d+)"', dom)
            if found is None:
                raise SystemExit(f"{shot.name}: the controls were not measured")
            close = IMAGES / f"{shot.name}-controls.png"
            _chrome(browser, page, bar,
                    f"--window-size={int(found[1]) + 12},{int(found[2]) + 8}", f"--screenshot={close}",
                    desk=True)  # fmt: skip
            print(close.relative_to(ROOT))


if __name__ == "__main__":
    main()
