def rag_store_find(args):
    # description: fetch rows from a collection in the backing document store
    import json, os, requests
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
    import json, os, requests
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
