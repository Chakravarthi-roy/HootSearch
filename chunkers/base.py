"""The chunker contract: a chunker only chooses (start, end) spans of clean_text."""
import os
import re

from loader import clean
from models import Chunk

SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")


class Chunker:
    method = ""

    def __init__(self, cfg, embedder=None):
        self.max = cfg.max_chunk
        self.min = cfg.min_chunk

    def spans(self, doc):
        raise NotImplementedError

    def chunk(self, doc):
        source = os.path.basename(doc.path)
        text = doc.clean_text
        chunks = []
        for start, end in self.spans(doc):
            while start < end and text[start] == " ":
                start += 1
            while end > start and text[end - 1] == " ":
                end -= 1
            if start < end:
                chunks.append(Chunk(clean(text[start:end]), source, len(chunks),
                                    self.method, start, end))
        return chunks


def cut_spans(text, start, end, size):
    """Cut one range into pieces of at most size, at a space where possible."""
    out = []
    while end - start > size:
        cut = text.rfind(" ", start + size // 2, start + size + 1)
        cut = cut if cut != -1 else start + size
        out.append((start, cut))
        start = cut + 1 if text[cut] == " " else cut
    if start < end:
        out.append((start, end))
    return out


def sentence_spans(text, start, end, size):
    """Sentences as spans; a sentence longer than size is cut at spaces."""
    out, position = [], start
    for match in SENTENCE_END.finditer(text, start, end):
        out.extend(cut_spans(text, position, match.start(), size))
        position = match.end()
    out.extend(cut_spans(text, position, end, size))
    return out


def pack(spans, size, overlap=0):
    """Join neighbouring sentences up to size, optionally repeating the last ones."""
    out, group = [], []
    for span in spans:
        if group and span[1] - group[0][0] > size:
            out.append((group[0][0], group[-1][1]))
            end = group[-1][1]
            keep = []
            for previous in reversed(group):
                if end - previous[0] > overlap or span[1] - previous[0] > size:
                    break
                keep.insert(0, previous)
            group = keep
        group.append(span)
    if group:
        out.append((group[0][0], group[-1][1]))
    return out


def merge_small(spans, min_size, max_size):
    """Merge pieces under min_size into a neighbour. The max size always wins."""
    out = []
    for start, end in spans:
        if out:
            previous_start, previous_end = out[-1]
            small = end - start < min_size or previous_end - previous_start < min_size
            if small and end - previous_start <= max_size:
                out[-1] = (previous_start, end)
                continue
        out.append((start, end))
    return out
