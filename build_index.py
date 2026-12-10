"""
Build the hierarchical tree index used by the PageIndex tree-walk retriever.

Reads a two-level Markdown knowledge base and emits a nested JSON tree:

    # Document title        -> root node
    ## Section              -> level 1 node
    ### ID: Question text   -> level 2 leaf

Each node carries a stable zero-padded node_id and the 1-based line number of
its heading, which is what rag_pageindex_walk uses to locate content.

Usage:
    python build_index.py [knowledge_base.md] [tree_index.json]
"""

import json
import os
import sys


def build_tree(path):
    with open(path, "r", encoding="utf-8") as f:
        lines = f.read().split("\n")

    counter = 0

    def next_id():
        nonlocal counter
        counter += 1
        return f"{counter:04d}"

    root = None
    section = None

    for i, raw in enumerate(lines, start=1):
        line = raw.rstrip()

        if line.startswith("# ") and not line.startswith("## "):
            if root is not None:
                raise ValueError(f"second level-1 heading at line {i}; expected exactly one")
            root = {"title": line[2:].strip(), "node_id": next_id(), "line_num": i, "nodes": []}

        elif line.startswith("## ") and not line.startswith("### "):
            if root is None:
                raise ValueError(f"section at line {i} precedes the document title")
            section = {"title": line[3:].strip(), "node_id": next_id(), "line_num": i, "nodes": []}
            root["nodes"].append(section)

        elif line.startswith("### "):
            if section is None:
                raise ValueError(f"entry at line {i} is outside any section")
            section["nodes"].append(
                {"title": line[4:].strip(), "node_id": next_id(), "line_num": i}
            )

    if root is None:
        raise ValueError("no level-1 document title found")

    return {
        "doc_name": os.path.splitext(os.path.basename(path))[0],
        "line_count": len(lines),
        "structure": [root],
    }


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "knowledge_base.md"
    dst = sys.argv[2] if len(sys.argv) > 2 else "tree_index.json"

    index = build_tree(src)

    with open(dst, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1, ensure_ascii=False)
        f.write("\n")

    root = index["structure"][0]
    sections = root["nodes"]
    entries = sum(len(s["nodes"]) for s in sections)
    print(f"{src} -> {dst}")
    print(f"  document: {root['title']}")
    print(f"  {len(sections)} sections, {entries} entries, {index['line_count']} lines")
    for s in sections:
        print(f"    {s['node_id']}  {s['title']:<34} {len(s['nodes']):>3} entries")


if __name__ == "__main__":
    main()
