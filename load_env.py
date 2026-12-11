"""
Minimal .env loader.

Python does not read .env files on its own, and pulling in python-dotenv for
this would be the project's only dependency beyond the Anthropic SDK. This
reads the handful of lines the project needs.

A real environment variable always wins over the file, which is what lets you
override a single value for one command without editing .env.

Call load_env() at the top of an entry point. The pipeline functions in src/
read os.environ directly and never call this, so they stay self-contained for
deployment on a function-runner platform.
"""

import os


def load_env(path=".env"):
    """Set variables from `path` that are not already in the environment.

    Returns the list of names it set. Missing file is not an error.
    """
    if not os.path.exists(path):
        return []

    applied = []
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            if "=" not in line:
                continue

            name, value = line.split("=", 1)
            name = name.strip()
            value = value.strip()

            if not name:
                continue
            # Strip one matching pair of surrounding quotes.
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]

            if name in os.environ:
                continue
            os.environ[name] = value
            applied.append(name)

    return applied


if __name__ == "__main__":
    names = load_env()
    if names:
        print("loaded from .env: " + ", ".join(names))
    else:
        print("nothing loaded (no .env, or every value already set in the environment)")
