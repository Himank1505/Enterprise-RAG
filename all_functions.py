# ============================================================================
# Modular RAG - all pipeline functions in one module
# ============================================================================
# GENERATED FILE - do not edit.
# Generated from src/ by build_module.py; edit the files in src/ instead.
#
# Each function is independently registerable on a function-runner platform.
# Collected here so they resolve each other by name on a plain import.
# ============================================================================


import json
import os
import re
import time

import requests


# ==========================================================================
# 00_rag_store.py  ->  rag_store_find, rag_store_insert
# ==========================================================================
def rag_store_find(args):
    # description: fetch rows from a collection in the backing document store
    if not args or len(args) < 1:
        return {"rows_json": "[]"}

    collection = str(args[0])
    raw_filters = args[1] if len(args) > 1 and args[1] else "{}"
    limit = int(args[2]) if len(args) > 2 and args[2] else 0

    try:
        filters = json.loads(raw_filters) if isinstance(raw_filters, str) else dict(raw_filters)
    except Exception:
        filters = {}

    STORE_API_URL = os.environ.get("STORE_API_URL", "http://localhost:8080/api/execute")
    STORE_FIND_OP = os.environ.get("STORE_FIND_OP", "find_documents")
    STORE_DB_NAME = os.environ.get("STORE_DB_NAME", "rag_db")
    STORE_RESPONSE_KEY = os.environ.get("STORE_RESPONSE_KEY", "data")

    payload = {
        "operation": STORE_FIND_OP,
        "database": STORE_DB_NAME,
        "collection": collection,
        "filters": filters,
    }
    if limit:
        payload["limit"] = limit

    try:
        r = requests.post(STORE_API_URL, json=payload, timeout=60)
        if r.status_code // 100 != 2:
            return {"rows_json": "[]"}
        rows = r.json().get(STORE_RESPONSE_KEY, [])
        if not isinstance(rows, list):
            rows = []
    except Exception:
        rows = []

    return {"rows_json": json.dumps(rows)}


def rag_store_insert(args):
    # description: insert one document into a collection in the backing document store
    if not args or len(args) < 2:
        return {"status": "error"}

    collection = str(args[0])
    raw_document = args[1]

    try:
        document = json.loads(raw_document) if isinstance(raw_document, str) else dict(raw_document)
    except Exception:
        return {"status": "error"}

    STORE_API_URL = os.environ.get("STORE_API_URL", "http://localhost:8080/api/execute")
    STORE_INSERT_OP = os.environ.get("STORE_INSERT_OP", "insert_document")
    STORE_DB_NAME = os.environ.get("STORE_DB_NAME", "rag_db")

    try:
        r = requests.post(
            STORE_API_URL,
            json={
                "operation": STORE_INSERT_OP,
                "database": STORE_DB_NAME,
                "collection": collection,
                "document": document,
            },
            timeout=30,
        )
        # The original pipeline reported success on any response, including a 404
        # or a 500, which hid a misconfigured endpoint behind a healthy status.
        if r.status_code // 100 != 2:
            return {"status": "error"}
        return {"status": "success"}
    except Exception:
        return {"status": "error"}


# ==========================================================================
# 01_rag_call_vllm.py  ->  rag_call_vllm
# ==========================================================================
def rag_call_vllm(args):
    # description: helper to call the vLLM chat completions endpoint
    if not args or len(args) < 4:
        return {"result": "[ERROR] rag_call_vllm needs 4 args: prompt, temperature, max_tokens, timeout"}
    prompt = str(args[0])
    temperature = float(args[1]) if args[1] else 0.3
    max_tokens = int(args[2]) if args[2] else 800
    timeout = int(args[3]) if args[3] else 120

    VLLM_URL = os.environ.get("VLLM_URL", "http://localhost:8000/v1/chat/completions")
    VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3-VL-4B-Thinking")

    try:
        payload = {
            "model": VLLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}
        }
        r = requests.post(VLLM_URL, json=payload, timeout=timeout)
        r.raise_for_status()
        return {"result": r.json()["choices"][0]["message"]["content"].strip()}
    except Exception as e:
        return {"result": "[ERROR] " + str(e)}


