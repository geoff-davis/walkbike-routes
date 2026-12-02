"""The risk lists and overlap are made by ``report`` from a run's saved routes, not by ``run``."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

from walkbike_routes import __main__ as cli
from walkbike_routes import config, study
from walkbike_routes.analysis import exposure_factors, exposure_rules
from walkbike_routes.report import map as report
from walkbike_routes.report import scoring

DEMO = Path(__file__).resolve().parents[1] / "config" / "demo.yaml"


@dataclass(frozen=True)
class _LooserRule(exposure_rules.FixFirst):
    """The priority rule with a made-up new default: 1 risk point, not 3."""

    min_points: float = 1.0


def _build(folder: Path, **settings: object) -> Path:
    """The demo run to the school, with no report yet."""
    raw = yaml.safe_load(DEMO.read_text())
    raw["destinations"] = [d for d in raw["destinations"] if d["id"] == "school"]
    raw["site"] = {"publish": True}
    raw.update(settings)
    path = folder / "study.yaml"
    path.write_text(yaml.safe_dump(raw))
    cli.build(config.load(path), folder / "out")
    return folder / "out"


@pytest.fixture
def out(tmp_path: Path) -> Path:
    return _build(tmp_path)


def _hashes(out: Path) -> dict[str, str]:
    return {
        str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.rglob("*"))
        if p.is_file() and p.suffix in (".parquet", ".csv")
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
    assert "**Priority:** A place with 3 or more risk points" in before
    saved = _hashes(out)
    first = _priority(out)
    # Nothing routes from here on.
    monkeypatch.setattr(study, "analyze", _no_routing)
    monkeypatch.setattr(study, "active_run", _no_routing)
    monkeypatch.setattr(cli, "build", _no_routing)
    # New words for every factor, and a new default priority rule in the code.
    words = exposure_factors.factor_words
    monkeypatch.setattr(exposure_factors, "factor_words", lambda f: f"made-up {words(f)}")
    monkeypatch.setattr(exposure_rules, "FixFirst", _LooserRule)
    cli.main(["report", "--out", str(out)])
    cli.main(["site-export", "--out", str(out)])
    after = (out / "report.md").read_text()
    assert "made-up " not in before and "made-up " in after
    assert "**Priority:** A place with 1 or more risk points" in after
    assert _priority(out) > first  # more places meet the looser rule
    page = (out / "school" / "map.html").read_text()
    assert "made-up " in page and "Priority: 1 or more risk points" in page
    places = json.loads((out / "site" / "site.json").read_text())["priority"]
    assert places and all("made-up " in p["why"] for p in places)
    # The routes are as the run left them, and no lists were saved beside them.
    assert _hashes(out) == saved
    assert not list(out.rglob("exposure_*.parquet")) and not list(out.rglob("overlap.parquet"))


def test_the_configs_own_setting_still_wins_over_a_new_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = _build(tmp_path, exposure={"fix_first": {"min_points": 4}})
    manifest = json.loads((out / "manifest.json").read_text())
    assert manifest["exposure_overrides"] == {"fix_first": {"min_points": 4}}
    assert manifest["exposure"]["fix_first"]["min_people"] == 5  # the full rules, as a record
    monkeypatch.setattr(exposure_rules, "FixFirst", _LooserRule)
    cli.main(["report", "--out", str(out)])
    text = (out / "report.md").read_text()
    assert "**Priority:** A place with 4 or more risk points" in text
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
