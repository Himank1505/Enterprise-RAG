"""
Generate all_functions.py by concatenating the numbered function files in src/.

The pipeline's deployable unit is one function per file, because function-runner
platforms register each separately. For local use and testing a single importable
module is more convenient, so this script produces one from the same sources
rather than keeping a hand-maintained duplicate.

Function-local imports in src/ are hoisted to module level and de-duplicated.

Usage:
    python build_module.py
"""

import pathlib
import re

HEADER = '''# ============================================================================
# Modular RAG - all pipeline functions in one module
# ============================================================================
# GENERATED FILE - do not edit.
# Generated from src/ by build_module.py; edit the files in src/ instead.
#
# Each function is independently registerable on a function-runner platform.
# Collected here so they resolve each other by name on a plain import.
# ============================================================================
'''


def main():
    src = pathlib.Path("src")
    files = sorted(src.glob("[0-9][0-9]_*.py"))
    if not files:
        raise SystemExit("no numbered function files found in src/")

    imports = set()
    blocks = []

    for f in files:
        body_lines = []
        for ln in f.read_text(encoding="utf-8").split("\n"):
            m = re.fullmatch(r"    import ([\w, ]+)", ln)
            if m:
                imports.update(p.strip() for p in m.group(1).split(","))
                continue
            body_lines.append(ln)

        body = "\n".join(body_lines).strip("\n")
        names = re.findall(r"^def (\w+)", body, flags=re.M)
        banner = (
            "# " + "=" * 74 + "\n"
            f"# {f.name}  ->  {', '.join(names)}\n"
            "# " + "=" * 74
        )
        blocks.append(banner + "\n" + body)

    THIRD_PARTY = {"anthropic", "requests"}
    stdlib = sorted(i for i in imports if i not in THIRD_PARTY)
    third = sorted(i for i in imports if i in THIRD_PARTY)

    parts = [HEADER, ""]
    parts += [f"import {i}" for i in stdlib]
    if third:
        parts.append("")
        parts += [f"import {i}" for i in third]
    parts.append("")
    parts.append("")
    parts.append("\n\n\n".join(blocks))

    out = pathlib.Path("all_functions.py")
    out.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")

    total = sum(len(re.findall(r"^def \w+", b, flags=re.M)) for b in blocks)
    print(f"src/ ({len(files)} files) -> {out}")
    print(f"  {total} functions, imports: {', '.join(stdlib + third)}")


if __name__ == "__main__":
    main()
