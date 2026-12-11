"""
Build the local SQLite database the pipeline reads from.

Parses the two-level Markdown corpus and populates five tables:

    kb_documents    one row per entry: key, section, question, content
    kb_bm25_index   per-entry tokens and length, precomputed for scoring
    kb_bm25_stats   corpus statistics: average document length, IDF table
    kb_tree         section and entry lists the tree walk reads
    rag_sessions    conversation state, written at runtime (created empty)

Tokenisation here must match rag_tokenize exactly, or scores computed at query
time will not correspond to the index. The shared implementation is tokenize().

Usage:
    python ingest.py [knowledge_base.md] [rag.db]
"""

import json
import math
import os
import re
import sqlite3
import sys

from load_env import load_env

load_env()

SCHEMA = """
DROP TABLE IF EXISTS kb_documents;
DROP TABLE IF EXISTS kb_bm25_index;
DROP TABLE IF EXISTS kb_bm25_stats;
DROP TABLE IF EXISTS kb_tree;

CREATE TABLE kb_documents (
    key       TEXT PRIMARY KEY,
    section   TEXT NOT NULL,
    question  TEXT NOT NULL,
    content   TEXT NOT NULL
);

CREATE TABLE kb_bm25_index (
    key         TEXT PRIMARY KEY,
    section     TEXT NOT NULL,
    question    TEXT NOT NULL,
    tokens_json TEXT NOT NULL,
    doc_length  INTEGER NOT NULL
);

CREATE TABLE kb_bm25_stats (
    avg_doc_length REAL NOT NULL,
    doc_count      INTEGER NOT NULL,
    idf_json       TEXT NOT NULL
);

CREATE TABLE kb_tree (
    _type    TEXT NOT NULL,
    section  TEXT,
    title    TEXT NOT NULL,
    key      TEXT
);

CREATE TABLE IF NOT EXISTS rag_sessions (
    session_id                 TEXT NOT NULL,
    history_json               TEXT NOT NULL,
    current_section_focus      TEXT,
    pending_clarification_json TEXT,
    created_at                 TEXT
);

CREATE INDEX IF NOT EXISTS idx_sessions ON rag_sessions(session_id);
CREATE INDEX IF NOT EXISTS idx_tree_type ON kb_tree(_type, section);
"""

SUFFIXES = ("ing", "ies", "ed", "es", "s")


def tokenize(text):
    """Lowercase, split on word characters, strip one common suffix.

    Must stay identical to rag_tokenize in src/02_rag_tokenize.py.
    """
    tokens = []
    for t in re.findall(r"\w+", str(text).lower()):
        if len(t) > 4:
            for suffix in SUFFIXES:
                if t.endswith(suffix) and len(t) - len(suffix) >= 3:
                    t = t[: -len(suffix)]
                    break
        tokens.append(t)
    return tokens


def parse_corpus(path):
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().split("\n")

    entries = []
    section = None
    current = None

    for raw in lines:
        line = raw.rstrip()
        if line.startswith("## ") and not line.startswith("### "):
            if current:
                entries.append(current)
                current = None
            section = line[3:].strip()
        elif line.startswith("### "):
            if current:
                entries.append(current)
            title = line[4:].strip()
            m = re.match(r"^([A-Za-z]+-\d+):\s*(.+)$", title)
            key = m.group(1) if m else title
            question = m.group(2) if m else title
            current = {"key": key, "section": section or "", "question": question,
                       "title": title, "body": []}
        elif current is not None:
            current["body"].append(line)

    if current:
        entries.append(current)

    for e in entries:
        e["content"] = "\n".join(e["body"]).strip()
        del e["body"]

    return [e for e in entries if e["content"]]


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "knowledge_base.md"
    dst = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("RAG_DB_PATH", "rag.db")

    entries = parse_corpus(src)
    if not entries:
        raise SystemExit(f"no entries with content found in {src}")

    conn = sqlite3.connect(dst)
    try:
        conn.executescript(SCHEMA)

        doc_freq = {}
        total_length = 0

        for e in entries:
            # The question text is indexed along with the body: in a Q&A corpus
            # the user's phrasing usually overlaps the question, not the answer.
            tokens = tokenize(e["question"] + " " + e["content"])
            total_length += len(tokens)
            for term in set(tokens):
                doc_freq[term] = doc_freq.get(term, 0) + 1

            conn.execute(
                "INSERT INTO kb_documents (key, section, question, content) VALUES (?, ?, ?, ?)",
                (e["key"], e["section"], e["question"], e["content"]),
            )
            conn.execute(
                "INSERT INTO kb_bm25_index (key, section, question, tokens_json, doc_length)"
                " VALUES (?, ?, ?, ?, ?)",
                (e["key"], e["section"], e["question"], json.dumps(tokens), len(tokens)),
            )

        n = len(entries)
        idf = {
            term: math.log(1 + (n - df + 0.5) / (df + 0.5))
            for term, df in doc_freq.items()
        }
        conn.execute(
            "INSERT INTO kb_bm25_stats (avg_doc_length, doc_count, idf_json) VALUES (?, ?, ?)",
            (total_length / n, n, json.dumps(idf)),
        )

        seen = []
        for e in entries:
            if e["section"] not in seen:
                seen.append(e["section"])
                conn.execute(
                    "INSERT INTO kb_tree (_type, section, title, key) VALUES (?, ?, ?, ?)",
                    ("section_list", None, e["section"], None),
                )
        for e in entries:
            conn.execute(
                "INSERT INTO kb_tree (_type, section, title, key) VALUES (?, ?, ?, ?)",
                ("question_list", e["section"], e["title"], e["key"]),
            )

        conn.commit()
    finally:
        conn.close()

    print(f"{src} -> {dst}")
    print(f"  {n} entries across {len(seen)} sections")
    print(f"  {len(idf)} distinct terms, average document length {total_length / n:.1f}")
    for s in seen:
        c = sum(1 for e in entries if e["section"] == s)
        print(f"    {s:<34} {c:>3} entries")


if __name__ == "__main__":
    main()
