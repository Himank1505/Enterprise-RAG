def rag_generate_answer(args):
    # description: generate final answer from context using strict prompt (no hallucination)
    import os, requests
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
