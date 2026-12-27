import json
import logging
import os

import chromadb
from chromadb.config import Settings

from config import METHODS
from models import RetrievedChunk

log = logging.getLogger(__name__)
BATCH = 500

# Chroma's built-in local model
def default_embedder():
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
    return DefaultEmbeddingFunction()

def model_is_downloaded():
    return os.path.exists(os.path.join(
        os.path.expanduser("~"), ".cache", "chroma", "onnx_models",
        "all-MiniLM-L6-v2", "onnx", "model.onnx"))

class Store:
    """One Chroma collection per chunking method."""

    def __init__(self, path, embedder):
        self.client = chromadb.PersistentClient(
            path=path, settings=Settings(anonymized_telemetry=False))
        self.embedder = embedder
        self.bad_path = os.path.join(path, "bad_files.json")

    def collection(self, method):
        return self.client.get_or_create_collection(f"docqa_{method}", embedding_function=None)

    def embed(self, texts):
        out = []
        for i in range(0, len(texts), BATCH):
            out.extend([float(x) for x in v] for v in self.embedder(texts[i:i + BATCH]))
        return out

    def hashes(self, method):
        metadatas = self.collection(method).get(include=["metadatas"])["metadatas"]
        return {m["source"]: m["hash"] for m in metadatas}

    # Writes the new chunks first,
    # delete the old ones only after that works
    def replace(self, method, source, file_hash, chunks):
        col = self.collection(method)
        old = col.get(where={"source": source}, include=[])["ids"]

        # The file name keeps identical files from sharing IDs.
        ids = [f"{file_hash}:{source}:{c.chunk_number}" for c in chunks]
        vectors = self.embed([c.text for c in chunks])
        try:
            for i in range(0, len(ids), BATCH):
                part = chunks[i:i + BATCH]
                col.upsert(
                    ids=ids[i:i + BATCH], embeddings=vectors[i:i + BATCH],
                    documents=[c.text for c in part],
                    metadatas=[{"source": source, "chunk": c.chunk_number, "hash": file_hash,
                                "start": c.start_char, "end": c.end_char} for c in part])
        except Exception:
            added = [i for i in ids if i not in old]
            col.delete(ids=added)
            raise
        stale = [i for i in old if i not in ids]
        if stale:
            col.delete(ids=stale)

    def delete_source(self, method, source):
        self.collection(method).delete(where={"source": source})

    def chunks(self, method, source):
        res = self.collection(method).get(where={"source": source},
                                          include=["documents", "metadatas"])
        items = [{"chunk": m["chunk"], "text": d}
                 for d, m in zip(res["documents"], res["metadatas"])]
        return sorted(items, key=lambda x: x["chunk"])

    def search(self, method, question, k):
        col = self.collection(method)
        total = col.count()
        if total == 0:
            return []
        res = col.query(query_embeddings=self.embed([question]), n_results=min(k, total))
        return [RetrievedChunk(text, meta["source"], meta["chunk"], distance, method)
                for text, meta, distance in zip(res["documents"][0], res["metadatas"][0],
                                                res["distances"][0])]

    # Files that failed or were skipped, per method: {method: {name: [hash, status]}}
    def bad_files(self, method):
        try:
            with open(self.bad_path, encoding="utf-8") as f:
                return json.load(f).get(method, {})
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            log.warning("could not read %s", self.bad_path, exc_info=True)
            return {}

    def save_bad_files(self, method, records):
        data = {m: self.bad_files(m) for m in METHODS}
        data[method] = records
        os.makedirs(os.path.dirname(self.bad_path), exist_ok=True)
        with open(self.bad_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(self.bad_path + ".tmp", self.bad_path)

    def reset(self):
        existing = {getattr(c, "name", c) for c in self.client.list_collections()}
        for method in METHODS:
            if f"docqa_{method}" in existing:
                self.client.delete_collection(f"docqa_{method}")
        if os.path.exists(self.bad_path):
            os.remove(self.bad_path)
