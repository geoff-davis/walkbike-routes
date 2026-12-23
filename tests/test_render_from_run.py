"""The risk lists and overlap are made by ``report`` from a run's saved routes, not by ``run``."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
import yaml

from tests import runs
from walkbike_routes import __main__ as cli
from walkbike_routes import study
from walkbike_routes.analysis import exposure_factors, exposure_rules, screens
from walkbike_routes.report import cache as render_cache
from walkbike_routes.report import map as report
from walkbike_routes.report import scoring, site_export, text

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


@dataclass(frozen=True)
class _LooserRule(exposure_rules.FixFirst):
    """The priority rule with a made-up new default: 1 traffic danger point, not 3."""

    min_points: float = 1.0


def _build(folder: Path, **settings: object) -> Path:
    """The demo run to the school, with no report yet (built once, copied here)."""
    raw = yaml.safe_load(DEMO.read_text())
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["site"] = {"publish": True}
    raw.update(settings)
    return runs.built(folder, raw)


@pytest.fixture
def out(tmp_path: Path) -> Path:
    return _build(tmp_path)


def _hashes(out: Path) -> dict[str, str]:
    return {
        str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.suffix in (".parquet", ".csv") and ".render-cache" not in p.parts
    }


def _priority(out: Path) -> int:
    """How many places the run's lists put in the priority tier."""
    return sum(int(t.tier.eq("priority").sum()) for t in scoring.score(out).values() if "tier" in t)


def _no_routing(*_: object, **__: object) -> None:
    raise AssertionError("report routed again")


