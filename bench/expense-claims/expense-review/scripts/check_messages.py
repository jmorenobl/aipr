# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Gate for write_messages: each text at most 120 words and citing every id in failed_rules.

stdin: {"state": {...}, "output": {...}}. Exit 0 passes; otherwise print why, for the agent.
Also used by the grader on every arm's messages: `check(failed_rules, output) -> list[str]`.
"""

import json
import re
import sys

MAX_WORDS = 120
TEXTS = ("employee_message", "approver_note")


def check(failed_rules: list[str], output: dict) -> list[str]:
    problems = []
    for key in TEXTS:
        text = output.get(key)
        if not isinstance(text, str) or not text.strip():
            problems.append(f"{key} is missing or empty")
            continue
        words = len(text.split())
        if words > MAX_WORDS:
            problems.append(f"{key} has {words} words; the limit is {MAX_WORDS}")
        uncited = [rule for rule in failed_rules if not re.search(rf"\b{rule}\b", text)]
        if uncited:
            problems.append(f"{key} does not cite {', '.join(uncited)}")
    return problems


if __name__ == "__main__":
    request = json.load(sys.stdin)
    problems = check(request["state"].get("failed_rules", []), request["output"])
    if problems:
        print("; ".join(problems))
        sys.exit(1)
