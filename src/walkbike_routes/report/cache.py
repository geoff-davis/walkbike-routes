"""Saved scoring and page data, so drawing the pages again after a change to the map
template takes seconds, not the minutes the figures take to work out.

What a rebuild works out is saved in two parts, each under its own key:

- the lists :func:`~walkbike_routes.report.scoring.score` makes, in
  ``<run>/.render-cache/scored-<key>/``, keyed on the run's own files (its
  manifest, and the name, size and time of each file it lists) and every file of
  this package except the page templates and the modules that only word and draw
  the lists (:data:`DISPLAY_ONLY`; see :func:`scoring_fingerprint`).  Lists are
  saved under that key only when worked out in a process of their own that
  loaded no display-only module; otherwise they are saved under a key on all the
  code, as the page data is;
- each map's page data, in ``<run>/.render-cache/<key>/``, keyed on the run's
  files and every file of this package except the page templates, which only
  draw them (:func:`code_fingerprint`).

So a change to the map template, its styles or its script reuses both; a change
to a display-only module, such as the report's wording, reuses the lists and
works the page data out again; and any other change to the code, a preset or the
run works both out again.  ``fresh`` always works both out again, and so does a
package holding a link or anything but plain files and folders, whose files
cannot all be hashed.

Only the current key's folder of each part is kept: a new one replaces any other
of the same part.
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
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

from walkbike_routes.report import parallel
from walkbike_routes.report.scoring import Scored, score

FOLDER = ".render-cache"
# Each key's folder is named by this many hex digits of the key and holds MARK:
# the page data's by the digits alone, the scored lists' after SCORED.
KEY_LENGTH = 20
_KEY = re.compile(f"[0-9a-f]{{{KEY_LENGTH}}}")
SCORED = "scored-"
_SCORED_KEY = re.compile(f"{SCORED}[0-9a-f]{{{KEY_LENGTH}}}")
MARK = "walkbike-routes-cache"
# Files that only draw the figures: a change to them keeps the saved ones.
DRAWING_ONLY = ("report/map.html", "report/guide/")
PACKAGE = "walkbike_routes"
# Modules that only word and draw the scored lists: a change to them keeps the
# saved lists, which are worked out without them (report/fill.py).
DISPLAY_ONLY = (
    "report/text.py",
    "report/tables.py",
    "report/map.py",
    "report/site_export.py",
    "__main__.py",
)


class UnhashablePackage(OSError):
    """A package file that cannot be hashed for certain: a link, or not a plain file."""


def code_fingerprint() -> str:
    """A hash of every file of the package that the figures can depend on."""
    return _hash(lambda name: True)


def scoring_fingerprint() -> str:
    """A hash of every file of the package the scored lists can depend on: all but
    :data:`DRAWING_ONLY` and :data:`DISPLAY_ONLY`.  Lists saved under it are only
    ever worked out in a process of their own that loads no display-only module
    (:mod:`walkbike_routes.report.fill`)."""
    return "scoring code\0" + _hash(lambda name: name not in DISPLAY_ONLY)


def _hash(chosen: Callable[[str], bool]) -> str:
    root = _package()
    digest = hashlib.sha256()
    for path in sorted(_files(root)):
        name = path.relative_to(root).as_posix()
        if "__pycache__" in name or name.startswith(DRAWING_ONLY) or not chosen(name):
            continue
        digest.update(name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def _dotted(name: str) -> str:
    """A module's dotted name, from its file's path in the package."""
    parts = [PACKAGE, *name.removesuffix(".py").split("/")]
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def display_modules() -> list[str]:
    """The dotted names of :data:`DISPLAY_ONLY`."""
    return [_dotted(name) for name in DISPLAY_ONLY]


def _package() -> Path:
    return Path(str(resources.files("walkbike_routes")))


def _files(root: Path) -> list[Path]:
    """Every file of the package, or :class:`UnhashablePackage` if it holds a link
    (to a file or a folder, which a walk would skip) or anything but plain files
    and folders."""
    if root.is_symlink():
        raise UnhashablePackage(f"{root} is a link")
    found = []

    def unlistable(error: OSError) -> None:
        raise UnhashablePackage(f"{error.filename} cannot be listed ({error.strerror})")

    # Does not follow links; a folder it cannot list stops it, not skipped.
    for folder, folders, files in os.walk(root, onerror=unlistable):
        for name in [*folders, *files]:
            path = Path(folder) / name
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                raise UnhashablePackage(f"{path} is a link")
            if name in files:
                if not stat.S_ISREG(mode):
                    raise UnhashablePackage(f"{path} is not a plain file")
                found.append(path)
    return found


def run_fingerprint(out: Path) -> str:
    """A hash of the run's manifest and the name, size and time of each file it lists."""
    manifest = (out / "manifest.json").read_bytes()
    digest = hashlib.sha256(manifest)
    for name in sorted(json.loads(manifest)["files"]):
        path = out / name
        stat = path.stat() if path.exists() else None
        digest.update(f"{name}\0{stat and stat.st_size}\0{stat and stat.st_mtime_ns}\0".encode())
    return digest.hexdigest()


