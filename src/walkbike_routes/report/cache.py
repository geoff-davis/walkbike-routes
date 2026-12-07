"""Saved scoring and page data, so drawing the pages again after a change to the map
template takes seconds, not the minutes the figures take to work out.

What a rebuild works out is saved in two parts, each under its own key:

- the lists :func:`~walkbike_routes.report.scoring.score` makes, in
  ``<run>/.render-cache/scored-<key>/``, keyed on the run's own files (its
  manifest, and the name, size and time of each file it lists) and on the code
  scoring depends on (:func:`scoring_fingerprint`);
- each map's page data, in ``<run>/.render-cache/<key>/``, keyed on the run's
  files and every file of this package except the page templates, which only
  draw them (:func:`code_fingerprint`).

So a change to the map template, its styles or its script reuses both; a change
to code scoring does not import, such as the report's wording, reuses the lists
and works the page data out again; and any other change to the code, a preset or
the run works both out again.  ``fresh`` always works both out again.

Only the current key's folder of each part is kept: a new one replaces any other
of the same part.
"""

from __future__ import annotations

import ast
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
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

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
# Where the scored lists' code starts: this module, which saves and reads them and
# imports score.  Everything these import from the package, at any depth, is
# scoring's code.
SCORING_ROOTS = (f"{PACKAGE}.report.cache",)
# What loads a module chosen while running, which reading the imports cannot
# follow: code using any of these is keyed as all of the code.  Functions called by
# name, functions reached as an attribute, and modules imported at all (of
# importlib, only its resources and metadata, which load no module).
_DYNAMIC_NAMES = frozenset({
    "__import__", "import_module", "reload", "exec", "eval", "compile", "__builtins__",
    "spec_from_file_location", "module_from_spec", "run_module", "run_path", "entry_points",
})  # fmt: skip
_DYNAMIC_ATTRIBUTES = frozenset({
    "__import__", "import_module", "reload", "spec_from_file_location", "module_from_spec",
    "exec_module", "load_module", "run_module", "run_path", "entry_points", "modules",
})  # fmt: skip
_DYNAMIC_MODULES = ("importlib", "runpy", "pkgutil", "imp", "zipimport", "builtins")
_SAFE_IMPORTLIB = frozenset({"resources", "metadata"})


def code_fingerprint() -> str:
    """A hash of every file of the package that the figures can depend on."""
    return _hash(lambda name: True)


def scoring_fingerprint() -> str:
    """A hash of the code the scored lists depend on: the package's modules
    :data:`SCORING_ROOTS` import, at any depth, and every file of the package that
    is not Python (presets and other data), except the templates.

    Where the imports cannot be followed for certain (a module loaded by a name
    worked out while running, an import that names no file of the package, a
    module that does not parse), it is the hash of all of the code instead."""
    modules = scoring_modules()
    if modules is None:
        return "all code\0" + code_fingerprint()
    return "scoring code\0" + _hash(lambda name: not name.endswith(".py") or name in modules)


