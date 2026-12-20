# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Check the hard rules H1-H12 of the expense policy against one claim.

stdin: {"state": {"claim": {...}}, ...}. stdout: one JSON object with the keys the step produces.
Amounts are judged in euros, converted with the policy's table and rounded half up to the cent.
"""

import json
import sys
from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

RATES = {
    "EUR": Decimal("1.00"),
    "GBP": Decimal("1.17"),
    "USD": Decimal("0.92"),
    "CHF": Decimal("1.05"),
}
HOTEL_CAPS = {
    "Madrid": Decimal("160.00"),
    "Barcelona": Decimal("170.00"),
    "Lisbon": Decimal("130.00"),
    "Paris": Decimal("200.00"),
    "Berlin": Decimal("150.00"),
    "London": Decimal("220.00"),
    "Zurich": Decimal("230.00"),
    "New York": Decimal("260.00"),
}
DEFAULT_HOTEL_CAP = Decimal("120.00")
RECEIPT_LIMIT = Decimal("25.00")
DEADLINE_DAYS = 60
MEAL_CAP_PER_ATTENDEE = Decimal("60.00")
TAXI_CAP = Decimal("80.00")
MILEAGE_RATE = Decimal("0.26")
PREAPPROVAL_TOTAL = Decimal("2000.00")
CENT = Decimal("0.01")
VIOLATIONS = ("H2", "H3", "H4", "H5", "H6", "H7", "H8", "H10", "H11", "H12")
INCOMPLETE = ("H1", "H9")


def day(text: str) -> date:
    return date.fromisoformat(text)


def cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def money(value: float) -> Decimal:
    return Decimal(str(value))


def euros(item: dict) -> Decimal:
    return cents(money(item["amount"]) * RATES[item["currency"]])


def mileage_due(item: dict) -> Decimal:
    return cents(money(item["km"]) * MILEAGE_RATE)


def check(claim: dict) -> dict:
    items = claim["items"]
    submitted = day(claim["submitted_on"])
    start, end = day(claim["trip"]["start"]), day(claim["trip"]["end"])
    cap = HOTEL_CAPS.get(claim["trip"]["destination"], DEFAULT_HOTEL_CAP)
    eur = [euros(i) for i in items]
    pairs = list(zip(items, eur))
    total = sum(eur, Decimal("0.00"))

    no_receipt = [
        i["description"]
        for i, e in pairs
        if i["category"] != "mileage" and e > RECEIPT_LIMIT and not i["receipt"]
    ]
    late = [
        {"item": i["description"], "days": (submitted - day(i["date"])).days}
        for i in items
        if (submitted - day(i["date"])).days > DEADLINE_DAYS
    ]
    meals_over = [
        {"item": i["description"], "per_attendee_eur": str(cents(e / i["attendees"]))}
        for i, e in pairs
        if i["category"] == "meal" and e / i["attendees"] > MEAL_CAP_PER_ATTENDEE
    ]
    hotels_over = [
        {"item": i["description"], "per_night_eur": str(cents(e / i["nights"]))}
        for i, e in pairs
        if i["category"] == "hotel" and e / i["nights"] > cap
    ]
    taxis_over = [
        {"item": i["description"], "eur": str(e)}
        for i, e in pairs
        if i["category"] == "taxi" and e > TAXI_CAP
    ]
    mileage_wrong = [
        {
            "item": i["description"],
            "claimed": f"{money(i['amount'])} {i['currency']}",
            "due": f"{mileage_due(i)} EUR",
        }
        for i in items
        if i["category"] == "mileage"
        and (i["currency"] != "EUR" or money(i["amount"]) != mileage_due(i))
    ]
    alcohol = [i["description"] for i in items if i["category"] == "alcohol"]
    same_approver = claim["approver_id"] == claim["employee_id"]
    needs_preapproval = total > PREAPPROVAL_TOTAL and not claim.get("preapproval_id")
    off_trip = [i["description"] for i in items if not start <= day(i["date"]) <= end]
    key = lambda i: (i["category"], i["date"], money(i["amount"]), i["currency"])  # noqa: E731
    seen = Counter(key(i) for i in items)
    duplicates = [i["description"] for i in items if seen[key(i)] > 1]
    hotel_nights = sum(i["nights"] for i in items if i["category"] == "hotel")
    trip_nights = (end - start).days
    oldest = max((submitted - day(i["date"])).days for i in items)

    checks = {
        "H1": {
            "pass": not no_receipt,
            "figure": f"{len(no_receipt)} items above 25.00 EUR without a receipt",
            "items": no_receipt,
        },
        "H2": {
            "pass": not late,
            "figure": f"oldest item {oldest} days before submission",
            "items": late,
        },
        "H3": {
            "pass": not meals_over,
            "figure": f"{len(meals_over)} meals over 60.00 EUR per attendee",
            "items": meals_over,
        },
        "H4": {
            "pass": not hotels_over,
            "figure": f"{len(hotels_over)} hotels over {cap} EUR per night",
            "items": hotels_over,
        },
        "H5": {
            "pass": not taxis_over,
            "figure": f"{len(taxis_over)} taxis over 80.00 EUR",
            "items": taxis_over,
        },
        "H6": {
            "pass": not mileage_wrong,
            "figure": f"{len(mileage_wrong)} mileage items not at 0.26 EUR per km",
            "items": mileage_wrong,
        },
        "H7": {"pass": not alcohol, "figure": f"{len(alcohol)} alcohol items", "items": alcohol},
        "H8": {
            "pass": not same_approver,
            "figure": f"employee {claim['employee_id']}, approver {claim['approver_id']}",
            "items": [],
        },
        "H9": {
            "pass": not needs_preapproval,
            "figure": f"total {total} EUR, preapproval {claim.get('preapproval_id') or 'none'}",
            "items": [],
        },
        "H10": {"pass": not off_trip, "figure": f"trip {start} to {end}", "items": off_trip},
        "H11": {
            "pass": not duplicates,
            "figure": f"{len(duplicates)} items share category, date and amount",
            "items": duplicates,
        },
        "H12": {
            "pass": hotel_nights <= trip_nights,
            "figure": f"{hotel_nights} hotel nights, trip of {trip_nights} nights",
            "items": [],
        },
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
        "claim_summary": summary(claim, eur, total),
    }


def summary(claim: dict, eur: list[Decimal], total: Decimal) -> str:
    trip = claim["trip"]
    lines = [
        f"Purpose: {claim['purpose']}",
        f"Trip: {trip['destination']}, {trip['start']} to {trip['end']}",
        f"Total: {total} EUR",
        "Items:",
    ]
    for i, e in zip(claim["items"], eur):
        extra = ""
        if i["category"] == "meal":
            extra = f", {i['attendees']} attendees"
        elif i["category"] == "hotel":
            extra = f", {i['nights']} nights"
        elif i["category"] == "mileage":
            extra = f", {i['km']} km"
        lines.append(f"- {i['category']} {e} EUR on {i['date']}{extra}: {i['description']}")
    return "\n".join(lines)


if __name__ == "__main__":
    request = json.load(sys.stdin)
    print(json.dumps(check(request["state"]["claim"])))