@dataclass(frozen=True)
class _Part:
    """One part of the cache: the scored lists, or the page data."""

    key: str  # saved files' hashes start from it: one from another key does not match
    folder: Path  # named by the key's first digits
    names: re.Pattern[str]  # what this part's folders are named: only these are removed


def _list_part(root: Path, key: str) -> _Part:
    return _Part(key, root / f"{SCORED}{key[:KEY_LENGTH]}", _SCORED_KEY)


# How the process of its own ends (report/fill.py).
FILL_SAVED, FILL_DISPLAY = 0, 3


# The start of that process's code: an audit hook, the standard library only, set
# before anything of the package runs (``-m`` would run the package's __init__
# files first).  It records ``(event, module name or path)``; an open of a
# relative path is kept as such, since a folder's descriptor (``dir_fd``), which
# the event leaves out, may say where it is; an event it cannot read is kept as
# "unreadable".  Both count as touching display code (:func:`_display_touched`).
FILL_WATCH = """\
import os, sys
seen = []
def _hook(event, args, seen=seen, fspath=os.fspath, isabs=os.path.isabs, abspath=os.path.abspath):
    if event not in ("import", "open", "compile", "exec") or not args:
        return
    try:
        value = args[0]
        if event == "exec":
            value = getattr(value, "co_filename", "")
        elif event == "compile":
            value = args[1] if len(args) > 1 else ""
        if event != "import" and not isinstance(value, int):
            value = fspath(value)
            if event == "open" and not isabs(value):
                event = "relative open"
            else:
                value = abspath(value)
        seen.append((event, value))
    except Exception:
        seen.append(("unreadable", repr((event, args))))
sys.addaudithook(_hook)
"""
# The rest, once the hook is set.
FILL_RUN = """\
from walkbike_routes.report.fill import main
sys.exit(main(sys.argv[1:], seen))
"""


def fill_command(out: Path, key: str) -> list[str]:
    """The command that works out a run's lists in a process of its own, isolated
    from the environment, and saves them under ``key``."""
    code = FILL_WATCH + FILL_RUN
    # Absolute, so the child's ordinary reads of the run's own files are not
    # relative opens, which its hook counts as display reads (CK-11).
    return [sys.executable, "-I", "-c", code, str(out.absolute()), key, str(_package())]


def fill(
    out: Path,
    key: str,
    package: str,
    seen: list[tuple[str, Any]] | None = None,
    jobs: int = 1,
) -> int:
    """Work out a run's lists and save them under ``key`` (the narrow key); how the
    process should end.  Nothing is saved (:data:`FILL_DISPLAY`) if this process
    imports another copy of the package than ``package``, the one the key hashed,
    or if a display-only module was loaded, or its file read or run, while scoring:
    ``seen`` holds what the process's audit hook saw (:data:`FILL_WATCH`).

    With ``jobs`` above 1 the destinations are scored in worker processes, which
    this process's hook cannot see: each sets the same hook before its setup and
    sends back what it saw with each destination, and that counts as well."""
    if Path(package).resolve() != _package().resolve():
        logging.info("scoring apart imports %s, not %s", _package(), package)
        return FILL_DISPLAY
    parallel.audit_workers(FILL_WATCH)
    try:
        scored = score(out, jobs=jobs)
        in_workers = parallel.worker_events()
    finally:
        parallel.audit_workers(None)
    loaded = sorted(set(display_modules()) & set(sys.modules))
    touched = _display_touched([*(seen or []), *in_workers])
    if loaded or touched:
        logging.info("scoring apart used %s", ", ".join([*loaded, *touched][:1]))
        return FILL_DISPLAY
    cache = RenderCache.__new__(RenderCache)
    cache.out, cache.root, cache.fresh, cache.usable = out, out / FOLDER, False, True
    cache._save_scored(_list_part(cache.root, key), scored)
    return FILL_SAVED


