import logging
import time
from contextlib import contextmanager

log = logging.getLogger("timing")

@contextmanager
def timed(label, results=None):
    start = time.perf_counter()
    try:
        yield
    finally:
        seconds = time.perf_counter() - start
        log.info("%s | %.0f ms", label, seconds * 1000)
        if results is not None:
            results[label] = results.get(label, 0.0) + seconds
