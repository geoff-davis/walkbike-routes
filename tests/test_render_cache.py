"""Saved figures: a second rebuild draws from them, and anything they come from
changing (the run, the code, or ``--fresh``) works them out again.  The scored
lists are keyed on scoring's code only, so a wording change redraws the pages
from the saved lists."""

from __future__ import annotations

import hashlib
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import yaml

from tests.test_render_from_run import DEMO, _build
from walkbike_routes import __main__ as cli
from walkbike_routes import config
from walkbike_routes.report import cache, scoring, site_export, tables, text
from walkbike_routes.report import map as report_map


def _written(out: Path) -> dict[str, bytes]:
    """Every page, report and site file a rebuild writes."""
    return {
        str(p.relative_to(out)): p.read_bytes()
        for p in sorted(out.rglob("*"))
        if p.is_file()
        and p.suffix in (".html", ".md", ".json")
        and cache.FOLDER not in p.parts
        and p.name != "manifest.json"
    }


class _Counts:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.scored = self.pages = 0
        real_score, real_data = scoring.score, report_map._destination_data

        def score(*args: Any, **kwargs: Any) -> Any:
            self.scored += 1
            return real_score(*args, **kwargs)

        def data(*args: Any, **kwargs: Any) -> Any:
            self.pages += 1
            return real_data(*args, **kwargs)

        monkeypatch.setattr(cache, "score", score)
        monkeypatch.setattr(report_map, "_destination_data", data)


def _rebuild(out: Path, *more: str) -> None:
    cli.main(["report", "--site", "--out", str(out), *more])


def _parts(out: Path) -> list[str]:
    """The cache's folders, each named by which part it is: "pages" or "scored"."""
    return sorted(
        "scored" if p.name.startswith(cache.SCORED) else "pages"
        for p in (out / cache.FOLDER).iterdir()
    )


