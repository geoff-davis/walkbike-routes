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
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_EXCEPTION, Future, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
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
    when working here, and as each finishes when in workers.  The first error in
    a worker is raised here as soon as it happens, noting its item, and the items
    not yet started are dropped.  A worker that dies outright is reported with
    the item it was working on, or each it may have been when several were
    running.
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
    spawn = multiprocessing.get_context("spawn")
    # Each worker says here which item it starts, so a worker that dies can be told apart
    # from those still waiting.  (Written straight to the pipe: nothing is lost if the
    # worker dies just after.)
    started = spawn.SimpleQueue()
    pool = ProcessPoolExecutor(
        workers,
        mp_context=spawn,
        initializer=_start,
        initargs=(setup, logging.getLogger().getEffectiveLevel(), started),
    )
    names = [name for name, _ in items]
    finished: list[str] = []
    # Read as each item finishes, so the pipe never fills.
    seen: set[str] = set()
    reading = threading.Lock()

    def read_started() -> set[str]:
        with reading:
            seen.update(_drained(started))
            return set(seen)

    def done(name: str) -> Callable[[Future[R]], None]:
        def log_done(future: Future[R]) -> None:
            # In the pool's own thread, as each finishes; logging is safe there.
            read_started()
            if not future.cancelled() and future.exception() is None:
                finished.append(name)
                log.info("%s %s (%d of %d done)", doing, name, len(finished), len(items))

        return log_done

    futures = [pool.submit(_work, work, name, item) for name, item in items]
    for name, future in zip(names, futures, strict=True):
        future.add_done_callback(done(name))
    try:
        waiting = set(futures)
        while waiting:
            _, waiting = wait(waiting, return_when=FIRST_EXCEPTION)
            failed = [f for f in futures if f.done() and not f.cancelled() and f.exception()]
            if failed:
                # The first to fail, in the items' order; the queued ones never start.
                pool.shutdown(wait=False, cancel_futures=True)
                error = failed[0].exception()
                assert error is not None
                if isinstance(error, BrokenProcessPool):
                    error.add_note(_died(doing, names, futures, read_started()))
                else:
                    error.add_note(
                        f"while {doing} {names[futures.index(failed[0])]}, in a worker process "
                        "(--jobs 1 works in this one)"
                    )
                raise error
        return [future.result() for future in futures]
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    finally:
        # Waits only for items already running; the rest were cancelled above.
        pool.shutdown(wait=True)
        started.close()


def _drained(started: Any) -> set[str]:
    """Every item a worker said it started."""
    found = set()
    while not started.empty():
        found.add(started.get())
    return found


def _died[R](doing: str, names: list[str], futures: list[Future[R]], started: set[str]) -> str:
    """Which item a worker that died was working on: the one started and not finished,
    or each it may have been."""
    unfinished = [
        name
        for name, future in zip(names, futures, strict=True)
        if name in started and not (future.done() and future.exception() is None)
    ]
    if len(unfinished) == 1:
        return f"a worker process died while {doing} {unfinished[0]} (--jobs 1 works in this one)"
    if unfinished:
        return (
            f"a worker process died while {doing} one of: {', '.join(unfinished)} "
            "(--jobs 1 works in this one)"
        )
    return f"a worker process died before {doing} any destination (--jobs 1 works in this one)"


def _start(setup: Callable[[], Any], level: int, started: Any) -> None:
    """A worker's start: log as the command does, and work out the shared context."""
    logging.basicConfig(level=level, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _CONTEXT[:] = [setup(), started]


def _work[T, R](work: Callable[[Any, T], R], name: str, item: T) -> R:
    context, started = _CONTEXT
    started.put(name)
    return work(context, item)
