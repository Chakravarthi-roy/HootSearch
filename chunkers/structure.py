import logging
import re

from pypdf import PdfReader

from chunkers.base import Chunker, merge_small, pack, sentence_spans
from chunkers.fixed import FixedChunker
from loader import clean

log = logging.getLogger(__name__)
_NUMBERED = re.compile(r"^\d+(\.\d+)*[.)]?\s+[A-Z]")


def _key(text):
    return re.sub(r"[\W_]+", "", text).lower()

def _lines(raw):
    """(offset in raw, stripped text) for every non-empty line."""
    out, offset = [], 0
    for line in raw.split("\n"):
        if line.strip():
            out.append((offset, line.strip()))
        offset += len(line) + 1
    return out

def bookmark_offsets(path, lines):
    reader = PdfReader(path)
    keys = [_key(text) for _, text in lines]
    offsets, cursor = [], 0
    # Page numbers are used to skip a table of contents that repeats the titles.
    page_starts, total = [], 0
    for page in reader.pages:
        page_starts.append(total)
        total += len(page.extract_text() or "") + 2
    outline = []
    def walk(items):
        for item in items:
            if isinstance(item, list):
                walk(item)
            else:
                number = reader.get_destination_page_number(item)
                outline.append((item.title.strip(), max(number or 0, 0)))
    walk(reader.outline)

    for title, page in outline:
        wanted = _key(title)
        if not wanted:
            continue
        for first in range(cursor, len(lines)):
            if lines[first][0] < page_starts[min(page, len(page_starts) - 1)]:
                continue
            joined, found = "", False
            for last in range(first, min(first + 6, len(lines))):  # wrapped titles
                joined += keys[last]
                if joined == wanted:
                    found, cursor = True, last + 1
                    break
                if not wanted.startswith(joined):
                    break
            if found:
                offsets.append(lines[first][0])
                break
        else:
            log.warning("bookmark '%s' not found in the text", title)
    return offsets

def guessed_offsets(lines):
    out = []
    for offset, line in lines:
        if len(line) > 60 or line[-1] in ".,;:":
            continue
        letters = [c for c in line if c.isalpha()]
        if _NUMBERED.match(line) or (len(letters) >= 3 and all(c.isupper() for c in letters)):
            out.append(offset)
    return out

def markdown_offsets(lines):
    out, fenced = [], False
    for offset, line in lines:
        if line.startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,6}\s", line):
            out.append(offset)
    return out

class StructureChunker(Chunker):
    method = "structure"

    def __init__(self, cfg, embedder=None):
        super().__init__(cfg)
        self.fallback = FixedChunker(cfg)

    def _headings(self, doc):
        lines = _lines(doc.raw_text)
        extension = doc.path.lower().rsplit(".", 1)[-1]
        if extension == "md":
            return markdown_offsets(lines)
        if extension == "pdf":
            try:
                found = bookmark_offsets(doc.path, lines)
            except Exception:
                log.warning("could not read bookmarks of %s", doc.path, exc_info=True)
                found = []
            if found:
                return found
        return guessed_offsets(lines)

    def spans(self, doc):
        headings = self._headings(doc)
        if not headings:
            log.warning("%s: no bookmarks or headings, using fixed-size", doc.path)
            return self.fallback.spans(doc)

        text = doc.clean_text
        # A heading's position in clean_text is the length of the cleaned text before it.
        cuts = {0, len(text)}
        for offset in headings:
            cuts.add(min(len(clean(doc.raw_text[:offset])), len(text)))
        cuts = sorted(cuts)
        sections = [(a + (text[a] == " "), b) for a, b in zip(cuts, cuts[1:])]

        spans = []
        for start, end in merge_small(sections, self.min, self.max):
            if end - start <= self.max:
                spans.append((start, end))
            else:
                parts = pack(sentence_spans(text, start, end, self.max), self.max)
                spans.extend(merge_small(parts, self.min, self.max))
        return spans
