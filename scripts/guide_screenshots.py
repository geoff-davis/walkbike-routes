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
for(const b of document.querySelectorAll("header input[type=checkbox]"))b.checked=%(on)r.includes(b.id);
draw();
"""
# Then, for a picture of the map: show a list row's place, as a click on it does.
ROW = 'const row=document.querySelector("#panel tr[data-go]");if(row)row.click();'
# Or open Model details, as a click on it does.
DETAILS = 'document.querySelector("#modeldetails").open=true;'
# Or, for a picture of the controls alone: nothing but the bar and the named controls
# in one row, one of them boxed.
BAR = """
const css=document.createElement("style");
css.textContent="body>*:not(header),header h1,#runnote,#help,header :is(label,button,a)%(others)s{display:none!important}"+
  "header{width:max-content;border:0}.grp{display:contents!important}"+
  "#%(box)s{outline:3px solid #c8102e;outline-offset:4px;border-radius:4px}";
document.head.append(css);
const r=document.querySelector("header").getBoundingClientRect();
document.body.setAttribute("data-size",Math.ceil(r.right)+"x"+Math.ceil(r.bottom));
"""


# The controls a map opens with, and the ones behind "More options".
FIRST = ("destwrap", "modewrap", "exposurewrap", "screenwrap", "flowwrap", "cellswrap")
TOOLS = ("copy", "morebtn")
MORE = ("runwrap", "limitwrap", "agreewrap", "overlapwrap", "outlinewrap", "print")
# A phone's screen. Headless Chrome will not open a window this narrow, so the page is
# shown in a frame of this size.
PHONE = (390, 700)
FRAME = (
    "<!doctype html><body style='margin:0;background:#fff'><iframe src='%s' width='%d' "
    "height='%d' style='border:1px solid #999;display:block;margin:8px auto'></iframe></body>"
)


@dataclasses.dataclass(frozen=True)
class Shot:
    name: str
    page: str  # the destination's folder
    on: tuple[str, ...]  # the layers' checkboxes
    box: str = ""  # the control to box in the close-up; "" for no close-up
    mode: str = "walk"
    limit: str = ""  # "" for the full limit
    row: bool = False  # show the first listed place
    details: bool = False  # open Model details in the list
    keep: tuple[str, ...] = FIRST  # the controls the close-up shows
    whole: bool = True  # take the picture of the map too
    phone: bool = False  # the map's picture is of a phone's screen


SHOTS = (
    Shot("destination", "all-destinations", ("showflow",), box="destwrap",
         keep=("destwrap", "modewrap")),
    Shot("reading", "school", ("showflow", "showcells", "showoutline"), box="none"),
    Shot("more", "school", ("showflow", "showcells", "showoutline"), box="morebtn",
         keep=(*TOOLS, *MORE), whole=False),
    Shot("limit", "school", ("showflow", "showcells", "showoutline"), box="limitwrap", limit="10",
         keep=MORE),
    Shot("risk", "school", ("showflow", "showexposure", "showoutline"), box="exposurewrap", row=True),
    Shot("car-overlap", "school", ("showflow", "showoverlap", "showoutline"), box="overlapwrap",
         keep=MORE),
    Shot("barriers", "school", ("showflow", "showscreen", "showoutline"), box="screenwrap", row=True),
    Shot("agreement", "school", ("showagree", "showoutline"), box="agreewrap", keep=MORE,
         details=True),
    Shot("all-destinations", "all-destinations", ("showflow", "showscreen"), row=True),
    Shot("share", "school", ("showflow", "showexposure", "showoutline"), box="copy", keep=TOOLS,
         whole=False),
    Shot("phone", "school", ("showflow", "showexposure", "showoutline"), phone=True),
)  # fmt: skip


def _chrome(browser: str, page: Path, script: str, *args: str, phone: bool = False) -> str:
    """Open a copy of ``page`` that runs ``script`` after its own; return Chrome's output.
    With ``phone``, the copy is shown in a frame the size of a phone's screen."""
    copy, frame = page.with_name("_shot.html"), page.with_name("_frame.html")
    added = f"<script>try{{{script}}}catch(e){{document.body.setAttribute('data-err',String(e))}}</script></body>"
    copy.write_text(page.read_text().replace("</body>", added, 1))
    frame.write_text(FRAME % (copy.name, *PHONE))
    try:
        done = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
             "--virtual-time-budget=8000", *args, (frame if phone else copy).as_uri()],
            check=True, capture_output=True, text=True, timeout=120,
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
            # More options starts closed: open it for the pictures of the settings behind it.
            more = "true" if set(shot.keep) & set(MORE) else "false"
            view = VIEW % {
                "mode": shot.mode,
                "limit": shot.limit,
                "on": list(shot.on),
                "more": more,
            }
            whole = IMAGES / f"{shot.name}.png"
            size = (PHONE[0] + 110, PHONE[1] + 18) if shot.phone else SIZE
            if shot.whole:
                _chrome(browser, page, view + (ROW if shot.row else "") + (DETAILS if shot.details else ""),
                        f"--window-size={size[0]},{size[1]}", f"--screenshot={whole}",
                        phone=shot.phone)  # fmt: skip
                print(whole.relative_to(ROOT))
            if not shot.box:
                continue
            others = "".join(f":not(#{name})" for name in shot.keep)
            bar = view + BAR % {"box": shot.box, "others": others}
            dom = _chrome(browser, page, bar, "--dump-dom")
            if failed := re.search(r'data-err="([^"]*)"', dom):
                raise SystemExit(f"{shot.name}: {failed[1]}")
            found = re.search(r'data-size="(\d+)x(\d+)"', dom)
            if found is None:
                raise SystemExit(f"{shot.name}: the controls were not measured")
            close = IMAGES / f"{shot.name}-controls.png"
            _chrome(browser, page, bar,
                    f"--window-size={int(found[1]) + 12},{int(found[2]) + 8}", f"--screenshot={close}")  # fmt: skip
            print(close.relative_to(ROOT))


if __name__ == "__main__":
    main()
