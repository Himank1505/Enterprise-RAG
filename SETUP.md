# Setup

Three dependencies: Python 3.8+, the `anthropic` SDK, and Anthropic credentials.
The store is SQLite from the standard library, so there is nothing to install or run.

## 1. Install

```bash
pip install -r requirements.txt
```

## 2. Credentials

Create an API key at [platform.claude.com](https://platform.claude.com) → API keys, then
copy the template and paste it in:

```bash
cp .env.example .env
```

```
ANTHROPIC_API_KEY=sk-ant-...
```

`.env` is gitignored, so the key stays out of the repository. `.env.example` is tracked
and must never contain a real key.

`load_env.py` reads the file at startup — Python does not do this on its own. A real
environment variable always wins over `.env`, so you can override one value for a single
command:

```bash
CLAUDE_MODEL=claude-haiku-5-5 python chat.py
```

Two alternatives, if you prefer: export `ANTHROPIC_API_KEY` in your shell, or run
`ant auth login` for a browser sign-in with no key to store. The SDK checks the
environment first, then a stored profile.

Retrieval, ingestion and the BM25 evaluation all work with no credentials at all. Only
answer generation, follow-up detection, query rewriting and the tree walk call the model.

## 3. Build the database

```bash
python ingest.py                    # knowledge_base.md -> rag.db
```

This parses the corpus and writes five tables:

| Table | Contents |
|---|---|
| `kb_documents` | one row per entry: `key`, `section`, `question`, `content` |
| `kb_bm25_index` | per-entry tokens and length, precomputed |
| `kb_bm25_stats` | average document length and the IDF table |
| `kb_tree` | section and entry rows the tree walk reads |
| `rag_sessions` | conversation state, appended at runtime |

Tokens and IDF are computed at ingest time so query-time scoring does no tokenisation of
the corpus. Re-run `ingest.py` whenever the corpus changes — it rebuilds the knowledge
tables and leaves `rag_sessions` intact.

> `ingest.tokenize` must stay identical to `rag_tokenize`. If they drift, query tokens
> and indexed tokens stem differently and every score is quietly wrong. `test_pipeline.py`
> checks parity across the whole corpus vocabulary, which is the only reason this is safe
> to have in two places.

## 4. Run it

```bash
python chat.py
```

```
> can we bring our own models

Yes, for generation and for intent classification...

  [bm25]
```

`/path` shows the retrieval path of the last turn, `/reset` starts a new session,
`/quit` exits.

## 5. Test

```bash
python test_pipeline.py
```

36 checks: tokenizer parity, BM25 ordering and edge cases, ingestion, the store layer
including identifier validation, retrieval against the real index, session round-trips,
clarification matching, index alignment, and the orchestrator's guard paths. No
credentials needed and no model calls, so it is free to run.

## Configuration

Copy `.env.example` to `.env`. Everything except the key has a working default.

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Your API key. Put it in `.env` |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model for every stage |
| `RAG_DB_PATH` | `rag.db` | SQLite file |
| `KB_PATH` | `knowledge_base.md` | Corpus the harness parses |
| `EVAL_QUERIES` | `eval_queries.jsonl` | Paraphrase set for evaluation |

Two values are tuned in code, because changing either alters retrieval behaviour:

- **`BM25_CONFIDENCE_THRESHOLD`** in `src/12_rag_query_v2.py`, default `8.0`. The score
  above which BM25 is trusted and the tree walk is skipped. Lower it and more queries
  take the free path, including some that should have fallen back. Raise it and the tree
  walk fires more often, costing model calls.
- **Per-stage effort**, set at each `rag_call_llm` call site: `low` for classification,
  routing and rewriting; `medium` for answer generation. Effort is the depth and spend
  control on current Claude models — there is no `temperature` to set, and sending one
  returns a 400.

## Deploying the functions separately

The twelve pipeline stages plus the two store helpers are still independently
registerable on a function-runner platform: each takes a positional `args` list, returns
a flat dict, and declares its own imports inside the function body. Register the files in
`src/` in numeric order — `00_rag_store.py` first, since most stages depend on it — then
point your orchestration at `rag_query_v2`.

To swap SQLite for a different store, `src/00_rag_store.py` is the only file to change.
Nothing else in the pipeline knows how rows are fetched.

| Function | Inputs | Outputs |
|---|---|---|
| `rag_store_find` | `collection, filters_json, limit` | `rows_json` |
| `rag_store_insert` | `collection, document_json` | `status` |
| `rag_call_llm` | `prompt, effort, max_tokens, system` | `result` |
| `rag_tokenize` | `text` | `tokens` |
| `rag_bm25_score` | `query_tokens_json, doc_tokens_json, doc_length, avg_doc_length, idf_json` | `score` |
| `rag_bm25_retrieve` | `query` | `matches_json, top_score` |
| `rag_pageindex_walk` | `query` | `matches_json, multiple_sections, l1_matched_count, l1_raw` |
| `rag_detect_followup` | `user_message, history_json` | `type` |
| `rag_rewrite_query` | `user_message, history_json` | `query` |
| `rag_match_clarification` | `user_message, pending_clarification_json` | `matched_json` |
| `rag_load_session` | `session_id` | `history_json, current_section_focus, pending_clarification_json` |
| `rag_save_session` | `session_id, user_message, bot_message, history_json, section_focus, pending_json` | `status` |
| `rag_generate_answer` | `question, context` | `answer` |
| `rag_query_v2` | `session_id, user_message` | `response, debug_path` |

## Troubleshooting

| Symptom | Cause |
|---|---|
| `No database at rag.db` | Run `python ingest.py` |
| Answers always the fallback line | No credentials — retrieval works, generation does not |
| `[ERROR] no Anthropic credentials` | Run `ant auth login` or set `ANTHROPIC_API_KEY` |
| Every query takes the tree-walk path | Database empty, or the confidence threshold is too high |
| Scores look wrong after editing the corpus | Re-run `ingest.py`; the index is stale |
| `all_functions.py` out of step with `src/` | It is generated — re-run `python build_module.py` |
