"""Saved figures: a second rebuild draws from them, and anything they come from
changing (the run, the code, or ``--fresh``) works them out again."""

from __future__ import annotations

import os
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
