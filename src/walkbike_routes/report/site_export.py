"""A run's outputs, made safe to publish on a public site.

``export_site`` writes ``site/`` in a run folder: ``site.json`` and the files
it names, the joint map, each destination's, the plain-language methods
pages, and the guide to using the maps with its pictures.  The format is ``docs/site-export.md``; a site reads only the files
``site.json`` names.  A study is exported only when its config sets
``site.publish``, and the maps leave out the crash layers, which come from
crash records, unless it also sets ``site.crash_layers``.
"""

from __future__ import annotations

import json
import re
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Any

import pandas as pd

from walkbike_routes.analysis.exposure_lists import ALL_DESTINATIONS
from walkbike_routes.report import text
from walkbike_routes.report.cache import RenderCache
from walkbike_routes.report.map import crash_credit_lines, read_summary, site_maps
from walkbike_routes.report.scoring import Scored, score
from walkbike_routes.report.tables import _first, _spots

VERSION = 1
FOLDER = "site"
PLACE_FILES = (("street", "exposure_streets.parquet"), ("crossing", "exposure_crossings.parquet"))
AS_PROVIDED = "Data used as provided by each source, without warranty."
JOINT_MAP = "map.html"
# Names a destination's own map may not take, compared without case (a site may
# sit on a disk that ignores it): the joint map's, and the page a web server
# shows for a folder.  Such a destination's map is ``destination.<id>.html``,
# which no id can collide with, as an id has no dots.
RESERVED_NAMES = ("map", "index")
# The methods pages, docs/methods/<key>.md, shipped in the package (docs/ is
# not); a test checks the copies match.  A site publishes them as Markdown.
METHODS = "methods"
METHODS_PAGES = ("index", "routes", "risk", "barriers", "data")
# The guide to using the maps and its pictures, docs/using-the-maps.md and
# docs/images/guide/: a built package carries them under report/guide/ in the
# same layout (pyproject.toml), and a checkout reads them where they are, so
# the pictures are kept once.
GUIDE = "using-the-maps.md"
GUIDE_PICTURES = "images/guide"
_SHIPPED_GUIDE = "guide"
_CHECKOUT_DOCS = Path(__file__).resolve().parents[3] / "docs"
# A Markdown link or picture: its "!" if a picture, its text, its address.
# A picture that opens itself full size, [![description](file)](file); else a
# picture, ![description](file), or a link, [label](target).
# Any picture file the guide names, in whatever Markdown; a web address is an
# ordinary link, left alone.
_PICTURE_FILE = re.compile(r"[^\s()\[\]\"'<>]+\.png\b")
_LINK = re.compile(r"\[!\[[^\]]*\]\(([^)\s]+)\)\]\(([^)\s]+)\)|(!?)\[([^\]]*)\]\(([^)\s]+)\)")


class ExportError(ValueError):
    """A run that cannot be exported for a site."""


def export_site(
    out: Path,
    *,
    offline: bool = False,
    crash_layers: bool = False,
    scored: Scored | None = None,
    cache: RenderCache | None = None,
    jobs: int = 1,
) -> Path:
    """Write ``site/site.json``, ``site/map.html`` and each destination's map for a
    finished run; return the JSON path.

    The maps keep the run's crash layers only when the study's config set
    ``site.crash_layers`` or ``crash_layers`` is given (for a run finished
    before the setting existed): either is its author's say-so.

    ``scored`` is the run's :func:`~walkbike_routes.report.scoring.score`, when the
    caller worked it out from the same run a moment ago (``report --site``).
    ``jobs`` destinations are worked out at once, in separate processes.
    """
    manifest = json.loads((out / "manifest.json").read_text())
    settings = manifest.get("settings") or {}
    site = settings.get("site") or {}
    # The manifest is read as written: only a literal true is a yes, never a
    # value that merely counts as true (the string "false" does).
    if site.get("publish") is not True:
        raise ExportError(
            "site.publish is not set in the study config: a study is exported for a public "
            "site only once its author sets it (see docs/site-export.md)"
        )
    allowed = site.get("crash_layers", False)
    if not isinstance(allowed, bool):
        raise ExportError(
            f"site.crash_layers must be true or false in the run's manifest, not {allowed!r}"
        )
    summary = read_summary(out)
    if summary.empty:
        raise ExportError("the run has no destinations to export")
    # Worked out from this run's own files, not read from any left in the folder.
    if scored is None:
        scored = cache.scored(jobs=jobs) if cache is not None else score(out, manifest, jobs=jobs)
    destinations = [
        {"id": str(d["id"]), "name": str(d["name"]), "kind": d.get("category")}
        for d in settings.get("destinations", [])
    ]
    # The maps link to each other by these names (their Destination menus).
    files = {d["id"]: page_name(d["id"]) for d in destinations}
    joint, own, crash_credits = site_maps(
        out,
        files,
        JOINT_MAP,
        offline=offline,
        scored=scored,
        crash_layers=crash_layers or allowed,
        cache=cache,
        jobs=jobs,
    )
    folder = out / FOLDER
    folder.mkdir(exist_ok=True)
    (folder / JOINT_MAP).write_text(joint)
    names = {d: files[d] for d in own}
    for destination_id, page in own.items():
        (folder / names[destination_id]).write_text(page)
    (folder / METHODS).mkdir(exist_ok=True)
    methods = {}
    for key in METHODS_PAGES:
        page = methods_page(key)
        file = f"{METHODS}/{key}.md"
        (folder / file).write_text(page, encoding="utf-8")
        methods[key] = {"file": file, "title": page_title(page)}
    guide, pictures = guide_page()
    (folder / GUIDE).write_text(guide, encoding="utf-8")
    (folder / GUIDE_PICTURES).mkdir(parents=True, exist_ok=True)
    for name, picture in pictures.items():
        (folder / name).write_bytes(picture)
    found = {
        "version": VERSION,
        "study": manifest.get("study"),
        "city": site.get("city"),
        "built": str(manifest.get("written", ""))[:10],
        "draft": True,
        "synthetic": bool(manifest.get("synthetic")),
        "destinations": destinations,
        "priority": priority(out, summary, scored),
        # The crash layers the maps draw: any of "forecast", "recorded" and "unusual".
        "crash_layers": list(crash_credits),
        "credits": [*text.credits(manifest), *crash_credit_lines(crash_credits), AS_PROVIDED],
        "files": {
            "map": JOINT_MAP,
            "destinations": names,
            "methods": methods,
            "guide": {"file": GUIDE, "title": page_title(guide), "images": sorted(pictures)},
        },
    }
    path = folder / "site.json"
    path.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n")
    return path


