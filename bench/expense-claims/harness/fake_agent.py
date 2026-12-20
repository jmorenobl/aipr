# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Scripted stand-in for the agent, for stage 0 (no money): reads the prompt on stdin and answers
the write_messages step with two short texts citing every failed rule it finds in the prompt."""

import json
import re
import sys

prompt = sys.stdin.read()
found = re.search(r"Rules that failed: (\[.*?\])", prompt)
rules = re.findall(r"[HJ]\d+", found.group(1)) if found else []
cited = ", ".join(rules) or "none"
outcome = re.search(r"Outcome: (\S+)", prompt)
decided = outcome.group(1) if outcome else "unknown"
print(
    json.dumps(
        {
            "employee_message": f"Your claim was reviewed: {decided}. Rules: {cited}.",
            "approver_note": f"Decision {decided}. Rules: {cited}.",
        }
    )
)
