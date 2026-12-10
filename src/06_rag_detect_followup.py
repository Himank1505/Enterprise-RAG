def rag_detect_followup(args):
    # description: detect FOLLOWUP vs FRESH using heuristic first, LLM fallback
    import json, os, requests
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