# ==========================================================================
# 02_rag_tokenize.py  ->  rag_tokenize
# ==========================================================================
def rag_tokenize(args):
    # description: lowercase, split into words, light stemming (strip common suffixes)
    if not args or len(args) < 1:
        return {"tokens": []}
    text = str(args[0]).lower()
    tokens_raw = re.findall(r'\w+', text)
    tokens = []
    for t in tokens_raw:
        if len(t) > 4:
            for suffix in ('ing', 'ies', 'ed', 'es', 's'):
                if t.endswith(suffix) and len(t) - len(suffix) >= 3:
                    t = t[:-len(suffix)]
                    break
        tokens.append(t)
    return {"tokens": tokens}


# ==========================================================================
# 03_rag_bm25_score.py  ->  rag_bm25_score
# ==========================================================================
def rag_bm25_score(args):
    # description: score a single document against a query using BM25 formula
    # args: [query_tokens_json, doc_tokens_json, doc_length, avg_doc_length, idf_json]
    if not args or len(args) < 5:
        return {"score": 0.0}

    K1 = 1.5
    B = 0.75

    try:
        query_tokens = json.loads(args[0]) if isinstance(args[0], str) else args[0]
        doc_tokens = json.loads(args[1]) if isinstance(args[1], str) else args[1]
        doc_length = float(args[2]) if args[2] else 0
        avg_dl = float(args[3]) if args[3] else 1
        idf = json.loads(args[4]) if isinstance(args[4], str) else args[4]

        if not doc_tokens or not doc_length:
            return {"score": 0.0}

        tf = {}
        for t in doc_tokens:
            tf[t] = tf.get(t, 0) + 1

        score = 0.0
        for term in query_tokens:
            if term not in tf:
                continue
            term_idf = idf.get(term, 0)
            term_tf = tf[term]
            norm = 1 - B + B * (doc_length / avg_dl) if avg_dl else 1
            score += term_idf * (term_tf * (K1 + 1)) / (term_tf + K1 * norm)

        return {"score": float(score)}
    except Exception as e:
        return {"score": 0.0, "error": str(e)}


# ==========================================================================
# 04_rag_bm25_retrieve.py  ->  rag_bm25_retrieve
# ==========================================================================
def rag_bm25_retrieve(args):
    # description: load BM25 index from Mongo, score all docs against query, return top matches
    if not args or len(args) < 1:
        return {"matches_json": "{}", "top_score": 0.0}

    query = str(args[0])

    # Tokenize query inline (calling rag_tokenize would also work here but this saves a call)
    tokens_raw = re.findall(r'\w+', query.lower())
    tokens_q = []
    for t in tokens_raw:
        if len(t) > 4:
            for suffix in ('ing', 'ies', 'ed', 'es', 's'):
                if t.endswith(suffix) and len(t) - len(suffix) >= 3:
                    t = t[:-len(suffix)]
                    break
        tokens_q.append(t)

    # Load corpus stats
    idf = {}
    avg_dl = 0
    try:
        rows = json.loads(rag_store_find(["kb_bm25_stats", "{}", 0])["rows_json"])
        for row in rows:
            raw_idf = row.get("idf_json", "")
            raw_avg = row.get("avg_doc_length", 0)
            if raw_idf:
                try:
                    idf = json.loads(raw_idf)
                    avg_dl = float(raw_avg) if raw_avg else 0
                    break
                except:
                    continue
    except:
        pass

    # Load all BM25 doc entries
    all_docs = []
    try:
        all_docs = json.loads(rag_store_find(["kb_bm25_index", "{}", 0])["rows_json"])
    except:
        pass

    # Score each doc
    K1 = 1.5
    B = 0.75
    scores = []
    for doc in all_docs:
        key = doc.get("key", "")
        tokens_str = doc.get("tokens_json", "[]")
        try:
            doc_tokens = json.loads(tokens_str)
        except:
            doc_tokens = []
        doc_len = doc.get("doc_length", len(doc_tokens))
        if not doc_tokens or not doc_len:
            continue
        tf = {}
        for t in doc_tokens:
            tf[t] = tf.get(t, 0) + 1
        score = 0.0
        for term in tokens_q:
            if term not in tf:
                continue
            term_idf = idf.get(term, 0)
            term_tf = tf[term]
            norm = 1 - B + B * (doc_len / avg_dl) if avg_dl else 1
            score += term_idf * (term_tf * (K1 + 1)) / (term_tf + K1 * norm)
        if score > 0:
            scores.append({"key": key, "score": score})

    scores.sort(key=lambda x: x["score"], reverse=True)

    # Group by section
    matches = {}
    for item in scores[:10]:
        key = item["key"]
        if " > " in key:
            section = key.split(" > ")[0]
            question = key.split(" > ", 1)[1]
        else:
            section = "Unknown"
            question = key
        if section not in matches:
            matches[section] = []
        matches[section].append({"key": key, "question": question, "score": item["score"]})

    top_score = scores[0]["score"] if scores else 0
    return {"matches_json": json.dumps(matches), "top_score": float(top_score)}


