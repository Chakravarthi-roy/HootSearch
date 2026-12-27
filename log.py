import logging
import os

from security import redact

class RedactingFormatter(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))

def setup_logging(path="logs/doc.log", level="INFO"):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    handler = logging.FileHandler(path, mode="w", encoding="utf-8") # cleared every time the application starts
    handler.setFormatter(RedactingFormatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s", "%Y-%m-%d %H:%M:%S"))

    root = logging.getLogger()

    for old in root.handlers[:]:
        root.removeHandler(old)
        old.close()

    root.addHandler(handler)
    root.setLevel(level)

    # These can log request details at DEBUG.
    for name in ("anthropic", "httpx", "httpx2", "httpcore", "httpcore2", "chromadb", "pypdf"):
        logging.getLogger(name).setLevel(logging.WARNING)
        
    logging.captureWarnings(True)
