import hashlib
import logging
import os
import threading
import time
from dataclasses import dataclass

from chunkers import make_chunker
from config import METHODS
from loader import SkippedFile, load
from security import doc_path, is_inside
from timing import timed

log = logging.getLogger("sync")

class StorageError(Exception):
    """Embedding or database trouble: not the file's fault, so retry later."""

@dataclass
class Summary:
    total: int = 0
    new: int = 0
    updated: int = 0
    removed: int = 0
    skipped: int = 0
    failed: int = 0

    def line(self, log_file):
        return (f"Synced {self.total} files! ({self.new} new, {self.updated} updated, "
                f"{self.removed} removed, {self.skipped} skipped, {self.failed} failed)"
                f" · details in {log_file}")

def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()

class Pipeline:
    def __init__(self, cfg, store):
        self.cfg = cfg
        self.store = store
        self.lock = threading.RLock()

    def _embed(self, texts):
        try:
            return self.store.embed(texts)
        except Exception as e:
            raise StorageError("embedding failed") from e

    def files(self):
        folder = self.cfg.docs_dir
        os.makedirs(folder, exist_ok=True)
        names = []
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not name.lower().endswith(self.cfg.extensions) or os.path.isdir(path):
                continue
            if not is_inside(path, folder):
                log.warning("%s | ignored: link points outside the docs folder", name)
                continue
            names.append(name)
        return names

    # Bring the active collection up to date
    # quiet=True -> instead of terminal, goes to logs
    def sync(self, settle=0.0, quiet=False, timings=None):
        with self.lock:
            method = self.cfg.method
            chunker = make_chunker(method, self.cfg, self._embed)
            names = self.files()
            stored = self.store.hashes(method)
            old_bad = self.store.bad_files(method)
            bad = {}
            summary = Summary(total=len(names))
            if not quiet:
                log.info("collection docqa_%s", method)

            for name in names:
                path = os.path.join(self.cfg.docs_dir, name)
                digest = None
                try:
                    # The watcher waits for files that are still being written.
                    if settle and time.time() - os.path.getmtime(path) < settle:
                        if name in old_bad:
                            bad[name] = old_bad[name]
                        continue
                    if os.path.getsize(path) > self.cfg.max_file_mb * 1024 * 1024:
                        self.store.delete_source(method, name)
                        summary.skipped += 1
                        if not quiet:
                            log.warning("%s | skipped | over %s MB", name, self.cfg.max_file_mb)
                        continue
                    digest = file_hash(path)
                    if name in old_bad and old_bad[name][0] == digest:
                        bad[name] = old_bad[name]
                        status = old_bad[name][1]
                        setattr(summary, status, getattr(summary, status) + 1)
                        if not quiet:
                            log.info("%s | %s earlier, unchanged", name, status)
                        continue
                    if stored.get(name) == digest:
                        if not quiet:
                            log.info("%s | unchanged", name)
                        continue
                    with timed(f"index {method} {name}", timings):
                        chunks = chunker.chunk(load(path))
                        if not chunks:
                            raise SkippedFile("no chunks")
                        try:
                            self.store.replace(method, name, digest, chunks)
                        except Exception as e:
                            raise StorageError("could not store chunks") from e
                    if name in stored:
                        summary.updated += 1
                    else:
                        summary.new += 1
                    log.info("%s | indexed | %d chunks", name, len(chunks))
                except SkippedFile as e:
                    log.warning("%s | skipped | %s", name, e)
                    self.store.delete_source(method, name)   # the old version is gone
                    bad[name] = [digest, "skipped"]
                    summary.skipped += 1
                except (StorageError, OSError):
                    log.error("%s | failed, will retry", name, exc_info=True)
                    summary.failed += 1
                except Exception:
                    log.error("%s | failed", name, exc_info=True)
                    bad[name] = [digest, "failed"]   # old chunks are kept
                    summary.failed += 1

            for name in set(stored) - set(names):
                self.store.delete_source(method, name)
                log.info("%s | removed", name)
                summary.removed += 1

            if bad != old_bad:
                self.store.save_bad_files(method, bad)
            return summary

    def watch(self, stop):
        while not stop.wait(self.cfg.watch_interval):
            try:
                self.sync(settle=2.0, quiet=True)
            except Exception:
                logging.getLogger("watcher").error("sync failed", exc_info=True)

    def start_watcher(self):
        stop = threading.Event()
        threading.Thread(target=self.watch, args=(stop,), daemon=True).start()
        return stop

    def delete_document(self, name):
        """Remove the file and its chunks from every collection."""
        path = doc_path(name, self.cfg.docs_dir)
        with self.lock:
            found = os.path.isfile(path) or any(
                name in self.store.hashes(m) for m in METHODS)
            if os.path.isfile(path) or os.path.islink(path):
                os.remove(path)
            for method in METHODS:
                self.store.delete_source(method, name)
            return found
