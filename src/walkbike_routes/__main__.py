"""Run a study: ``walkbike-routes run --config config/demo.yaml --out output/demo``.

``run`` builds the study's layers, runs every destination, mode and preset,
and writes the outputs with a manifest, a map per destination
(``<out>/<destination>/map.html``) and a report of tables and method
(``<out>/report.md`` and ``report.html``).  A real area is read from public
data, cached under ``--data`` (by default ``data/raw/<study>``).  ``report``
writes the maps and the report again from a finished run's outputs.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import logging
import os
import re
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

from walkbike_routes import __version__, demo, layers, network_flows
from walkbike_routes import config as settings
from walkbike_routes import study as study_runs
from walkbike_routes.demo import Town
from walkbike_routes.download import geofabrik
from walkbike_routes.download.area import AreaError
from walkbike_routes.download.http import DownloadError
from walkbike_routes.download.lodes import CREDIT as LODES_CREDIT
from walkbike_routes.outputs.manifests import git_provenance
from walkbike_routes.report import parallel, scoring
from walkbike_routes.report.cache import RenderCache
from walkbike_routes.report.map import build_maps
from walkbike_routes.report.site_export import ExportError, export_site
from walkbike_routes.report.tables import build_report
from walkbike_routes.report.text import DEMO_CREDIT

LAYERS = ("nodes", "links", "homes", "destinations", "access_points")
# Destinations routed at once by default: three, or fewer on a machine with fewer cores.
DEFAULT_JOBS = min(3, os.cpu_count() or 1)


def load_env_file(path: Path = Path(".env")) -> list[str]:
    """Set environment variables from ``path`` (``NAME=value`` lines) and return their names.

    A variable already set in the environment wins.  Blank lines and ``#``
    comments are skipped, ``export`` before a name is allowed, and matching
    quotes around a value are removed.  Values are never logged; a bad line
    is reported by its number only, since it may hold a key.
    """
    if not path.is_file():
        return []
    names: list[str] = []
    for number, raw in enumerate(path.read_text().splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, value = line.removeprefix("export ").partition("=")
        name, value = name.strip(), value.strip()
        if not sep or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            raise settings.ConfigError(f"{path}: line {number} is not NAME=value")
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        if name not in os.environ:
            os.environ[name] = value
            names.append(name)
    return names


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="walkbike-routes", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="run a study and write its outputs and maps")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--out", type=Path, default=Path("output"))
    run.add_argument("--data", type=Path, help="where downloads are cached")
    run.add_argument("--no-map", action="store_true", help="skip the maps")
    run.add_argument(
        "--no-local",
        action="store_true",
        help="ignore the config's private .local.yaml layers (a public-data run)",
    )
    run.add_argument(
        "--refresh-osm",
        action="store_true",
        help="download OpenStreetMap again instead of using the saved extract",
    )
    run.add_argument(
        "--rerun",
        action="store_true",
        help="work the routes out again even when the folder holds a finished run and "
        "nothing that affects its routes has changed",
    )
    run.add_argument(
        "--jobs",
        type=int,
        default=DEFAULT_JOBS,
        help="destinations routed at once, in separate processes (each needs its own memory);"
        f" {DEFAULT_JOBS} by default",
    )
    report = commands.add_parser("report", help="write the maps and report from a finished run")
    report.add_argument("--out", type=Path, required=True, help="the run's output folder")
    report.add_argument(
        "--site",
        action="store_true",
        help="write site/ too, as site-export does, from the same scoring (about half the "
        "time of running both)",
    )
    export = commands.add_parser(
        "site-export",
        help="write site/ in a finished run's folder for a public site (docs/site-export.md)",
    )
    export.add_argument("--out", type=Path, required=True, help="the run's output folder")
    for command in (report, export):
        command.add_argument(
            "--crash-layers",
            action="store_true",
            help="keep the run's crash layers on the exported maps, as site.crash_layers in the "
            "study config does (for a run finished before that setting)",
        )
    for command in (run, report, export):
        command.add_argument(
            "--offline", action="store_true", help="build the map library into each map"
        )
    for command in (report, export):
        command.add_argument(
            "--jobs",
            type=_jobs,
            default=parallel.DEFAULT_JOBS,
            help="destinations worked out at once, in separate processes (each holds its own "
            f"copy of the run's streets and homes); {parallel.DEFAULT_JOBS} by default, 1 for "
            "one process",
        )
        command.add_argument(
            "--fresh",
            action="store_true",
            help="work every figure out again, not from those saved in the run's "
            ".render-cache/ (they are reused only when the code and run are unchanged)",
        )
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    # httpx logs full request URLs, keys included, at INFO.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    if args.command in ("report", "site-export"):
        if not (args.out / "manifest.json").exists():
            parser.exit(2, f"{args.out}: no manifest.json; is this a run's output folder?\n")
        try:
            scoring.check_format(json.loads((args.out / "manifest.json").read_text()))
            if args.command == "report":
                if args.crash_layers and not args.site:
                    parser.exit(2, "--crash-layers: only with --site, for the site's maps\n")
                site = {"crash_layers": args.crash_layers} if args.site else None
                cache = RenderCache(args.out, fresh=args.fresh)
                _write_reports(
                    args.out, maps=True, offline=args.offline, site=site, cache=cache,
                    jobs=args.jobs,
                )  # fmt: skip
            else:
                written = export_site(
                    args.out,
                    offline=args.offline,
                    crash_layers=args.crash_layers,
                    cache=RenderCache(args.out, fresh=args.fresh),
                    jobs=args.jobs,
                )
                logging.info("wrote %s", written)
        except (ExportError, scoring.OldRunError, settings.ConfigError) as err:
            parser.exit(2, f"{args.out}: {err}\n")
        return
    try:
        loaded = load_env_file()  # keys such as CENSUS_API_KEY
    except settings.ConfigError as err:
        parser.exit(2, f"{err}\n")
    if loaded:
        logging.info("settings from .env: %s", ", ".join(loaded))
    try:
        study = settings.load(args.config, local=not args.no_local)
    except settings.ConfigError as err:
        parser.exit(2, f"{args.config}: {err}\n")
    if study.local_source is not None:
        logging.info("local layers: added from %s", study.local_source.name)
    if study.area.source != "demo":
        named = ", ".join(layer.name or layer.file.name for layer in study.local_layers)
        logging.info("local layers: %s", named or "none; OpenStreetMap only")
    try:
        if args.jobs < 1:
            parser.exit(2, "--jobs: expected 1 or more\n")
        written = build(
            study,
            args.out,
            args.data,
            refresh_osm=args.refresh_osm,
            workers=args.jobs,
            rerun=args.rerun,
        )
    except (settings.ConfigError, AreaError, DownloadError) as err:
        parser.exit(2, f"{args.config}: {err}\n")
    logging.info("wrote %s", written)
    _write_reports(args.out, maps=not args.no_map, offline=args.offline)


def _jobs(value: str) -> int:
    """``--jobs``: a whole number, 1 or more."""
    try:
        jobs = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a whole number, not {value!r}") from None
    if jobs < 1:
        raise argparse.ArgumentTypeError(f"expected 1 or more, not {jobs}")
    return jobs


def _write_reports(
    out: Path,
    *,
    maps: bool,
    offline: bool,
    site: dict[str, bool] | None = None,
    cache: RenderCache | None = None,
    jobs: int = 1,
) -> None:
    """The maps and report; with ``site``, the site export too, from the same scoring.
    With ``cache``, from the run's saved figures where they are still current; ``jobs``
    destinations are worked out at once."""
    if not _has_destinations(out):
        if site is not None:  # as site-export says it
            raise ExportError("the run has no destinations to export")
        logging.info("no destinations of the study's own: no maps or report")
        return
    # The risk lists and overlap, worked out once for the maps and the report.
    manifest = json.loads((out / "manifest.json").read_text())
    scored = (
        cache.scored(manifest, jobs=jobs)
        if cache is not None
        else scoring.score(out, manifest, jobs=jobs)
    )
    paths = build_maps(out, offline=offline, scored=scored, cache=cache, jobs=jobs) if maps else []
    for path in [*paths, *build_report(out, scored=scored)]:
        logging.info("wrote %s", path)
    if site is not None:
        written = export_site(out, offline=offline, scored=scored, cache=cache, jobs=jobs, **site)
        logging.info("wrote %s", written)


def _has_destinations(out: Path) -> bool:
    """Whether a run routed to any destination of its own (network flows alone have none)."""
    try:
        return not pd.read_csv(out / "summary.csv").empty
    except pd.errors.EmptyDataError:
        return False


def build(
    study: settings.Study,
    out: Path,
    data: Path | None = None,
    *,
    refresh_osm: bool = False,
    workers: int = 1,
    rerun: bool = False,
) -> Path:
    """Write the study's layers to ``out`` and return the manifest's path.

    ``refresh_osm`` removes the saved OpenStreetMap extract first, so the
    streets are downloaded again.  ``workers`` destinations are routed at once.

    When ``out`` holds a finished run and nothing that affects its routes has
    changed (:func:`_kept`), the routes and lists are kept and only what is
    drawn is written again: the outlines, the crash layers and the settings a
    map or a site export reads.  ``rerun`` works them out again regardless.
    """
    before = _finished(out)
    if study.area.source == "demo":
        town = _demo_town(study)
        crs = study.crs or demo.CRS
    else:
        if study.synthetic:
            raise settings.ConfigError("a real area is not made up: remove synthetic: true")
        missing = settings.missing_files(study)
        if missing:  # before any download: a typo should not cost a long wait
            raise settings.ConfigError("; ".join(missing))
        cache = data or Path("data/raw") / _slug(study.study)
        if refresh_osm and study.area.osm_file is not None:
            raise settings.ConfigError(
                "--refresh-osm: area.osm_file names the streets to use; nothing is downloaded"
            )
        if refresh_osm:
            removed = geofabrik.forget(cache)
            logging.info("streets: removed %d saved OpenStreetMap file(s)", len(removed))
        town = layers.build(study, cache)
        crs = str(town.links.crs.to_string()) if town.links.crs else ""
    out.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    jobs = town.jobs.to_crs(crs) if town.jobs is not None else None
    town = dataclasses.replace(
        town, **{name: getattr(town, name).to_crs(crs) for name in LAYERS}, jobs=jobs
    )
    for name in LAYERS:
        layer: gpd.GeoDataFrame = getattr(town, name)
        if name == "destinations":
            # Which nearest group each shares its homes with, so pages can say how
            # its homes were chosen; empty for one with its own area or none.
            group = {d.id: d.nearest or "" for d in study.destinations}
            layer = layer.assign(
                nearest_group=[group.get(i, "") for i in layer.destination_id.astype(str)]
            )
        path = out / f"{name}.parquet"
        layer.to_parquet(path)
        files[path.name] = _sha256(path)
    # An earlier run's outlines may be private: a run without them removes the file.
    drawn = layers.outlines(study, crs) if study.area.source != "demo" else None
    if drawn is not None and not drawn.empty:
        drawn.to_parquet(out / "outlines.parquet")
        files["outlines.parquet"] = _sha256(out / "outlines.parquet")
    else:
        (out / "outlines.parquet").unlink(missing_ok=True)
    # Likewise the crash layers (another model's forecast, and police
    # records), drawn within the streets' extent; the records only near the
    # destinations' own areas, where every destination has one.
    extent = box(*town.links.total_bounds)
    near = crash_area(study, crs, extent)
    for name, layer in [
        ("crash_forecast.parquet", layers.crash_forecast(study, crs, extent)),
        ("recorded_crashes.parquet", layers.recorded_crashes(study, crs, near)),
    ]:
        if not layer.empty:
            layer.to_parquet(out / name)
            files[name] = _sha256(out / name)
        else:
            (out / name).unlink(missing_ok=True)
    if jobs is not None:
        jobs.to_parquet(out / "jobs.parquet")
        files["jobs.parquet"] = _sha256(out / "jobs.parquet")
    areas = _areas(study, crs)
    kept, why = ({}, "--rerun") if rerun else _kept(before, study, crs, files, areas, out)
    if kept and before is not None:
        routes = before.get("routes_from") or {
            key: before.get(key) for key in ("written", "version", "git_commit", "git_dirty")
        }
        logging.info(
            "routes: kept from the run of %s; nothing that affects them has changed",
            routes.get("written"),
        )
        now = {"version": __version__, **_code()}
        if any(routes.get(key) != now.get(key) for key in ("version", "git_commit")):
            # A change of version is not a change of data: say so, and how to ask.
            logging.info(
                "routes: they were worked out by version %s%s; use --rerun if this "
                "version works routes out differently",
                routes.get("version"),
                f" ({str(routes['git_commit'])[:7]})" if routes.get("git_commit") else "",
            )
        files.update(kept)
    else:
        routes = None
        if before is not None:
            logging.info("routes: worked out again (%s)", why)
        for path in [
            *study_runs.analyze(study, town, out, workers=workers),
            *network_flows.analyze(study, town, out),
        ]:
            files[str(path.relative_to(out))] = _sha256(path)
    manifest = {
        "run_format": scoring.RUN_FORMAT,
        "study": study.study,
        "synthetic": study.synthetic,
        "written": datetime.now(UTC).isoformat(timespec="seconds"),
        "version": __version__,
        **_code(),
        "python": sys.version.split()[0],
        "packages": _packages(),
        "config": _sha256(study.source) if study.source else None,
        # The private .local.yaml beside the config, when the run used one.
        "local_config": _sha256(study.local_source) if study.local_source else None,
        "settings": _plain(study),
        "inputs": {
            where: {"file": path.name, "sha256": _sha256(path)}
            for where, path in settings.named_files(study)
            if path.is_file()  # a folder dataset is named in the settings but not hashed
        },
        "data": town.sources,
        "crs": crs,
        "sources": sources(study, town),
        "local_layers": [
            {"kind": layer.kind, "name": layer.name or layer.file.name}
            for layer in study.local_layers
        ],
        # The rules as this run worked them out, and the config's own settings,
        # which the report applies to the defaults of its day.
        "exposure": study.exposure.as_dict(),
        "exposure_overrides": _plain(study.exposure_overrides),
        # A checksum of the area each destination takes its homes from, as read.
        "areas": areas,
        "files": files,
        # When the routes were kept from an earlier run: when and by what code they
        # were worked out.  The fields above are then of the run that kept them.
        **({"routes_from": routes} if routes else {}),
    }
    path = out / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return path


# Settings that change only what is drawn or published, never a route, a flow or
# a list: a run that differs in these alone keeps the folder's routes.
DRAWN_SETTINGS = frozenset(
    {
        "site", "map", "crash_forecast", "crash_forecast_years", "recorded_crashes",
        "crash_parties", "source", "local_source",
    }
)  # fmt: skip
# Layers a run writes for its maps alone.
DRAWN_FILES = frozenset({"outlines.parquet", "crash_forecast.parquet", "recorded_crashes.parquet"})
# The layers the routes are worked out from.
ROUTED_FILES = frozenset({*(f"{name}.parquet" for name in LAYERS), "jobs.parquet"})


def _routed(recorded: Mapping[str, Any]) -> dict[str, Any]:
    """A run's settings as its manifest holds them, without what is only drawn:
    :data:`DRAWN_SETTINGS` and each destination's outline that does not limit
    whose homes count.
    """
    kept = {key: value for key, value in recorded.items() if key not in DRAWN_SETTINGS}
    destinations = kept.get("destinations")
    if isinstance(destinations, list):
        kept["destinations"] = [
            {**d, "outline": None}
            if isinstance(d, dict)
            and isinstance(d.get("outline"), dict)
            and d["outline"].get("limits") is False
            else d
            for d in destinations
        ]
    return kept


CRASH_MARGIN_M = 500.0  # recorded crashes this far outside the destinations' areas are drawn


def crash_area(study: settings.Study, crs: str, extent: BaseGeometry) -> BaseGeometry:
    """Where recorded crashes are drawn: within ``extent``, and within
    ``CRASH_MARGIN_M`` of the destinations' own areas (``study.served_area``)
    when every destination has one.  Without that, a study's streets, which
    reach a time limit past every destination, would draw the crashes of
    neighbouring places the study does not cover.  ``crs`` is in metres.
    """
    found = [study_runs.served_area(d, crs) for d in study.destinations]
    if not found or any(area is None for area in found):
        return extent
    return shapely.union_all(found).buffer(CRASH_MARGIN_M).intersection(extent)


def _areas(study: settings.Study, crs: str) -> dict[str, str]:
    """A checksum of the area each destination takes its homes from, by its id:
    the shape the routes are worked out with (``study.served_area``), whatever
    kind of file holds it.  A destination that takes every home in reach has none.
    """
    found = {d.id: study_runs.served_area(d, crs) for d in study.destinations}
    return {
        key: hashlib.sha256(shapely.to_wkb(area)).hexdigest()
        for key, area in found.items()
        if area is not None
    }


def _finished(out: Path) -> dict[str, Any] | None:
    """The manifest of the finished run in ``out``, if there is one."""
    path = out / "manifest.json"
    if not path.is_file():
        return None
    try:
        found = json.loads(path.read_text())
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def _kept(
    before: Mapping[str, Any] | None,
    study: settings.Study,
    crs: str,
    files: Mapping[str, str],
    areas: Mapping[str, str],
    out: Path,
) -> tuple[dict[str, str], str]:
    """The route outputs of the finished run in ``out`` that this run may keep,
    with their checksums, or none and why the routes must be worked out again.

    They are kept only when everything the routes are worked out from is the
    same: every setting that affects a route (:func:`_routed`), the rules for
    the lists, the layers just written to ``files`` (streets, homes,
    destinations, their entrances, jobs), compared by checksum with the
    finished run's, and ``areas``, the area each destination takes its homes
    from (:func:`_areas`).  Each kept file must still be in the folder,
    unchanged.
    """
    if before is None:
        return {}, "the folder holds no finished run"
    if before.get("run_format") != scoring.RUN_FORMAT:
        return {}, "the folder's run was made by an older version"
    if before.get("crs") != crs:
        return {}, "the map projection changed"
    old = before.get("settings")
    new = json.loads(json.dumps(_plain(study)))
    if not isinstance(old, dict):
        return {}, "the folder's run records no settings"
    old, new = _routed(old), _routed(new)
    for key in sorted(set(old) | set(new)):
        if old.get(key) != new.get(key):
            return {}, f"the setting {key} changed"
    if before.get("exposure") != json.loads(json.dumps(study.exposure.as_dict())):
        return {}, "the rules for the priority lists changed"
    # The files the config names reach the routes in two ways.  Streets, local
    # layers, overrides and boundaries are read to build the layers, which are
    # compared below as written.  A destination's serves area or limiting
    # outline is read again when the routes are worked out, so what was read is
    # compared: not the file, whose checksum misses a shapefile's attribute
    # table, a folder of files and the features a ``where`` picks.
    known = before.get("areas", {})
    if known != areas:
        if not isinstance(known, dict) or not known:
            return {}, "the folder's run does not record the areas its destinations take homes from"
        changed = sorted(i for i in set(known) | set(areas) if known.get(i) != areas.get(i))
        return {}, f"the area destination {changed[0]!r} takes its homes from changed"
    was = before.get("files")
    if not isinstance(was, dict):
        return {}, "the folder's run lists no files"
    for name in sorted(ROUTED_FILES & (set(was) | set(files))):
        if was.get(name) != files.get(name):
            return {}, f"{name} changed"
    kept = {
        str(name): str(digest)
        for name, digest in was.items()
        if name not in ROUTED_FILES and name not in DRAWN_FILES
    }
    if not kept:
        return {}, "the folder's run has no routes"
    for name, digest in kept.items():
        path = out / name
        if not path.is_file() or _sha256(path) != digest:
            return {}, f"{name} is missing or was changed"
    return kept, ""


def sources(study: settings.Study, town: Town) -> list[str]:
    """Credit lines for the data a run used, as maps and reports print them."""
    if study.area.source == "demo":
        return [DEMO_CREDIT]
    found = [
        "Streets: \u00a9 OpenStreetMap contributors (ODbL)",
        "Population: US Census Bureau, 2020 Census, Demographic and Housing Characteristics",
    ]
    if "building_source" in town.homes:
        buildings = sorted({str(s) for s in town.homes.building_source.dropna() if str(s)})
        if buildings:
            found.append(
                f"Home locations: {', '.join(buildings)} buildings, \u00a9 OpenStreetMap "
                "contributors, Overture Maps Foundation (ODbL)"
            )
    if "traffic_aadt_source" in town.links:
        counts = sorted({str(s) for s in town.links.traffic_aadt_source.dropna() if str(s)})
        if counts:
            found.append(f"Traffic counts: {', '.join(counts)} (each state DOT, via FHWA)")
    if town.jobs is not None:
        found.append(LODES_CREDIT)
    if "elevation_m" in town.nodes and town.nodes.elevation_m.notna().any():
        found.append("Elevation: USGS 3D Elevation Program")
    for layer in study.local_layers:
        credit = f" ({layer.credit})" if layer.credit else ""
        found.append(f"Local {layer.kind}: {layer.name or layer.file.name}{credit}")
    for destination in study.destinations:
        if destination.outline is not None:
            drawn = destination.outline
            found.append(f"{drawn.name}, {destination.name}: {drawn.credit or drawn.file.name}")
        if destination.serves is not None:
            found.append(f"Homes counted, {destination.name}: {destination.serves.name}")
    return found


def _demo_town(study: settings.Study) -> Town:
    if not study.synthetic:
        raise settings.ConfigError("the demo area is made up: set synthetic: true")
    town = demo.build()
    if study.network_flows is not None:
        town = dataclasses.replace(town, jobs=demo.jobs())
    known = set(town.destinations.destination_id)
    unknown = [d.id for d in study.destinations if d.id not in known]
    if unknown:
        raise settings.ConfigError(
            f"destination {unknown[0]!r} is not in the demo town ({', '.join(sorted(known))})"
        )
    return town


def _code() -> dict[str, Any]:
    """The commit the code ran from, when it ran from a git checkout."""
    root = Path(__file__).resolve().parents[2]
    if not (root / ".git").exists():
        return {}
    found = git_provenance(root)
    return {"git_commit": found["git_commit"], "git_dirty": found["git_dirty"]}


def _packages() -> dict[str, str]:
    """The version of each package this one needs, as installed."""
    needed = {
        re.split(r"[\s;<>=!~\[(]", line, maxsplit=1)[0]
        for line in metadata.requires("walkbike-routes") or []
        if "extra ==" not in line
    }
    versions: dict[str, str] = {}
    for name in sorted(needed):
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return versions


def _plain(value: Any) -> Any:
    """Settings as plain values for the manifest; a file is given by its name alone."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    if isinstance(value, Path):
        return value.name
    return value


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "study"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    main()