def test_a_second_rebuild_draws_the_same_pages_from_the_saved_figures(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    first = _written(out)
    assert (counts.scored, counts.pages) == (1, 1)
    _rebuild(out)
    assert (counts.scored, counts.pages) == (1, 1)  # nothing worked out again
    assert _written(out) == first
    assert _parts(out) == ["pages", "scored"]
    # As site-export does on its own.
    cli.main(["site-export", "--out", str(out)])
    assert (counts.scored, counts.pages) == (1, 1)
    assert _written(out) == first


def test_fresh_or_a_changed_run_works_the_figures_out_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    first = _written(out)
    _rebuild(out, "--fresh")
    assert (counts.scored, counts.pages) == (2, 2)
    assert _written(out) == first
    # A run file written again (a rerun) is a new run: its figures are new, and the
    # old key's folder goes.
    links = out / "links.parquet"
    stat = links.stat()
    os.utime(links, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    _rebuild(out)
    assert (counts.scored, counts.pages) == (3, 3)
    assert _parts(out) == ["pages", "scored"]


def test_the_code_fingerprint_ignores_the_templates_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = tmp_path / "walkbike_routes"
    (package / "report" / "guide").mkdir(parents=True)
    files = {
        "report/map.py": "x = 1\n",
        "report/map.html": "<p>map</p>",
        "report/guide/using-the-maps.md": "guide",
        "presets/walk.yaml": "a: 1\n",
    }
    for name, body in files.items():
        (package / name).parent.mkdir(parents=True, exist_ok=True)
        (package / name).write_text(body)
    monkeypatch.setattr(cache, "_package", lambda: package)
    before = cache.code_fingerprint()
    (package / "report" / "map.html").write_text("<p>a new layout</p>")
    (package / "report" / "guide" / "using-the-maps.md").write_text("new words")
    assert cache.code_fingerprint() == before
    for name in ("report/map.py", "presets/walk.yaml"):
        (package / name).write_text((package / name).read_text() + "# changed\n")
        assert cache.code_fingerprint() != before
        before = cache.code_fingerprint()


def test_a_new_key_removes_only_the_old_keys_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RC-1: anything else under .render-cache, or behind a link, is left alone; and a
    new page key keeps the scored lists' folder while its key holds."""
    out = _build(tmp_path)
    _rebuild(out)
    old, old_scored = _key(out), _scored_key(out)
    notes = out / cache.FOLDER / "review-notes"
    notes.mkdir()
    (notes / "keep.txt").write_text("keep")
    lookalikes = [  # keys' names, no mark
        out / cache.FOLDER / ("0" * cache.KEY_LENGTH),
        out / cache.FOLDER / f"{cache.SCORED}{'0' * cache.KEY_LENGTH}",
    ]
    for lookalike in lookalikes:
        lookalike.mkdir()
        (lookalike / "keep.txt").write_text("keep")
    monkeypatch.setattr(cache, "code_fingerprint", lambda: "new code")
    _rebuild(out)
    assert not old.exists()
    assert (old_scored / cache.MARK).is_file() and _scored_key(out) == old_scored
    monkeypatch.setattr(cache, "scoring_fingerprint", lambda: "new scoring code")
    _rebuild(out)
    assert not old_scored.exists() and _scored_key(out) != old_scored
    assert (notes / "keep.txt").exists()
    assert all((lookalike / "keep.txt").exists() for lookalike in lookalikes)


def test_a_linked_cache_folder_is_neither_used_nor_cleared(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / ("a" * cache.KEY_LENGTH)).mkdir(parents=True)
    (elsewhere / ("a" * cache.KEY_LENGTH) / cache.MARK).write_text("")
    (out / cache.FOLDER).symlink_to(elsewhere)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    _rebuild(out)
    assert counts.scored == 2  # nothing saved, nothing reused
    assert sorted(p.name for p in elsewhere.iterdir()) == ["a" * cache.KEY_LENGTH]


def test_page_data_is_read_back_not_held(tmp_path: Path) -> None:
    """RC-2: a rebuild keeps no page data in memory between pages."""
    out = _build(tmp_path)
    saved = cache.RenderCache(out, fresh=True)
    first = saved.data("destination-x", lambda: {"rows": [1, 2]})
    again = saved.data("destination-x", lambda: pytest.fail("worked out twice"))
    assert first == again == {"rows": [1, 2]} and first is not again


def test_a_long_destination_id_has_a_short_file(tmp_path: Path) -> None:
    """RC-3: the file's name does not grow with the destination's ID."""
    out = _build(tmp_path)
    saved = cache.RenderCache(out)
    name = "destination-" + "x" * 250
    assert saved.data(name, lambda: {"a": 1}) == {"a": 1}
    assert cache.RenderCache(out).data(name, lambda: pytest.fail("not saved")) == {"a": 1}


def test_a_missing_saved_table_works_the_lists_out_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RC-4: an incomplete cache is a miss, not an error."""
    out = _build(tmp_path)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    first = _written(out)
    next((out / cache.FOLDER).glob("*/scored/0.parquet")).unlink()
    _rebuild(out)
    assert counts.scored == 2
    assert _written(out) == first
    _rebuild(out)  # and the lists saved again are whole
    assert counts.scored == 2


def _key(out: Path) -> Path:
    """The page data's key folder."""
    return next(
        p
        for p in (out / cache.FOLDER).iterdir()
        if (p / cache.MARK).is_file() and not p.name.startswith(cache.SCORED)
    )


def _scored_key(out: Path) -> Path:
    """The scored lists' key folder."""
    return next(
        p
        for p in (out / cache.FOLDER).iterdir()
        if (p / cache.MARK).is_file() and p.name.startswith(cache.SCORED)
    )


@pytest.mark.parametrize("part", [_key, _scored_key])
def test_an_unmarked_current_key_is_left_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, part: Callable[[Path], Path]
) -> None:
    """RC-1: a folder named as a current key but without the mark is not used,
    written to or cleared."""
    out = _build(tmp_path)
    _rebuild(out)
    key = part(out)
    shutil.rmtree(key)
    (key / "scored" / "review-notes").mkdir(parents=True)
    (key / "scored" / "review-notes" / "keep.txt").write_text("keep")
    counts = _Counts(monkeypatch)
    _rebuild(out)
    _rebuild(out)
    assert counts.scored == 2
    assert sorted(str(p.relative_to(key)) for p in key.rglob("*")) == [
        "scored",
        "scored/review-notes",
        "scored/review-notes/keep.txt",
    ]


def test_nothing_is_written_through_a_link_inside_the_key(tmp_path: Path) -> None:
    """RC-1: a linked pages/ folder inside the cache's own folder is not written to."""
    out = _build(tmp_path)
    _rebuild(out)
    first = _written(out)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    pages = _key(out) / "pages"
    shutil.rmtree(pages)
    pages.symlink_to(elsewhere)
    _rebuild(out, "--fresh")
    _rebuild(out)
    assert list(elsewhere.iterdir()) == []
    assert _written(out) == first


def _replace_scored_with_a_file(out: Path) -> None:
    shutil.rmtree(_scored_key(out) / "scored")
    (_scored_key(out) / "scored").write_text("not a folder")


def _empty_pages(out: Path) -> None:
    for page in (_key(out) / "pages").glob("*.json"):
        page.write_text("[]")


def _empty_pages_with_their_hash(out: Path) -> None:
    for page in (_key(out) / "pages").glob("*.json"):
        page.write_text(f"{hashlib.sha256(b'[]').hexdigest()}\n[]")


def _empty_index(out: Path) -> None:
    (_scored_key(out) / "scored" / "index.json").write_text("[]")


def _empty_index_with_its_hash(out: Path) -> None:
    text = '{"tables": []}'
    (_scored_key(out) / "scored" / "index.json").write_text(
        f"{hashlib.sha256(text.encode()).hexdigest()}\n{text}"
    )


def _index_from_the_page_key(out: Path) -> None:
    """The scored lists' index, hashed from the page data's key, not its own."""
    index = _scored_key(out) / "scored" / "index.json"
    text = index.read_text().partition("\n")[2]
    page_key = hashlib.sha256(
        (cache.code_fingerprint() + cache.run_fingerprint(out)).encode()
    ).hexdigest()
    index.write_text(f"{hashlib.sha256(f'{page_key}\n{text}'.encode()).hexdigest()}\n{text}")


@pytest.mark.parametrize(
    "damage",
    [
        _replace_scored_with_a_file,
        _empty_pages,
        _empty_pages_with_their_hash,
        _empty_index,
        _empty_index_with_its_hash,
        _index_from_the_page_key,
    ],
)
def test_damaged_saved_figures_are_worked_out_again(
    tmp_path: Path, damage: Callable[[Path], None]
) -> None:
    """RC-4: a damaged cache gives the same pages as a whole one."""
    out = _build(tmp_path)
    _rebuild(out)
    first = _written(out)
    damage(out)
    _rebuild(out)
    assert _written(out) == first


def _link_a_table(out: Path) -> None:
    table = _scored_key(out) / "scored" / "0.parquet"
    moved = out.parent / "moved.parquet"  # outside the run
    table.rename(moved)
    table.symlink_to(moved)


def _pipe_for_a_table(out: Path) -> None:
    table = _scored_key(out) / "scored" / "0.parquet"
    table.unlink()
    os.mkfifo(table)


@pytest.mark.parametrize("damage", [_link_a_table, _pipe_for_a_table])
def test_a_saved_table_that_is_not_a_plain_file_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, damage: Callable[[Path], None]
) -> None:
    """RC-1, RC-4: a linked table is not read through; a pipe does not stall the rebuild."""
    out = _build(tmp_path)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    first = _written(out)
    damage(out)
    _rebuild(out)
    assert counts.scored == 2
    assert _written(out) == first


