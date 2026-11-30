"""Run the latest call after a quiet interval."""

import inspect
import logging
import math
import threading
import time
from functools import wraps

logger = logging.getLogger(__name__)


def recall(fn, wait_time):
    """Wrap a synchronous function; calls return None and run later in a worker.

    Only Python functions and bound methods are supported. The calling thread
    must be single-threaded; calling the wrapper from its target is unsupported.
    Arguments are kept by reference. Background work may be lost at process exit.
    """
    if not (inspect.isfunction(fn) or inspect.ismethod(fn)) or (
        inspect.iscoroutinefunction(fn)
        or inspect.isasyncgenfunction(fn)
        or inspect.isgeneratorfunction(fn)
    ):
        raise TypeError("fn must be a synchronous Python function or bound method")
    if isinstance(wait_time, bool) or not isinstance(wait_time, (int, float)):
        raise TypeError("wait_time must be a number of seconds")
    try:
        wait_time = float(wait_time)
    except OverflowError:
        raise ValueError("wait_time must be finite and greater than zero") from None
    if not math.isfinite(wait_time) or wait_time <= 0:
        raise ValueError("wait_time must be finite and greater than zero")

    condition = threading.Condition()
    pending = None
    deadline = 0.0
    thread = None

    def worker():
        nonlocal pending, thread
        while True:
            with condition:
                if pending is None:
                    thread = None
                    return
                remaining = deadline - time.monotonic()
                if remaining > 0:
                    condition.wait(min(remaining, threading.TIMEOUT_MAX))
                    continue
                args, kwargs = pending
                pending = None

            try:
                fn(*args, **kwargs)
            except Exception:
                logger.exception("Debounced function failed")

    @wraps(fn)
    def wrapper(*args, **kwargs):
        nonlocal pending, deadline, thread
        with condition:
            pending = (args, kwargs)
            deadline = time.monotonic() + wait_time
            if thread is None:
                thread = threading.Thread(target=worker, daemon=True)
                try:
                    thread.start()
                except RuntimeError:
                    thread = None
                    pending = None
                    raise
            condition.notify()

    return wrapper
