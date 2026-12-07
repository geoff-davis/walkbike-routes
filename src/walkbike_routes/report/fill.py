"""Work out a run's scored lists in a process of their own and save them in its
render cache.

The process loads scoring and nothing that only words or draws the lists, so the
lists saved under the key that leaves those modules out cannot depend on them.
It is started by :func:`walkbike_routes.report.cache.fill_command`, whose
``-I -c`` bootstrap sets an audit hook, written with the standard library only,
before anything of the package is imported, this module and the package's
``__init__`` files included.  The hook records every import, open, compile and
run, so a display-only module loaded, read or run in any way, even without being
kept in ``sys.modules``, keeps the lists from that key, as does any open of a
relative path, which could name a display file through a folder's descriptor.
See :mod:`walkbike_routes.report.cache`.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any


def main(argv: list[str], seen: list[tuple[str, Any]]) -> int:
    """Score the run ``argv`` names and save the lists; ``seen`` is the list the
    bootstrap's audit hook fills."""
    # As the command line sets it (walkbike_routes/__main__.py), so scoring's
    # progress shows during a rebuild.
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from walkbike_routes.report.cache import fill

    out, key, package, *more = argv  # then, if given, how many destinations at once
    return fill(Path(out), key, package, seen, jobs=int(more[0]) if more else 1)
