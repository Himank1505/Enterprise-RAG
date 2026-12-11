# Enterprise RAG

**Conversational RAG over structured Markdown: BM25 lexical retrieval with a PageIndex
fallback — a two-level walk of the document's heading tree for when query and corpus share
no vocabulary. No vector DB, no embeddings. Multi-turn follow-up rewriting and a
clarification loop. Claude API + local SQLite.**

Retrieval is hand-rolled. BM25 scores every document first; when its confidence is low,
PageIndex takes over and walks the corpus's own heading tree — the model picks a section,
then an entry within it. There is no vector database, no embedding model and no retrieval
framework. The store is a SQLite file and the model is Claude, so the whole thing runs
locally with nothing to host.

The pipeline is twelve single-purpose stages over a store layer and a model layer, each
independently deployable.

```bash
pip install -r requirements.txt
cp .env.example .env    # then paste your ANTHROPIC_API_KEY into it
python ingest.py        # knowledge_base.md -> rag.db
python chat.py
```

## Why lexical retrieval

The corpora this targets are structured question-and-answer documents, where a user's
phrasing often overlaps the stored question closely. BM25 handles that case well, and it
comes with no embedding model to serve, no vector store to operate, and no re-indexing
pass when a document changes. Scores are also legible: when retrieval picks the wrong
document, term overlap explains why.

Its weakness is vocabulary mismatch. Ask *"how do you keep it from making stuff up"*
against a document titled *"How do you prevent the system from inventing answers"* and
lexical overlap is almost nil — that query really does score below the threshold here.

PageIndex covers that case. Instead of matching words, it gives the model the corpus's
heading structure and asks it to navigate: first which section, then which entry inside
it. Because it reasons over titles rather than scoring term overlap, it finds the entry
whose *meaning* matches when no words do. It costs two model calls, which is why BM25 is
tried first and PageIndex only runs when BM25's confidence is low.

