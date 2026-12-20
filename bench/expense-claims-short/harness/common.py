# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Shared helpers for the bench harness: paths, inputs, the independent truth for hard rules."""

import json
from datetime import date
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
PROCEDURE = BENCH / "expense-review"
MATERIAL = BENCH / "material"
HARD = ("H1", "H2", "H3", "H4", "H5", "H6", "H7")
JUDGMENT = ("J1", "J2", "J3", "J4", "J5")
VIOLATIONS = {"H2", "H3", "H4", "H5", "H7"}


def load_cases(name: str) -> dict[str, dict]:
    return json.loads((BENCH / "cases" / f"{name}.json").read_text())


def inputs_for(claim: dict) -> dict:
    return {
        "claim": claim,
        "policy": (MATERIAL / "policy.md").read_text(),
        "judgment_rules": json.loads((MATERIAL / "judgment_rules.json").read_text()),
    }


def hard_failures(claim: dict) -> tuple[list[str], list[str]]:
    """The hard rules a claim breaks and what it lacks, written apart from the procedure's script."""
    d = date.fromisoformat
    items, sub = claim["items"], d(claim["submitted_on"])
    lo, hi = d(claim["trip"]["start"]), d(claim["trip"]["end"])
    no_receipt = [i["description"] for i in items if i["amount"] > 25 and i["receipt"] is not True]
    total = sum(i["amount"] for i in items)

    def over(i: dict) -> bool:
        cat = i["category"]
        return (
            (cat == "meal" and i["amount"] > 60 * i["attendees"])
            or (cat == "hotel" and i["amount"] > 150 * i["nights"])
            or (cat == "taxi" and i["amount"] > 80)
        )

    broken = {
        "H1": bool(no_receipt),
        "H2": any((sub - d(i["date"])).days > 60 for i in items),
        "H3": any(over(i) for i in items),
        "H4": any(i["category"] == "alcohol" for i in items),
        "H5": claim["approver_id"] == claim["employee_id"],
        "H6": total > 2000 and not claim.get("preapproval_id"),
        "H7": any(not lo <= d(i["date"]) <= hi for i in items),
    }
    failed = [r for r in HARD if broken[r]]
    missing = no_receipt + (["preapproval_id"] if broken["H6"] else [])
    return failed, missing


def expected(claim: dict, labels: dict[str, bool] | None) -> dict:
    """The right outcome, failed_rules and missing, from the hard rules and the J labels."""
    failed, missing = hard_failures(claim)
    if VIOLATIONS & set(failed):
        return {"outcome": "reject", "failed_rules": failed, "missing": missing}
    if failed:
        return {"outcome": "return", "failed_rules": failed, "missing": missing}
    assert labels is not None, "a claim that passes every hard rule needs J labels"
    failed_j = [r for r in JUDGMENT if not labels[r]]
    return {
        "outcome": "escalate" if failed_j else "approve",
        "failed_rules": failed_j,
        "missing": [],
    }