def methods_page(key: str) -> str:
    """A methods page's Markdown, as shipped in the package."""
    return (
        resources.files("walkbike_routes.report")
        .joinpath(METHODS, f"{key}.md")
        .read_text(encoding="utf-8")
    )


def guide_folder() -> Traversable:
    """Where the guide and its pictures are: the package's own copy when it was
    built with one, else the docs folder of the checkout the code runs from."""
    shipped = _shipped_guide()
    return shipped if shipped.joinpath(GUIDE).is_file() else _CHECKOUT_DOCS


def _shipped_guide() -> Traversable:
    return resources.files("walkbike_routes.report").joinpath(_SHIPPED_GUIDE)


def guide_page() -> tuple[str, dict[str, bytes]]:
    """The guide as a site gets it, and its pictures by their file in ``site/``.

    The Markdown is ``docs/using-the-maps.md`` with every link made an absolute
    address, as the methods pages' are, so a site can point them at its own
    copies; the pictures, and the links that open them full size, keep their
    relative addresses, which hold in ``site/``.
    """
    folder = guide_folder()
    if not folder.joinpath(GUIDE).is_file():
        raise ExportError(
            f"the guide to using the maps ({GUIDE}) is not in this installation: "
            "export from a checkout of walkbike-routes or a package built from one"
        )
    pictures: dict[str, bytes] = {}

    def keep(target: str) -> None:
        # Every picture is a file the export lists, wherever its address points.
        source = folder.joinpath(target)
        if Path(target).parent.as_posix() != GUIDE_PICTURES or not source.is_file():
            raise ExportError(f"the guide shows {target}, which is not one of its pictures")
        pictures[target] = source.read_bytes()

    def placed(found: re.Match[str]) -> str:
        shown, opened, picture, label, target = found.groups()
        if shown is not None:
            # A picture linked to its own file keeps both addresses, which hold in site/.
            if opened != shown:
                raise ExportError(f"the guide's picture {shown} links to {opened}, not to itself")
            keep(shown)
            return found.group(0)
        if picture:
            keep(target)
            return found.group(0)
        if target.startswith(("https://", "http://", "#")):
            return found.group(0)
        return f"[{label}]({text.DOCS}/{target})"

    source = folder.joinpath(GUIDE).read_text(encoding="utf-8")
    page = _LINK.sub(placed, source)
    # Fail closed: a picture written in a form the pattern does not read (an
    # escaped bracket in its description, a title on its link) is refused, not
    # left out of the files or pointed elsewhere.
    for named in dict.fromkeys(_PICTURE_FILE.findall(source)):
        if "://" not in named and named not in pictures:
            raise ExportError(
                f"the guide refers to {named} in a form the export does not read: "
                "write it as ![description](file) or [![description](file)](file)"
            )
    return page, pictures


def page_title(page: str) -> str:
    """A Markdown page's title: its first line, a ``# `` heading."""
    first = page.split("\n", 1)[0]
    if not first.startswith("# "):
        raise ExportError(f"a page must start with its # title, not {first!r}")
    return first[2:].strip()


def page_name(destination_id: str) -> str:
    """The file name of a destination's own map in ``site/``."""
    if destination_id.lower() in RESERVED_NAMES:
        return f"destination.{destination_id}.html"
    return f"{destination_id}.html"


def priority(out: Path, summary: pd.DataFrame, scored: Scored) -> list[dict[str, Any]]:
    """The priority places of each mode's main route model, worst first.

    With several destinations these are the joint lists, every destination's
    routes added up; with one, that destination's own.  The lists are the
    run's :func:`~walkbike_routes.report.scoring.score`.
    """
    together = out / ALL_DESTINATIONS
    first = str(summary.destination_id.iloc[0])
    found: list[dict[str, Any]] = []
    for mode in ("walk", "bike"):
        rows = summary[summary["mode"].astype(str).eq(mode)]
        if rows.empty:
            continue
        run = f"{mode}-{rows.preset.iloc[0]}"
        joint = any(together / run / name in scored for _, name in PLACE_FILES)
        base = together if joint else out / first
        places: list[tuple[float, dict[str, Any]]] = []
        for kind, name in PLACE_FILES:
            path = base / run / name
            if path not in scored:
                continue
            table = _first(scored[path])
            for row, spot in zip(table.to_dict("records"), _spots(table), strict=True):
                places.append(
                    (
                        float(row["exposure"]),
                        {
                            "mode": mode,
                            "tag": text.tag(kind, int(row["rank"])),
                            "where": str(row["label"]),
                            "why": str(row["risk_factors"]),
                            "people": round(float(row["people"])),
                            "at": None if spot is None else [round(spot[0], 5), round(spot[1], 5)],
                        },
                    )
                )
        places.sort(key=lambda p: -p[0])
        found += [place for _, place in places]
    return found
