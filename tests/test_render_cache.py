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
from walkbike_routes.analysis import exposure_rules
from walkbike_routes.report import cache, parallel, scoring, site_export, tables, text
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

        # Absent before scoring apart existed, so these tests also run on older code.
        real_apart: Callable[..., bool] | None = getattr(cache.RenderCache, "_score_apart", None)

        def apart(cache_: cache.RenderCache, *args: Any) -> bool:
            # Scored in a process of its own: counted when it saved the lists.
            assert real_apart is not None
            saved = real_apart(cache_, *args)
            self.scored += saved
            self.apart += saved
            return saved

        self.apart = 0
        monkeypatch.setattr(cache, "score", score)
        if real_apart is not None:
            monkeypatch.setattr(cache.RenderCache, "_score_apart", apart)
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


def _scored_bytes(out: Path, jobs: int = 1) -> dict[str, bytes]:
    """Each scored table as the cache saves it."""
    found = {}
    for path, table in scoring.score(out, jobs=jobs).items():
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


def test_scoring_imports_no_display_module(tmp_path: Path) -> None:
    """Run on its own, scoring loads no display-only module, and gives the same
    lists as it does with every display module loaded."""
    out = _build_both(tmp_path)
    script = (
        "import hashlib, io, json, sys\n"
        "from pathlib import Path\n"
        "from walkbike_routes.report import cache\n"
        f"out = Path({str(out)!r})\n"
        "tables = {}\n"
        "for path, table in cache.RenderCache(out, fresh=True).scored().items():\n"
        "    buffer = io.BytesIO()\n"
        "    table.to_parquet(buffer)\n"
        "    tables[path.relative_to(out).as_posix()] = hashlib.sha256(buffer.getvalue()).hexdigest()\n"
        "loaded = sorted(m for m in sys.modules if m.split('.')[0] == cache.PACKAGE)\n"
        "print(json.dumps({'loaded': loaded, 'tables': tables}))\n"
    )
    found = json.loads(
        subprocess.run(
            [sys.executable, "-c", script], check=True, capture_output=True, text=True
        ).stdout.splitlines()[-1]
    )
    display = set(cache.display_modules())
    assert "walkbike_routes.report.scoring" in found["loaded"]
    assert not display & set(found["loaded"])
    assert found["tables"] == {
        name: hashlib.sha256(data).hexdigest() for name, data in _scored_bytes(out).items()
    }


def test_the_display_only_modules_are_the_package_s_own() -> None:
    root = cache._package()
    assert all((root / name).is_file() for name in cache.DISPLAY_ONLY)


def _copy_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A copy of the package for the fingerprints to read, to edit freely."""
    package = tmp_path / "package" / "walkbike_routes"
    shutil.copytree(cache._package(), package, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(cache, "_package", lambda: package)
    return package


def _edit(package: Path, name: str, added: str = "\n# changed\n") -> None:
    path = package / name
    path.write_text(path.read_text() + added)


@pytest.mark.parametrize("name", [*cache.DISPLAY_ONLY, "report/map.html"])
def test_an_edit_to_a_display_only_file_keeps_the_scored_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    package = _copy_package(tmp_path, monkeypatch)
    scored, pages = cache.scoring_fingerprint(), cache.code_fingerprint()
    _edit(package, name)
    assert cache.scoring_fingerprint() == scored
    assert (cache.code_fingerprint() == pages) == (name == "report/map.html")


@pytest.mark.parametrize(
    "name",
    [
        "report/scoring.py",
        "report/cache.py",
        "report/__init__.py",
        "__init__.py",
        "analysis/exposure_rules.py",
        "network/prepare.py",
        "config.py",
        "demo.py",
        "presets/walk/broach-2016.yaml",
        "report/assumption_sections.json",
        "report/methods/risk.md",
    ],
)
def test_an_edit_to_any_other_file_changes_both_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    package = _copy_package(tmp_path, monkeypatch)
    scored, pages = cache.scoring_fingerprint(), cache.code_fingerprint()
    _edit(package, name)
    assert cache.scoring_fingerprint() != scored
    assert cache.code_fingerprint() != pages


def _fill_from(package: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Score apart from the copy of the package, as the installed one would be."""

    def command(out: Path, key: str) -> list[str]:
        # The hook first, as in the real command; only then the path to the copy.
        code = cache.FILL_WATCH + f"sys.path.insert(0, {str(package.parent)!r})\n" + cache.FILL_RUN
        return [sys.executable, "-I", "-c", code, str(out), key, str(package)]

    monkeypatch.setattr(cache, "fill_command", command, raising=False)


