"""
Retrieval evaluation harness.

Replays every entry in the corpus as a query and scores retrieval two ways:

    section-level hit   did retrieval land in the correct section
    exact-entry hit     did it land on the correct entry

Runs against the local pipeline directly - no server, no deployment.

Two query sources:

  --source corpus      replays each stored question verbatim. BM25 scores near
                       100% on this because the query *is* the indexed text.
                       Useful as a sanity check that indexing worked; it is not
                       a measure of retrieval quality.
  --source paraphrase  (default) reads eval_queries.jsonl: paraphrases written
                       to avoid the stored wording. This is the measurement
                       that means something, and the case the tree-walk
                       fallback exists for.

By default it scores BM25 only, which needs no credentials and no model calls,
so the retrieval stage can be tuned for free. Pass --full to run the whole
pipeline including the tree-walk fallback and answer generation, which does
make model calls and does cost money.

Usage:
    python validate_retrieval.py                      # paraphrases, BM25, free
    python validate_retrieval.py --source corpus      # sanity check
    python validate_retrieval.py --full               # whole pipeline, billed
    python validate_retrieval.py --limit 20
"""

import argparse
import csv
import json
import os
import re
import sys
import time

from load_env import load_env

load_env()

KB_PATH = os.environ.get("KB_PATH", "knowledge_base.md")
DB_PATH = os.environ.get("RAG_DB_PATH", "rag.db")
QUERIES_PATH = os.environ.get("EVAL_QUERIES", "eval_queries.jsonl")


def parse_corpus(path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    questions = []
    section = None
    for line in content.split("\n"):
        if line.startswith("## ") and not line.startswith("### "):
            section = line[3:].strip()
        elif line.startswith("### ") and section:
            title = line[4:].strip()
            m = re.match(r"^([A-Za-z]+-\d+):\s*(.+)$", title)
            questions.append({
                "section": section,
                "key": m.group(1) if m else title,
                "query": m.group(2) if m else title,
                "title": title,
            })
    return questions


def load_paraphrases(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            d = json.loads(line)
            rows.append({"section": d["section"], "key": d["key"],
                         "query": d["query"], "title": d["key"]})
    return rows


def best_match(matches_json):
    """Highest-scoring entry across all sections, or None."""
    try:
        matches = json.loads(matches_json)
    except Exception:
        return None
    best = None
    for section, items in matches.items():
        for item in items:
            if best is None or item.get("score", 0) > best["score"]:
                best = {"section": section, "key": item.get("key", ""),
                        "score": item.get("score", 0)}
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=("paraphrase", "corpus"), default="paraphrase",
                    help="paraphrase: eval_queries.jsonl (default). corpus: stored questions verbatim")
    ap.add_argument("--full", action="store_true",
                    help="run the whole pipeline (makes model calls; costs money)")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions")
    ap.add_argument("--out", default="validation_results.csv")
    ap.add_argument("--summary", default="validation_summary.txt")
    args = ap.parse_args()

    if not os.path.exists(DB_PATH):
        print(f"No database at {DB_PATH}. Run:  python ingest.py")
        return 1

    from all_functions import rag_bm25_retrieve, rag_query_v2

    if args.source == "corpus":
        questions = parse_corpus(KB_PATH)
        source_label = f"{KB_PATH} (stored questions, verbatim)"
    else:
        if not os.path.exists(QUERIES_PATH):
            print(f"No paraphrase set at {QUERIES_PATH}; use --source corpus")
            return 1
        questions = load_paraphrases(QUERIES_PATH)
        source_label = f"{QUERIES_PATH} (paraphrases)"

    if args.limit:
        questions = questions[: args.limit]
    if not questions:
        print(f"No questions parsed from {KB_PATH}")
        return 1

    mode = "full pipeline (billed)" if args.full else "BM25 only (free)"
    print("Modular RAG - retrieval validation")
    print(f"  queries:  {source_label}  ({len(questions)})")
    print(f"  database: {DB_PATH}")
    print(f"  mode:     {mode}")
    print()

    rows = []
    started = time.time()

    for i, q in enumerate(questions, 1):
        t0 = time.time()
        if args.full:
            result = rag_query_v2([f"eval-{i}", q["query"]])
            # The orchestrator does not report the chosen key, so score the
            # retrieval stage directly and record the path it took.
            got = best_match(rag_bm25_retrieve([q["query"]])["matches_json"])
            path = result.get("debug_path", "")
            answer = (result.get("response") or "")[:200]
        else:
            r = rag_bm25_retrieve([q["query"]])
            got = best_match(r["matches_json"])
            path = "bm25"
            answer = ""
        elapsed = time.time() - t0

        section_hit = bool(got and got["section"] == q["section"])
        exact_hit = bool(got and got["key"] == q["key"])

        rows.append({
            "n": i,
            "key": q["key"],
            "question": q["query"],
            "expected_section": q["section"],
            "got_section": got["section"] if got else "",
            "got_key": got["key"] if got else "",
            "score": round(got["score"], 2) if got else 0.0,
            "section_hit": section_hit,
            "exact_hit": exact_hit,
            "path": path,
            "seconds": round(elapsed, 2),
            "answer": answer,
        })

        mark = "+" if exact_hit else ("~" if section_hit else " ")
        print(f"  {mark} {i:>3}/{len(questions)}  {q['key']:<8} {q['query'][:58]}")
        sys.stdout.flush()

    total_time = time.time() - started
    n = len(rows)
    sec_hits = sum(1 for r in rows if r["section_hit"])
    exact_hits = sum(1 for r in rows if r["exact_hit"])

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    by_section = {}
    for r in rows:
        s = r["expected_section"]
        by_section.setdefault(s, [0, 0])
        by_section[s][1] += 1
        if r["section_hit"]:
            by_section[s][0] += 1

    lines = [
        "Modular RAG - Retrieval Validation Summary",
        "=" * 42,
        "",
        f"Queries:         {source_label}",
        f"Database:        {DB_PATH}",
        f"Mode:            {mode}",
        f"Questions:       {n}",
        "",
        f"Section-level hit rate: {100.0 * sec_hits / n:.1f}%  ({sec_hits}/{n})",
        f"Exact-entry hit rate:   {100.0 * exact_hits / n:.1f}%  ({exact_hits}/{n})",
        "",
        f"Average time per query: {total_time / n:.2f}s",
        f"Total time:             {total_time:.0f}s",
        "",
        "Section-level breakdown:",
        "-" * 42,
    ]
    for s in sorted(by_section):
        hit, tot = by_section[s]
        lines.append(f"  {s}: {hit}/{tot}")

    summary = "\n".join(lines) + "\n"
    with open(args.summary, "w", encoding="utf-8") as f:
        f.write(summary)

    print()
    print(summary)
    print(f"Wrote {args.out} and {args.summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
