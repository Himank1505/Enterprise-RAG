def rag_load_session(args):
    # description: load newest session row from Mongo by session_id
    import json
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
