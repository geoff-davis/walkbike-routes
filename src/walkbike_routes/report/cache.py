"""Saved scoring and page data, so drawing the pages again after a change to the map
template takes seconds, not the minutes the figures take to work out.

What a rebuild works out (the lists :func:`~walkbike_routes.report.scoring.score`
makes and each map's page data) is saved in ``<run>/.render-cache/<key>/``.  The
key is a fingerprint of everything those figures come from: the run's own files
(its manifest, and the name, size and time of each file it lists) and every file
of this package except the page templates, which only draw them.  So a change to
the map template, its styles or its script reuses the saved figures, and any other
change to the code, a preset or the run works them out again.  ``fresh`` always
works them out again.

Only the current key's folder is kept: a new one replaces any other.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from walkbike_routes.report.scoring import Scored, score

FOLDER = ".render-cache"
# Files that only draw the figures: a change to them keeps the saved ones.
DRAWING_ONLY = ("report/map.html", "report/guide/")


def code_fingerprint() -> str:
    """A hash of every file of the package that the figures can depend on."""
    root = _package()
    digest = hashlib.sha256()
    for path in sorted(_files(root)):
        name = path.relative_to(root).as_posix()
        if "__pycache__" in name or name.startswith(DRAWING_ONLY):
            continue
        digest.update(name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def _package() -> Path:
    return Path(str(resources.files("walkbike_routes")))


def _files(root: Path) -> list[Path]:
    return [p for p in root.rglob("*") if p.is_file()]


def run_fingerprint(out: Path) -> str:
    """A hash of the run's manifest and the name, size and time of each file it lists."""
    manifest = (out / "manifest.json").read_bytes()
    digest = hashlib.sha256(manifest)
    for name in sorted(json.loads(manifest)["files"]):
        path = out / name
        stat = path.stat() if path.exists() else None
        digest.update(f"{name}\0{stat and stat.st_size}\0{stat and stat.st_mtime_ns}\0".encode())
    return digest.hexdigest()


class RenderCache:
    """The saved figures of one run, for the code and run files as they are now."""

    def __init__(self, out: Path, *, fresh: bool = False) -> None:
        self.out = out
        self.fresh = fresh
        key = hashlib.sha256((code_fingerprint() + run_fingerprint(out)).encode()).hexdigest()
        self.folder = out / FOLDER / key[:20]
        self._scored: Scored | None = None
        # What this rebuild has already read or worked out, by name.
        self._held: dict[str, Any] = {}

    def scored(self, manifest: dict[str, Any] | None = None) -> Scored:
        """The run's lists: saved ones if there are any for this key, else worked out."""
        if self._scored is None:
            self._scored = self._load_scored() if not self.fresh else None
            if self._scored is None:
                self._scored = score(self.out, manifest)
                self._save_scored(self._scored)
        return self._scored

    def data(self, name: str, compute: Callable[[], Any]) -> Any:
        """Page data called ``name``: saved if there is any for this key, else worked out."""
        if name not in self._held:
            path = self.folder / "pages" / f"{name}.json"
            if not self.fresh and path.exists():
                self._held[name] = json.loads(path.read_text())
            else:
                found = compute()
                self._write(path, json.dumps(found, separators=(",", ":"), allow_nan=False))
                # Held as read back, so this rebuild draws what the next one will.
                self._held[name] = json.loads(path.read_text())
        return self._held[name]

    def _load_scored(self) -> Scored | None:
        index = self.folder / "scored" / "index.json"
        if not index.exists():
            return None
        found: dict[Path, Any] = {}
        for i, (relative, geo) in enumerate(json.loads(index.read_text())):
            path = self.folder / "scored" / f"{i}.parquet"
            found[self.out / relative] = gpd.read_parquet(path) if geo else pd.read_parquet(path)
        return found

    def _save_scored(self, scored: Scored) -> None:
        self._claim()
        staging = Path(tempfile.mkdtemp(dir=self.folder))
        names = []
        for i, (path, table) in enumerate(scored.items()):
            table.to_parquet(staging / f"{i}.parquet")
            geo = isinstance(table, gpd.GeoDataFrame)
            names.append([path.relative_to(self.out).as_posix(), geo])
        (staging / "index.json").write_text(json.dumps(names))
        target = self.folder / "scored"
        shutil.rmtree(target, ignore_errors=True)
        staging.rename(target)

    def _write(self, path: Path, text: str) -> None:
        self._claim()
        path.parent.mkdir(parents=True, exist_ok=True)
        staging = path.with_name(path.name + ".part")
        staging.write_text(text)
        staging.replace(path)

    def _claim(self) -> None:
        """Make this key's folder, and remove any other key's."""
        if self.folder.exists():
            return
        for other in (self.out / FOLDER).glob("*") if (self.out / FOLDER).exists() else []:
            if other.is_dir() and other != self.folder:
                shutil.rmtree(other)
        self.folder.mkdir(parents=True)
