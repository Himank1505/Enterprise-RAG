def rag_bm25_score(args):
    # description: score a single document against a query using BM25 formula
    import json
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