def _hash(chosen: Callable[[str], bool]) -> str:
    root = _package()
    digest = hashlib.sha256()
    for path in sorted(_files(root)):
        name = path.relative_to(root).as_posix()
        if "__pycache__" in name or name.startswith(DRAWING_ONLY) or not chosen(name):
            continue
        digest.update(name.encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def scoring_modules() -> frozenset[str] | None:
    """The package's Python files (as paths in it) that scoring's code imports, at
    any depth, with every package above each; None if that cannot be told for
    certain from the code as written."""
    root = _package()
    found: set[str] = set()
    waiting = list(SCORING_ROOTS)
    while waiting:
        module = waiting.pop()
        name = _module_file(root, module)
        if name is None:
            logging.info("scoring imports %s, which is no file of the package", module)
            return None
        if name in found:
            continue
        found.add(name)
        imported = _imports(root, module, name)
        if imported is None:
            return None
        waiting.extend(imported)
        # Importing a module runs every package's __init__ above it.
        parts = module.split(".")
        waiting.extend(".".join(parts[:i]) for i in range(1, len(parts)))
    return frozenset(found)


def _module_file(root: Path, module: str) -> str | None:
    """The file of the package a module is, as a path in it, or None."""
    parts = module.split(".")
    if parts[0] != PACKAGE:
        return None
    where = Path(*parts[1:]) if len(parts) > 1 else Path()
    for name in ((where / "__init__.py").as_posix(), f"{where.as_posix()}.py"):
        name = name.removeprefix("./")
        path = root / name
        if not path.is_symlink() and path.is_file():
            return name
    return None


def _is_package(root: Path, module: str) -> bool:
    name = _module_file(root, module)
    return name is not None and name.endswith("__init__.py")


def _imports(root: Path, module: str, name: str) -> list[str] | None:
    """The package's modules ``module`` (the file ``name``) imports, anywhere in it,
    or None if it may import one these cannot name."""
    try:
        tree = ast.parse((root / name).read_bytes(), filename=name)
    except (SyntaxError, ValueError) as error:
        logging.info("%s does not parse (%s): keying the scored lists on all code", name, error)
        return None
    package = module if name.endswith("__init__.py") else module.rpartition(".")[0]
    found: list[str] = []
    bound: dict[str, str] = {}  # a name in the module, for a module of the package
    for node in ast.walk(tree):
        if _dynamic(node):
            logging.info("%s may load a module by name: keying the scored lists on all code", name)
            return None
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and _ours(node.value):
            # A module named in a string, as ``resources.files`` is given: imported too.
            if _module_file(root, node.value) is not None:
                found.append(node.value)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if _ours(alias.name):
                    found.append(alias.name)
                    local = alias.asname or alias.name.partition(".")[0]
                    bound[local] = alias.name if alias.asname else PACKAGE
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base_parts = package.split(".")
                if node.level - 1 >= len(base_parts):
                    logging.info("%s imports from above the package", name)
                    return None
                base = ".".join(base_parts[: len(base_parts) - (node.level - 1)])
                base = f"{base}.{node.module}" if node.module else base
            else:
                base = node.module or ""
            if not _ours(base):
                continue
            found.append(base)
            for alias in node.names:
                if alias.name == "*":
                    if _is_package(root, base):
                        logging.info("%s imports * from the package %s", name, base)
                        return None
                    continue
                if _module_file(root, f"{base}.{alias.name}") is not None:
                    found.append(f"{base}.{alias.name}")
                    bound[alias.asname or alias.name] = f"{base}.{alias.name}"
    # A module of the package reached as an attribute (``walkbike_routes.report.text``
    # after ``import walkbike_routes``) is imported too, wherever it was loaded.
    for node in ast.walk(tree):
        chain: list[str] = []
        while isinstance(node, ast.Attribute):
            chain.append(node.attr)
            node = node.value
        if not (isinstance(node, ast.Name) and node.id in bound):
            continue
        reached = bound[node.id]
        for attr in reversed(chain):
            if _module_file(root, f"{reached}.{attr}") is None:
                break
            reached = f"{reached}.{attr}"
            found.append(reached)
    return found


def _dynamic(node: ast.AST) -> bool:
    """Whether ``node`` may load a module by a name worked out while running."""
    if isinstance(node, ast.Name):
        return node.id in _DYNAMIC_NAMES
    if isinstance(node, ast.Attribute):
        return node.attr in _DYNAMIC_ATTRIBUTES  # ``sys.modules`` too, however sys is named
    if isinstance(node, ast.Import):
        return any(_dynamic_module(a.name) for a in node.names)
    if isinstance(node, ast.ImportFrom) and not node.level and node.module:
        if node.module == "importlib":
            return any(a.name not in _SAFE_IMPORTLIB for a in node.names)
        if any(a.name in _DYNAMIC_NAMES | _DYNAMIC_ATTRIBUTES for a in node.names):
            return (
                True  # ``from sys import modules``, ``from importlib.metadata import entry_points``
            )
        return _dynamic_module(node.module)
    return False


def _dynamic_module(module: str) -> bool:
    top, _, rest = module.partition(".")
    if top == "importlib" and rest.partition(".")[0] in _SAFE_IMPORTLIB:
        return False
    return top in _DYNAMIC_MODULES


def _ours(module: str) -> bool:
    return module == PACKAGE or module.startswith(f"{PACKAGE}.")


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


@dataclass(frozen=True)
class _Part:
    """One part of the cache: the scored lists, or the page data."""

    key: str  # saved files' hashes start from it: one from another key does not match
    folder: Path  # named by the key's first digits
    names: re.Pattern[str]  # what this part's folders are named: only these are removed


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
        pages = hashlib.sha256((code_fingerprint() + run).encode()).hexdigest()
        lists = hashlib.sha256((scoring_fingerprint() + run).encode()).hexdigest()
        self._pages = _Part(pages, self.root / pages[:KEY_LENGTH], _KEY)
        self._lists = _Part(lists, self.root / f"{SCORED}{lists[:KEY_LENGTH]}", _SCORED_KEY)
        parts = (self._pages, self._lists)
        self.usable = _plain_folder(self.root) and all(
            not _exists(p.folder) or _owned(p.folder) for p in parts
        )
        if not self.usable:
            logging.warning(
                "%s is not a folder this package made: working every figure out, saving none",
                self.root,
            )
        self._scored: Scored | None = None
        # The page data this rebuild has worked out and saved: read back from the saved
        # file when asked again, even with ``fresh``, rather than held in memory.
        self._written: set[str] = set()

    def scored(self, manifest: dict[str, Any] | None = None) -> Scored:
        """The run's lists: saved ones if there are any for this key, else worked out."""
        if self._scored is None:
            if self.usable and not self.fresh:
                self._scored = self._load_scored()
            if self._scored is None:
                self._scored = score(self.out, manifest)
                self._saving(lambda: self._save_scored(self._scored or {}))
        return self._scored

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

    def _load_scored(self) -> Scored | None:
        """The saved lists, or None if any part of them is missing, changed or unreadable."""
        text = self._read_checked(self._lists, self._lists.folder / "scored" / "index.json")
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
                path = self._lists.folder / "scored" / f"{i}.parquet"
                data = _read_regular(path) if self._inside(self._lists, path) else None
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
        self._claim(self._lists)
        staging = Path(tempfile.mkdtemp(dir=self._lists.folder))  # a new, empty folder of its own
        tables = []
        for i, (path, table) in enumerate(scored.items()):
            buffer = io.BytesIO()
            table.to_parquet(buffer)
            (staging / f"{i}.parquet").write_bytes(buffer.getvalue())
            geo = isinstance(table, gpd.GeoDataFrame)
            digest = hashlib.sha256(buffer.getvalue()).hexdigest()
            tables.append([path.relative_to(self.out).as_posix(), geo, digest])
        text = json.dumps({"tables": tables})
        (staging / "index.json").write_text(self._checked(self._lists, text))
        target = self._lists.folder / "scored"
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
