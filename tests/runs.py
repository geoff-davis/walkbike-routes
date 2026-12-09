"""Demo runs built once per test process and copied into each test's own folder.

Many tests start from the same demo run and only then change it (rebuild its
report, damage its files, patch the code).  Building it once and copying it
saves a whole build for each of them.  A test gets its own copy, so what it
does to its run never reaches another test.

Only for builds that nothing patched: a test that patches what the build reads
(the demo town, say) must build its run itself.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any

import yaml

from walkbike_routes import __main__ as cli
from walkbike_routes import config

# Set by the session fixture in conftest.py: a folder under pytest's own temporary one.
ROOT: Path | None = None
_built: dict[str, Path] = {}


def built(folder: Path, raw: dict[str, Any]) -> Path:
    """The run of the study ``raw``, copied into ``folder`` with its ``study.yaml``,
    as building it there would leave it; the path of its ``out`` folder."""
    if ROOT is None:
        raise RuntimeError("tests.runs.ROOT is set by the session fixture in conftest.py")
    text = yaml.safe_dump(raw)
    key = hashlib.sha256(text.encode()).hexdigest()[:16]
    if key not in _built:
        source = ROOT / key
        source.mkdir()
        (source / "study.yaml").write_text(text)
        cli.build(config.load(source / "study.yaml"), source / "out")
        _built[key] = source
    shutil.copytree(_built[key], folder, dirs_exist_ok=True)
    return folder / "out"
