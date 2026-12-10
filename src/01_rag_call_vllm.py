def rag_call_vllm(args):
    # description: helper to call the vLLM chat completions endpoint
    import os, requests
    if not args or len(args) < 4:
        return {"result": "[ERROR] rag_call_vllm needs 4 args: prompt, temperature, max_tokens, timeout"}
    prompt = str(args[0])
    temperature = float(args[1]) if args[1] else 0.3
    max_tokens = int(args[2]) if args[2] else 800
    timeout = int(args[3]) if args[3] else 120

    VLLM_URL = os.environ.get("VLLM_URL", "http://localhost:8000/v1/chat/completions")
    VLLM_MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3-VL-4B-Thinking")

    try:
        payload = {
            "model": VLLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": False}
        }
        r = requests.post(VLLM_URL, json=payload, timeout=timeout)
        r.raise_for_status()
        return {"result": r.json()["choices"][0]["message"]["content"].strip()}
    except Exception as e:
        return {"result": "[ERROR] " + str(e)}
