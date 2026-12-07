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
from collections.abc import Callable, Sequence
from concurrent.futures import Future, ProcessPoolExecutor
from typing import Any

log = logging.getLogger(__name__)

# Destinations worked out at once by default: eight, or fewer on a machine with
# fewer cores.  Beyond eight the rebuild gains little (the steps that add every
# destination up stay on one core), and each worker holds its own copy of the
# run's streets and homes.
DEFAULT_JOBS = min(8, os.cpu_count() or 1)

# In a worker: what :func:`each`'s ``setup`` returned, for every item it is given.
_CONTEXT: list[Any] = []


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
    when working here, and as each finishes when in workers.  An error in a
    worker is raised here, noting the item, and the items not yet started are
    dropped.
    """
    if jobs <= 1 or len(items) <= 1:
        context = local if local is not None else setup()
        found = []
        for number, (name, item) in enumerate(items, 1):
            log.info("%s %s (%d of %d)", doing, name, number, len(items))
            found.append(work(context, item))
        return found
    workers = min(jobs, len(items))
    log.info("%s %d destinations in %d processes", doing, len(items), workers)
    pool = ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_start,
        initargs=(setup, logging.getLogger().getEffectiveLevel()),
    )
    finished: list[str] = []

    def done(name: str) -> Callable[[Future[R]], None]:
        def log_done(future: Future[R]) -> None:
            # In the pool's own thread, as each finishes; logging is safe there.
            if not future.cancelled() and future.exception() is None:
                finished.append(name)
                log.info("%s %s (%d of %d done)", doing, name, len(finished), len(items))

        return log_done

    with pool:
        futures = [pool.submit(_work, work, item) for _, item in items]
        for (name, _), future in zip(items, futures, strict=True):
            future.add_done_callback(done(name))
        try:
            return [
                _result(future, doing, name)
                for (name, _), future in zip(items, futures, strict=True)
            ]
        except BaseException:
            pool.shutdown(wait=True, cancel_futures=True)
            raise


def _result[R](future: Future[R], doing: str, name: str) -> R:
    try:
        return future.result()
    except Exception as error:
        error.add_note(f"while {doing} {name}, in a worker process (--jobs 1 works in this one)")
        raise


def _start(setup: Callable[[], Any], level: int) -> None:
    """A worker's start: log as the command does, and work out the shared context."""
    logging.basicConfig(level=level, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _CONTEXT[:] = [setup()]


def _work[T, R](work: Callable[[Any, T], R], item: T) -> R:
    return work(_CONTEXT[0], item)
