def rag_match_clarification(args):
    # description: match user reply against pending clarification options (number, section name, keyword)
    import json
    if not args or len(args) < 2:
        return {"matched_json": ""}

    user_message = str(args[0]).strip().lower()
    pending_json_str = str(args[1])
    try:
        pending = json.loads(pending_json_str)
    except:
        return {"matched_json": ""}

    if not pending:
        return {"matched_json": ""}

    # Numeric
    if user_message.isdigit():
        idx = int(user_message) - 1
        if 0 <= idx < len(pending):
            return {"matched_json": json.dumps(pending[idx])}

    # Section name
    for opt in pending:
        sec_low = opt.get("section", "").lower()
        if user_message == sec_low:
            return {"matched_json": json.dumps(opt)}
        first_word = sec_low.split()[0] if sec_low else ""
        if user_message == first_word or (first_word and user_message.startswith(first_word)):
            return {"matched_json": json.dumps(opt)}
        if len(user_message) >= 4 and user_message in sec_low:
            return {"matched_json": json.dumps(opt)}

    return {"matched_json": ""}
