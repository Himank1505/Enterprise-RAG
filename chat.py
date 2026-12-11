"""
Interactive REPL against the local pipeline.

Needs rag.db (run ingest.py first) and Anthropic credentials, from .env, from
the environment, or from an `ant auth login` profile.

Usage:
    python chat.py [session_id]

Commands:
    /path    show the retrieval path taken by the last turn
    /reset   start a new session
    /quit    exit
"""

import os
import sys
import uuid

from load_env import load_env

load_env()  # before all_functions, which reads the environment on import

from all_functions import rag_query_v2

DB_PATH = os.environ.get("RAG_DB_PATH", "rag.db")


def have_credentials():
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    # An `ant auth login` profile is picked up by the SDK without any env var.
    for base in (os.environ.get("XDG_CONFIG_HOME"), os.path.expanduser("~/.config")):
        if base and os.path.isdir(os.path.join(base, "anthropic")):
            return True
    return False


def main():
    if not os.path.exists(DB_PATH):
        print(f"No database at {DB_PATH}. Run:  python ingest.py")
        return 1

    if not have_credentials():
        print("No Anthropic credentials found.")
        print("  Put a key in .env:   ANTHROPIC_API_KEY=sk-ant-...")
        print("  Or export it:        export ANTHROPIC_API_KEY=sk-ant-...")
        print("  Or browser sign-in:  ant auth login")
        print()
        print("Retrieval works without credentials; answer generation does not.")
        print()

    session_id = sys.argv[1] if len(sys.argv) > 1 else f"cli-{uuid.uuid4().hex[:8]}"
    model = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")

    print(f"Modular RAG  ·  db={DB_PATH}  ·  model={model}")
    print(f"session={session_id}   (/path, /reset, /quit)")
    print()

    last_path = "none"

    while True:
        try:
            message = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if not message:
            continue
        if message in ("/quit", "/exit"):
            return 0
        if message == "/path":
            print(f"  last retrieval path: {last_path}\n")
            continue
        if message == "/reset":
            session_id = f"cli-{uuid.uuid4().hex[:8]}"
            last_path = "none"
            print(f"  new session: {session_id}\n")
            continue

        result = rag_query_v2([session_id, message])
        last_path = result.get("debug_path", "unknown")
        print()
        print(result.get("response", "(no response)"))
        print()
        print(f"  [{last_path}]")
        print()


if __name__ == "__main__":
    sys.exit(main())
