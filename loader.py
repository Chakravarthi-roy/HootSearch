import os
import re

from pypdf import PdfReader

from models import Document

MIN_CHARS_PER_PAGE = 50

class SkippedFile(Exception):
    """A readable file with nothing worth indexing, such as a scanned PDF."""

def clean(text):
    """Remove line breaks and extra spaces (and line-break hyphenation)."""
    text = re.sub(r"-\n(?=[a-z])", "", text)
    return re.sub(r"\s+", " ", text).strip()

def load(path):
    if path.lower().endswith(".pdf"):
        pages = [page.extract_text() or "" for page in PdfReader(path).pages]
        if not pages or sum(len(p.strip()) for p in pages) / len(pages) < MIN_CHARS_PER_PAGE:
            raise SkippedFile("looks like a scanned PDF (too little text)")
        raw = "\n\n".join(pages)
    else:
        with open(path, "rb") as f:
            data = f.read()
        try:
            raw = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raw = data.decode("latin-1")
        raw = raw.replace("\r\n", "\n").replace("\r", "\n")
        
    # Lone surrogates from broken PDFs would crash storage later.
    raw = raw.encode("utf-8", "replace").decode("utf-8")
    cleaned = clean(raw)
    if not cleaned:
        raise SkippedFile("no text")
    return Document(path, raw, cleaned)
