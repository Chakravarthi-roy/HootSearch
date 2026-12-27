import math

from chunkers.base import Chunker, merge_small, pack, sentence_spans

def distance(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return 1 - dot / norm if norm else 1.0

def percentile(values, q):
    ordered = sorted(values)
    position = (len(ordered) - 1) * q / 100
    low, high = math.floor(position), math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)

class SemanticChunker(Chunker):
    method = "semantic"

    def __init__(self, cfg, embedder=None):
        super().__init__(cfg)
        if embedder is None:
            raise ValueError("The semantic chunker needs an embedder")
        self.embedder = embedder
        self.percentile = cfg.semantic_percentile

    def spans(self, doc):
        text = doc.clean_text
        sentences = sentence_spans(text, 0, len(text), self.max)
        if len(sentences) < 2:
            return sentences
        vectors = self.embedder([text[s:e] for s, e in sentences])
        gaps = [distance(a, b) for a, b in zip(vectors, vectors[1:])]
        threshold = percentile(gaps, self.percentile)

        groups = [[sentences[0]]]
        for sentence, gap in zip(sentences[1:], gaps):
            if gap > threshold:
                groups.append([])
            groups[-1].append(sentence)
        spans = [span for group in groups for span in pack(group, self.max)]
        return merge_small(spans, self.min, self.max)
