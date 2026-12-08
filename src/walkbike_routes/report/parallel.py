"""Each destination's share of a rebuild, worked out on several cores at once.

``report`` and ``site-export`` work out each destination's risk lists and each
map's page data on their own, so :func:`each` hands them to worker processes and
gives the results back in the destinations' order, the same as one process
would.  What adds every destination up stays in the calling process, after them.

Workers are started fresh ("spawn": forking a process that runs threads can
deadlock), and each reads what every destination needs (the streets, the homes)
once, when it starts, rather than being sent it with each destination.
"""

from __future__ import annotations

import logging
import multiprocessing
import os
import time
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from datetime import datetime, timedelta
from typing import Any

log = logging.getLogger(__name__)

# Destinations worked out at once by default: eight, or fewer on a machine with
# fewer cores.  Beyond eight the rebuild gains little (the steps that add every
# destination up stay on one core), and each worker holds its own copy of the
# run's streets and homes.
DEFAULT_JOBS = min(8, os.cpu_count() or 1)

# In a worker: what :func:`each`'s ``setup`` returned, for every item it is given.
_CONTEXT: list[Any] = []


def _eta(started: float, done: int, total: int) -> str:
    """ ", ETA HH:MM" at the pace so far, once an item is done and while some are left."""
    if done < 1 or done >= total:
        return ""
    left = (time.monotonic() - started) / done * (total - done)
    return f", ETA {datetime.now() + timedelta(seconds=left):%H:%M}"


def each[C, T, R](
    work: Callable[[C, T], R],
    items: Sequence[tuple[str, T]],
    *,
    jobs: int,
    setup: Callable[[], C],
    doing: str,
    local: C | None = None,
) -> list[R]:
    """``work(context, item)`` for each ``(name, item)``, the results in ``items``' order.

    With ``jobs`` above 1 and more than one item, in up to ``jobs`` worker
    processes, each starting with ``context = setup()``; else here, with
    ``local`` (or ``setup()``) as the context.  ``work`` and ``setup`` are sent
    to the workers, so must be module-level functions (or partials of them), and
    the items and results must pickle.

    Progress is logged here, as "``doing`` <name> (n of N)": before each item
    when working here, and as each finishes when in workers. Once an item is
    done and while some are left, the line adds the clock time all should be
    done by at the pace so far ("ETA 14:05").  After an error in a
    worker no further item starts; once those running have finished, the first
    error (in ``items``' order) is raised here, noting its item.  A worker that
    dies outright is reported with the items in progress, since it may have died
    on any of them or while starting.
    """
    started = time.monotonic()
    if jobs <= 1 or len(items) <= 1:
        context = local if local is not None else setup()
        started = time.monotonic()
        results = []
        for number, (name, item) in enumerate(items, 1):
            eta = _eta(started, number - 1, len(items))
            log.info("%s %s (%d of %d%s)", doing, name, number, len(items), eta)
            results.append(work(context, item))
        return results
    workers = min(jobs, len(items))
    log.info("%s %d destinations in %d processes", doing, len(items), workers)
    # No more items are handed to the pool than there are workers, and the next only
    # when one finishes: nothing waits in the pool's queue, so after a failure no
    # further item starts, and the one shutdown below waits only for those running.
    running: dict[Future[R], int] = {}
    found: dict[int, R] = {}
    failed: dict[int, BaseException] = {}
    broken: list[int] = []  # the items in progress when a worker died
    upcoming = iter(range(len(items)))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_start,
        initargs=(setup, logging.getLogger().getEffectiveLevel()),
    ) as pool:
        done_unlogged: list[int] = []
        logged = 0

        def report_done() -> None:
            """Log the items finished since last time, after any error has been taken in."""
            nonlocal logged
            for index in done_unlogged:
                logged += 1
                eta = _eta(started, logged, len(items))
                log.info("%s %s (%d of %d done%s)", doing, items[index][0], logged, len(items), eta)
            done_unlogged.clear()

        def settle() -> None:
            """Take in every finished item: its result, or its error."""
            for future in [f for f in running if f.done()]:
                index = running.pop(future)
                problem = future.exception()
                if problem is None:
                    found[index] = future.result()
                    done_unlogged.append(index)
                else:
                    failed[index] = problem
                    if isinstance(problem, BrokenProcessPool):
                        broken.append(index)

        while True:
            while len(running) < workers:
                # Checked right before each item is handed out, with nothing (not even
                # logging) between: once any item has failed, no other starts.
                settle()
                if failed:
                    break
                index = next(upcoming, None)
                if index is None:
                    break
                try:
                    running[pool.submit(_work, work, items[index][1])] = index
                except BrokenProcessPool as refused:  # the items running say which
                    failed.setdefault(index, refused)
            if not running:
                break
            wait(running, return_when=FIRST_COMPLETED)
            settle()
            report_done()
        report_done()
    if failed:
        first = min(failed)
        error = failed[first]
        if isinstance(error, BrokenProcessPool):
            names = ", ".join(items[i][0] for i in sorted(broken)) or "none"
            error.add_note(
                f"a worker process died; the destinations in progress were: {names}. It may "
                "have died on one of them or while starting up (--jobs 1 runs them in this "
                "process)"
            )
        else:
            error.add_note(
                f"while {doing} {items[first][0]}, in a worker process (--jobs 1 runs it in "
                "this process)"
            )
        raise error
    return [found[i] for i in range(len(items))]


def _start(setup: Callable[[], Any], level: int) -> None:
    """A worker's start: log as the command does, and work out the shared context."""
    logging.basicConfig(level=level, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _CONTEXT[:] = [setup()]


def _work[T, R](work: Callable[[Any, T], R], item: T) -> R:
    return work(_CONTEXT[0], item)