# The scored lists' own key: scoring's code only.

# Modules that only word or draw what scoring found: none may reach the lists.
DISPLAY = (text, tables, report_map, site_export, cli)


def _build_both(folder: Path) -> Path:
    """The whole demo run, both destinations (so lists for all destinations too, one
    of them with weighted trips) and a shorter limit."""
    raw = yaml.safe_load(DEMO.read_text())
    raw["shorter_limits_min"] = [10]
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    cli.build(config.load(path), folder / "out")
    return folder / "out"


def _scored_bytes(out: Path) -> dict[str, bytes]:
    """Each scored table as the cache saves it."""
    found = {}
    for path, table in scoring.score(out).items():
        buffer = io.BytesIO()
        table.to_parquet(buffer)
        found[path.relative_to(out).as_posix()] = buffer.getvalue()
    return found


def _changed(value: Any) -> Any:
    """Different words: a string, or a container of them, changed throughout."""
    if isinstance(value, str):
        return f"{value} [CHANGED]"
    if isinstance(value, tuple):
        return tuple(_changed(v) for v in value)
    if isinstance(value, list):
        return [_changed(v) for v in value]
    if isinstance(value, dict):
        return {k: _changed(v) for k, v in value.items()}
    return value


def _change_every_word(
    module: ModuleType, monkeypatch: pytest.MonkeyPatch, calls: list[str]
) -> int:
    """Change every public function (each records its call and words its result
    differently) and every string constant of ``module``; how many were changed."""
    changed = 0
    for name, value in list(vars(module).items()):
        if name.startswith("_"):
            continue
        if inspect.isfunction(value) and value.__module__ == module.__name__:

            def wrapped(*args: Any, __real: Any = value, __name: str = name, **kwargs: Any) -> Any:
                calls.append(f"{module.__name__}.{__name}")
                return _changed(__real(*args, **kwargs))

            monkeypatch.setattr(module, name, wrapped)
            changed += 1
        elif _changed(value) != value:
            monkeypatch.setattr(module, name, _changed(value))
            changed += 1
    return changed


