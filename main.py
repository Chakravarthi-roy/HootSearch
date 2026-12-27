import argparse
import contextlib
import io
import logging
import os
import sys
import threading

from chat import ask, chat
from config import METHODS, ConfigError, load_config
from llm import LLM, make_client
from load import Spinner
from loader import load
from log import setup_logging
from pipeline import Pipeline
from retriever import retrieve
from security import doc_path, safe_output
from store import Store, default_embedder, model_is_downloaded

log = logging.getLogger("app")

def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Document Q&A")
    p.add_argument("--method", choices=METHODS, help="chunker to use for this run")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--ask", metavar="QUESTION")
    group.add_argument("--search", metavar="QUESTION", help="show top matching chunks")
    group.add_argument("--list", action="store_true", help="chunk counts per method")
    group.add_argument("--show", metavar="NAME", help="chunks of one document, per method")
    group.add_argument("--text", metavar="FILE", help="print the cleaned text of a file")
    group.add_argument("--sync", action="store_true")
    group.add_argument("--watch", action="store_true")
    group.add_argument("--reset", action="store_true", help="wipe the database and rebuild")
    group.add_argument("--delete", metavar="NAME", help="delete a document and its chunks")
    return p.parse_args(argv)

def download_model(embedder):
    """First run only: fetch the model without Chroma's progress bar."""
    try:
        with Spinner("Downloading embedding model…"), contextlib.redirect_stderr(io.StringIO()):
            embedder(["warm up"])
    except Exception:
        # Keep running: indexing is retried later, once the model can be fetched.
        log.error("embedding model download failed", exc_info=True)
        print("✖ Couldn't download the embedding model. Check your internet connection.")
    else:
        print("✔ Model ready")

def rebuild(pipeline, cfg, before=None):
    with Spinner("Rebuilding index…"):
        if before:
            before()
        summary = pipeline.sync()
    print("✔ Done")
    print(summary.line(cfg.log_file))

def run(args, cfg):
    if args.text:
        print(safe_output(load(args.text).clean_text))
        return

    embedder = default_embedder()
    store = Store(cfg.chroma_path, embedder)
    pipeline = Pipeline(cfg, store)

    if args.list:
        counts = {m: {} for m in METHODS}
        for method in METHODS:
            for m in store.collection(method).get(include=["metadatas"])["metadatas"]:
                counts[method][m["source"]] = counts[method].get(m["source"], 0) + 1
        names = sorted(set().union(*counts.values()))
        if not names:
            print("Nothing stored yet. Run --sync")
        for name in names:
            cells = "  ".join(f"{m} {counts[m].get(name, '-')}" for m in METHODS)
            print(f"  {safe_output(name)}:  {cells}")
        return
    if args.show:
        for method in METHODS:
            chunks = store.chunks(method, args.show)
            print(f"=== {method}: {len(chunks)} chunks ===")
            for c in chunks:
                print(f"--- chunk {c['chunk']} ({len(c['text'])} chars) ---")
                print(safe_output(c["text"]), end="\n\n")
        return
    if args.delete:
        doc_path(args.delete, cfg.docs_dir)    # reject bad names before asking
        msg = f"Delete {args.delete} from {cfg.docs_dir}/ and the database? This cannot be undone. [y/N] "
        if input(msg).strip().lower() != "y":
            return

    if not model_is_downloaded():
        download_model(embedder)

    if args.delete:
        found = []
        rebuild(pipeline, cfg, lambda: found.append(pipeline.delete_document(args.delete)))
        if not found[0]:
            print(f"No document named {args.delete}. Try --list")
    elif args.reset:
        if input("Wipe the whole database? Files in docs/ are kept. [y/N] ").strip().lower() == "y":
            rebuild(pipeline, cfg, store.reset)
    elif args.sync:
        rebuild(pipeline, cfg)
    elif args.search:
        hits = retrieve(store, cfg.method, args.search, cfg.k)
        if not hits:
            print("✖ Search failed." if hits.failed else "Nothing stored yet. Run --sync")
        for h in hits:
            print(f"{safe_output(h.source)} · chunk {h.chunk_number} · {h.distance:.2f}")
            print(safe_output(h.text), end="\n\n")
    else:
        llm = LLM(make_client(cfg, os.environ.get("ANTHROPIC_API_KEY")), cfg)
        if args.ask:
            ask(args.ask.strip(), cfg, store, llm)
            return
        with Spinner("Syncing documents…"):
            summary = pipeline.sync()
        print(summary.line(cfg.log_file))
        if args.watch:
            print(f"Watching {cfg.docs_dir}/ every {cfg.watch_interval:g}s. Press Ctrl+C to stop.")
            pipeline.watch(threading.Event())
        else:
            stop = pipeline.start_watcher()
            try:
                chat(cfg, store, llm)
            finally:
                stop.set()
                with pipeline.lock:    # let a running index step finish
                    pass

def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = parse_args(argv)
    try:
        cfg = load_config(method=args.method)
    except ConfigError as e:
        print(f"✖ {e}")
        return 1
    setup_logging(cfg.log_file, cfg.log_level)
    try:
        run(args, cfg)
    except KeyboardInterrupt:
        print("\nStopped.")
    except Exception as e:
        log.error("command failed", exc_info=True)
        message = str(e) if isinstance(e, ValueError) else "Something went wrong."
        print(f"✖ {safe_output(message)} Details in {cfg.log_file}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
