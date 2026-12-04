"""Retake the screenshots in docs/using-the-maps.md from the made-up demo town.

    uv run --locked python scripts/guide_screenshots.py

Needs Chrome or Chromium. Each layer gets two pictures: the controls with its
checkbox boxed, and the map with that layer on. Run it again after the map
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
pick("mode",%(mode)r);pick("limit",%(limit)r);
for(const b of document.querySelectorAll("header input[type=checkbox]"))b.checked=%(on)r.includes(b.id);
draw();
"""
# Then, for a picture of the map: show a list row's place, as a click on it does.
ROW = 'const row=document.querySelector("#panel tr[data-go]");if(row)row.click();'
# Or, for a picture of the controls alone: nothing but the bar, one control boxed.
BAR = """
const css=document.createElement("style");
css.textContent="body>*:not(header),header>*%(others)s{display:none!important}header{width:max-content;border:0}"+
  "#%(box)s{outline:3px solid #c8102e;outline-offset:4px;border-radius:4px}";
document.head.append(css);
const r=document.querySelector("header").getBoundingClientRect();
document.body.setAttribute("data-size",Math.ceil(r.right)+"x"+Math.ceil(r.bottom));
"""


MENUS = ("modewrap", "runwrap", "limitwrap")
LAYERS = ("flowwrap", "cellswrap", "exposurewrap", "screenwrap", "agreewrap", "overlapwrap")


@dataclasses.dataclass(frozen=True)
class Shot:
    name: str
    page: str  # the destination's folder
    on: tuple[str, ...]  # the layers' checkboxes
    box: str = ""  # the control to box in the close-up; "" for no close-up
    mode: str = "walk"
    limit: str = ""  # "" for the full limit
    row: bool = False  # show the first listed place
    keep: tuple[str, ...] = LAYERS  # the controls the close-up shows


SHOTS = (
    Shot("destination", "all-destinations", ("showflow",), box="destwrap",
         keep=("destwrap", "modewrap", "limitwrap")),
    Shot("reading", "school", ("showflow", "showcells", "showoutline"), box="none",
         keep=(*MENUS, "flowwrap", "cellswrap")),
    Shot("limit", "school", ("showflow", "showcells", "showoutline"), box="limitwrap", limit="10",
         keep=MENUS),
    Shot("risk", "school", ("showflow", "showexposure", "showoutline"), box="exposurewrap", row=True),
    Shot("car-overlap", "school", ("showflow", "showoverlap", "showoutline"), box="overlapwrap"),
    Shot("barriers", "school", ("showflow", "showscreen", "showoutline"), box="screenwrap", row=True),
    Shot("agreement", "school", ("showagree", "showoutline"), box="agreewrap"),
    Shot("all-destinations", "all-destinations", ("showflow", "showscreen"), row=True),
)  # fmt: skip


def _chrome(browser: str, page: Path, script: str, *args: str) -> str:
    """Open a copy of ``page`` that runs ``script`` after its own; return Chrome's output."""
    copy = page.with_name("_shot.html")
    added = f"<script>try{{{script}}}catch(e){{document.body.setAttribute('data-err',String(e))}}</script></body>"
    copy.write_text(page.read_text().replace("</body>", added, 1))
    try:
        done = subprocess.run(
            [browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
             "--virtual-time-budget=8000", *args, copy.as_uri()],
            check=True, capture_output=True, text=True, timeout=120,
        )  # fmt: skip
    finally:
        copy.unlink()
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
            view = VIEW % {"mode": shot.mode, "limit": shot.limit, "on": list(shot.on)}
            whole = IMAGES / f"{shot.name}.png"
            _chrome(browser, page, view + (ROW if shot.row else ""),
                    f"--window-size={SIZE[0]},{SIZE[1]}", f"--screenshot={whole}")  # fmt: skip
            print(whole.relative_to(ROOT))
            if not shot.box:
                continue
            others = "".join(f":not(#{name})" for name in shot.keep)
            bar = view + BAR % {"box": shot.box, "others": others}
            dom = _chrome(browser, page, bar, "--dump-dom")
            if failed := re.search(r'data-err="([^"]*)"', dom):
                raise SystemExit(f"{shot.name}: {failed[1]}")
            size = re.search(r'data-size="(\d+)x(\d+)"', dom)
            if size is None:
                raise SystemExit(f"{shot.name}: the controls were not measured")
            close = IMAGES / f"{shot.name}-controls.png"
            _chrome(browser, page, bar,
                    f"--window-size={int(size[1]) + 12},{int(size[2]) + 8}", f"--screenshot={close}")  # fmt: skip
            print(close.relative_to(ROOT))


if __name__ == "__main__":
    main()
