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
import logging
import re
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
# Each key's folder is named by this many hex digits of the key and holds MARK.
KEY_LENGTH = 20
_KEY = re.compile(f"[0-9a-f]{{{KEY_LENGTH}}}")
MARK = "walkbike-routes-cache"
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
        self.root = out / FOLDER
        self.folder = self.root / key[:KEY_LENGTH]
        self.usable = _plain_folder(self.root) and _plain_folder(self.folder)
        if not self.usable:
            logging.warning(
                "%s is not a plain folder: working every figure out, saving none", self.root
            )
        self._scored: Scored | None = None
        # The page data this rebuild has worked out and saved: read back from the saved
        # file when asked again, even with ``fresh``, rather than held in memory.
        self._written: set[str] = set()

    def scored(self, manifest: dict[str, Any] | None = None) -> Scored:
        """The run's lists: saved ones if there are any for this key, else worked out."""
        if self._scored is None:
            self._scored = self._load_scored() if self.usable and not self.fresh else None
            if self._scored is None:
                self._scored = score(self.out, manifest)
                if self.usable:
                    self._save_scored(self._scored)
        return self._scored

    def data(self, name: str, compute: Callable[[], Any]) -> Any:
        """Page data called ``name``: saved if there is any for this key, else worked out."""
        if not self.usable:
            return compute()
        # A bounded file name, whatever the length of the destination's ID.
        path = self.folder / "pages" / f"{hashlib.sha256(name.encode()).hexdigest()[:32]}.json"
        if name in self._written or not self.fresh:
            found = _read_json(path)
            if found is not None:
                return found[1]
        text = json.dumps(compute(), separators=(",", ":"), allow_nan=False)
        self._write(path, text)
        self._written.add(name)
        # As read back, so this rebuild draws what the next one will.
        return json.loads(text)

    def _load_scored(self) -> Scored | None:
        """The saved lists, or None if any part of them is missing or unreadable."""
        index = _read_json(self.folder / "scored" / "index.json")
        if index is None:
            return None
        found: dict[Path, Any] = {}
        try:
            for i, (relative, geo) in enumerate(index[1]):
                path = self.folder / "scored" / f"{i}.parquet"
                found[self.out / relative] = (
                    gpd.read_parquet(path) if geo else pd.read_parquet(path)
                )
        except (OSError, ValueError, TypeError) as error:
            logging.info("saved lists unreadable (%s): working them out again", error)
            return None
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
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        staging.rename(target)

    def _write(self, path: Path, text: str) -> None:
        self._claim()
        path.parent.mkdir(parents=True, exist_ok=True)
        staging = path.with_name(path.name + ".part")
        staging.write_text(text)
        staging.replace(path)

    def _claim(self) -> None:
        """Make this key's folder, and remove other keys' folders this package made:
        only plain folders named as a key and holding its mark, nothing else."""
        if self.folder.exists():
            return
        if self.root.exists():
            for other in self.root.iterdir():
                if (
                    _KEY.fullmatch(other.name)
                    and _plain_folder(other)
                    and (other / MARK).is_file()
                    and not (other / MARK).is_symlink()
                ):
                    shutil.rmtree(other)
        self.folder.mkdir(parents=True)
        (self.folder / MARK).write_text("saved figures of walkbike-routes; safe to delete\n")


def _plain_folder(path: Path) -> bool:
    """A real folder, or nothing yet: not a link, and not a file."""
    return not path.is_symlink() and (path.is_dir() or not path.exists())


def _read_json(path: Path) -> tuple[bool, Any] | None:
    """(True, the file's JSON), or None if it is missing or unreadable."""
    try:
        return True, json.loads(path.read_text())
    except (OSError, ValueError):
        return None
