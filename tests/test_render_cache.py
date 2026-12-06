"""Saved figures: a second rebuild draws from them, and anything they come from
changing (the run, the code, or ``--fresh``) works them out again."""

from __future__ import annotations

import hashlib
import os
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from tests.test_render_from_run import _build
from walkbike_routes import __main__ as cli
from walkbike_routes.report import cache, scoring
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
    assert len(list((out / cache.FOLDER).iterdir())) == 1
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
    assert len(list((out / cache.FOLDER).iterdir())) == 1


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
    """RC-1: anything else under .render-cache, or behind a link, is left alone."""
    out = _build(tmp_path)
    _rebuild(out)
    old = next(p for p in (out / cache.FOLDER).iterdir() if p.is_dir())
    notes = out / cache.FOLDER / "review-notes"
    notes.mkdir()
    (notes / "keep.txt").write_text("keep")
    lookalike = out / cache.FOLDER / ("0" * cache.KEY_LENGTH)  # a key's name, no mark
    lookalike.mkdir()
    (lookalike / "keep.txt").write_text("keep")
    monkeypatch.setattr(cache, "code_fingerprint", lambda: "new code")
    _rebuild(out)
    assert not old.exists()
    assert (notes / "keep.txt").exists() and (lookalike / "keep.txt").exists()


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
    return next(p for p in (out / cache.FOLDER).iterdir() if (p / cache.MARK).is_file())


def test_an_unmarked_current_key_is_left_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RC-1: a folder named as the current key but without the mark is not used,
    written to or cleared."""
    out = _build(tmp_path)
    _rebuild(out)
    key = _key(out)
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


def _replace_scored_with_a_file(key: Path) -> None:
    shutil.rmtree(key / "scored")
    (key / "scored").write_text("not a folder")


def _empty_pages(key: Path) -> None:
    for page in (key / "pages").glob("*.json"):
        page.write_text("[]")


def _empty_pages_with_their_hash(key: Path) -> None:
    for page in (key / "pages").glob("*.json"):
        page.write_text(f"{hashlib.sha256(b'[]').hexdigest()}\n[]")


def _empty_index(key: Path) -> None:
    (key / "scored" / "index.json").write_text("[]")


def _empty_index_with_its_hash(key: Path) -> None:
    text = '{"tables": []}'
    (key / "scored" / "index.json").write_text(
        f"{hashlib.sha256(text.encode()).hexdigest()}\n{text}"
    )


@pytest.mark.parametrize(
    "damage",
    [
        _replace_scored_with_a_file,
        _empty_pages,
        _empty_pages_with_their_hash,
        _empty_index,
        _empty_index_with_its_hash,
    ],
)
def test_damaged_saved_figures_are_worked_out_again(
    tmp_path: Path, damage: Callable[[Path], None]
) -> None:
    """RC-4: a damaged cache gives the same pages as a whole one."""
    out = _build(tmp_path)
    _rebuild(out)
    first = _written(out)
    damage(_key(out))
    _rebuild(out)
    assert _written(out) == first


def _link_a_table(key: Path) -> None:
    table = key / "scored" / "0.parquet"
    moved = key.parent.parent.parent / "moved.parquet"  # outside the run
    table.rename(moved)
    table.symlink_to(moved)


def _pipe_for_a_table(key: Path) -> None:
    table = key / "scored" / "0.parquet"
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
    damage(_key(out))
    _rebuild(out)
    assert counts.scored == 2
    assert _written(out) == first
