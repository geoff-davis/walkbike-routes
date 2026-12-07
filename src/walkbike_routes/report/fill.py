"""Work out a run's scored lists in a process of their own and save them in its
render cache: ``python -I -m walkbike_routes.report.fill <run> <key> <package folder>``.

The process loads scoring and nothing that only words or draws the lists, so the
lists saved under the key that leaves those modules out cannot depend on them.
An audit hook, set before anything of the package is imported, records every
import, open, compile and run, so a display-only module loaded, read or run in
any way, even without being kept in ``sys.modules``, keeps the lists from that
key.  See :mod:`walkbike_routes.report.cache`.
"""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

WATCHED = ("import", "open", "compile", "exec")


def watch() -> list[tuple[str, Any]]:
    """Start recording the process's imports, opens, compiles and runs: each as
    ``(event, module name or path)``, paths made absolute when seen."""
    seen: list[tuple[str, Any]] = []

    def hook(event: str, args: tuple[Any, ...]) -> None:
        if event not in WATCHED or not args:
            return
        try:
            value = args[0]
            if event == "exec":
                value = getattr(value, "co_filename", "")
            elif event == "compile":
                value = args[1] if len(args) > 1 else ""
            if isinstance(value, (str, bytes, os.PathLike)) and event != "import":
                value = os.path.abspath(value)
            seen.append((event, value))
        except Exception:  # noqa: BLE001  # an event that cannot be read counts as seen
            seen.append((event, repr(args)))

    sys.addaudithook(hook)
    return seen


def main(argv: list[str]) -> int:
    seen = watch()
    # As the command line sets it (walkbike_routes/__main__.py), so scoring's
    # progress shows during a rebuild.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from walkbike_routes.report.cache import fill  # after the hook, so it sees this

    out, key, package = argv
    return fill(Path(out), key, package, seen)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
