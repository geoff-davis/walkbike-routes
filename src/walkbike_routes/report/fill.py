"""Work out a run's scored lists in a process of their own and save them in its
render cache: ``python -I -m walkbike_routes.report.fill <run> <key> <package folder>``.

The process loads scoring and nothing that only words or draws the lists, so the
lists saved under the key that leaves those modules out cannot depend on them.
See :mod:`walkbike_routes.report.cache`.
"""

from __future__ import annotations

import sys
from pathlib import Path

from walkbike_routes.report.cache import fill


def main(argv: list[str]) -> int:
    out, key, package = argv
    return fill(Path(out), key, package)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
