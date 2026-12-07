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
import io
import json
import logging
import os
import re
import shutil
import stat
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
    """The saved figures of one run, for the code and run files as they are now.

    Anything wrong with the saved figures (a missing or changed file, a link where
    a folder should be, a folder this package did not make) means working the
    figures out again from the run, never an error: each saved file carries a
    hash of its contents, nothing is read or written through a link, and only
    folders holding the cache's mark are ever written to or removed.
    """

    def __init__(self, out: Path, *, fresh: bool = False) -> None:
        self.out = out
        self.fresh = fresh
        key = hashlib.sha256((code_fingerprint() + run_fingerprint(out)).encode()).hexdigest()
        self.root = out / FOLDER
        self.folder = self.root / key[:KEY_LENGTH]
        # Saved files' hashes start from the whole key: one from another key, or edited
        # by hand, does not match.
        self._key = key
        self.usable = _plain_folder(self.root) and (not _exists(self.folder) or _owned(self.folder))
        if not self.usable:
            logging.warning(
                "%s is not a folder this package made: working every figure out, saving none",
                self.folder,
            )
        self._scored: Scored | None = None
        # The page data this rebuild has worked out and saved: read back from the saved
        # file when asked again, even with ``fresh``, rather than held in memory.
        self._written: set[str] = set()

    def scored(self, manifest: dict[str, Any] | None = None, *, jobs: int = 1) -> Scored:
        """The run's lists: saved ones if there are any for this key, else worked out
        (``jobs`` destinations at once)."""
        if self._scored is None:
            if self.usable and not self.fresh:
                self._scored = self._load_scored()
            if self._scored is None:
                self._scored = score(self.out, manifest, jobs=jobs)
                self._saving(lambda: self._save_scored(self._scored or {}))
        return self._scored

    def data(self, name: str, compute: Callable[[], Any]) -> Any:
        """Page data called ``name`` (an object, or None): saved if there is any for
        this key, else worked out."""
        # A bounded file name, whatever the length of the destination's ID.
        path = self.folder / "pages" / f"{hashlib.sha256(name.encode()).hexdigest()[:32]}.json"
        if self.usable and (name in self._written or not self.fresh):
            text = self._read_checked(path)
            if text is not None:
                found = _json(text)
                if isinstance(found, dict) and found.get("name") == name:
                    page = found.get("data")
                    if page is None or isinstance(page, dict):
                        return page
        page = compute()
        text = json.dumps({"name": name, "data": page}, separators=(",", ":"), allow_nan=False)
        if self._saving(lambda: self._write_checked(path, text)):
            self._written.add(name)
        # As read back, so this rebuild draws what the next one will.
        return json.loads(text)["data"]

    def _saving(self, save: Callable[[], None]) -> bool:
        """Run ``save``; on a file system error, stop using the cache for this rebuild."""
        if not self.usable:
            return False
        try:
            save()
        except OSError as error:
            logging.warning("could not save figures in %s (%s): saving none", self.root, error)
            self.usable = False
            return False
        return True

    def _load_scored(self) -> Scored | None:
        """The saved lists, or None if any part of them is missing, changed or unreadable."""
        text = self._read_checked(self.folder / "scored" / "index.json")
        index = _json(text) if text is not None else None
        if not (isinstance(index, dict) and isinstance(index.get("tables"), list)):
            return None
        found: dict[Path, Any] = {}
        try:
            for i, entry in enumerate(index["tables"]):
                relative, geo, digest = entry
                place = Path(relative)
                if place.is_absolute() or ".." in place.parts or not isinstance(geo, bool):
                    return None
                path = self.folder / "scored" / f"{i}.parquet"
                data = _read_regular(path) if self._inside(path) else None
                if data is None or hashlib.sha256(data).hexdigest() != digest:
                    return None
                buffer: Any = io.BytesIO(data)
                found[self.out / place] = (
                    gpd.read_parquet(buffer) if geo else pd.read_parquet(buffer)
                )
        except (OSError, ValueError, TypeError) as error:
            logging.info("saved lists unreadable (%s): working them out again", error)
            return None
        return found

    def _save_scored(self, scored: Scored) -> None:
        self._claim()
        staging = Path(tempfile.mkdtemp(dir=self.folder))  # a new, empty folder of its own
        tables = []
        for i, (path, table) in enumerate(scored.items()):
            buffer = io.BytesIO()
            table.to_parquet(buffer)
            (staging / f"{i}.parquet").write_bytes(buffer.getvalue())
            geo = isinstance(table, gpd.GeoDataFrame)
            digest = hashlib.sha256(buffer.getvalue()).hexdigest()
            tables.append([path.relative_to(self.out).as_posix(), geo, digest])
        text = json.dumps({"tables": tables})
        (staging / "index.json").write_text(self._checked(text))
        target = self.folder / "scored"
        if target.is_symlink() or (target.exists() and not target.is_dir()):
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)  # inside this package's own marked folder
        staging.rename(target)

    def _read_checked(self, path: Path) -> str | None:
        """A saved file's text, or None if it is missing, a link, or not as saved."""
        data = _read_regular(path) if self._inside(path) else None
        if data is None:
            return None
        try:
            digest, _, text = data.decode().partition("\n")
        except ValueError:
            return None
        return text if self._checked(text) == f"{digest}\n{text}" else None

    def _write_checked(self, path: Path, text: str) -> None:
        """Save ``text`` with its hash, through a new file in a checked folder."""
        self._claim()
        if not _exists(path.parent):
            path.parent.mkdir()
        if not self._inside(path):
            raise OSError(f"{path.parent} is not a plain folder")
        handle, staging = tempfile.mkstemp(dir=path.parent, suffix=".part")
        with os.fdopen(handle, "w") as file:
            file.write(self._checked(text))
        os.replace(staging, path)  # replaces a link at ``path`` itself, not what it points to

    def _checked(self, text: str) -> str:
        """``text`` after a first line holding its hash, begun from this cache's key."""
        return hashlib.sha256(f"{self._key}\n{text}".encode()).hexdigest() + "\n" + text

    def _inside(self, path: Path) -> bool:
        """Whether ``path`` is in this package's key folder, with every folder from the
        cache's root down to it a real one, not a link."""
        folders = [path.parent, *path.parent.parents]
        if self.folder not in folders or not _owned(self.folder):
            return False
        below_root = folders[: folders.index(self.folder) + 2]  # up to the root itself
        return all(_plain_folder(f) for f in below_root)

    def _claim(self) -> None:
        """Make this key's folder, and remove other keys' folders this package made:
        only plain folders named as a key and holding its mark, nothing else."""
        if not _plain_folder(self.root):
            raise OSError(f"{self.root} is not a plain folder")
        if _exists(self.folder):
            if not _owned(self.folder):
                raise OSError(f"{self.folder} is not this package's")
            return
        self.root.mkdir(exist_ok=True)
        for other in self.root.iterdir():
            if _KEY.fullmatch(other.name) and _owned(other):
                shutil.rmtree(other)
        self.folder.mkdir()
        (self.folder / MARK).write_text("saved figures of walkbike-routes; safe to delete\n")


def _exists(path: Path) -> bool:
    return path.is_symlink() or path.exists()


def _plain_folder(path: Path) -> bool:
    """A real folder, or nothing yet: not a link, and not a file."""
    return not path.is_symlink() and (path.is_dir() or not path.exists())


def _owned(folder: Path) -> bool:
    """A real folder holding the cache's mark as a real file."""
    mark = folder / MARK
    return not folder.is_symlink() and folder.is_dir() and not mark.is_symlink() and mark.is_file()


def _read_regular(path: Path) -> bytes | None:
    """A file's bytes, or None unless it is a regular file reached without a link:
    opened without following a link and without waiting (a pipe would block),
    then checked to be a regular file before anything is read."""
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            return None
        with os.fdopen(handle, "rb", closefd=False) as file:
            return file.read()
    except OSError:
        return None
    finally:
        os.close(handle)


def _json(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        return None
