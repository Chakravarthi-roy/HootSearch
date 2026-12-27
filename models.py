from dataclasses import dataclass

@dataclass(frozen=True)
class Document:
    path: str
    raw_text: str
    clean_text: str

@dataclass(frozen=True)
class Chunk:
    text: str
    source: str
    chunk_number: int
    method: str
    start_char: int
    end_char: int

@dataclass(frozen=True)
class RetrievedChunk:
    text: str
    source: str
    chunk_number: int
    distance: float
    method: str