def test_no_display_wording_reaches_the_scored_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every word function and string of the report's display modules changed, the
    scored lists are byte for byte the same, and scoring called none of them."""
    out = _build_both(tmp_path)
    before = _scored_bytes(out)
    assert any("all-destinations" in name for name in before)
    assert any("/limit-10/" in name for name in before)
    assert any(b"weighted trips" in data for data in before.values())
    calls: list[str] = []
    assert all(_change_every_word(module, monkeypatch, calls) for module in DISPLAY)
    assert _scored_bytes(out) == before
    assert calls == []
    assert text.flow_heading("people", True).endswith("[CHANGED]")  # the change took
    assert text.SYNTHETIC.endswith("[CHANGED]")


def test_scoring_imports_nothing_outside_its_code(tmp_path: Path) -> None:
    """Run on its own, scoring loads only package modules its fingerprint covers."""
    out = _build_both(tmp_path)
    script = (
        "import json, sys\n"
        "from pathlib import Path\n"
        "from walkbike_routes.report import cache\n"
        f"cache.RenderCache(Path({str(out)!r}), fresh=True).scored()\n"
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0] == cache.PACKAGE)))\n"
    )
    loaded = json.loads(
        subprocess.run(
            [sys.executable, "-c", script], check=True, capture_output=True, text=True
        ).stdout.splitlines()[-1]
    )
    covered = cache.scoring_modules()
    assert covered is not None and "report/text.py" not in covered
    root = cache._package()
    assert "walkbike_routes.report.scoring" in loaded
    for module in loaded:
        assert cache._Reader(root).file(module) in covered, module


def _copy_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of the package for the fingerprints to read, to edit freely."""
    package = tmp_path / "package" / "walkbike_routes"
    shutil.copytree(cache._package(), package, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(cache, "_package", lambda: package)
    return package


def _edit(package: Path, name: str, added: str = "\n# changed\n") -> None:
    path = package / name
    path.write_text(path.read_text() + added)


def test_the_scored_key_follows_scoring_code_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = _copy_package(tmp_path, monkeypatch)
    scored, pages = cache.scoring_fingerprint(), cache.code_fingerprint()
    # Display wording and drawing: the lists keep their key.
    for name in ("report/text.py", "report/tables.py", "report/map.py", "report/map.html"):
        _edit(package, name)
        assert cache.scoring_fingerprint() == scored, name
    assert cache.code_fingerprint() != pages
    # Scoring's code, near or deep, the cache's own, and any data file: a new key for both.
    for name in (
        "report/scoring.py",
        "report/cache.py",
        "analysis/exposure_rules.py",
        "network/prepare.py",
        "__init__.py",
        "presets/walk/broach-2016.yaml",
    ):
        pages = cache.code_fingerprint()
        _edit(package, name)
        assert cache.scoring_fingerprint() != scored, name
        assert cache.code_fingerprint() != pages, name
        scored = cache.scoring_fingerprint()


@pytest.mark.parametrize(
    "added",
    [
        "import importlib\nimportlib.import_module('walkbike_routes.report.text')\n",
        "from importlib import import_module\n",
        "x = __import__('walkbike_routes.report.text')\n",
        "import importlib.util\n",
        "import sys\nsys.modules.get('walkbike_routes.report.text')\n",
        "import sys as system\nsystem.modules.get('walkbike_routes.report.text')\n",
        "from sys import modules\n",
        "from importlib.metadata import entry_points\n",
        "import builtins\n",
        "exec('import walkbike_routes.report.text')\n",
        "from walkbike_routes.report.nowhere import thing\n",
        "from walkbike_routes.report import *\n",
        "from .... import far\n",
        "def broken(:\n",
    ],
)
def test_an_import_that_cannot_be_followed_keys_the_lists_on_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, added: str
) -> None:
    package = _copy_package(tmp_path, monkeypatch)
    _edit(package, "analysis/exposure.py", "\n" + added)
    assert cache.scoring_modules() is None
    scored = cache.scoring_fingerprint()
    _edit(package, "report/text.py")  # now a wording change is a new key for the lists too
    assert cache.scoring_fingerprint() != scored


