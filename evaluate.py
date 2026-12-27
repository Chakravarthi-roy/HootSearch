import argparse
import json
import sys
import tempfile
from dataclasses import replace

from config import METHODS, load_config
from loader import clean
from log import setup_logging
from pipeline import Pipeline
from retriever import retrieve
from llm import LLM, AnswerError, make_client
from prompt import build_prompt
from store import Store, default_embedder
from timing import timed

# True if a retrieved chunk of that file contains the expected answer
def is_hit(hits, source, expect):
    wanted = clean(expect).casefold()
    return any(h.source == source and wanted in h.text.casefold() for h in hits)

def evaluate(cfg, store, questions, llm=None):
    rows = []
    for method in METHODS:
        run_cfg = replace(cfg, method=method)
        timings = {}
        with timed("indexing", timings):
            summary = Pipeline(run_cfg, store).sync()
        found, misses = 0, []
        for q in questions:
            with timed("search", timings):
                hits = retrieve(store, method, q["question"], cfg.k)
            if is_hit(hits, q["source"], q["expect"]):
                found += 1
            else:
                misses.append(q["question"])
            if llm and hits:
                try:
                    with timed("answer", timings):
                        "".join(llm.stream(*build_prompt(q["question"], hits)))
                except AnswerError as e:
                    print(f"answer timing stopped: {e}")
                    llm = None
                    timings.pop("answer", None)
        n = len(questions)
        rows.append({"method": method, "hit_rate": found / n,
                     "chunks": store.collection(method).count(), "failed": summary.failed,
                     "index_s": timings["indexing"], "search_ms": timings["search"] / n * 1000,
                     "answer_s": timings["answer"] / n if "answer" in timings else None,
                     "misses": misses})
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("questions", nargs="?", default="eval/questions.json")
    parser.add_argument("--answers", action="store_true",
                        help="also time real API answers (costs money)")
    args = parser.parse_args()
    cfg = load_config()
    try:
        with open(args.questions, encoding="utf-8") as f:
            questions = json.load(f)
    except (OSError, ValueError) as e:
        sys.exit(f"Could not read {args.questions}: {e}")
    if not questions:
        sys.exit("The question file is empty.")
    setup_logging("logs/eval.log", cfg.log_level)
    llm = None
    if args.answers:
        import os
        llm = LLM(make_client(cfg, os.environ.get("ANTHROPIC_API_KEY")), cfg)

    # A throwaway database: clean indexing times, and your real one is untouched.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        embedder = default_embedder()
        embedder(["warm up"])    # keep model loading out of the first timing
        rows = evaluate(cfg, Store(tmp, embedder), questions, llm)

    print(f"{'method':<10} {'hit@'+str(cfg.k):>7} {'chunks':>7} {'index s':>8} {'search ms':>10} {'answer s':>9}")
    for r in rows:
        answer = f"{r['answer_s']:.1f}" if r["answer_s"] is not None else "-"
        print(f"{r['method']:<10} {r['hit_rate']:>7.0%} {r['chunks']:>7} {r['index_s']:>8.1f} "
              f"{r['search_ms']:>10.0f} {answer:>9}")
    for r in rows:
        if r["failed"]:
            print(f"{r['method']}: {r['failed']} file(s) failed to index")
        for q in r["misses"]:
            print(f"{r['method']} missed: {q}")


if __name__ == "__main__":
    main()