def _lists_folders(out: Path) -> list[Path]:
    return sorted(p for p in (out / cache.FOLDER).iterdir() if p.name.startswith(cache.SCORED))


def _which_key(out: Path) -> str:
    """Which key the saved lists are under: "narrow" (display modules left out) or "all"."""
    saved = cache.RenderCache(out)
    (folder,) = _lists_folders(out)
    return {saved._lists.folder: "narrow", saved._every.folder: "all"}[folder]


SCORE_TAIL = """
_real_score = score


def score(out, manifest=None, **more):
    found = _real_score(out, manifest, **more)
{body}
    return found
"""


@pytest.mark.parametrize(
    "body",
    [
        # CK-3: a display module reached through its parent package, preloaded here.
        "    from walkbike_routes import report as parent\n    parent.text.SYNTHETIC",
        # A display module loaded by a name worked out while running.
        "    import importlib\n    importlib.import_module('walkbike_routes.report.' + 'te' + 'xt')",
        "    import walkbike_routes.report.tables",
        # CK-6: display source run without being kept in sys.modules.
        "    import runpy\n    runpy.run_module('walkbike_routes.report.text')",
        "    import pathlib\n    exec(pathlib.Path(__file__).with_name('text.py').read_text(), {})",
        "    import pathlib\n"
        "    compile(pathlib.Path(__file__).with_name('map.py').read_text(), 'x', 'exec')",
        # CK-10: a display file opened by a relative path, through a folder's descriptor.
        "    import os, pathlib\n"
        "    folder = os.open(pathlib.Path(__file__).parent, os.O_RDONLY)\n"
        "    opened = os.open('text.py', os.O_RDONLY, dir_fd=folder)\n"
        "    os.read(opened, 64)\n"
        "    os.close(opened)\n"
        "    os.close(folder)",
    ],
)
def test_scoring_that_reaches_display_code_saves_under_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str
) -> None:
    """Scored apart, a display module loaded (or failing to be found unloaded) means
    no lists under the narrow key: they are saved under the key on all the code, so a
    wording edit works them out again."""
    out = _build(tmp_path)
    package = _copy_package(tmp_path, monkeypatch)
    _edit(package, "report/scoring.py", SCORE_TAIL.format(body=body))
    _fill_from(package, monkeypatch)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    assert counts.apart == 0 and counts.scored == 1
    _edit(package, "report/text.py")
    _rebuild(out)
    assert counts.scored == 2  # never the old lists
    assert _which_key(out) == "all"


def test_display_code_run_by_the_package_init_saves_under_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CK-9: report/__init__.py runs text.py (leaving nothing in sys.modules) and
    scoring reads what it found.  The hook is set before any package code runs,
    the package's __init__ files included, so the lists are saved under all code."""
    command = cache.fill_command(tmp_path, "key")
    assert command[1:4] == ["-I", "-c", cache.FILL_WATCH + cache.FILL_RUN]
    assert "walkbike_routes" not in cache.FILL_WATCH  # nothing of the package before the hook
    out = _build(tmp_path)
    package = _copy_package(tmp_path, monkeypatch)
    _edit(
        package,
        "report/__init__.py",
        "\nimport runpy as _runpy\n"
        "FOUND = _runpy.run_module('walkbike_routes.report.text').get('FOUND', 'before')\n",
    )
    body = "    from walkbike_routes import report as parent\n    parent.FOUND"
    _edit(package, "report/scoring.py", SCORE_TAIL.format(body=body))
    _fill_from(package, monkeypatch)
    counts = _Counts(monkeypatch)
    _rebuild(out)
    assert counts.apart == 0 and counts.scored == 1
    _edit(package, "report/text.py", "\nFOUND = 'after-display-edit'\n")
    _rebuild(out)
    assert counts.scored == 2  # never the old lists
    assert _which_key(out) == "all"