@pytest.mark.parametrize(
    "added",
    [
        "from . import text\n",
        "from .text import capital\n",
        "from walkbike_routes.report import text\n",
        "import walkbike_routes.report.text as words\n",
        "import walkbike_routes\nwalkbike_routes.report.text.capital('a')\n",
        "from walkbike_routes import report\nreport.text.capital('a')\n",
        "from importlib import resources\nresources.files('walkbike_routes.report.text')\n",
        "def later():\n    from walkbike_routes.report import text\n",
    ],
)
def test_every_way_of_importing_a_module_is_followed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, added: str
) -> None:
    package = _copy_package(tmp_path, monkeypatch)
    assert "report/text.py" not in (cache.scoring_modules() or {"report/text.py"})
    _edit(package, "report/scoring.py", "\n" + added)
    assert "report/text.py" in (cache.scoring_modules() or set())


def test_a_wording_change_reuses_the_scored_lists_and_redraws_the_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    package = _copy_package(tmp_path, monkeypatch)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    first, lists = _written(out), _scored_key(out)
    _edit(package, "report/text.py")
    _rebuild(out)
    assert (counts.scored, counts.pages) == (1, 2)  # the lists reused, the pages worked out
    assert _written(out) == first
    assert _scored_key(out) == lists and _parts(out) == ["pages", "scored"]
    _edit(package, "analysis/exposure_rules.py")  # scoring's own code: both again
    _rebuild(out)
    assert (counts.scored, counts.pages) == (2, 3)
    assert _written(out) == first
    assert not lists.exists() and _parts(out) == ["pages", "scored"]
    _rebuild(out, "--fresh")  # and --fresh works out both
    assert (counts.scored, counts.pages) == (3, 4)


def _linked_module(package: Path) -> None:
    """CK-1: a module of the package that is a link to a file elsewhere."""
    target = package.parent / "elsewhere.py"
    target.write_text("VALUE = 1\n")
    (package / "report" / "wording.py").symlink_to(target)


def _linked_package(package: Path) -> None:
    target = package.parent / "elsewhere"
    target.mkdir()
    (target / "__init__.py").write_text("VALUE = 1\n")
    (package / "report" / "wording").symlink_to(target)


def _linked_init(package: Path) -> None:
    target = package.parent / "elsewhere.py"
    target.write_text("VALUE = 1\n")
    (package / "report" / "wording").mkdir()
    (package / "report" / "wording" / "__init__.py").symlink_to(target)


def _package_without_init(package: Path) -> None:
    """A folder Python imports as a namespace package."""
    (package / "report" / "wording").mkdir()
    (package / "report" / "wording" / "inner.py").write_text("VALUE = 1\n")


def _compiled_module(package: Path) -> None:
    """A compiled module, which Python imports before the .py beside it."""
    (package / "report" / "wording.py").write_text("VALUE = 1\n")
    (package / "report" / "wording.cpython-315-x86_64-linux-gnu.so").write_bytes(b"\0")


