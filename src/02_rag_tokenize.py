def rag_tokenize(args):
    # description: lowercase, split into words, light stemming (strip common suffixes)
    import re
    if not args or len(args) < 1:
        return {"tokens": []}
    text = str(args[0]).lower()
    tokens_raw = re.findall(r'\w+', text)
    tokens = []
    for t in tokens_raw:
        if len(t) > 4:
            for suffix in ('ing', 'ies', 'ed', 'es', 's'):
                if t.endswith(suffix) and len(t) - len(suffix) >= 3:
                    t = t[:-len(suffix)]
                    break
        tokens.append(t)
    return {"tokens": tokens}
