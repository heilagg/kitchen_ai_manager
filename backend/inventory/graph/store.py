"""Access to the Relate store.

Relate is embedded: the database runs inside this Django process and keeps
everything in one file (single-file mode, ``*.rl``). Two Relate rules shape
this module:

* a connection is thread-affine (``relate.threadsafety == 1``), and
* only one writable connection per store file may be open at a time,
  across processes and inside one process.

So the process owns exactly one connection, opened lazily on a dedicated
worker thread. Every query is submitted to that thread, which also
serializes writes. Django's threaded dev server can call ``run()`` from
any request thread safely.
"""

import atexit
import logging
import queue
import threading
from concurrent.futures import Future
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)


class GraphUnavailable(Exception):
    """The Relate store cannot be used (missing file, locked by another process...)."""


MISSING_STORE_MESSAGE = (
    "The kitchen graph store was not found at {path}. "
    "Create it with: python manage.py seed_graph"
)
LOCKED_STORE_MESSAGE = (
    "The kitchen graph store {path} is open in another process "
    "(Relate allows one writer per file). Stop the running server and retry."
)


class _Worker:
    """One daemon thread that runs submitted callables in order.

    A daemon thread (unlike ThreadPoolExecutor) is still alive when atexit
    handlers run, so the connection can be closed and checkpointed cleanly.
    """

    def __init__(self):
        self._queue = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name="relate-graph", daemon=True)
        self._thread.start()

    def _loop(self):
        while True:
            item = self._queue.get()
            if item is None:
                return
            fn, future = item
            try:
                future.set_result(fn())
            except BaseException as exc:  # noqa: BLE001 - re-raised in the caller
                future.set_exception(exc)

    def submit(self, fn):
        future = Future()
        self._queue.put((fn, future))
        return future

    def shutdown(self, wait=True):
        self._queue.put(None)
        if wait:
            self._thread.join()


class GraphStore:
    def __init__(self):
        self._executor = None
        self._conn = None
        self._path = None
        self._lock = threading.Lock()

    # -- lifecycle ---------------------------------------------------------
    def configure(self, path=None, create=False):
        """Point the store at ``path`` (defaults to settings.RELATE_STORE_PATH).

        ``create=True`` allows a missing file to be created (seed commands, tests).
        """
        with self._lock:
            self._close_locked()
            self._path = str(path or settings.RELATE_STORE_PATH)
            self._create = create

    def _ensure_executor(self):
        if self._executor is None:
            self._executor = _Worker()

    def _open_on_worker(self):
        # Runs on the worker thread: the connection belongs to this thread.
        import relate

        if self._conn is not None:
            return
        path = Path(self._path or settings.RELATE_STORE_PATH)
        create = getattr(self, "_create", False)
        if not path.exists() and not create:
            raise GraphUnavailable(MISSING_STORE_MESSAGE.format(path=path))
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._conn = relate.connect(str(path))
        except relate.Error as exc:
            if "locked" in str(exc).lower():
                raise GraphUnavailable(LOCKED_STORE_MESSAGE.format(path=path)) from exc
            raise GraphUnavailable(f"Could not open the graph store {path}: {exc}") from exc
        logger.info("Relate store opened: %s", path)

    def _close_locked(self):
        if self._executor is not None:
            def _close():
                if self._conn is not None:
                    try:
                        self._conn.close()  # checkpoints the WAL into the .rl file
                    finally:
                        self._conn = None

            self._executor.submit(_close).result()
            self._executor.shutdown(wait=True)
            self._executor = None

    def close(self):
        with self._lock:
            self._close_locked()

    # -- queries -----------------------------------------------------------
    def run(self, query, params=None):
        """Run one Cypher statement and return a list of plain dicts."""
        with self._lock:
            self._ensure_executor()
            executor = self._executor

        def _work():
            self._open_on_worker()
            cursor = self._conn.execute(query, params or {})
            return [dict(row) for row in cursor]

        return executor.submit(_work).result()

    def run_many(self, statements):
        """Run several (query, params) pairs in one Relate transaction."""
        with self._lock:
            self._ensure_executor()
            executor = self._executor

        def _work():
            self._open_on_worker()
            conn = self._conn
            conn.autocommit = False
            try:
                results = [[dict(row) for row in conn.execute(q, p or {})] for q, p in statements]
                conn.commit()
                return results
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.autocommit = True

        return executor.submit(_work).result()

    def flush(self):
        with self._lock:
            self._ensure_executor()
            executor = self._executor

        def _work():
            self._open_on_worker()
            self._conn.flush()

        executor.submit(_work).result()

    @property
    def path(self):
        return self._path or str(settings.RELATE_STORE_PATH)


store = GraphStore()
atexit.register(store.close)


def run(query, params=None):
    return store.run(query, params)


def run_many(statements):
    return store.run_many(statements)