def _compiled_init(package: Path) -> None:
    (package / "report" / "wording").mkdir()
    (package / "report" / "wording" / "__init__.py").write_text("VALUE = 1\n")
    (package / "report" / "wording" / "__init__.cpython-315-x86_64-linux-gnu.so").write_bytes(b"\0")


def _bytecode_only(package: Path) -> None:
    (package / "report" / "wording.pyc").write_bytes(b"\0")


@pytest.mark.parametrize(
    "make",
    [
        _linked_module,
        _linked_package,
        _linked_init,
        _package_without_init,
        _compiled_module,
        _compiled_init,
        _bytecode_only,
    ],
)
def test_a_module_that_is_not_a_plain_source_file_keys_the_lists_on_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make: Callable[[Path], None]
) -> None:
    """CK-1: a name imported from a package that is a module Python can load, but not
    as a plain .py file of the package, is never taken for an attribute."""
    package = _copy_package(tmp_path, monkeypatch)
    make(package)
    _edit(package, "report/scoring.py", "\nfrom walkbike_routes.report import wording\n")
    assert cache.scoring_modules() is None
    scored = cache.scoring_fingerprint()
    _edit(package, "report/text.py")
    assert cache.scoring_fingerprint() != scored


def test_a_linked_module_edited_elsewhere_changes_the_scored_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CK-1, the reviewer's probe: editing the file a linked module points to."""
    package = _copy_package(tmp_path, monkeypatch)
    _linked_module(package)
    _edit(package, "report/scoring.py", "\nfrom walkbike_routes.report import wording\n")
    scored = cache.scoring_fingerprint()
    (package.parent / "elsewhere.py").write_text("VALUE = 2\n")
    assert cache.scoring_fingerprint() != scored


@pytest.mark.parametrize(
    "added",
    [
        # CK-2, the reviewer's probe: one alias, two modules, in two functions.
        "def a():\n    import walkbike_routes as pkg\n    return pkg.report.text.SYNTHETIC\n\n"
        "def b():\n    import walkbike_routes.network as pkg\n    return pkg.routable_links_to_graph\n",
        "def a():\n    import walkbike_routes as pkg\n    return pkg.report.text.SYNTHETIC\n\n"
        "def b():\n    from walkbike_routes import network as pkg\n    return pkg.routable_links_to_graph\n",
        "def a():\n    from walkbike_routes import report as pkg\n    return pkg.text.SYNTHETIC\n\n"
        "def b():\n    from walkbike_routes.analysis import exposure as pkg\n    return pkg.exposure\n",
        # A package re-exported by another module of the package.
        "from walkbike_routes.report.again import pkg\npkg.text.SYNTHETIC\n",
        "from walkbike_routes.report import again\nagain.pkg.text.SYNTHETIC\n",
    ],
)
def test_every_module_an_alias_is_bound_to_is_followed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, added: str
) -> None:
    """CK-2: an alias stands for every module it is ever bound to in the file."""
    package = _copy_package(tmp_path, monkeypatch)
    (package / "report" / "again.py").write_text("from walkbike_routes import report as pkg\n")
    _edit(package, "report/scoring.py", "\n" + added)
    assert "report/text.py" in (cache.scoring_modules() or set())
    scored = cache.scoring_fingerprint()
    _edit(package, "report/text.py")
    assert cache.scoring_fingerprint() != scored


@pytest.mark.parametrize(
    "added",
    [
        "import walkbike_routes.report as r\nalias = r\nalias.text.SYNTHETIC\n",
        "import walkbike_routes.report as r\ngetattr(r, 'text')\n",
        "from walkbike_routes import report\n\ndef f(m=report):\n    return m.text\n",
        "import walkbike_routes\npackages = [walkbike_routes.report]\n",
        "from walkbike_routes.report.again import *\npkg.text.SYNTHETIC\n",
    ],
)
def test_a_module_used_as_a_value_keys_the_lists_on_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, added: str
) -> None:
    """A module assigned, passed or star-imported may be reached through anywhere."""
    package = _copy_package(tmp_path, monkeypatch)
    (package / "report" / "again.py").write_text("from walkbike_routes import report as pkg\n")
    _edit(package, "report/scoring.py", "\n" + added)
    assert cache.scoring_modules() is None
