"""
Modular RAG - Retrieval Validation Script (v2)
================================================
Uses retrieved_section field from the RAG response for accurate section matching.
Assumes the deployed workflow returns a retrieved_section field.
"""

import csv
import os
import re
import time

import requests

WORKFLOW_API_URL = os.environ.get("WORKFLOW_API_URL", "http://localhost:8080/llm_api/execute_workflow")
WORKFLOW_NAME = os.environ.get("WORKFLOW_NAME", "rag_query_workflow_v2")
KB_PATH = os.environ.get("KB_PATH", "knowledge_base.md")

DELAY_BETWEEN_CALLS = 0.5


def parse_kb_questions(path):
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    questions = []
    current_section = None

    for line in content.split("\n"):
        if line.startswith("## ") and not line.startswith("### "):
            current_section = line[3:].strip()
        elif line.startswith("### "):
            if current_section is None:
                continue
            q_title = line[4:].strip()
            m = re.match(r'^([A-Z]+-\d+):\s*(.+)', q_title)
            if m:
                q_id = m.group(1)
                q_text = m.group(2)
            else:
                q_id = "GEN"
                q_text = q_title
            questions.append({
                "section": current_section,
                "id": q_id,
                "title": q_title,
                "query_text": q_text
            })
    return questions


def ask_rag(query, session_id):
    payload = {
        "workflow_name": WORKFLOW_NAME,
        "session_id": session_id,
        "user_message": query
    }
    try:
        r = requests.post(WORKFLOW_API_URL, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        return {
            "response": data.get("functions_rag_query_v2_output_response", ""),
            "debug_path": data.get("functions_rag_query_v2_output_debug_path", ""),
            "retrieved_section": data.get("functions_rag_query_v2_output_retrieved_section", ""),
            "elapsed": r.elapsed.total_seconds()
        }
    except Exception as e:
        return {
            "response": "[ERROR] " + str(e),
            "debug_path": "error",
            "retrieved_section": "",
            "elapsed": 0
        }


def main():
    print("=" * 60)
    print("  Modular RAG - Retrieval Validation (v2)")
    print("=" * 60)

    print("\n[1/3] Parsing knowledge base...")
    questions = parse_kb_questions(KB_PATH)
    all_sections = sorted(set(q["section"] for q in questions))
    print(f"      Loaded {len(questions)} questions across {len(all_sections)} sections")

    print(f"\n[2/3] Testing each question against {WORKFLOW_NAME}...")
    print(f"      Estimated time: ~{len(questions) * 5 // 60} minutes at ~5s per call")
    print()

    results = []
    section_hits = 0
    exact_hits = 0
    errors = 0
    total_elapsed = 0

    for i, q in enumerate(questions, 1):
        session_id = f"validate_v2_{i:03d}"
        rag_result = ask_rag(q["query_text"], session_id)

        routed_section = rag_result.get("retrieved_section", "")
        section_match = routed_section == q["section"]

        response_lower = rag_result.get("response", "").lower()
        exact_match = q["title"].lower()[:40] in response_lower

        if "ERROR" in rag_result.get("response", ""):
            errors += 1
        else:
            if section_match:
                section_hits += 1
            if exact_match:
                exact_hits += 1

        total_elapsed += rag_result["elapsed"]

        results.append({
            "num": i,
            "id": q["id"],
            "title": q["title"][:80],
            "expected_section": q["section"],
            "routed_section": routed_section or "unknown",
            "section_match": section_match,
            "exact_match": exact_match,
            "debug_path": rag_result.get("debug_path", ""),
            "elapsed": f"{rag_result['elapsed']:.2f}",
            "response_preview": rag_result.get("response", "")[:150].replace("\n", " ")
        })

        if i % 10 == 0:
            valid_so_far = i - errors
            pct_section = 100 * section_hits / valid_so_far if valid_so_far > 0 else 0
            print(f"      {i}/{len(questions)}  section_hit_rate={pct_section:.0f}%  errors={errors}")

        time.sleep(DELAY_BETWEEN_CALLS)

    print("\n[3/3] Writing results...")

    with open("validation_results_v2.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        for row in results:
            writer.writerow(row)

    valid = len(questions) - errors
    with open("validation_summary_v2.txt", "w", encoding="utf-8") as f:
        f.write("Modular RAG - Validation Summary v2\n")
        f.write("=" * 40 + "\n\n")
        f.write(f"Workflow tested:       {WORKFLOW_NAME}\n")
        f.write(f"Total questions:       {len(questions)}\n")
        f.write(f"Errors:                {errors}\n")
        f.write(f"Valid responses:       {valid}\n\n")
        f.write(f"Section-level hit rate: {100 * section_hits / valid:.1f}%  ({section_hits}/{valid})\n")
        f.write(f"Exact-question hits:    {100 * exact_hits / valid:.1f}%  ({exact_hits}/{valid})\n\n")
        f.write(f"Average time per query: {total_elapsed / len(questions):.2f}s\n")
        f.write(f"Total time:             {total_elapsed:.0f}s\n\n")

        f.write("Section-level breakdown:\n")
        f.write("-" * 40 + "\n")
        for section in all_sections:
            sec_questions = [r for r in results if r["expected_section"] == section]
            sec_hits = sum(1 for r in sec_questions if r["section_match"])
            f.write(f"  {section}: {sec_hits}/{len(sec_questions)}\n")

    print("      -> validation_results_v2.csv")
    print("      -> validation_summary_v2.txt")
    print()
    print("=" * 60)
    print(f"  Section hit rate: {100 * section_hits / valid:.1f}%")
    print(f"  Exact match rate: {100 * exact_hits / valid:.1f}%")
    print("=" * 60)


if __name__ == "__main__":
    main()