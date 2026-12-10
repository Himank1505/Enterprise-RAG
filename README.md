# Modular RAG Pipeline

A retrieval-augmented generation pipeline for conversational Q&A over structured
Markdown, built as small single-purpose functions rather than one handler: twelve
pipeline stages over a two-function store layer.

Retrieval is hand-rolled: BM25 lexical scoring with a hierarchical tree-walk fallback.
No vector database, no embedding model, no retrieval framework.

## Why lexical retrieval

The corpora this targets are structured question-and-answer documents, where a user's
phrasing often overlaps the stored question closely. That is the case BM25 handles well,
and it comes with no embedding model to serve, no vector store to operate, and no
re-indexing pass when a document changes. Scores are also legible — when retrieval picks
the wrong document, term overlap explains why.

The weakness is vocabulary mismatch: a user who asks "what does it cost" against a
document that says "pricing model" scores near zero. That is what the fallback exists
for, and it is why the pipeline is two-stage rather than one.

## Pipeline

`rag_query_v2` orchestrates eight stages and short-circuits as soon as it can answer.

```
user message
    │
    ├─ 1. load session ──────────── history, section focus, pending clarification
    │
    ├─ 2. pending clarification? ── match reply against offered options
    │                               └─ matched → answer directly, done
    │
    ├─ 3. follow-up detection ───── heuristics, then a small model if inconclusive
    │
    ├─ 4. rewrite ───────────────── follow-up → standalone query, using history
    │
    ├─ 5. BM25 retrieval ────────── score all documents
    │                               └─ top score > threshold → use it, skip to 7
    │
    ├─ 6. tree walk (fallback) ──── model picks section, then entry within it
    │                               └─ several plausible → ask for clarification, done
    │
    ├─ 7. generate answer ───────── grounded strictly in retrieved context
    │
    └─ 8. save session ──────────── history + section focus for the next turn
```

Three details that matter more than they look:

**Follow-ups are rewritten before retrieval, not during.** Retrieval has no conversation
memory — it scores the string it is handed. "What about for enterprise" retrieves nothing
useful; rewritten to "What is the pricing model for enterprise" it retrieves correctly.

**Ambiguity produces a question, not a guess.** When several documents score similarly,
the pipeline offers them as numbered options and stores them as pending state. The next
turn matches the reply against those options and skips retrieval entirely. An unmatched
reply is treated as a fresh query rather than trapping the user in a clarification loop.

**The confidence threshold is the main tuning knob.** `BM25_CONFIDENCE_THRESHOLD`
decides how readily the pipeline gives up on lexical scoring and spends a model call on
the tree walk. It is the one value worth tuning against your own corpus.

## The functions

| # | Function | Purpose |
|---|----------|---------|
| 0 | `rag_store_find` | Read rows from a collection |
| 0 | `rag_store_insert` | Write one document to a collection |
| 1 | `rag_call_vllm` | HTTP call to an OpenAI-compatible chat completions endpoint |
| 2 | `rag_tokenize` | Lowercase, split, light suffix stripping |
| 3 | `rag_bm25_score` | BM25 scoring math, pure, no I/O |
| 4 | `rag_bm25_retrieve` | Load index, score all documents, return top matches |
| 5 | `rag_pageindex_walk` | Two-level tree walk: section, then entry |
| 6 | `rag_detect_followup` | Heuristic then model-based follow-up detection |
| 7 | `rag_rewrite_query` | Rewrite a follow-up into a standalone query |
| 8 | `rag_match_clarification` | Match a reply against pending options |
| 9 | `rag_load_session` | Load newest session state |
| 10 | `rag_save_session` | Persist updated session state |
| 11 | `rag_generate_answer` | Grounded answer generation |
| 12 | `rag_query_v2` | Orchestrator |

Each takes a positional `args` list and returns a flat dict — the contract
function-runner platforms expect. `rag_bm25_score` and `rag_tokenize` are pure, which is
what makes the scoring logic testable without a store or a model.

Stages 1–12 never talk to the store directly; they go through `rag_store_find` and
`rag_store_insert`, which own the request envelope and the response shape. Changing
backend is one file, not fourteen call sites.

## Layout

```
src/00_rag_store.py         store access layer (find, insert)
src/01_*.py … src/12_*.py   the pipeline, one function per file
all_functions.py            generated: all functions in one importable module
build_module.py             generates all_functions.py from src/
build_index.py              builds tree_index.json from the corpus
validate_retrieval.py       retrieval evaluation harness
knowledge_base.md           sample corpus (82 Q&A entries, 12 sections)
tree_index.json             generated index
workflow.json               workflow definition
DEPLOYMENT.md               deployment, configuration, troubleshooting
```

`all_functions.py` is generated, not edited: the deployable unit is one function per
file, so `src/` is the source of truth and `build_module.py` collects it into a module
for local use.

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env          # point VLLM_URL and STORE_API_URL at your services
python build_index.py         # knowledge_base.md -> tree_index.json
python build_module.py        # src/ -> all_functions.py
```

Then see [DEPLOYMENT.md](DEPLOYMENT.md) — either import `all_functions.py` directly or
register the functions on your platform.

Every endpoint reads from the environment with a localhost default, so nothing is
pinned to a particular host. With no store reachable, reads return no rows and writes
report `error` rather than raising — the pipeline degrades to a fallback response
instead of failing.

## Corpus format

Two heading levels. Section, then entry with a stable identifier:

```markdown
# Document Title

## Section Name

### ID-1: The question text

The answer body.
```

The identifier is what evaluation and analytics reference, so it should not change when
the text is edited. `build_index.py` turns this into a nested tree of
`{title, node_id, line_num}` nodes, which is what the tree walk traverses — it reads
titles to choose a branch, then uses `line_num` to locate content.

The bundled `knowledge_base.md` documents a fictional product called Meridian. It exists
so the pipeline can be run and tuned against a realistic corpus; the subject matter is
interchangeable. Swap it for your own and re-run `build_index.py`.

## Evaluation

`validate_retrieval.py` parses every `###` entry out of the corpus, replays each as a
query against the deployed workflow, and scores two ways:

- **section-level hit** — did retrieval land in the right `##` section
- **exact-entry hit** — did it land on the right `###` entry

```bash
python validate_retrieval.py
```

It writes a per-question CSV and a summary with a per-section breakdown and timing.

Section-level and exact-entry rates are reported separately on purpose. Exact-entry rate
is the harder measure and will always be lower; the gap between the two tells you whether
retrieval is landing in roughly the right neighbourhood and losing on the final choice,
or missing entirely. Those two failures have different fixes — the first is usually the
confidence threshold or the tree-walk prompt, the second is usually the corpus.

Treat the harness as the tuning loop: change the threshold, re-run, compare. The absolute
numbers depend entirely on the corpus, so numbers from one corpus say nothing about
another.

## Requirements

Python 3.8+ and `requests`. An OpenAI-compatible inference endpoint for stages 3, 4, 6,
and 7.

## License

MIT — see [LICENSE](LICENSE).