# ==========================================================================
# 05_rag_pageindex_walk.py  ->  rag_pageindex_walk
# ==========================================================================
def rag_pageindex_walk(args):
    # description: two-level PageIndex tree walk - Level 1 picks sections, Level 2 picks questions
    if not args or len(args) < 1:
        return {"matches_json": "{}", "multiple_sections": False, "l1_matched_count": 0, "l1_raw": ""}

    query = str(args[0])
    VLLM_URL = os.environ.get("VLLM_URL", "http://localhost:8000/v1/chat/completions")
    VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3-VL-4B-Thinking")

    # Load sections list from tree
    sections_list = []
    try:
        rows = json.loads(rag_store_find(["kb_tree", json.dumps({"_type": "section_list"}), 0])["rows_json"])
        for row in rows:
            raw = row.get("sections_json", "")
            if raw and raw.strip() and raw.strip() != "[]":
                try:
                    sections_list = json.loads(raw)
                    break
                except:
                    continue
    except:
        pass

    if not sections_list:
        return {"matches_json": "{}", "multiple_sections": False, "l1_matched_count": 0, "l1_raw": ""}

    # Level 1
    sections_text = ""
    for s in sections_list:
        sections_text += "- " + s + "\n"
    l1_prompt = "Route the user question to one or more knowledge base sections.\n\nSections:\n" + sections_text + "\nUser question: " + query + "\n\nInstructions:\n- If the question fits ONE section perfectly, reply with just that section name.\n- If the question could genuinely fit 2, 3, or 4 sections (like a broad topic that spans multiple areas), list ALL of them, one per line.\n- Broad questions like 'tell me about X', 'how does Y work overall', 'what are your Zs' usually span multiple sections. Be generous with including sections in this case.\n- Reply with ONLY section names. No explanations, no numbering.\n\nSections that match:"

    l1_response = ""
    try:
        r = requests.post(VLLM_URL, json={"model": VLLM_MODEL, "messages": [{"role": "user", "content": l1_prompt}], "stream": False, "temperature": 0.1, "max_tokens": 200, "chat_template_kwargs": {"enable_thinking": False}}, timeout=120)
        l1_response = r.json()["choices"][0]["message"]["content"].strip()
    except:
        pass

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
        try:
            rows = json.loads(rag_store_find(["kb_tree", json.dumps({"_type": "question_list", "section": section}), 0])["rows_json"])
            if rows:
                section_qs = json.loads(rows[0].get("questions_json", "[]"))
        except:
            pass

        if not section_qs:
            continue

        qs_text = ""
        for q in section_qs:
            qs_text += "- " + q + "\n"
        l2_prompt = "Pick the single question title that best matches the user's query.\n\nQuestions:\n" + qs_text + "\nUser question: " + query + "\n\nReply with only the exact question title:\n\nBest match:"
        l2_clean = ""
        try:
            r = requests.post(VLLM_URL, json={"model": VLLM_MODEL, "messages": [{"role": "user", "content": l2_prompt}], "stream": False, "temperature": 0.1, "max_tokens": 200, "chat_template_kwargs": {"enable_thinking": False}}, timeout=120)
            l2_clean = r.json()["choices"][0]["message"]["content"].strip().lstrip("-*").strip()
        except:
            pass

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
            full_key = section + " > " + best_q
            pi_matches[section] = [{"key": full_key, "question": best_q, "score": 10.0}]

    return {
        "matches_json": json.dumps(pi_matches),
        "multiple_sections": len(matched_sections) >= 2,
        "l1_matched_count": len(matched_sections),
        "l1_raw": l1_response.replace("\n", " | ")[:200]
    }


