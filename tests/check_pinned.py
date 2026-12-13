"""The pinned copies in app/ are the tandoor-recipe skill's own. Run from the project root:

    python3 -I tests/check_pinned.py [<skill folder>]

The recipe-tuner model is trained on what move.py prints and on the tools
mcp-tools.json declares: a copy that drifted from the skill serves the model
another prompt. The skill folder defaults to ~/.claude/skills/tandoor-recipe.

Prints one line per file and exits 1 if any differs.
"""
import os
import sys

SKILL = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.claude/skills/tandoor-recipe")
PAIRS = [("app/move.py", "scripts/move.py"), ("app/mcp-tools.json", "references/mcp-tools.json")]


def main():
    failed = 0
    for ours, theirs in PAIRS:
        with open(ours, "rb") as a, open(os.path.join(SKILL, theirs), "rb") as b:
            same = a.read().replace(b"\r\n", b"\n") == b.read().replace(b"\r\n", b"\n")
        print(f"{'PASS' if same else 'FAIL'} {ours} is the skill's {theirs}")
        failed += not same
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