The repo measures that gap rather than asserting it — see [Evaluation](#evaluation).

## Pipeline

`rag_query_v2` orchestrates eight stages and short-circuits as soon as it can answer.

```
user message
    │
    ├─ 1. load session ──────────── history, section focus, pending clarification
    │
    ├─ 2. pending clarification? ── match reply against the offered options
    │                               └─ matched → answer directly, done
    │
    ├─ 3. follow-up detection ───── heuristics, then a model call if inconclusive
    │
    ├─ 4. rewrite ───────────────── follow-up → standalone query, using history
    │
    ├─ 5. BM25 retrieval ────────── score every document (no model call)
    │                               └─ top score > threshold → use it, skip to 7
    │
    ├─ 6. PageIndex walk ────────── fallback: model picks a section, then an entry
    │     (only if BM25 was weak)   └─ several plausible → ask for clarification, done
    │
    ├─ 7. generate answer ───────── grounded strictly in the retrieved context
    │
    └─ 8. save session ──────────── history + section focus for the next turn
```

Three details that matter more than they look:

**Follow-ups are rewritten before retrieval, not during.** Retrieval has no conversation
memory — it scores the string it is handed. *"What about for enterprise"* retrieves
nothing useful; rewritten to *"What is the pricing model for enterprise"* it retrieves
correctly.

**Ambiguity produces a question, not a guess.** When several documents score alike, the
pipeline offers them as numbered options and stores them as pending state. The next turn
matches the reply against those options and skips retrieval entirely. An unmatched reply
is treated as a fresh query rather than trapping the user in a clarification loop.

**The confidence threshold is the main tuning knob.** `BM25_CONFIDENCE_THRESHOLD` decides
how readily the pipeline abandons lexical scoring and spends model calls on PageIndex. It
is the one value worth tuning against your own corpus. `debug_path` in every response
reports which path a query took — `bm25`, `pageindex`, `clarify`, `clarify_answer` — so
you can see where a bad answer came from.

## Functions

| # | Function | Purpose |
|---|----------|---------|
| 0 | `rag_store_find` | Read rows from a table |
| 0 | `rag_store_insert` | Write one row |
| 1 | `rag_call_llm` | One completion from Claude via the Messages API |
| 2 | `rag_tokenize` | Lowercase, split, light suffix stripping |
| 3 | `rag_bm25_score` | BM25 scoring math — pure, no I/O |
| 4 | `rag_bm25_retrieve` | Load index, score every document, return top matches |
| 5 | `rag_pageindex_walk` | PageIndex: two-level tree walk, section then entry |
| 6 | `rag_detect_followup` | Heuristic then model-based follow-up detection |
| 7 | `rag_rewrite_query` | Rewrite a follow-up into a standalone query |
| 8 | `rag_match_clarification` | Match a reply against pending options |
| 9 | `rag_load_session` | Load newest session state |
| 10 | `rag_save_session` | Persist updated session state |
| 11 | `rag_generate_answer` | Grounded answer generation |
| 12 | `rag_query_v2` | Orchestrator |

Each takes a positional `args` list and returns a flat dict, and declares its own imports
inside the function body — the contract function-runner platforms expect, so every stage
stays independently deployable. `rag_tokenize` and `rag_bm25_score` are pure, which is
what makes the scoring logic testable without a database or a model.

Stages 2–12 never reach the store or the model directly. They go through
`rag_store_find` / `rag_store_insert` and `rag_call_llm`, so swapping SQLite for another
database, or Claude for another provider, is one file each rather than fourteen call
sites.

## Layout

```
src/00_rag_store.py         SQLite store layer (find, insert)
src/01_rag_call_llm.py      Anthropic Messages API layer
src/02_*.py … src/12_*.py   the pipeline, one function per file
all_functions.py            generated: every function in one importable module
build_module.py             generates all_functions.py from src/
load_env.py                 reads .env at startup (stdlib, no dependency)
ingest.py                   corpus -> rag.db (documents, BM25 index, stats, tree)
chat.py                     interactive REPL
validate_retrieval.py       retrieval evaluation harness
test_pipeline.py            42 checks, no credentials, no model calls
knowledge_base.md           sample corpus (82 entries, 12 sections)
eval_queries.jsonl          49 paraphrased queries with expected answers
SETUP.md                    setup, configuration, troubleshooting
```

`all_functions.py` is generated, not edited: the deployable unit is one function per
file, so `src/` is the source of truth and `build_module.py` collects it into a module
for local use.

## Model usage

Every stage uses one model, `claude-opus-5-5` by default, with per-stage **effort**:
`low` for classification, routing and rewriting; `medium` for answer generation. Effort
is the depth and spend control on current Claude models — there is no `temperature` to
set, and sending one returns a 400.

Stages 5, 6, 7 and 11 call the model. Stages 2, 3, 4 and the whole store layer do not, so
ingestion, BM25 retrieval and most of the test suite cost nothing and need no
credentials. The pipeline degrades to a fallback response when credentials are missing
rather than raising.

The grounding rules for answer generation live in a **system prompt**, not in the user
turn, so retrieved document text cannot be read as an instruction that overrides them.

## Corpus format

Two heading levels — section, then entry with a stable identifier:

```markdown
# Document Title

## Section Name

### ID-1: The question text

The answer body.
```

The identifier is what evaluation and analytics reference, so it should not change when
the text is edited. `ingest.py` turns this into five SQLite tables; the schema is in
[SETUP.md](SETUP.md).

The bundled `knowledge_base.md` documents a fictional product called Meridian. It exists
so the pipeline can be run and tuned against a realistic corpus; the subject matter is
interchangeable. Swap it for your own and re-run `ingest.py`.

## Evaluation

```bash
python validate_retrieval.py                 # paraphrases, BM25 only — free
python validate_retrieval.py --source corpus # sanity check
python validate_retrieval.py --full          # whole pipeline — makes model calls
```

Two query sources, and the difference between them is the point:

- **`--source corpus`** replays each stored question verbatim. BM25 scores **100%** here,
  because the query *is* the indexed text. That is a useful check that ingestion worked
  and a meaningless measure of retrieval quality.
- **`--source paraphrase`** (default) reads `eval_queries.jsonl`: 49 queries deliberately
  worded to avoid the stored phrasing, the way real users ask. BM25 alone scores
  **30.6% section-level, 26.5% exact-entry**.

That gap — 100% down to 31% — is the vocabulary-mismatch problem stated as a number, and
it is exactly what PageIndex exists to recover. `--full` runs both stages and measures how
much of it PageIndex actually wins back on your corpus.

Section-level and exact-entry rates are reported separately on purpose. The gap between
them tells you whether retrieval is landing in the right neighbourhood and losing on the
final choice, or missing entirely — different failures with different fixes. The first is
usually the confidence threshold or the tree-walk prompt; the second is usually the
corpus.

Absolute numbers depend entirely on the corpus, so figures from one say nothing about
another. Treat the harness as the tuning loop: change the threshold, re-run, compare.

## Tests

```bash
python test_pipeline.py
```

Covers what fails silently if it drifts: tokenizer parity between the indexer and the
pipeline across the whole corpus vocabulary, BM25 ordering and edge cases, ingestion,
store-layer identifier validation, retrieval against a real index, session round-trips,
clarification matching, `kb_tree` alignment with the corpus, and the orchestrator's guard
paths. No credentials, no model calls, nothing billed.

The tokenizer-parity check earns its place: `ingest.py` and `rag_tokenize` stem text
independently, and if their suffix lists diverge, query tokens and indexed tokens stop
matching and every score is quietly wrong with nothing raised.

## Requirements

Python 3.8+ and the `anthropic` SDK. SQLite is in the standard library.

## License

MIT — see [LICENSE](LICENSE).