# ==========================================================================
# 06_rag_detect_followup.py  ->  rag_detect_followup
# ==========================================================================
def rag_detect_followup(args):
    # description: detect FOLLOWUP vs FRESH using heuristic first, LLM fallback
    if not args or len(args) < 2:
        return {"type": "FRESH"}

    user_message = str(args[0])
    history_json_str = str(args[1]) if args[1] else "[]"
    try:
        history = json.loads(history_json_str)
    except:
        history = []

    if not history:
        return {"type": "FRESH"}

    msg_low = user_message.lower().strip()
    followup_starters = ["what about", "and ", "also ", "how about", "can you explain", "tell me more", "more about", "elaborate", "what else", "why is that", "in that case", "so ", "but ", "additionally", "furthermore", "and what", "ok but", "okay but"]
    for s in followup_starters:
        if msg_low.startswith(s):
            return {"type": "FOLLOWUP"}

    first_words = " ".join(msg_low.split()[:5])
    pronouns = ["about it", "about that", "does it", "is it", "can it", "does that", "how does it", "how is it"]
    for p in pronouns:
        if p in first_words:
            return {"type": "FOLLOWUP"}

    # LLM fallback
    VLLM_URL = os.environ.get("VLLM_URL", "http://localhost:8000/v1/chat/completions")
    VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3-VL-4B-Thinking")

    last_exchange = history[-2:] if len(history) >= 2 else history
    history_text = ""
    for i, msg in enumerate(last_exchange):
        role = "User" if i % 2 == 0 else "Bot"
        history_text += role + ": " + msg + "\n"
    prompt = "Classify the new message as FOLLOWUP (continuation of prior topic) or FRESH (new unrelated question). Reply with only FOLLOWUP or FRESH.\n\nHistory:\n" + history_text + "\nNew message: " + user_message + "\n\nClassification:"

    try:
        r = requests.post(VLLM_URL, json={"model": VLLM_MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False, "temperature": 0.1, "max_tokens": 10, "chat_template_kwargs": {"enable_thinking": False}}, timeout=120)
        result = r.json()["choices"][0]["message"]["content"].strip()
        if "FOLLOWUP" in result.upper():
            return {"type": "FOLLOWUP"}
    except:
        pass

    return {"type": "FRESH"}


# ==========================================================================
# 07_rag_rewrite_query.py  ->  rag_rewrite_query
# ==========================================================================
def rag_rewrite_query(args):
    # description: rewrite a follow-up question into a standalone query using history
    if not args or len(args) < 2:
        return {"query": str(args[0]) if args else ""}

    user_message = str(args[0])
    history_json_str = str(args[1]) if args[1] else "[]"
    try:
        history = json.loads(history_json_str)
    except:
        history = []

    if not history:
        return {"query": user_message}

    VLLM_URL = os.environ.get("VLLM_URL", "http://localhost:8000/v1/chat/completions")
    VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3-VL-4B-Thinking")

    history_text = ""
    for i, msg in enumerate(history[-4:]):
        role = "User" if i % 2 == 0 else "Bot"
        history_text += role + ": " + msg + "\n"
    prompt = "Given the conversation history and follow-up question, rewrite the follow-up into a complete standalone question.\n\nHistory:\n" + history_text + "\nFollow-up: " + user_message + "\n\nStandalone question:"

    try:
        r = requests.post(VLLM_URL, json={"model": VLLM_MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False, "temperature": 0.2, "max_tokens": 200, "chat_template_kwargs": {"enable_thinking": False}}, timeout=120)
        rewritten = r.json()["choices"][0]["message"]["content"].strip()
        if rewritten:
            return {"query": rewritten}
    except:
        pass

    return {"query": user_message}


# ==========================================================================
# 08_rag_match_clarification.py  ->  rag_match_clarification
# ==========================================================================
def rag_match_clarification(args):
    # description: match user reply against pending clarification options (number, section name, keyword)
    if not args or len(args) < 2:
        return {"matched_json": ""}

    user_message = str(args[0]).strip().lower()
    pending_json_str = str(args[1])
    try:
        pending = json.loads(pending_json_str)
    except:
        return {"matched_json": ""}

    if not pending:
        return {"matched_json": ""}

    # Numeric
    if user_message.isdigit():
        idx = int(user_message) - 1
        if 0 <= idx < len(pending):
            return {"matched_json": json.dumps(pending[idx])}

    # Section name
    for opt in pending:
        sec_low = opt.get("section", "").lower()
        if user_message == sec_low:
            return {"matched_json": json.dumps(opt)}
        first_word = sec_low.split()[0] if sec_low else ""
        if user_message == first_word or (first_word and user_message.startswith(first_word)):
            return {"matched_json": json.dumps(opt)}
        if len(user_message) >= 4 and user_message in sec_low:
            return {"matched_json": json.dumps(opt)}

    return {"matched_json": ""}


