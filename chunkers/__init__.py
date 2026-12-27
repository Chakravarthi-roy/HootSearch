from chunkers.fixed import FixedChunker
from chunkers.recursive import RecursiveChunker
from chunkers.semantic import SemanticChunker
from chunkers.structure import StructureChunker

CHUNKERS = {c.method: c for c in
            (FixedChunker, StructureChunker, RecursiveChunker, SemanticChunker)}

def make_chunker(method, cfg, embedder=None):
    return CHUNKERS[method](cfg, embedder)