def test_scoring_apart_from_another_copy_of_the_package_saves_under_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The process of its own imports the installed package, but the key hashed a
    copy: nothing under the narrow key, the lists under all code."""
    out = _build(tmp_path)
    _copy_package(tmp_path, monkeypatch)  # the key reads the copy; the child does not
    counts = _Counts(monkeypatch)
    _rebuild(out)
    assert counts.apart == 0 and counts.scored == 1
    assert _which_key(out) == "all"


def test_a_score_apart_writing_bytes_that_are_not_text_still_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CK-7: its status decides, whatever it writes."""
    out = _build(tmp_path)
    child = "import sys; sys.stderr.buffer.write(b'\\xff\\xfe caf\\xe9\\n'); sys.exit(3)"
    monkeypatch.setattr(cache, "fill_command", lambda out, key: [sys.executable, "-c", child])
    counts = _Counts(monkeypatch)
    _rebuild(out)
    assert counts.apart == 0 and counts.scored == 1
    assert _which_key(out) == "all"


def test_a_cold_rebuild_shows_scoring_progress(tmp_path: Path) -> None:
    """CK-8: scoring apart logs its progress as the command line does."""
    out = _build_both(tmp_path)
    done = subprocess.run(
        [sys.executable, "-m", "walkbike_routes", "report", "--out", str(out)],
        capture_output=True,
        check=True,
    )
    log = done.stderr.decode(errors="replace")
    assert "INFO scoring school (1 of 2)" in log and "INFO scoring downtown (2 of 2, ETA " in log
    assert _which_key(out) == "narrow"


def test_a_relative_run_path_still_uses_the_narrow_key(tmp_path: Path) -> None:
    """CK-11: ``--out`` given relative to the working folder, as the docs show,
    scores once, under the narrow key, not as a relative open in the child."""
    out = _build_both(tmp_path)
    done = subprocess.run(
        [sys.executable, "-m", "walkbike_routes", "report", "--out", out.name],
        capture_output=True,
        check=True,
        cwd=out.parent,
    )
    log = done.stderr.decode(errors="replace")
    assert "relative open" not in log
    assert log.count("INFO scoring school (1 of 2)") == 1
    assert _which_key(out) == "narrow"


def test_a_failing_score_apart_scores_here_and_saves_under_all_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    monkeypatch.setattr(
        cache, "fill_command", lambda out, key: [sys.executable, "-c", "raise SystemExit(1)"]
    )
    counts = _Counts(monkeypatch)
    _rebuild(out)
    first = _written(out)
    assert counts.apart == 0 and counts.scored == 1 and _which_key(out) == "all"
    _rebuild(out)
    assert counts.scored == 1  # reused, under all code
    assert _written(out) == first
    monkeypatch.setattr(cache, "fill_command", lambda out, key: ["/nonexistent/python"])
    _rebuild(out, "--fresh")
    assert counts.scored == 2 and _which_key(out) == "all"


