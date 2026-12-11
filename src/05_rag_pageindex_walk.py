def rag_pageindex_walk(args):
    # description: two-level PageIndex tree walk - Level 1 picks sections, Level 2 picks questions
    import json
    if not args or len(args) < 1:
        return {"matches_json": "{}", "multiple_sections": False, "l1_matched_count": 0, "l1_raw": ""}

    query = str(args[0])

    # Load the section list: one row per section, in corpus order
    sections_list = []
    try:
        rows = json.loads(rag_store_find(["kb_tree", json.dumps({"_type": "section_list"}), 0])["rows_json"])
        sections_list = [r.get("title", "") for r in rows if r.get("title")]
    except Exception:
        pass

    if not sections_list:
        return {"matches_json": "{}", "multiple_sections": False, "l1_matched_count": 0, "l1_raw": ""}

    # Level 1
    sections_text = ""
    for s in sections_list:
        sections_text += "- " + s + "\n"
    l1_prompt = "Route the user question to one or more knowledge base sections.\n\nSections:\n" + sections_text + "\nUser question: " + query + "\n\nInstructions:\n- If the question fits ONE section perfectly, reply with just that section name.\n- If the question could genuinely fit 2, 3, or 4 sections (like a broad topic that spans multiple areas), list ALL of them, one per line.\n- Broad questions like 'tell me about X', 'how does Y work overall', 'what are your Zs' usually span multiple sections. Be generous with including sections in this case.\n- Reply with ONLY section names. No explanations, no numbering.\n\nSections that match:"

    l1_response = rag_call_llm([l1_prompt, "low", 256])["result"]
    if l1_response.startswith("["):
        l1_response = ""

    matched_sections = []
    for line in l1_response.split("\n"):
        cleaned = line.strip().lstrip("-*").strip()
        for section in sections_list:
            if section.lower() == cleaned.lower():
                if section not in matched_sections:
                    matched_sections.append(section)
                break
            if section.lower() in cleaned.lower() and len(cleaned) < len(section) + 20:
                if section not in matched_sections:
                    matched_sections.append(section)
                break

    if not matched_sections:
        return {"matches_json": "{}", "multiple_sections": False, "l1_matched_count": 0, "l1_raw": l1_response.replace("\n", " | ")[:200]}

    # Level 2
    pi_matches = {}
    for section in matched_sections:
        section_qs = []
        key_of = {}
        try:
            rows = json.loads(rag_store_find(["kb_tree", json.dumps({"_type": "question_list", "section": section}), 0])["rows_json"])
            for r in rows:
                title = r.get("title", "")
                if title:
                    section_qs.append(title)
                    key_of[title] = r.get("key") or title
        except Exception:
            pass

        if not section_qs:
            continue

        qs_text = ""
        for q in section_qs:
            qs_text += "- " + q + "\n"
        l2_prompt = "Pick the single question title that best matches the user's query.\n\nQuestions:\n" + qs_text + "\nUser question: " + query + "\n\nReply with only the exact question title:\n\nBest match:"
        l2_clean = rag_call_llm([l2_prompt, "low", 256])["result"]
        if l2_clean.startswith("["):
            l2_clean = ""
        l2_clean = l2_clean.lstrip("-*").strip()

        best_q = None
        for q in section_qs:
            if q.lower() == l2_clean.lower():
                best_q = q
                break
        if not best_q:
            for q in section_qs:
                if q.lower() in l2_clean.lower() or l2_clean.lower() in q.lower():
                    best_q = q
                    break

        if best_q:
            pi_matches[section] = [{"key": key_of.get(best_q, best_q), "question": best_q, "score": 10.0}]

    return {
        "matches_json": json.dumps(pi_matches),
        "multiple_sections": len(matched_sections) >= 2,
        "l1_matched_count": len(matched_sections),
        "l1_raw": l1_response.replace("\n", " | ")[:200]
    }
