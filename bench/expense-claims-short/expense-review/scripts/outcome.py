# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Write the outcome of an expense review and the rules that failed.

Usage: python scripts/outcome.py approve|escalate|return|reject
stdin: {"state": {...}, ...}. For escalate, the state holds `verdicts` (the decision model's answers,
one per judgment rule, in order) and `judgment_rules` ("J1: ..."); a rule fails when the model was
not more than 0.75 sure it holds, the bar the procedure's Aggregate uses.
"""

import json
import sys

BAR = 0.75


def probability_holds(verdict: dict) -> float:
    holds = verdict["holds"]
    return float(holds["noul"]) if "noul" in holds else (1.0 if holds["value"] else 0.0)


def failed_judgment(state: dict) -> list[str]:
    rules = state["judgment_rules"]
    verdicts = state["verdicts"]
    return [
        rule.split(":", 1)[0]
        for rule, verdict in zip(rules, verdicts)
        if not probability_holds(verdict) > BAR
    ]


def main(outcome: str, state: dict) -> dict:
    if outcome == "approve":
        failed: list[str] = []
    elif outcome == "escalate":
        failed = failed_judgment(state)
    else:
        failed = list(state["failed_hard"])
    return {"outcome": outcome, "failed_rules": failed}


if __name__ == "__main__":
    request = json.load(sys.stdin)
    print(json.dumps(main(sys.argv[1], request["state"])))