def test_a_display_module_changing_scoring_state_does_not_reach_saved_lists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CK-4: what display code changes in this process (here, the noun the tier
    reasons use) does not reach lists saved under the narrow key, worked out apart."""
    out = _build_both(tmp_path)
    clean = _scored_bytes(out)
    monkeypatch.setattr(exposure_rules, "flow_noun", lambda unit, decayed: "CHANGED")
    monkeypatch.setattr(scoring, "flow_noun", lambda unit, decayed: "CHANGED")
    assert _scored_bytes(out) != clean  # the change reaches scoring done here
    lists = cache.RenderCache(out).scored()
    saved = {}
    for path, table in lists.items():
        buffer = io.BytesIO()
        table.to_parquet(buffer)
        saved[path.relative_to(out).as_posix()] = buffer.getvalue()
    assert saved == clean
    assert _which_key(out) == "narrow"


def _unlistable_folder(package: Path) -> None:
    """CK-5: a folder that can be searched but not listed, which a walk would skip."""
    folder = package / "presets" / "hidden"
    folder.mkdir()
    (folder / "rules.yaml").write_text("a: 1\n")
    folder.chmod(0o311)


def test_a_re_export_beside_a_same_named_module_is_in_the_scored_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Round 2, CK-2: report/__init__.py re-exports real_words as words beside a
    report/words.py; scoring reads words.details.VALUE.  Every one of those files is
    in the scored key, so an edit to real_words/details.py is a new key."""
    package = _copy_package(tmp_path, monkeypatch)
    (package / "report" / "real_words").mkdir()
    (package / "report" / "real_words" / "__init__.py").write_text("")
    (package / "report" / "real_words" / "details.py").write_text("VALUE = 'before'\n")
    (package / "report" / "words.py").write_text("VALUE = 'decoy'\n")
    _edit(package, "report/__init__.py", "\nfrom . import real_words as words\n")
    _edit(package, "report/scoring.py", "\nfrom . import words\nWORDS = words.details.VALUE\n")
    scored = cache.scoring_fingerprint()
    (package / "report" / "real_words" / "details.py").write_text("VALUE = 'after-change'\n")
    assert cache.scoring_fingerprint() != scored


def _linked_file(package: Path) -> None:
    target = package.parent / "elsewhere.py"
    target.write_text("VALUE = 'before'\n")
    (package / "report" / "wording.py").symlink_to(target)


def _linked_folder(package: Path) -> None:
    """Round 2, CK-1: a package folder that is a link, which a walk does not enter."""
    target = package.parent / "elsewhere"
    target.mkdir()
    (target / "__init__.py").write_text("")
    (target / "wording.py").write_text("VALUE = 'before'\n")
    (package / "report" / "wording").symlink_to(target)


def _pipe(package: Path) -> None:
    os.mkfifo(package / "report" / "pipe.py")


@pytest.mark.parametrize("make", [_linked_file, _linked_folder, _pipe, _unlistable_folder])
def test_a_link_or_odd_file_in_the_package_turns_the_cache_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make: Callable[[Path], None]
) -> None:
    """Nothing is saved or reused while a package file cannot be hashed for certain."""
    out = _build(tmp_path)
    package = _copy_package(tmp_path, monkeypatch)
    make(package)
    _edit(package, "report/scoring.py", "\nfrom walkbike_routes.report import wording\n")
    with pytest.raises(cache.UnhashablePackage):
        cache.code_fingerprint()
    with pytest.raises(cache.UnhashablePackage):
        cache.scoring_fingerprint()
    assert not cache.RenderCache(out).usable
    counts = _Counts(monkeypatch)
    _rebuild(out)
    _rebuild(out)
    assert counts.scored == 2  # worked out each time, so never stale
    assert not (out / cache.FOLDER).exists() or not any((out / cache.FOLDER).iterdir())


def test_a_wording_change_reuses_the_scored_lists_and_redraws_the_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    package = _copy_package(tmp_path, monkeypatch)
    _fill_from(package, monkeypatch)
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


def _saved_lists(out: Path) -> dict[str, bytes]:
    """The saved lists' tables, by their place in the run, as saved."""
    (folder,) = _lists_folders(out)
    index = json.loads((folder / "scored" / "index.json").read_text().partition("\n")[2])
    return {
        relative: (folder / "scored" / f"{i}.parquet").read_bytes()
        for i, (relative, _, _) in enumerate(index["tables"])
    }


