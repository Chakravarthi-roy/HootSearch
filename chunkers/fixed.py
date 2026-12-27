from chunkers.base import Chunker

class FixedChunker(Chunker):
    method = "fixed"

    def __init__(self, cfg, embedder=None):
        super().__init__(cfg)
        self.overlap = cfg.overlap

    def spans(self, doc):
        text, start, out = doc.clean_text, 0, []
        while start < len(text):
            end = min(start + self.max, len(text))
            if end < len(text):
                cut = text.rfind(" ", start + self.max // 2, end + 1)
                if cut != -1:
                    end = cut
            elif out and end - start < self.min:
                start = max(0, end - self.min)     # no tiny last chunk
            out.append((start, end))
            if end >= len(text):
                break
            following = max(end - self.overlap, start + 1)
            space = text.find(" ", following - 1, end)   # begin on a whole word
            start = space + 1 if space != -1 else following
        return out