def _display_touched(seen: list[tuple[str, Any]]) -> list[str]:
    """What, of the audit events ``seen``, touched a display-only module: an import
    of one, or an open, compile or run of its source or its compiled file.  An
    open of a relative path, which may be relative to any folder, and an event
    the hook could not read (:data:`FILL_WATCH`) count too."""
    root = _package().resolve()
    files = {(root / name).resolve() for name in DISPLAY_ONLY}
    names = display_modules()
    found = []
    for event, value in seen:
        if event in ("relative open", "unreadable"):
            found.append(f"{event} {value!r}")
            continue
        if event == "import":
            if any(value == n or str(value).startswith(f"{n}.") for n in names):
                found.append(str(value))
            continue
        if isinstance(value, int) or not value:
            continue  # a file already open, by number
        try:
            path = Path(os.path.realpath(os.fsdecode(value)))
        except (TypeError, ValueError):
            found.append(repr(value))  # a path that cannot be read: count it
            continue
        compiled = path.parent.name == "__pycache__" and any(
            path.parent.parent == f.parent and path.name.startswith(f"{f.stem}.") for f in files
        )
        if path in files or compiled:
            found.append(str(path))
    return found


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
        run = run_fingerprint(out)
        self.root = out / FOLDER
        try:
            code, scoring_code = code_fingerprint(), scoring_fingerprint()
            hashable = True
        except OSError as error:  # a link, an odd file, a folder or file it cannot read
            logging.warning("%s: working every figure out, saving none", error)
            code, scoring_code, hashable = "unhashable", "unhashable", False
        pages = hashlib.sha256((code + run).encode()).hexdigest()
        lists = hashlib.sha256((scoring_code + run).encode()).hexdigest()
        every = hashlib.sha256(("all code\0" + code + run).encode()).hexdigest()
        self._pages = _Part(pages, self.root / pages[:KEY_LENGTH], _KEY)
        # The lists under the key that leaves the display-only modules out, saved only
        # by a process that loaded none of them; else under a key on all the code.
        self._lists = _list_part(self.root, lists)
        self._every = _list_part(self.root, every)
        parts = (self._pages, self._lists, self._every)
        self.usable = _plain_folder(self.root) and all(
            not _exists(p.folder) or _owned(p.folder) for p in parts
        )
        if not self.usable:
            logging.warning(
                "%s is not a folder this package made: working every figure out, saving none",
                self.root,
            )
        self.usable = self.usable and hashable
        self._scored: Scored | None = None
        # The page data this rebuild has worked out and saved: read back from the saved
        # file when asked again, even with ``fresh``, rather than held in memory.
        self._written: set[str] = set()

    def scored(self, *, jobs: int = 1) -> Scored:
        """The run's lists: saved ones if there are any for this code and run, else
        worked out from the run's own manifest, which the keys hash, ``jobs``
        destinations at once.

        On a miss they are worked out in a process of their own and saved under the
        key that leaves the display-only modules out, if that process loaded none of
        them.  If it did, or failed, or with ``fresh``, they are worked out here and
        saved under the key on all the code."""
        if self._scored is None:
            if self.usable and not self.fresh:
                self._scored = self._load_scored(self._lists) or self._load_scored(self._every)
                if self._scored is None and self._score_apart(jobs):
                    self._scored = self._load_scored(self._lists)
            if self._scored is None:
                self._scored = score(self.out, jobs=jobs)
                self._saving(lambda: self._save_scored(self._every, self._scored or {}))
        return self._scored

    def _score_apart(self, jobs: int = 1) -> bool:
        """Work the lists out in a process of their own (``jobs`` destinations at once,
        its last argument), which saves them under the narrow key unless it or any of
        its workers loaded a display-only module; whether it saved them."""
        if not (
            _plain_folder(self.root)
            and (not _exists(self._lists.folder) or _owned(self._lists.folder))
        ):
            return False
        try:
            # Its output goes where this process's does, undecoded: only its status counts.
            done = subprocess.run([*fill_command(self.out, self._lists.key), str(jobs)])
        except OSError as error:
            logging.warning("could not start scoring apart (%s): scoring here", error)
            return False
        if done.returncode == FILL_SAVED:
            return True
        if done.returncode == FILL_DISPLAY:
            logging.info(
                "scoring apart reached display code or another copy of the package: "
                "scoring here, saving the lists under all code"
            )
        else:
            logging.warning("scoring apart failed (exit %s): scoring here", done.returncode)
        return False

    def data(self, name: str, compute: Callable[[], Any]) -> Any:
        """Page data called ``name`` (an object, or None): saved if there is any for
        this key, else worked out."""
        # A bounded file name, whatever the length of the destination's ID.
        path = (
            self._pages.folder / "pages" / f"{hashlib.sha256(name.encode()).hexdigest()[:32]}.json"
        )
        if self.usable and (name in self._written or not self.fresh):
            text = self._read_checked(self._pages, path)
            if text is not None:
                found = _json(text)
                if isinstance(found, dict) and found.get("name") == name:
                    page = found.get("data")
                    if page is None or isinstance(page, dict):
                        return page
        page = compute()
        text = json.dumps({"name": name, "data": page}, separators=(",", ":"), allow_nan=False)
        if self._saving(lambda: self._write_checked(self._pages, path, text)):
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

    def _load_scored(self, part: _Part) -> Scored | None:
        """The saved lists, or None if any part of them is missing, changed or unreadable."""
        text = self._read_checked(part, part.folder / "scored" / "index.json")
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
                path = part.folder / "scored" / f"{i}.parquet"
                data = _read_regular(path) if self._inside(part, path) else None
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

    def _save_scored(self, part: _Part, scored: Scored) -> None:
        self._claim(part)
        staging = Path(tempfile.mkdtemp(dir=part.folder))  # a new, empty folder of its own
        tables = []
        for i, (path, table) in enumerate(scored.items()):
            buffer = io.BytesIO()
            table.to_parquet(buffer)
            (staging / f"{i}.parquet").write_bytes(buffer.getvalue())
            geo = isinstance(table, gpd.GeoDataFrame)
            digest = hashlib.sha256(buffer.getvalue()).hexdigest()
            tables.append([path.relative_to(self.out).as_posix(), geo, digest])
        text = json.dumps({"tables": tables})
        (staging / "index.json").write_text(self._checked(part, text))
        target = part.folder / "scored"
        if target.is_symlink() or (target.exists() and not target.is_dir()):
            target.unlink()
        elif target.is_dir():
            shutil.rmtree(target)  # inside this package's own marked folder
        staging.rename(target)

    def _read_checked(self, part: _Part, path: Path) -> str | None:
        """A saved file's text, or None if it is missing, a link, or not as saved."""
        data = _read_regular(path) if self._inside(part, path) else None
        if data is None:
            return None
        try:
            digest, _, text = data.decode().partition("\n")
        except ValueError:
            return None
        return text if self._checked(part, text) == f"{digest}\n{text}" else None

    def _write_checked(self, part: _Part, path: Path, text: str) -> None:
        """Save ``text`` with its hash, through a new file in a checked folder."""
        self._claim(part)
        if not _exists(path.parent):
            path.parent.mkdir()
        if not self._inside(part, path):
            raise OSError(f"{path.parent} is not a plain folder")
        handle, staging = tempfile.mkstemp(dir=path.parent, suffix=".part")
        with os.fdopen(handle, "w") as file:
            file.write(self._checked(part, text))
        os.replace(staging, path)  # replaces a link at ``path`` itself, not what it points to

    def _checked(self, part: _Part, text: str) -> str:
        """``text`` after a first line holding its hash, begun from its part's key."""
        return hashlib.sha256(f"{part.key}\n{text}".encode()).hexdigest() + "\n" + text

    def _inside(self, part: _Part, path: Path) -> bool:
        """Whether ``path`` is in its part's key folder, made by this package, with
        every folder from the cache's root down to it a real one, not a link."""
        folders = [path.parent, *path.parent.parents]
        if part.folder not in folders or not _owned(part.folder):
            return False
        below_root = folders[: folders.index(part.folder) + 2]  # up to the root itself
        return all(_plain_folder(f) for f in below_root)

    def _claim(self, part: _Part) -> None:
        """Make a part's key folder, and remove the same part's other keys' folders
        this package made: only plain folders named as a key of that part and holding
        the mark, nothing else (so never the other part's folder)."""
        if not _plain_folder(self.root):
            raise OSError(f"{self.root} is not a plain folder")
        if _exists(part.folder):
            if not _owned(part.folder):
                raise OSError(f"{part.folder} is not this package's")
            return
        self.root.mkdir(exist_ok=True)
        for other in self.root.iterdir():
            if other != part.folder and part.names.fullmatch(other.name) and _owned(other):
                shutil.rmtree(other)
        part.folder.mkdir()
        (part.folder / MARK).write_text("saved figures of walkbike-routes; safe to delete\n")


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