def test_scoring_apart_is_not_given_jobs_and_saves_what_two_jobs_score(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The process of its own is started as fill_command says, whatever ``--jobs``:
    it scores on one core, under its own audit hook.  Its lists are the same as
    scoring with two jobs here."""
    out = _build_both(tmp_path)
    commands: list[list[str]] = []
    real_run = subprocess.run

    def run(command: list[str], *args: Any, **kwargs: Any) -> Any:
        commands.append(command)
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)  # as cache.py calls it
    cli.main(["report", "--jobs", "2", "--out", str(out)])
    assert commands == [cache.fill_command(out, cache.RenderCache(out)._lists.key)]
    assert _which_key(out) == "narrow"
    assert _saved_lists(out) == _scored_bytes(out, jobs=2)


NO_POOL = """\
import concurrent.futures.process as _process
def _no_pool(*args, **kwargs):
    raise SystemExit(9)
_process.ProcessPoolExecutor.__init__ = _no_pool
"""


def test_scoring_apart_never_starts_worker_processes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Workers would run code its audit hook cannot see (their start-up included), so
    the process of its own never starts any: here starting one fails it, and the lists
    would be saved under all code instead."""
    out = _build_both(tmp_path)
    real_command = cache.fill_command

    def command(out: Path, key: str) -> list[str]:
        real = real_command(out, key)
        return [*real[:3], cache.FILL_WATCH + NO_POOL + cache.FILL_RUN, *real[4:]]

    monkeypatch.setattr(cache, "fill_command", command)
    counts = _Counts(monkeypatch)
    cli.main(["report", "--jobs", "2", "--out", str(out)])
    assert counts.apart == 1 and _which_key(out) == "narrow"


def test_filling_the_narrow_key_scores_in_one_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build_both(tmp_path)

    def no_pool(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("fill started worker processes")

    monkeypatch.setattr(parallel, "ProcessPoolExecutor", no_pool)
    # This test process has display modules loaded, so nothing is saved; it scored.
    assert cache.fill(out, "0" * 64, str(cache._package()), []) == cache.FILL_DISPLAY


# Display code reached only in a worker process: the lists would differ by --jobs.
WORKER_ONLY_DISPLAY = """
_real_lists = _destination_lists


def _destination_lists(ground, destination):
    import multiprocessing

    if multiprocessing.parent_process() is not None:  # only in a worker process
        import walkbike_routes.report.text
    return _real_lists(ground, destination)
"""


def test_the_narrow_key_is_filled_the_same_way_whatever_jobs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Lists saved under the narrow key come from the one way of scoring whose display
    independence the audit hook checked, so a cold run with two jobs saves what one
    job saves, and a later run with either reuses it."""
    out = _build_both(tmp_path)
    package = _copy_package(tmp_path, monkeypatch)
    _edit(package, "report/scoring.py", WORKER_ONLY_DISPLAY)
    _fill_from(package, monkeypatch)
    saved = {}
    for jobs in ("1", "2"):
        shutil.rmtree(out / cache.FOLDER, ignore_errors=True)
        cli.main(["report", "--jobs", jobs, "--out", str(out)])
        assert _which_key(out) == "narrow"
        saved[jobs] = _saved_lists(out)
    assert saved["1"] == saved["2"]


# Run wherever scoring is imported: marks a worker process that imports it.
WORKER_START_MARK = """
import multiprocessing as _mp
import os as _os

if _mp.current_process().name != "MainProcess":
    open(_os.path.join({folder!r}, f"worker-{{_os.getpid()}}"), "w").close()
"""


def test_scoring_apart_starts_no_worker_that_imports_scoring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A worker imports scoring as it starts, before any hook of its own could be set;
    the process of its own starts none, so nothing runs that its hook did not see."""
    out = _build_both(tmp_path)
    marks = tmp_path / "marks"
    marks.mkdir()
    package = _copy_package(tmp_path, monkeypatch)
    _edit(package, "report/scoring.py", WORKER_START_MARK.format(folder=str(marks)))
    _fill_from(package, monkeypatch)
    cli.main(["report", "--jobs", "2", "--out", str(out)])
    assert _which_key(out) == "narrow"
    assert list(marks.iterdir()) == []
