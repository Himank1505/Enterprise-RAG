def rag_bm25_retrieve(args):
    # description: load BM25 index from Mongo, score all docs against query, return top matches
    import json, re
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
            scores.append({
                "key": key,
                "score": score,
                "section": doc.get("section") or "Unknown",
                "question": doc.get("question") or key,
            })

    scores.sort(key=lambda x: x["score"], reverse=True)

    # Group by section. Section and question come from the indexed row rather
    # than from parsing a composite key, so the key stays a stable identifier.
    matches = {}
    for item in scores[:10]:
        section = item["section"]
        if section not in matches:
            matches[section] = []
        matches[section].append({
            "key": item["key"],
            "question": item["question"],
            "score": item["score"],
        })

    top_score = scores[0]["score"] if scores else 0
    return {"matches_json": json.dumps(matches), "top_score": float(top_score)}
