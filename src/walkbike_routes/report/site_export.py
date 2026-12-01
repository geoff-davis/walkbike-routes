"""A run's outputs, made safe to publish on a public site.

``export_site`` writes ``site/`` in a run folder: ``site.json`` and the map
it names.  The format is ``docs/site-export.md``; a site reads only the files
``site.json`` names.  A study is exported only when its config sets
``site.publish``, and the map leaves out the crash layers, which come from
crash records.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from walkbike_routes.analysis.exposure_lists import ALL_DESTINATIONS
from walkbike_routes.report import text
from walkbike_routes.report.map import read_summary, site_map
from walkbike_routes.report.tables import _first, _read_places, _spots

VERSION = 1
FOLDER = "site"
PLACE_FILES = (("street", "exposure_streets.parquet"), ("crossing", "exposure_crossings.parquet"))
AS_PROVIDED = "Data used as provided by each source, without warranty."


class ExportError(ValueError):
    """A run that cannot be exported for a site."""


def export_site(out: Path, *, offline: bool = False) -> Path:
    """Write ``site/site.json`` and ``site/map.html`` for a finished run; return the JSON path."""
    manifest = json.loads((out / "manifest.json").read_text())
    settings = manifest.get("settings") or {}
    site = settings.get("site") or {}
    if not site.get("publish"):
        raise ExportError(
            "site.publish is not set in the study config: a study is exported for a public "
            "site only once its author sets it (see docs/site-export.md)"
        )
    summary = read_summary(out)
    # Only files this run wrote: an earlier run into the same folder, perhaps
    # one not meant to be published, can leave others behind.
    listed = {out / name for name in manifest["files"]}
    if summary.empty:
        raise ExportError("the run has no destinations to export")
    folder = out / FOLDER
    folder.mkdir(exist_ok=True)
    (folder / "map.html").write_text(site_map(out, offline=offline))
    found = {
        "version": VERSION,
        "study": manifest.get("study"),
        "city": site.get("city"),
        "built": str(manifest.get("written", ""))[:10],
        "draft": True,
        "synthetic": bool(manifest.get("synthetic")),
        "destinations": [
            {"id": str(d["id"]), "name": str(d["name"]), "kind": d.get("category")}
            for d in settings.get("destinations", [])
        ],
        "priority": priority(out, summary, listed),
        "credits": [*manifest.get("sources", []), AS_PROVIDED],
        "files": {"map": "map.html"},
    }
    path = folder / "site.json"
    path.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n")
    return path


def priority(out: Path, summary: pd.DataFrame, listed: set[Path]) -> list[dict[str, Any]]:
    """The priority places of each mode's main route model, worst first.

    With several destinations these are the joint lists, every destination's
    routes added up; with one, that destination's own.  Only ``listed`` files,
    the ones the current run wrote, are read.
    """
    together = out / ALL_DESTINATIONS
    first = str(summary.destination_id.iloc[0])
    found: list[dict[str, Any]] = []
    for mode in ("walk", "bike"):
        rows = summary[summary["mode"].astype(str).eq(mode)]
        if rows.empty:
            continue
        run = f"{mode}-{rows.preset.iloc[0]}"
        joint = any(together / run / name in listed for _, name in PLACE_FILES)
        base = together if joint else out / first
        places: list[tuple[float, dict[str, Any]]] = []
        for kind, name in PLACE_FILES:
            path = base / run / name
            if path not in listed:
                continue
            table = _first(_read_places(path))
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
