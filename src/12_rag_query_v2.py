def rag_query_v2(args):
    # description: main RAG orchestrator - calls helper functions to run the pipeline
    import json
    if not args or len(args) < 2:
        return {"response": "ERROR: missing session_id or user_message", "debug_path": "error"}

    session_id = str(args[0])
    user_message = str(args[1]).strip()
    if not user_message:
        return {"response": "Please ask a question.", "debug_path": "empty"}

    BM25_CONFIDENCE_THRESHOLD = 8.0

    # Step 1: Load session
    session = rag_load_session([session_id])

    # Step 2: Check pending clarification
    if session.get("pending_clarification_json"):
        picked = rag_match_clarification([user_message, session["pending_clarification_json"]])
        if picked.get("matched_json"):
            try:
                picked_opt = json.loads(picked["matched_json"])
                content = ""
                rows = json.loads(rag_store_find(["kb_documents", json.dumps({"key": picked_opt["question_key"]}), 1])["rows_json"])
                if rows:
                    content = rows[0].get("content", "")

                context = "[" + picked_opt["question"] + "]\n" + content[:3000] if content else ""
                answer_result = rag_generate_answer([user_message, context])
                response_text = answer_result.get("answer", "")

                rag_save_session([session_id, user_message, response_text, session.get("history_json", "[]"), picked_opt["section"], ""])
                return {"response": response_text, "debug_path": "clarify_answer"}
            except:
                pass
        # else fall through - treat as fresh query

    # Step 3: Follow-up detection
    followup_result = rag_detect_followup([user_message, session.get("history_json", "[]")])
    query_type = followup_result.get("type", "FRESH")
    effective_query = user_message
    section_focus = session.get("current_section_focus", "")

    if query_type == "FOLLOWUP":
        rewrite_result = rag_rewrite_query([user_message, session.get("history_json", "[]")])
        effective_query = rewrite_result.get("query", user_message)
    else:
        section_focus = ""

    # Step 4: BM25 retrieval
    bm25_result = rag_bm25_retrieve([effective_query])
    top_score = float(bm25_result.get("top_score", 0))
    try:
        matches = json.loads(bm25_result.get("matches_json", "{}"))
    except:
        matches = {}

    debug_path = "bm25"
    pageindex_multiple = False

    # Step 5: PageIndex if BM25 not confident
    if top_score < BM25_CONFIDENCE_THRESHOLD:
        debug_path = "pageindex"
        pi_result = rag_pageindex_walk([effective_query])
        try:
            pi_matches = json.loads(pi_result.get("matches_json", "{}"))
        except:
            pi_matches = {}
        pageindex_multiple = pi_result.get("multiple_sections", False)
        if pi_matches:
            matches = pi_matches

    # Step 6: Clarify if multiple sections
    if pageindex_multiple and query_type != "FOLLOWUP" and len(matches) >= 2:
        pending_opts = []
        display_lines = []
        for i, section in enumerate(list(matches.keys())[:4], start=1):
            top_item = matches[section][0]
            pending_opts.append({"section": section, "question_key": top_item["key"], "question": top_item["question"]})
            display_lines.append("  " + str(i) + ". " + section + ": e.g. " + top_item["question"][:80])
        clarify_msg = "Your question could apply to several areas. Which one are you asking about?\n\n" + "\n".join(display_lines) + "\n\n(Reply with a number, section name, or rephrase your question.)"

        rag_save_session([session_id, user_message, clarify_msg, session.get("history_json", "[]"), section_focus, json.dumps(pending_opts)])
        return {"response": clarify_msg, "debug_path": "clarify"}

    # Step 7: Retrieve context and generate answer
    if not matches:
        response_text = "I could not find specific information about that. Could you rephrase, or would you like me to connect you with our team?"
        rag_save_session([session_id, user_message, response_text, session.get("history_json", "[]"), "", ""])
        return {"response": response_text, "debug_path": debug_path + "_nomatch"}

    if section_focus and section_focus in matches:
        priority = [section_focus] + [s for s in matches if s != section_focus]
    else:
        priority = sorted(matches.keys(), key=lambda s: matches[s][0]["score"], reverse=True)

    context_parts = []
    total_chars = 0
    for section in priority:
        for item in matches[section][:2]:
            content = ""
            try:
                rows = json.loads(rag_store_find(["kb_documents", json.dumps({"key": item["key"]}), 1])["rows_json"])
                if rows:
                    content = rows[0].get("content", "")
            except:
                pass
            if content and len(content) > 50:
                chunk = "[" + item["question"] + "]\n" + content[:2000]
                if total_chars + len(chunk) <= 8000:
                    context_parts.append(chunk)
                    total_chars += len(chunk)

    if not context_parts:
        response_text = "I found related topics but the detailed answers are not available yet. Would you like me to connect you with our team?"
        rag_save_session([session_id, user_message, response_text, session.get("history_json", "[]"), section_focus, ""])
        return {"response": response_text, "debug_path": debug_path + "_empty"}

    new_focus = priority[0] if priority else ""
    context = "\n\n---\n\n".join(context_parts)
    answer_result = rag_generate_answer([effective_query, context])
    response_text = answer_result.get("answer", "")

    rag_save_session([session_id, user_message, response_text, session.get("history_json", "[]"), new_focus, ""])
    return {"response": response_text, "debug_path": debug_path}
