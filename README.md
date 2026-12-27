# DocQA

    pip install -r req.txt
    cp .env.example .env      # then add your ANTHROPIC_API_KEY
    python main.py            # put .pdf / .txt / .md files in docs/

Commands: `--ask`, `--search`, `--list`, `--show NAME`, `--text FILE`, `--sync`,
`--watch`, `--reset`, `--delete NAME`. Add `--method structure` to try another chunker.
Run one DocQA process at a time against the same database.

## Tests

    pytest              # fake API and fake embedder
    pytest -m slow      # real embeddings, needs eval/questions.json filled in
    pytest -m live      # one real API call

## Chunker evaluation

Put your documents in `docs/`, write questions in `eval/questions.json`
(see `eval/questions.example.json`), then run `python evaluate.py`.
`expect` is a passage copied from the document.

## Choices made where the doc was silent or conflicted

- Chunk IDs are `file_hash:name:number`, so identical files don't collide.
- The max chunk size beats the min: a small piece stays small if merging would exceed it.
- A failed search shows an error instead of "Docs does not have the data".
- Bad-file records are kept per method.
- The watcher also handles changed and deleted files.
- Chunk text is an exact slice of the cleaned text, so later pieces of a long
  section don't repeat its heading.