def test_report_alone_shows_new_words_and_a_new_default_rule(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cli.main(["report", "--out", str(out)])
    before = (out / "report.md").read_text()
    assert "**Priority:** A place with 3 or more traffic danger points" in before
    saved = _hashes(out)
    first = _priority(out)
    # Nothing routes from here on.
    monkeypatch.setattr(study, "analyze", _no_routing)
    monkeypatch.setattr(study, "active_run", _no_routing)
    monkeypatch.setattr(cli, "build", _no_routing)
    # New words for every factor, and a new default priority rule in the code.
    words = exposure_factors.factor_words
    monkeypatch.setattr(exposure_factors, "factor_words", lambda *a: f"made-up {words(*a)}")
    monkeypatch.setattr(exposure_rules, "FixFirst", _LooserRule)
    cli.main(["report", "--fresh", "--out", str(out)])
    cli.main(["site-export", "--fresh", "--out", str(out)])
    after = (out / "report.md").read_text()
    assert "made-up " not in before and "made-up " in after
    assert "**Priority:** A place with 1 or more traffic danger points" in after
    assert _priority(out) > first  # more places meet the looser rule
    page = (out / "school" / "map.html").read_text()
    assert "made-up " in page and "Priority: 1 or more traffic danger points" in page
    places = json.loads((out / "site" / "site.json").read_text())["priority"]
    assert places and all("made-up " in p["why"] for p in places)
    # The routes are as the run left them, and no lists were saved beside them.
    assert _hashes(out) == saved
    assert not list(out.rglob("exposure_*.parquet")) and not list(out.rglob("overlap.parquet"))


def test_report_alone_rewords_the_screen_and_whose_homes_count(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    town = [d | {"nearest": "town"} for d in yaml.safe_load(DEMO.read_text())["destinations"]]
    out = _build(tmp_path, destinations=town)
    # The run saves the screen and the summary as data: keys and names, no words.
    summary = (out / "summary.csv").read_text()
    assert "homes_counted" not in summary and "nearer by street" not in summary
    saved = [pd.read_parquet(p) for p in sorted(out.rglob("screen.parquet"))]
    assert saved and sum(len(t) for t in saved) > 0
    for table in saved:
        assert not {"label", "best_part"} & set(table.columns)
        assert set(table.treatment) <= set(screens.TREATMENT_WORDS)
    words = set(screens.TREATMENT_WORDS.values())
    kinds = {k for t in saved for k in t.place_kind} | {k for t in saved for k in t.best_part_kind}
    assert {"street", "junction", "section"} <= kinds  # a street with a best part, and a junction
    assert not any(isinstance(v, str) and v in words for t in saved for v in t.to_numpy().ravel())
    cli.main(["report", "--out", str(out)])
    before = (out / "report.md").read_text()
    assert "nearer by street to it than to Downtown" in before
    hashes = _hashes(out)
    # Nothing routes from here on.
    monkeypatch.setattr(study, "analyze", _no_routing)
    monkeypatch.setattr(study, "active_run", _no_routing)
    monkeypatch.setattr(cli, "build", _no_routing)
    # The demo town is small: its signals help fewer than the 10 people a listed one must.
    monkeypatch.setattr(screens, "PRIORITY_PEOPLE", 0.0)
    # New words for a treatment, for each kind of place, and for whose homes count.
    monkeypatch.setitem(screens.TREATMENT_WORDS, "signal", "made-up beacon")
    for kind in ("junction", "street", "span"):
        old = getattr(screens, f"{kind}_label")
        monkeypatch.setattr(screens, f"{kind}_label", lambda *a, o=old, k=kind: f"New{k} {o(*a)}")
    counted = text.homes_counted
    monkeypatch.setattr(text, "homes_counted", lambda s, d: f"made-up {counted(s, d)}")
    cli.main(["report", "--fresh", "--out", str(out)])
    cli.main(["site-export", "--fresh", "--out", str(out)])
    after = (out / "report.md").read_text()
    page = (out / "school" / "map.html").read_text()
    for found in (after, page):
        assert "made-up beacon" in found and "signal or crossing beacon" not in found
        assert "Newjunction " in found and "Newstreet " in found
        assert "Newspan " in found  # a whole street's best part
    assert "made-up nearer by street to it than to Downtown" in after
    assert "made-up nearer by street to it than to Downtown" in page
    assert "made-up" not in before
    assert _hashes(out) == hashes  # the run's files are as it left them


def test_the_configs_own_setting_still_wins_over_a_new_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path, exposure={"fix_first": {"min_points": 4}})
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["exposure_overrides"] == {"fix_first": {"min_points": 4}}
    assert manifest["exposure"]["fix_first"]["min_people"] == 10  # the full rules, as a record
    monkeypatch.setattr(exposure_rules, "FixFirst", _LooserRule)
    cli.main(["report", "--out", str(out)])
    text = (out / "report.md").read_text()
    assert "**Priority:** A place with 4 or more traffic danger points" in text
    # A setting the config would refuse is refused from the manifest too.
    manifest["exposure_overrides"] = {"fix_first": {"min_points": None}}
    (out / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(SystemExit) as stop:
        cli.main(["report", "--out", str(out)])
    assert stop.value.code == 2


def test_a_folder_from_an_older_version_is_refused(
    out: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["run_format"] == scoring.RUN_FORMAT
    del manifest["run_format"]
    (out / "manifest.json").write_text(json.dumps(manifest))
    for command in ("report", "site-export"):
        with pytest.raises(SystemExit) as stop:
            cli.main([command, "--out", str(out)])
        assert stop.value.code == 2
        assert (
            "made by an older version; run it again once with `walkbike-routes run`"
            in capsys.readouterr().err
        )
    assert not (out / "report.md").exists() and not (out / "site").exists()
    with pytest.raises(scoring.OldRunError):
        report.build_maps(out)


def _site_files(out: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(out)): p.read_bytes()
        for p in sorted((out / "site").rglob("*"))
        if p.is_file()
    }


def test_report_with_site_writes_the_same_export_from_one_scoring(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path)
    cli.main(["report", "--out", str(out)])
    cli.main(["site-export", "--out", str(out)])
    apart = _site_files(out)
    pages = {p: (out / p).read_bytes() for p in ("report.md", "school/map.html")}
    scorings = []
    real = scoring.score

    def counted(*args: Any, **kwargs: Any) -> Any:
        scorings.append(1)
        return real(*args, **kwargs)

    for module in (scoring, site_export, report, render_cache):
        monkeypatch.setattr(module, "score", counted)
    cli.main(["report", "--site", "--fresh", "--out", str(out)])
    assert len(scorings) == 1
    assert _site_files(out) == apart
    assert {p: (out / p).read_bytes() for p in pages} == pages


def test_report_takes_crash_layers_only_with_site(out: Path) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["report", "--crash-layers", "--out", str(out)])
    assert stop.value.code == 2


def test_report_with_site_refuses_a_run_without_destinations(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "_has_destinations", lambda _: False)
    cli.main(["report", "--out", str(out)])  # maps and report: nothing to draw, no error
    with pytest.raises(SystemExit) as stop:
        cli.main(["report", "--site", "--out", str(out)])
    assert stop.value.code == 2
    assert not (out / "site").exists()


def test_a_rebuild_logs_its_progress_through_the_destinations(
    out: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    cli.main(["report", "--fresh", "--out", str(out)])
    lines = [r.getMessage() for r in caplog.records]
    assert any(re.fullmatch(r"scoring \S+ \(1 of \d+\)", line) for line in lines)
    assert any(re.fullmatch(r"drawing the map of \S+ \(1 of \d+\)", line) for line in lines)
