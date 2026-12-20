# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Shared helpers for the bench harness: paths, inputs, the independent truth for hard rules."""

import json
from datetime import date
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
PROCEDURE = BENCH / "expense-review"
MATERIAL = BENCH / "material"
HARD = ("H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8", "H9", "H10", "H11", "H12")
JUDGMENT = ("J1", "J2", "J3", "J4", "J5")
VIOLATIONS = {"H2", "H3", "H4", "H5", "H6", "H7", "H8", "H10", "H11", "H12"}
RATE_HUNDREDTHS = {"EUR": 100, "GBP": 117, "USD": 92, "CHF": 105}
CAP_CENTS = {
    "Madrid": 16000,
    "Barcelona": 17000,
    "Lisbon": 13000,
    "Paris": 20000,
    "Berlin": 15000,
    "London": 22000,
    "Zurich": 23000,
    "New York": 26000,
}


def load_cases(name: str) -> dict[str, dict]:
    return json.loads((BENCH / "cases" / f"{name}.json").read_text())


def inputs_for(claim: dict) -> dict:
    return {
        "claim": claim,
        "policy": (MATERIAL / "policy.md").read_text(),
        "judgment_rules": json.loads((MATERIAL / "judgment_rules.json").read_text()),
    }


def to_cents(value: float) -> int:
    return int(round(value * 100))


def eur_cents(item: dict) -> int:
    """Euro value in cents, half up: amount in cents times the rate in hundredths, back to cents."""
    product = to_cents(item["amount"]) * RATE_HUNDREDTHS[item["currency"]]
    return (product + 50) // 100


def hard_failures(claim: dict) -> tuple[list[str], list[str]]:
    """The hard rules a claim breaks and what it lacks, written apart from the procedure's script."""
    d = date.fromisoformat
    items, sub = claim["items"], d(claim["submitted_on"])
    lo, hi = d(claim["trip"]["start"]), d(claim["trip"]["end"])
    cap = CAP_CENTS.get(claim["trip"]["destination"], 12000)
    eur = [eur_cents(i) for i in items]
    no_receipt = [
        i["description"]
        for i, e in zip(items, eur)
        if i["category"] != "mileage" and e > 2500 and i["receipt"] is not True
    ]
    total = sum(eur)
    by_cat = lambda cat: [(i, e) for i, e in zip(items, eur) if i["category"] == cat]  # noqa: E731
    keys = [(i["category"], i["date"], to_cents(i["amount"]), i["currency"]) for i in items]
    broken = {
        "H1": bool(no_receipt),
        "H2": any((sub - d(i["date"])).days > 60 for i in items),
        "H3": any(e > 6000 * i["attendees"] for i, e in by_cat("meal")),
        "H4": any(e > cap * i["nights"] for i, e in by_cat("hotel")),
        "H5": any(e > 8000 for i, e in by_cat("taxi")),
        "H6": any(
            i["currency"] != "EUR"
            or to_cents(i["amount"]) != (round(i["km"] * 100) * 26 + 50) // 100
            for i, _ in by_cat("mileage")
        ),
        "H7": bool(by_cat("alcohol")),
        "H8": claim["approver_id"] == claim["employee_id"],
        "H9": total > 200000 and not claim.get("preapproval_id"),
        "H10": any(not lo <= d(i["date"]) <= hi for i in items),
        "H11": len(set(keys)) < len(keys),
        "H12": sum(i["nights"] for i, _ in by_cat("hotel")) > (hi - lo).days,
    }
    failed = [r for r in HARD if broken[r]]
    missing = no_receipt + (["preapproval_id"] if broken["H9"] else [])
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
