# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Check the hard rules H1-H7 of the expense policy against one claim.

stdin: {"state": {"claim": {...}}, ...}. stdout: one JSON object with the keys the step produces.
"""

import json
import sys
from datetime import date

RECEIPT_LIMIT = 25.00
DEADLINE_DAYS = 60
MEAL_CAP_PER_ATTENDEE = 60.00
HOTEL_CAP_PER_NIGHT = 150.00
TAXI_CAP = 80.00
PREAPPROVAL_TOTAL = 2000.00
VIOLATIONS = ("H2", "H3", "H4", "H5", "H7")
INCOMPLETE = ("H1", "H6")


def day(text: str) -> date:
    return date.fromisoformat(text)


def check(claim: dict) -> dict:
    items = claim["items"]
    submitted = day(claim["submitted_on"])
    start, end = day(claim["trip"]["start"]), day(claim["trip"]["end"])
    total = round(sum(item["amount"] for item in items), 2)

    no_receipt = [
        i["description"] for i in items if i["amount"] > RECEIPT_LIMIT and not i["receipt"]
    ]
    late = [
        {"item": i["description"], "days": (submitted - day(i["date"])).days}
        for i in items
        if (submitted - day(i["date"])).days > DEADLINE_DAYS
    ]
    over_cap = []
    for i in items:
        if i["category"] == "meal" and i["amount"] / i["attendees"] > MEAL_CAP_PER_ATTENDEE:
            over_cap.append(
                {"item": i["description"], "per_attendee": round(i["amount"] / i["attendees"], 2)}
            )
        elif i["category"] == "hotel" and i["amount"] / i["nights"] > HOTEL_CAP_PER_NIGHT:
            over_cap.append(
                {"item": i["description"], "per_night": round(i["amount"] / i["nights"], 2)}
            )
        elif i["category"] == "taxi" and i["amount"] > TAXI_CAP:
            over_cap.append({"item": i["description"], "amount": i["amount"]})
    alcohol = [i["description"] for i in items if i["category"] == "alcohol"]
    same_approver = claim["approver_id"] == claim["employee_id"]
    needs_preapproval = total > PREAPPROVAL_TOTAL and not claim.get("preapproval_id")
    off_trip = [i["description"] for i in items if not start <= day(i["date"]) <= end]

    checks = {
        "H1": {
            "pass": not no_receipt,
            "figure": f"{len(no_receipt)} items above 25.00 without a receipt",
            "items": no_receipt,
        },
        "H2": {
            "pass": not late,
            "figure": f"oldest item {max((submitted - day(i['date'])).days for i in items)} days",
            "items": late,
        },
        "H3": {
            "pass": not over_cap,
            "figure": f"{len(over_cap)} items over their cap",
            "items": over_cap,
        },
        "H4": {"pass": not alcohol, "figure": f"{len(alcohol)} alcohol items", "items": alcohol},
        "H5": {
            "pass": not same_approver,
            "figure": f"employee {claim['employee_id']}, approver {claim['approver_id']}",
            "items": [],
        },
        "H6": {
            "pass": not needs_preapproval,
            "figure": f"total {total:.2f}, preapproval {claim.get('preapproval_id') or 'none'}",
            "items": [],
        },
        "H7": {"pass": not off_trip, "figure": f"trip {start} to {end}", "items": off_trip},
    }
    failed = [rule for rule, result in checks.items() if not result["pass"]]
    if any(rule in failed for rule in VIOLATIONS):
        status = "violation"
    elif any(rule in failed for rule in INCOMPLETE):
        status = "incomplete"
    else:
        status = "ok"
    missing = list(no_receipt) + (["preapproval_id"] if needs_preapproval else [])
    return {
        "hard_checks": checks,
        "status": status,
        "failed_hard": failed,
        "missing": missing,
        "claim_summary": summary(claim, total),
    }


def summary(claim: dict, total: float) -> str:
    trip = claim["trip"]
    lines = [
        f"Purpose: {claim['purpose']}",
        f"Trip: {trip['destination']}, {trip['start']} to {trip['end']}",
        f"Total: {total:.2f} EUR",
        "Items:",
    ]
    for i in claim["items"]:
        extra = ""
        if i["category"] == "meal":
            extra = f", {i['attendees']} attendees"
        elif i["category"] == "hotel":
            extra = f", {i['nights']} nights"
        lines.append(
            f"- {i['category']} {i['amount']:.2f} EUR on {i['date']}{extra}: {i['description']}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    request = json.load(sys.stdin)
    print(json.dumps(check(request["state"]["claim"])))
