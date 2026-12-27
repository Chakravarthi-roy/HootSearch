import logging

from timing import timed

log = logging.getLogger(__name__)

# Returns a normal list 
# 'failed' tells apart from a broken search and an empty one!
# Default is False
class Hits(list):
    failed = False

def retrieve(store, method, question, k):
    hits = Hits()
    try:
        with timed("search"):
            hits.extend(store.search(method, question, k))
        if not hits:
            log.warning("empty search results (%s)", method)
    except Exception:
        log.error("search failed (%s)", method, exc_info=True)
        hits.failed = True
    return hits
