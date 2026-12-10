def rag_save_session(args):
    # description: append new exchange to session history and save to Mongo
    import json, time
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
