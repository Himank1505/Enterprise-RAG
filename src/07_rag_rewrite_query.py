def rag_rewrite_query(args):
    # description: rewrite a follow-up question into a standalone query using history
    import json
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

    history_text = ""
    for i, msg in enumerate(history[-4:]):
        role = "User" if i % 2 == 0 else "Bot"
        history_text += role + ": " + msg + "\n"
    prompt = "Given the conversation history and follow-up question, rewrite the follow-up into a complete standalone question.\n\nHistory:\n" + history_text + "\nFollow-up: " + user_message + "\n\nStandalone question:"

    rewritten = rag_call_llm([prompt, "low", 256])["result"]
    if rewritten and not rewritten.startswith("["):
        return {"query": rewritten}

    return {"query": user_message}
