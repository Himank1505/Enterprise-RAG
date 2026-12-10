# Deployment

The pipeline is twelve independent Python functions. It can be deployed two ways: onto a
function-runner platform that registers each function separately, or imported as a single
module.

## Option A: single module

The simplest route. `all_functions.py` contains all twelve functions with module-level
imports, so they resolve each other by name on import.

```python
import os
os.environ["VLLM_URL"] = "http://localhost:8000/v1/chat/completions"
os.environ["WORKFLOW_API_URL"] = "http://localhost:8080/llm_api/execute_workflow"

from all_functions import rag_query_v2

result = rag_query_v2(["session-001", "How many languages do you support?"])
print(result["response"])
print(result["debug_path"])
```

Every function takes a positional `args` list and returns a flat dict. That signature is
not a style preference — it is what function-runner platforms generally require, and
keeping it means the same file works in both deployment modes.

## Option B: function-runner platform

Register the files in `src/` **in numeric order**. `00_rag_store.py` holds the two
store helpers and must go first, since most of the pipeline depends on them. The
orchestrator calls helpers by name, so one that is not yet registered fails with an
`AttributeError` at call time rather than at registration.

Each file declares its own imports inside the function body. This is deliberate: on
platforms that register each function as an isolated snippet, there is no shared module
scope to import into.

For each file, declare the inputs and outputs:

| # | Function | Inputs | Outputs |
|---|----------|--------|---------|
| 0 | `rag_store_find` | `collection, filters_json, limit` | `rows_json` |
| 0 | `rag_store_insert` | `collection, document_json` | `status` |
| 1 | `rag_call_vllm` | `prompt, temperature, max_tokens, timeout` | `result` |
| 2 | `rag_tokenize` | `text` | `tokens` |
| 3 | `rag_bm25_score` | `query_tokens_json, doc_tokens_json, doc_length, avg_doc_length, idf_json` | `score` |
| 4 | `rag_bm25_retrieve` | `query` | `matches_json, top_score` |
| 5 | `rag_pageindex_walk` | `query` | `matches_json, multiple_sections, l1_matched_count, l1_raw` |
| 6 | `rag_detect_followup` | `user_message, history_json` | `type` |
| 7 | `rag_rewrite_query` | `user_message, history_json` | `query` |
| 8 | `rag_match_clarification` | `user_message, pending_clarification_json` | `matched_json` |
| 9 | `rag_load_session` | `session_id` | `history_json, current_section_focus, pending_clarification_json` |
| 10 | `rag_save_session` | `session_id, user_message, bot_message, history_json, section_focus, pending_json` | `status` |
| 11 | `rag_generate_answer` | `question, context` | `answer` |
| 12 | `rag_query_v2` | `session_id, user_message` | `response, debug_path` |

Then register `workflow.json`, which defines `rag_query_workflow_v2` pointing at
`rag_query_v2`.

## Configuration

Copy `.env.example` and set the endpoints. Nothing is hardcoded; every endpoint reads
from the environment with a localhost default.

| Variable | Purpose |
|----------|---------|
| `VLLM_URL` | OpenAI-compatible chat completions endpoint |
| `VLLM_MODEL` | Model identifier passed in the request |
| `STORE_API_URL` | Document store endpoint |
| `STORE_FIND_OP` | Operation name for a read |
| `STORE_INSERT_OP` | Operation name for a write |
| `STORE_RESPONSE_KEY` | Response field holding the returned rows |
| `STORE_DB_NAME` | Database name passed to the store |
| `WORKFLOW_API_URL` | The deployed pipeline's own entry point, for the harness |
| `WORKFLOW_NAME` | Workflow the harness calls |
| `KB_PATH` | Corpus the harness parses questions from |

Two values are tuned in code rather than by environment, because changing either alters
retrieval behaviour and should go through review:

- `BM25_CONFIDENCE_THRESHOLD` in `12_rag_query_v2.py`, default `8.0` — the score above
  which BM25 is trusted and the tree walk is skipped. Lower it and more queries take the
  fast path, including some that should have fallen back. Raise it and the tree walk
  fires more often, costing a model call per query.
- `DB_NAME` in the functions that persist state, default `rag_db`.

## Data stores

All store access goes through `rag_store_find` and `rag_store_insert` in
`src/00_rag_store.py`. Nothing else in the pipeline knows how the store is reached, so
pointing this at MongoDB directly, at Postgres, or at a different workflow platform is a
single-file change.

The request envelope is:

```json
{ "operation": "find_documents", "database": "rag_db",
  "collection": "kb_documents", "filters": { "key": "AI-1" }, "limit": 1 }
```

and rows are read from the response under `STORE_RESPONSE_KEY`. A non-2xx response is
treated as a failure: reads return no rows and writes report `error`.

Five collections are expected:

- `kb_documents` — one row per `###` entry, with `key`, `content`, `tokens_json`, and
  `doc_length`. `tokens_json` and `doc_length` are precomputed at index time so BM25
  scoring does no tokenisation at query time.
- `kb_bm25_index` — the scored corpus BM25 iterates over.
- `kb_bm25_stats` — corpus-level statistics: average document length and IDF table.
- `kb_tree` — the section and entry lists the tree walk reads, rows tagged `_type` as
  `section_list` or `question_list`.
- `rag_sessions` — conversation state, one row appended per turn. `rag_load_session`
  takes the last row returned, so the store must preserve insertion order.

## Building the index

```bash
python build_index.py knowledge_base.md tree_index.json
```

Re-run this whenever the corpus changes. `line_num` in the index points at heading
positions in the Markdown file, so an index built against an older revision will walk to
the wrong content — silently, since the line numbers remain valid.

## Testing

```json
{
  "workflow_name": "rag_query_workflow_v2",
  "session_id": "test-001",
  "user_message": "How many languages do you support?"
}
```

Against the bundled corpus this should return a clarifying question with numbered
options, since several entries discuss language support and no single one dominates the
BM25 score. Replying with one of the numbers should return that entry's content.

`debug_path` in the response names the path taken — `bm25`, `pageindex`, `clarify_answer`,
`followup` — which is the first thing to check when a query returns something unexpected.

## Troubleshooting

| Symptom | Cause |
|---------|-------|
| `AttributeError: no attribute rag_*` | Helper not registered, or registered out of order |
| Everything works but nothing persists | `STORE_API_URL` wrong; writes now report `error` rather than succeeding silently |
| Every query takes the tree-walk path | `tree_index.json` stale, or BM25 index empty |
| Retrieval returns the wrong section | Index built against a different corpus revision |
| Answers are empty but `debug_path` looks right | `kb_documents` rows missing `content` |
| Model calls time out | `VLLM_URL` unset and falling back to the localhost default |
| `all_functions.py` out of step with `src/` | It is generated — re-run `python build_module.py` |
