from chunkers.base import Chunker, merge_small, pack, sentence_spans

class RecursiveChunker(Chunker):
    method = "recursive"

    def __init__(self, cfg, embedder=None):
        super().__init__(cfg)
        self.overlap = cfg.recursive_overlap

    def spans(self, doc):
        text = doc.clean_text
        sentences = sentence_spans(text, 0, len(text), self.max)
        return merge_small(pack(sentences, self.max, self.overlap), self.min, self.max)
