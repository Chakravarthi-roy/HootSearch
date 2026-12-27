import logging
import sys

from llm import AnswerError
from load import Spinner
from prompt import NO_DATA, build_prompt
from retriever import retrieve
from security import safe_output
from timing import timed

log = logging.getLogger(__name__)

def ask(question, cfg, store, llm, out=None):
    out = out or sys.stdout
    started = False
    spinner = Spinner("Searching docs…")
    try:
        with spinner:
            hits = retrieve(store, cfg.method, question, cfg.k)
            if hits.failed:
                error = "Search failed. See the log for details."
            elif not hits:
                error = None
            else:
                spinner.update("Waiting for answer…")
                with timed("answer"):
                    for piece in llm.stream(*build_prompt(question, hits)):
                        piece = safe_output(piece)
                        if not started:
                            piece = piece.lstrip()
                            if not piece:
                                continue
                            spinner.stop()
                            out.write("> ")
                            started = True
                        out.write(piece)
                        out.flush()
                error = None
    except AnswerError as e:
        if started:
            out.write("\n")
        out.write(f"✖ {e}\n")
        return False
    finally:
        out.flush()

    if error:
        out.write(f"✖ {error}\n")
        return False
    if not hits:
        out.write(f"> {NO_DATA}\n")
        return True
    out.write("\nSources:\n")
    for h in hits:
        out.write(f"  {safe_output(h.source)} · chunk {h.chunk_number} · {h.distance:.2f}\n")
    return True

def chat(cfg, store, llm):
    while True:
        try:
            question = input("\nquestion: ").strip()
        except (KeyboardInterrupt, EOFError):
            print()
            return
        if question.lower() in ("exit", "quit"):
            return
        if not question:
            continue
        try:
            ask(question, cfg, store, llm)
        except KeyboardInterrupt:
            print("\nCancelled.")
        except Exception:
            log.error("unexpected error", exc_info=True)
            print("✖ Something went wrong. See the log for details.")
