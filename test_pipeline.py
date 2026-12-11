"""
Tests that need no credentials and make no model calls.

Covers the parts that fail silently if they drift: tokenizer parity between
the indexer and the pipeline, BM25 ordering, store round-trips, index/corpus
alignment, and the guard paths through the orchestrator.

Usage:
    python test_pipeline.py          # builds a temp database and runs
"""

import json
import math
import os
import re
import sys
import tempfile

FAILURES = []


def check(name, condition, detail=""):
    if condition:
        print(f"  pass  {name}")
    else:
        print(f"  FAIL  {name}" + (f"  -- {detail}" if detail else ""))
        FAILURES.append(name)


def main():
    tmpdir = tempfile.mkdtemp(prefix="ragtest-")
    db = os.path.join(tmpdir, "test.db")
    os.environ["RAG_DB_PATH"] = db

    import ingest
    from all_functions import (
        rag_tokenize, rag_bm25_score, rag_bm25_retrieve, rag_store_find,
        rag_store_insert, rag_load_session, rag_save_session,
        rag_match_clarification, rag_query_v2,
    )

    print("\n-- tokenizer parity (indexer vs pipeline) --")
    # A mismatch here makes every score wrong without raising anything.
    vocab = sorted(set(re.findall(r"\w+", open("knowledge_base.md", encoding="utf-8").read().lower())))
    bad = [w for w in vocab if ingest.tokenize(w) != rag_tokenize([w])["tokens"]]
    check(f"ingest.tokenize matches rag_tokenize over {len(vocab)} corpus words",
          not bad, f"mismatches: {bad[:5]}")
    adversarial = ["policies", "capabilities", "queries", "running", "tested", "boxes", "is", "ties"]
    check("...and over -ies/-ing/-ed/-es edge cases",
          all(ingest.tokenize(w) == rag_tokenize([w])["tokens"] for w in adversarial))

    print("\n-- BM25 scoring --")
    qt = rag_tokenize(["how many languages are supported"])["tokens"]
    rel = rag_tokenize(["Twenty-three languages are supported in text and eleven in voice."])["tokens"]
    irr = rag_tokenize(["Service credits apply against the monthly fee."])["tokens"]
    idf = {t: math.log(1 + (82 - 3 + 0.5) / (3 + 0.5)) for t in qt}
    s_rel = float(rag_bm25_score([json.dumps(qt), json.dumps(rel), len(rel), 60.0, json.dumps(idf)])["score"])
    s_irr = float(rag_bm25_score([json.dumps(qt), json.dumps(irr), len(irr), 60.0, json.dumps(idf)])["score"])
    check("relevant document outscores irrelevant", s_rel > s_irr, f"{s_rel:.2f} vs {s_irr:.2f}")
    check("irrelevant document scores zero", s_irr == 0.0, str(s_irr))
    check("empty query scores zero",
          float(rag_bm25_score([json.dumps([]), json.dumps(rel), len(rel), 60.0, "{}"])["score"]) == 0.0)
    check("zero-length document does not divide by zero",
          float(rag_bm25_score([json.dumps(qt), json.dumps([]), 0, 60.0, json.dumps(idf)])["score"]) == 0.0)

    print("\n-- ingestion --")
    ingest.main_argv = None
    sys.argv = ["ingest.py", "knowledge_base.md", db]
    ingest.main()
    import sqlite3
    conn = sqlite3.connect(db)
    counts = {t: conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
              for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    check("kb_documents populated", counts.get("kb_documents", 0) > 0, str(counts))
    check("kb_bm25_index matches kb_documents",
          counts.get("kb_bm25_index") == counts.get("kb_documents"), str(counts))
    check("kb_bm25_stats has exactly one row", counts.get("kb_bm25_stats") == 1, str(counts))
    check("kb_tree populated", counts.get("kb_tree", 0) > 0, str(counts))

    print("\n-- store layer --")
    check("find on a missing collection returns no rows",
          json.loads(rag_store_find(["no_such_table", "{}", 0])["rows_json"]) == [])
    check("find rejects a non-identifier collection name",
          json.loads(rag_store_find(['kb"; DROP TABLE kb_documents; --', "{}", 0])["rows_json"]) == [])
    check("find rejects a non-identifier filter key",
          json.loads(rag_store_find(["kb_documents", json.dumps({"a b": 1}), 0])["rows_json"]) == [])
    rows = json.loads(rag_store_find(["kb_documents", json.dumps({"key": "AI-1"}), 1])["rows_json"])
    check("find by key returns exactly one row", len(rows) == 1, str(len(rows)))
    check("the row carries its content", bool(rows and rows[0].get("content")))
    check("insert with an empty document is rejected",
          rag_store_insert(["rag_sessions", "{}"])["status"] == "error")

    print("\n-- retrieval against the real index --")
    r = rag_bm25_retrieve(["where is conversation data stored"])
    matches = json.loads(r["matches_json"])
    check("retrieval returns matches", bool(matches))
    check("top score is positive", float(r["top_score"]) > 0, r["top_score"])
    flat = [i for items in matches.values() for i in items]
    check("every match carries a key, question and score",
          all(i.get("key") and i.get("question") and "score" in i for i in flat))
    check("section is resolved, not 'Unknown'",
          "Unknown" not in matches, str(list(matches)))
    # Matches are grouped by section, so ordering holds within a section, not globally.
    check("matches are ordered by descending score within each section",
          all(all(items[i]["score"] >= items[i + 1]["score"] for i in range(len(items) - 1))
              for items in matches.values()))

    print("\n-- sessions --")
    check("unknown session returns empty state",
          rag_load_session(["nobody"])["history_json"] == "[]")
    check("save succeeds", rag_save_session(["s1", "q1", "a1", "[]", "AI & Technology", ""])["status"] == "success")
    st = rag_load_session(["s1"])
    check("history round-trips", json.loads(st["history_json"]) == ["q1", "a1"], st["history_json"])
    check("section focus round-trips", st["current_section_focus"] == "AI & Technology")
    rag_save_session(["s1", "q2", "a2", st["history_json"], "", ""])
    check("second turn appends", json.loads(rag_load_session(["s1"])["history_json"]) == ["q1", "a1", "q2", "a2"])

    print("\n-- clarification matching --")
    # The orchestrator offers one option per section, so the matcher resolves a
    # reply by position or by section name. It deliberately does not match on
    # the question wording.
    pending = json.dumps([
        {"section": "Cost & Commercial", "question_key": "CC-1", "question": "How is the platform priced"},
        {"section": "Data, Security & Privacy", "question_key": "DS-1", "question": "Where is data stored"},
    ])
    m = rag_match_clarification(["1", pending])["matched_json"]
    check("a numeric reply selects by position",
          bool(m) and json.loads(m)["question_key"] == "CC-1", m)
    m2 = rag_match_clarification(["2", pending])["matched_json"]
    check("the second number selects the second option",
          bool(m2) and json.loads(m2)["question_key"] == "DS-1", m2)
    m3 = rag_match_clarification(["data, security & privacy", pending])["matched_json"]
    check("a full section name matches",
          bool(m3) and json.loads(m3)["question_key"] == "DS-1", m3)
    m4 = rag_match_clarification(["cost", pending])["matched_json"]
    check("a section's first word matches",
          bool(m4) and json.loads(m4)["question_key"] == "CC-1", m4)
    check("an out-of-range number matches nothing",
          not rag_match_clarification(["9", pending])["matched_json"])
    check("an unrelated reply matches nothing",
          not rag_match_clarification(["what is the weather today", pending])["matched_json"])
    # Known sharp edge: section matching uses a prefix/substring test, so a
    # fresh question opening with a section's first word is read as a pick.
    # The orchestrator treats a non-match as a fresh query, so the failure mode
    # is a wrong answer rather than a dead end.
    check("documented: a question starting with a section word is read as a pick",
          bool(rag_match_clarification(["cost of living in france", pending])["matched_json"]))

    print("\n-- kb_tree / corpus alignment --")
    # The tree walk reads kb_tree, so its rows must match the corpus headings.
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    sections = [r["title"] for r in conn.execute(
        "SELECT title FROM kb_tree WHERE _type='section_list' ORDER BY rowid")]
    entries = [dict(r) for r in conn.execute(
        "SELECT section, title, key FROM kb_tree WHERE _type='question_list' ORDER BY rowid")]
    doc_keys = {r["key"] for r in conn.execute("SELECT key FROM kb_documents")}
    conn.close()

    corpus_sections, corpus_titles = [], []
    cur = None
    for line in open("knowledge_base.md", encoding="utf-8").read().split("\n"):
        if line.startswith("## ") and not line.startswith("### "):
            cur = line[3:].strip()
            corpus_sections.append(cur)
        elif line.startswith("### ") and cur:
            corpus_titles.append((cur, line[4:].strip()))

    check("kb_tree sections match the corpus, in order",
          sections == corpus_sections, f"{sections[:3]} vs {corpus_sections[:3]}")
    check("every corpus entry has a kb_tree row",
          [(e["section"], e["title"]) for e in entries] == corpus_titles,
          f"{len(entries)} rows vs {len(corpus_titles)} headings")
    check("every kb_tree entry key resolves in kb_documents",
          all(e["key"] in doc_keys for e in entries),
          str([e["key"] for e in entries if e["key"] not in doc_keys][:5]))
    check("entry keys are unique",
          len({e["key"] for e in entries}) == len(entries))

    print("\n-- orchestrator guard paths (no model calls) --")
    check("missing arguments", rag_query_v2(["s"])["debug_path"] == "error")
    check("empty message", rag_query_v2(["s", "   "])["debug_path"] == "empty")
    out = rag_query_v2(["s", "where is conversation data stored"])
    check("returns both response and debug_path",
          set(out) == {"response", "debug_path"}, str(sorted(out)))
    check("response is non-empty", bool(out["response"]))

    print()
    if FAILURES:
        print(f"FAILED: {len(FAILURES)} check(s): {', '.join(FAILURES)}")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
