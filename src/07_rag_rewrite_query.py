def rag_rewrite_query(args):
    # description: rewrite a follow-up question into a standalone query using history
    import json, os, requests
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
