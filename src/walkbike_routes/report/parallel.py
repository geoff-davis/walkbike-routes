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
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from typing import Any

log = logging.getLogger(__name__)

# Destinations worked out at once by default: eight, or fewer on a machine with
# fewer cores.  Beyond eight the rebuild gains little (the steps that add every
# destination up stay on one core), and each worker holds its own copy of the
# run's streets and homes.
DEFAULT_JOBS = min(8, os.cpu_count() or 1)

# In a worker: what :func:`each`'s ``setup`` returned, for every item it is given,
# and the list its audit hook fills, if it has one (:func:`audit_workers`).
_CONTEXT: list[Any] = []
# Here: the audit hook's code workers set before their setup, if any, and what the
# workers' hooks saw.
_AUDIT: list[str] = []
_SEEN: list[tuple[str, Any]] = []


def audit_workers(code: str | None) -> None:
    """Have the workers :func:`each` starts from now on run ``code`` first, before
    their setup: code that sets an audit hook filling a list called ``seen``, as
    :data:`walkbike_routes.report.cache.FILL_WATCH` does.  What it sees comes back
    with each item (:func:`worker_events`).  None stops it, and forgets what was seen."""
    _AUDIT[:] = [] if code is None else [code]
    if code is None:
        _SEEN.clear()


def worker_events() -> list[tuple[str, Any]]:
    """What the workers' audit hooks saw since :func:`audit_workers` was given code."""
    return list(_SEEN)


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
    when working here, and as each finishes when in workers.  After an error in a
    worker no further item starts; once those running have finished, the first
    error (in ``items``' order) is raised here, noting its item.  A worker that
    dies outright is reported with the items in progress, since it may have died
    on any of them or while starting.
    """
    if jobs <= 1 or len(items) <= 1:
        context = local if local is not None else setup()
        results = []
        for number, (name, item) in enumerate(items, 1):
            log.info("%s %s (%d of %d)", doing, name, number, len(items))
            results.append(work(context, item))
        return results
    workers = min(jobs, len(items))
    log.info("%s %d destinations in %d processes", doing, len(items), workers)
    # No more items are handed to the pool than there are workers, and the next only
    # when one finishes: nothing waits in the pool's queue, so after a failure no
    # further item starts, and the one shutdown below waits only for those running.
    running: dict[Future[tuple[R, list[tuple[str, Any]]]], int] = {}
    found: dict[int, R] = {}
    failed: dict[int, BaseException] = {}
    broken: list[int] = []  # the items in progress when a worker died
    upcoming = iter(range(len(items)))
    with ProcessPoolExecutor(
        workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=_start,
        initargs=(setup, logging.getLogger().getEffectiveLevel(), _AUDIT[0] if _AUDIT else None),
    ) as pool:
        done_unlogged: list[int] = []
        logged = 0

        def report_done() -> None:
            """Log the items finished since last time, after any error has been taken in."""
            nonlocal logged
            for index in done_unlogged:
                logged += 1
                log.info("%s %s (%d of %d done)", doing, items[index][0], logged, len(items))
            done_unlogged.clear()

        def settle() -> None:
            """Take in every finished item: its result, or its error."""
            for future in [f for f in running if f.done()]:
                index = running.pop(future)
                problem = future.exception()
                if problem is None:
                    found[index], events = future.result()
                    _SEEN.extend(events)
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


def _start(setup: Callable[[], Any], level: int, audit: str | None) -> None:
    """A worker's start: set the audit hook, if asked, then log as the command does
    and work out the shared context."""
    seen: list[tuple[str, Any]] | None = None
    if audit is not None:
        names: dict[str, Any] = {}
        exec(audit, names)  # noqa: S102 - the package's own hook code (cache.FILL_WATCH)
        seen = names["seen"]
    logging.basicConfig(level=level, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _CONTEXT[:] = [setup(), seen]


def _work[T, R](work: Callable[[Any, T], R], item: T) -> tuple[R, list[tuple[str, Any]]]:
    """``work`` on one item, and what the audit hook saw since the last (with the
    worker's setup, for its first)."""
    context, seen = _CONTEXT
    found = work(context, item)
    if seen is None:
        return found, []
    events = list(seen)
    seen.clear()
    return found, events