# ==========================================================================
# 09_rag_load_session.py  ->  rag_load_session
# ==========================================================================
def rag_load_session(args):
    # description: load newest session row from Mongo by session_id
    if not args or len(args) < 1:
        return {"history_json": "[]", "current_section_focus": "", "pending_clarification_json": ""}

    session_id = str(args[0])

    try:
        rows = json.loads(rag_store_find(["rag_sessions", json.dumps({"session_id": session_id}), 0])["rows_json"])
        if rows:
            existing = rows[-1]
            return {
                "history_json": existing.get("history_json", "[]"),
                "current_section_focus": existing.get("current_section_focus", ""),
                "pending_clarification_json": existing.get("pending_clarification_json", "")
            }
    except:
        pass

    return {"history_json": "[]", "current_section_focus": "", "pending_clarification_json": ""}


# ==========================================================================
# 10_rag_save_session.py  ->  rag_save_session
# ==========================================================================
def rag_save_session(args):
    # description: append new exchange to session history and save to Mongo
    if not args or len(args) < 3:
        return {"status": "error"}

    session_id = str(args[0])
    user_message = str(args[1])
    bot_message = str(args[2])
    history_json_str = str(args[3]) if len(args) > 3 and args[3] else "[]"
    section_focus = str(args[4]) if len(args) > 4 and args[4] else ""
    pending_json = str(args[5]) if len(args) > 5 and args[5] else ""

    try:
        history = json.loads(history_json_str)
    except:
        history = []

    history.append(user_message)
    history.append(bot_message)
    if len(history) > 20:
        history = history[-20:]

    try:
        return rag_store_insert(["rag_sessions", json.dumps({
            "session_id": session_id,
            "history_json": json.dumps(history),
            "current_section_focus": section_focus,
            "pending_clarification_json": pending_json,
            "created_at": str(time.time())
        })])
    except Exception:
        return {"status": "error"}


# ==========================================================================
# 11_rag_generate_answer.py  ->  rag_generate_answer
# ==========================================================================
def rag_generate_answer(args):
    # description: generate final answer from context using strict prompt (no hallucination)
    if not args or len(args) < 2:
        return {"answer": "ERROR: missing question or context"}

    question = str(args[0])
    context = str(args[1])

    if not context or len(context) < 50:
        return {"answer": "I don't have detailed information on that specific question yet, but I can connect you with our team."}

    VLLM_URL = os.environ.get("VLLM_URL", "http://localhost:8000/v1/chat/completions")
    VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3-VL-4B-Thinking")

    prompt = ("You are a knowledge-base assistant. Answer STRICTLY based on the CONTEXT below. "
              "Follow these rules exactly:\n"
              "1. If the context contains a direct answer, give it concisely.\n"
              "2. If not, reply EXACTLY: 'I don't have detailed information on that specific question yet, but I can connect you with our team.'\n"
              "3. Do NOT invent facts or details not present in the context.\n"
              "4. Do NOT extrapolate or add helpful-sounding but unverified statements.\n\n"
              "CONTEXT:\n" + context +
              "\n\nQUESTION: " + question +
              "\n\nANSWER (strict, no invented content):")

    try:
        r = requests.post(VLLM_URL, json={"model": VLLM_MODEL, "messages": [{"role": "user", "content": prompt}], "stream": False, "temperature": 0.1, "max_tokens": 800, "chat_template_kwargs": {"enable_thinking": False}}, timeout=120)
        return {"answer": r.json()["choices"][0]["message"]["content"].strip()}
    except Exception:
        return {"answer": "I don't have detailed information on that specific question yet, but I can connect you with our team."}


# ==========================================================================
# 12_rag_query_v2.py  ->  rag_query_v2
# ==========================================================================
def rag_query_v2(args):
    # description: main RAG orchestrator - calls helper functions to run the pipeline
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
