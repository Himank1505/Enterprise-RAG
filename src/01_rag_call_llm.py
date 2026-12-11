def rag_call_llm(args):
    # description: single text completion from Claude via the Anthropic Messages API
    import anthropic, os
    if not args or len(args) < 1:
        return {"result": "[ERROR] rag_call_llm needs at least a prompt"}

    prompt = str(args[0])
    effort = str(args[1]).strip().lower() if len(args) > 1 and args[1] else "low"
    max_tokens = int(args[2]) if len(args) > 2 and args[2] else 1024
    system = str(args[3]) if len(args) > 3 and args[3] else ""

    if effort not in ("low", "medium", "high", "xhigh", "max"):
        effort = "low"

    MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

    # No temperature: current Claude models reject temperature/top_p/top_k with a
    # 400. Response depth and token spend are controlled by effort instead.
    request = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "output_config": {"effort": effort},
        "messages": [{"role": "user", "content": prompt}],
        # Server-side refusal fallback: if a safety classifier declines the
        # request, the API re-runs it on a fallback model within the same call
        # rather than returning nothing.
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
    }
    if system:
        request["system"] = system

    try:
        client = anthropic.Anthropic()
        response = client.beta.messages.create(**request)
    except anthropic.AuthenticationError:
        return {"result": "[ERROR] no valid Anthropic credentials; run 'ant auth login' or set ANTHROPIC_API_KEY"}
    except anthropic.NotFoundError:
        return {"result": "[ERROR] unknown model '%s'" % MODEL}
    except anthropic.BadRequestError as e:
        return {"result": "[ERROR] bad request: %s" % e}
    except anthropic.RateLimitError:
        return {"result": "[ERROR] rate limited after retries"}
    except anthropic.APIStatusError as e:
        return {"result": "[ERROR] api status %s: %s" % (e.status_code, e)}
    except anthropic.APIConnectionError:
        return {"result": "[ERROR] could not reach the Anthropic API"}
    except TypeError as e:
        # The SDK raises TypeError, not AuthenticationError, when it cannot
        # resolve any credential at request time.
        if "authentication" in str(e).lower():
            return {"result": "[ERROR] no Anthropic credentials; run 'ant auth login' or set ANTHROPIC_API_KEY"}
        return {"result": "[ERROR] %s" % e}
    except Exception as e:
        # Every caller treats a leading "[" as failure and falls back, so no
        # unexpected error from this layer should escape into the pipeline.
        return {"result": "[ERROR] %s: %s" % (type(e).__name__, e)}

    # Check stop_reason before reading content: on a refusal the content blocks
    # carry no usable answer.
    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None)
        return {"result": "[REFUSED] %s" % (category or "unspecified")}

    text = "".join(b.text for b in response.content if b.type == "text").strip()
    if not text:
        return {"result": "[ERROR] empty response (stop_reason=%s)" % response.stop_reason}

    return {"result": text}
