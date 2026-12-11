def rag_store_find(args):
    # description: fetch rows from a collection in the local SQLite store
    import json, os, sqlite3
    if not args or len(args) < 1:
        return {"rows_json": "[]"}

    collection = str(args[0])
    raw_filters = args[1] if len(args) > 1 and args[1] else "{}"
    limit = int(args[2]) if len(args) > 2 and args[2] else 0

    if not collection.replace("_", "").isalnum():
        return {"rows_json": "[]"}

    try:
        filters = json.loads(raw_filters) if isinstance(raw_filters, str) else dict(raw_filters)
    except Exception:
        filters = {}

    DB_PATH = os.environ.get("RAG_DB_PATH", "rag.db")
    if not os.path.exists(DB_PATH):
        return {"rows_json": "[]"}

    # Column names come from the pipeline's own filter keys, never from user
    # input, but they are still validated before interpolation; values always
    # go through placeholders.
    where, params = [], []
    for key, value in filters.items():
        if not str(key).replace("_", "").isalnum():
            return {"rows_json": "[]"}
        where.append('"%s" = ?' % key)
        params.append(value)

    sql = 'SELECT * FROM "%s"' % collection
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY rowid"
    if limit:
        sql += " LIMIT ?"
        params.append(limit)

    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
        finally:
            conn.close()
    except Exception:
        return {"rows_json": "[]"}

    return {"rows_json": json.dumps(rows)}


def rag_store_insert(args):
    # description: insert one document into a collection in the local SQLite store
    import json, os, sqlite3
    if not args or len(args) < 2:
        return {"status": "error"}

    collection = str(args[0])
    raw_document = args[1]

    if not collection.replace("_", "").isalnum():
        return {"status": "error"}

    try:
        document = json.loads(raw_document) if isinstance(raw_document, str) else dict(raw_document)
    except Exception:
        return {"status": "error"}
    if not document:
        return {"status": "error"}

    for key in document:
        if not str(key).replace("_", "").isalnum():
            return {"status": "error"}

    DB_PATH = os.environ.get("RAG_DB_PATH", "rag.db")

    columns = list(document.keys())
    sql = 'INSERT INTO "%s" (%s) VALUES (%s)' % (
        collection,
        ", ".join('"%s"' % c for c in columns),
        ", ".join("?" for _ in columns),
    )

    try:
        conn = sqlite3.connect(DB_PATH)
        try:
            conn.execute(sql, [document[c] for c in columns])
            conn.commit()
        finally:
            conn.close()
    except Exception:
        return {"status": "error"}

    return {"status": "success"}
