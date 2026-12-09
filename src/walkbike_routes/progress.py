"""The clock time a long job should be done by, for its progress lines."""

from __future__ import annotations

import time
from datetime import datetime, timedelta


def eta(started: float, done: int, total: int) -> str:
    """ ", ETA HH:MM" at the pace so far, once an item is done and while some are left.

    ``started`` is a :func:`time.monotonic` reading taken when the first item began.
    """
    if done < 1 or done >= total:
        return ""
    left = (time.monotonic() - started) / done * (total - done)
    return f", ETA {datetime.now() + timedelta(seconds=left):%H:%M}"
