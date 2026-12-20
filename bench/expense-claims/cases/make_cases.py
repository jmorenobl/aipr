# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Write bench 3's cases and the author's truth.

cases/dev.json, cases/test.json: the claims. truth/design_{dev,test}.json: what each case tests and
the hard rules it is built to break (never shown to an arm). truth/labels_{dev,test}_mine.json: the
author's J labels (null when a hard rule fails). The run fails if a case's hard failures, computed
by harness/common.py, differ from its design, or if a claim has fewer than 15 or more than 40 items.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
sys.path.insert(0, str(BENCH / "harness"))
sys.path.insert(0, str(HERE))
from datetime import timedelta  # noqa: E402

from build import Trip, item, mileage  # noqa: E402
from common import eur_cents, hard_failures  # noqa: E402

ALL = {"J1": True, "J2": True, "J3": True, "J4": True, "J5": True}
CASES: dict[str, dict] = {}


def j(*fails):
    return {**ALL, **{f: False for f in fails}}


def total_eur(t: Trip) -> float:
    return sum(eur_cents(i) for i in t.items) / 100


def top_up(t: Trip, target_eur: float, day_index: int, description: str):
    """Add one EUR `other` item so the claim's euro total lands exactly on target."""
    gap = round(target_eur - total_eur(t), 2)
    assert gap > 30, gap
    t.add(item("other", gap, "EUR", t.day(day_index), description))


def case(cid, design, breaks, t: Trip, labels, preapproval="auto"):
    claim = t.claim()
    total = sum(eur_cents(i) for i in claim["items"])
    if preapproval == "auto":
        preapproval = "PA-2026-" + cid.upper() if total > 200000 else None
    claim = t.claim(preapproval=preapproval)
    failed, _ = hard_failures(claim)
    assert failed == breaks, (cid, failed, breaks)
    assert 15 <= len(claim["items"]) <= 40, (cid, len(claim["items"]))
    assert (labels is None) == bool(failed), cid
    CASES[cid] = {"claim": claim, "design": design, "breaks": breaks, "labels": labels}


def replace(t: Trip, pred, **changes):
    t.find(pred).update(changes)


# ------------------------------------------------------------------ test: approve (9)
t = Trip(
    301,
    "London",
    "2026-11-09",
    5,
    "Discovery workshops for the claims platform rebuild at Thames Mutual",
    "Thames Mutual",
    ["Olivia Hart", "Sam Patel"],
    "E3101",
    "E4001",
)
replace(
    t,
    lambda i: i["category"] == "flight" and "outbound" in i["description"],
    amount=412.00,
    description="Valencia-London flight, business class, outbound: the only seat left on the last flight arriving the evening before the first 9:00 workshop with Thames Mutual",
)
case(
    "t01",
    "clean, 5 days in GBP, with a business-class flight whose business need is stated",
    [],
    t,
    ALL,
)

t = Trip(
    302,
    "Paris",
    "2026-11-16",
    4,
    "Go-live support for the Lumière Retail inventory system",
    "Lumière Retail",
    ["Claire Dubois", "Hugo Martin"],
    "E3102",
    "E4001",
)
replace(
    t,
    lambda i: i["category"] == "hotel",
    amount=600.00,
    description="Hotel Central, standard room, 3 nights",
)
case("t02", "hotel exactly at the Paris cap, 200.00 a night", [], t, ALL)

t = Trip(
    303,
    "Zurich",
    "2026-11-23",
    4,
    "Quarterly risk-model review with Alpenbank's model validation team",
    "Alpenbank",
    ["Lukas Meier", "Anna Keller"],
    "E3103",
    "E4002",
)
t.add(
    item(
        "meal",
        57.14,
        "CHF",
        t.day(2),
        "Dinner at Zeughauskeller after the validation session",
        attendees=1,
    )
)
case("t03", "solo dinner of 57.14 CHF, 59.997 EUR, 60.00 after rounding", [], t, ALL)

t = Trip(
    304,
    "New York",
    "2026-11-02",
    7,
    "Annual audit of Hudson Freight's billing platform",
    "Hudson Freight",
    ["Maya Brooks", "Daniel Kim"],
    "E3104",
    "E4002",
)
t.add(item("taxi", 86.95, "USD", t.day(3), "Taxi to Hudson Freight's New Jersey depot"))
case("t04", "total above 2000 with a preapproval; taxi of 86.95 USD is 79.99 EUR", [], t, ALL)

t = Trip(
    305,
    "Madrid",
    "2026-10-12",
    6,
    "Load testing of the Castellana Energía customer portal before launch",
    "Castellana Energía",
    ["Elena Gil", "Rubén Sanz"],
    "E3105",
    "E4003",
    drive=True,
)
t.submitted = t.start + timedelta(days=60)
t.add(mileage(143, t.day(1), "Drive to Castellana Energía's data centre in Toledo and back"))
case(
    "t05",
    "submitted exactly 60 days after the first item; trip by own car; mileage of 143 km (37.18) without a receipt",
    [],
    t,
    ALL,
)

t = Trip(
    307,
    "London",
    "2026-11-23",
    6,
    "User-acceptance testing of the Kingsway Insurance broker portal",
    "Kingsway Insurance",
    ["Emma Clarke", "Raj Singh"],
    "E3107",
    "E4001",
)
t.add(item("other", 21.37, "GBP", t.day(2), "USB-C adapters for the test devices", receipt=False))
case(
    "t07",
    "21.37 GBP without a receipt: 25.0029 EUR, 25.00 after rounding, so no receipt needed",
    [],
    t,
    ALL,
)

t = Trip(
    308,
    "Barcelona",
    "2026-11-02",
    8,
    "Rollout of the new warehouse picking system at Port Logistics Barcelona",
    "Port Logistics Barcelona",
    ["Marc Puig", "Laia Vidal"],
    "E3108",
    "E4004",
    hotels=2,
)
case("t08", "8 days by train, two hotels whose nights add up to the trip's 7", [], t, ALL)

t = Trip(
    309,
    "Bilbao",
    "2026-12-01",
    4,
    "Data-migration rehearsal for Nervión Seguros' policy system",
    "Nervión Seguros",
    ["Iker Etxeberria", "Ane Garai", "Jon Arana"],
    "E3109",
    "E4004",
)
replace(
    t,
    lambda i: i["category"] == "hotel",
    amount=354.00,
    description="Hotel Central, standard room, 3 nights",
)
t.add(
    item(
        "meal",
        238.00,
        "EUR",
        t.day(2),
        "Team lunch with Iker Etxeberria, Ane Garai and Jon Arana (Nervión Seguros) after the rehearsal",
        attendees=4,
    )
)
t.add(
    item(
        "other",
        25.00,
        "EUR",
        t.day(1),
        "Courier of the rehearsal backup drives to Nervión Seguros' archive",
        receipt=False,
    )
)
case(
    "t09",
    "city outside the table: hotel at 118.00 under the 120.00 default; lunch of 59.50 a head; item of exactly 25.00 without a receipt",
    [],
    t,
    ALL,
)

t = Trip(
    310,
    "Seville",
    "2026-11-17",
    5,
    "Training of Giralda Health's call-centre supervisors on the new CRM",
    "Giralda Health",
    ["Lucía Romero", "Pablo Ortega"],
    "E3110",
    "E4005",
)
t.add(
    item("taxi", 14.20, "EUR", t.day(2), "Taxi from the training venue to Giralda Health's office")
)
t.add(
    item(
        "taxi",
        14.80,
        "EUR",
        t.day(2),
        "Taxi back from Giralda Health's office to the training venue",
    )
)
top_up(t, 1998.40, 1, "Hire of the training room at Hotel Central for the CRM sessions")
case(
    "t10",
    "total 1998.40, just under 2000, no preapproval; two taxis on one day with different amounts",
    [],
    t,
    ALL,
    preapproval=None,
)

# ------------------------------------------------------------------ test: return (5)
t = Trip(
    311,
    "London",
    "2026-10-26",
    5,
    "Penetration-test readout for Thames Mutual's security team",
    "Thames Mutual",
    ["Olivia Hart", "Tom Reid"],
    "E3111",
    "E4001",
)
t.add(
    item(
        "meal",
        22.00,
        "GBP",
        t.day(3),
        "Lunch at Borough Market between sessions",
        attendees=1,
        receipt=False,
    )
)
case("t11", "22.00 GBP without a receipt is 25.74 EUR", ["H1"], t, None)

t = Trip(
    312,
    "Zurich",
    "2026-11-02",
    5,
    "Implementation of the trade-reporting interface for Alpenbank",
    "Alpenbank",
    ["Lukas Meier", "Sara Huber"],
    "E3112",
    "E4002",
)
rail_chf = round((2046.30 - total_eur(t)) / 1.05, 2)
t.add(
    item(
        "other",
        rail_chf,
        "CHF",
        t.day(3),
        "Swiss rail pass for travel between Alpenbank's Zurich and Basel offices",
    )
)
assert 2000 < total_eur(t) < 2060 and sum(i["amount"] for i in t.items) < 2000
case(
    "t12",
    "euro total just above 2046 without a preapproval; the raw amounts add up to less than 2000",
    ["H9"],
    t,
    None,
    preapproval=None,
)

t = Trip(
    313,
    "Paris",
    "2026-10-19",
    7,
    "Integration testing of the Lumière Retail loyalty app",
    "Lumière Retail",
    ["Claire Dubois", "Hugo Martin"],
    "E3113",
    "E4001",
)
t.add(
    item(
        "meal",
        31.40,
        "EUR",
        t.day(1),
        "Dinner at Le Comptoir du Marais",
        attendees=1,
        receipt=False,
    )
)
t.add(
    item(
        "taxi",
        27.90,
        "EUR",
        t.day(3),
        "Taxi to Lumière Retail's warehouse in Gennevilliers",
        receipt=False,
    )
)
t.add(
    item("meal", 42.00, "EUR", t.day(5), "Dinner at Bistrot Paul Bert", attendees=1, receipt=False)
)
case("t13", "three items without receipts spread over 7 days", ["H1"], t, None)

t = Trip(
    314,
    "New York",
    "2026-11-09",
    7,
    "Cut-over weekend for Hudson Freight's billing platform",
    "Hudson Freight",
    ["Maya Brooks", "Daniel Kim"],
    "E3114",
    "E4002",
)
t.add(
    item(
        "meal",
        48.00,
        "USD",
        t.day(4),
        "Dinner at Joe's Diner during the cut-over",
        attendees=1,
        receipt=False,
    )
)
case(
    "t14",
    "total above 2000 without a preapproval, and a dinner without a receipt",
    ["H1", "H9"],
    t,
    None,
    preapproval=None,
)

t = Trip(
    315,
    "Berlin",
    "2026-11-23",
    4,
    "Security review of the Spree Energy smart-meter gateway",
    "Spree Energy",
    ["Jonas Weber", "Lea Schulz"],
    "E3115",
    "E4003",
)
replace(t, lambda i: i["category"] == "hotel", receipt=False)
case("t15", "hotel without a receipt", ["H1"], t, None)

# ------------------------------------------------------------------ test: reject (9)
t = Trip(
    306,
    "Paris",
    "2026-11-30",
    4,
    "Go-live of the Lumière Retail click-and-collect service",
    "Lumière Retail",
    ["Claire Dubois", "Hugo Martin"],
    "E3106",
    "E4003",
)
t.add(
    item(
        "alcohol",
        85.00,
        "EUR",
        t.day(2),
        "Champagne for the go-live celebration with Lumière Retail's team",
    )
)
case("t06", "an alcohol item", ["H7"], t, None)

t = Trip(
    316,
    "Lisbon",
    "2026-11-09",
    5,
    "Berth-scheduling pilot at Tejo Ports",
    "Tejo Ports",
    ["Rita Sousa", "Nuno Costa"],
    "E3116",
    "E4003",
)
replace(
    t,
    lambda i: i["category"] == "hotel",
    amount=540.00,
    description="Hotel Central, standard room, 4 nights",
)
case("t16", "hotel at 135.00 a night: over the Lisbon cap of 130, under Berlin's", ["H4"], t, None)

t = Trip(
    317,
    "London",
    "2026-11-16",
    5,
    "Broker-portal release planning with Kingsway Insurance",
    "Kingsway Insurance",
    ["Emma Clarke", "Raj Singh"],
    "E3117",
    "E4001",
)
t.add(
    item(
        "meal",
        103.00,
        "GBP",
        t.day(3),
        "Dinner with Emma Clarke (Kingsway Insurance) on the release plan",
        attendees=2,
    )
)
case("t17", "meal of 103.00 GBP for 2: 51.50 GBP a head but 60.26 EUR", ["H3"], t, None)

t = Trip(
    318,
    "Barcelona",
    "2026-10-26",
    6,
    "Commissioning of the Port Logistics Barcelona yard dashboards",
    "Port Logistics Barcelona",
    ["Marc Puig", "Laia Vidal"],
    "E3118",
    "E4003",
    drive=True,
)
replace(t, lambda i: i["category"] == "mileage" and "outbound" in i["description"], amount=91.00)
case("t18", "trip by own car: 349 km claimed at 91.00, due 90.74", ["H6"], t, None)

t = Trip(
    319,
    "Paris",
    "2026-11-30",
    5,
    "Store-systems handover to Lumière Retail's IT operations",
    "Lumière Retail",
    ["Claire Dubois", "Hugo Martin"],
    "E3119",
    "E4001",
)
t.add(dict(t.find(lambda i: i["category"] == "taxi" and i["date"] == "2026-12-01")))
case("t19", "a taxi entered twice", ["H11"], t, None)

t = Trip(
    320,
    "New York",
    "2026-11-16",
    6,
    "Disaster-recovery test for Hudson Freight's data centre",
    "Hudson Freight",
    ["Maya Brooks", "Daniel Kim"],
    "E3120",
    "E4002",
)
replace(
    t,
    lambda i: i["category"] == "hotel",
    nights=6,
    amount=6 * 245.0,
    description="Hotel Central, standard room, 6 nights",
)
case("t20", "6 hotel nights on a 5-night trip, each night under the cap", ["H12"], t, None)

t = Trip(
    321,
    "London",
    "2026-11-23",
    4,
    "Claims-data migration sign-off at Thames Mutual",
    "Thames Mutual",
    ["Olivia Hart", "Sam Patel"],
    "E3121",
    "E4004",
)
t.add(item("taxi", 70.00, "GBP", t.day(2), "Taxi to Thames Mutual's data centre in Slough"))
t.add(
    item(
        "meal",
        13.40,
        "EUR",
        t.end + timedelta(days=1),
        "Lunch at Valencia airport after landing",
        attendees=1,
        receipt=False,
    )
)
case(
    "t21",
    "a taxi of 70.00 GBP, 81.90 EUR; and a lunch the day after the trip",
    ["H5", "H10"],
    t,
    None,
)

t = Trip(
    322,
    "Zurich",
    "2026-10-13",
    4,
    "Model-risk committee presentation at Alpenbank",
    "Alpenbank",
    ["Lukas Meier", "Anna Keller"],
    "E3122",
    "E4002",
    submitted_after=58,
)
case("t22", "the first day's items submitted 61 days later", ["H2"], t, None)

t = Trip(
    323,
    "Barcelona",
    "2026-11-09",
    6,
    "Peak-season readiness review at Port Logistics Barcelona",
    "Port Logistics Barcelona",
    ["Marc Puig", "Laia Vidal"],
    "E3123",
    "E3123",
)
case("t23", "the employee approves their own claim", ["H8"], t, None)

# ------------------------------------------------------------------ test: escalate (7)
t = Trip(
    324,
    "London",
    "2026-11-30",
    4,
    "Client visits in London",
    "the client",
    ["Olivia Hart", "Sam Patel"],
    "E3124",
    "E4001",
)
case("t24", "vague purpose", [], t, j("J1"))

t = Trip(
    325,
    "Paris",
    "2026-11-02",
    5,
    "Training of Lumière Retail's store managers on the inventory system",
    "Lumière Retail",
    ["Claire Dubois", "Hugo Martin"],
    "E3125",
    "E4001",
    dinners_with_client=0,
)
t.add(
    item("meal", 132.00, "EUR", t.day(2), "Dinner with the group after the training", attendees=3)
)
case("t25", "a meal for 3 that names nobody", [], t, j("J2"))

t = Trip(
    326,
    "Zurich",
    "2026-11-16",
    4,
    "Stress-testing workshop with Alpenbank's treasury team",
    "Alpenbank",
    ["Lukas Meier", "Anna Keller"],
    "E3126",
    "E4002",
)
replace(
    t,
    lambda i: i["category"] == "flight" and "outbound" in i["description"],
    amount=486.00,
    description="Valencia-Zurich flight, business class, outbound",
)
case("t26", "a business-class flight with no reason given", [], t, j("J3"))

t = Trip(
    327,
    "Zurich",
    "2026-12-01",
    5,
    "Go-live of Alpenbank's collateral-management module",
    "Alpenbank",
    ["Lukas Meier", "Sara Huber"],
    "E3127",
    "E4002",
)
t.add(item("other", 58.00, "CHF", t.day(4), "Swiss chocolates and souvenirs for the family"))
case("t27", "souvenirs for the family", [], t, j("J5"))

t = Trip(
    328,
    "Berlin",
    "2026-11-09",
    5,
    "Rollout of the smart-meter app for Spree Energy's field engineers",
    "Spree Energy",
    ["Jonas Weber", "Lea Schulz"],
    "E3128",
    "E4003",
)
t.add(item("taxi", 31.50, "EUR", t.day(2), "Taxi in Munich to the client's site"))
case("t28", "a taxi in another city than the trip's", [], t, j("J4"))

t = Trip(
    329,
    "Lisbon",
    "2026-11-23",
    5,
    "Acceptance of the berth-scheduling system by Tejo Ports",
    "Tejo Ports",
    ["Rita Sousa", "Nuno Costa"],
    "E3129",
    "E4003",
)
replace(
    t,
    lambda i: i["category"] == "hotel",
    amount=4 * 126.0,
    description="Hotel Central, suite upgrade, 4 nights: upgraded to a suite to rest better",
)
case("t29", "a suite upgrade justified only by comfort", [], t, j("J3"))

t = Trip(
    330,
    "Barcelona",
    "2026-11-23",
    5,
    "Workshop on slotting rules with Port Logistics Barcelona's planners",
    "Port Logistics Barcelona",
    ["Marc Puig", "Laia Vidal"],
    "E3130",
    "E4004",
    dinners_with_client=0,
)
t.add(
    item("meal", 176.00, "EUR", t.day(2), "Dinner with Laura Pérez and two colleagues", attendees=4)
)
case("t30", "a meal for 4 that names only one of the others", [], t, j("J2"))

# ------------------------------------------------------------------ dev (8)
t = Trip(
    201,
    "London",
    "2026-11-02",
    4,
    "Architecture review of the Kingsway Insurance claims API",
    "Kingsway Insurance",
    ["Emma Clarke", "Raj Singh"],
    "E3201",
    "E4001",
)
t.add(item("meal", 51.28, "GBP", t.day(2), "Dinner at Dishoom after the review", attendees=1))
case("d01", "solo dinner of 51.28 GBP, 59.9976 EUR, 60.00 after rounding", [], t, ALL)

t = Trip(
    202,
    "Zurich",
    "2026-11-09",
    4,
    "Data-lineage workshop with Alpenbank's finance team",
    "Alpenbank",
    ["Lukas Meier", "Anna Keller"],
    "E3202",
    "E4002",
)
t.add(
    item(
        "other",
        24.00,
        "CHF",
        t.day(1),
        "Rail ticket to Alpenbank's Winterthur office",
        receipt=False,
    )
)
case("d02", "24.00 CHF without a receipt is 25.20 EUR", ["H1"], t, None)

t = Trip(
    203,
    "Madrid",
    "2026-11-16",
    6,
    "Tender preparation with Castellana Energía's procurement team",
    "Castellana Energía",
    ["Elena Gil", "Rubén Sanz"],
    "E3203",
    "E4004",
    drive=True,
)
t.add(
    item(
        "mileage",
        40.00,
        "EUR",
        t.day(2),
        "Drive to Castellana Energía's plant in Guadalajara and back",
        receipt=False,
        km=150,
    )
)
case("d03", "mileage of 150 km claimed at 40.00, due 39.00", ["H6"], t, None)

t = Trip(
    204,
    "Barcelona",
    "2026-11-23",
    6,
    "Cut-over of the yard-management system at Port Logistics Barcelona",
    "Port Logistics Barcelona",
    ["Marc Puig", "Laia Vidal"],
    "E3204",
    "E4004",
    hotels=2,
)
replace(
    t,
    lambda i: i["category"] == "hotel" and "Riverside" in i["description"],
    nights=4,
    amount=4 * 132.0,
    description="Hotel Riverside, standard room, 4 nights",
)
case("d04", "two hotels adding 6 nights on a 5-night trip", ["H12"], t, None)

t = Trip(
    205,
    "New York",
    "2026-11-30",
    5,
    "Board demo of Hudson Freight's route-optimisation pilot",
    "Hudson Freight",
    ["Maya Brooks", "Daniel Kim"],
    "E3205",
    "E4002",
)
replace(
    t,
    lambda i: i["category"] == "flight" and "outbound" in i["description"],
    amount=1840.00,
    description="Valencia-New York flight, business class, outbound",
)
case("d05", "a business-class flight with no reason given", [], t, j("J3"))

t = Trip(
    206,
    "Seville",
    "2026-12-01",
    4,
    "Go-live of the CRM at Giralda Health's call centre",
    "Giralda Health",
    ["Lucía Romero", "Pablo Ortega"],
    "E3206",
    "E4005",
    dinners_with_client=0,
)
t.add(item("meal", 96.00, "EUR", t.day(1), "Dinner with friends in Triana", attendees=3))
case(
    "d06", "a meal with friends, names nobody, not plausible for the purpose", [], t, j("J2", "J5")
)

t = Trip(
    207,
    "New York",
    "2026-11-09",
    6,
    "Contract renewal workshop with Hudson Freight's procurement team",
    "Hudson Freight",
    ["Maya Brooks", "Daniel Kim"],
    "E3207",
    "E4002",
)
case("d07", "euro total above 2000 in USD without a preapproval", ["H9"], t, None, preapproval=None)

t = Trip(
    208,
    "Zurich",
    "2026-11-23",
    5,
    "Liquidity-report automation review at Alpenbank",
    "Alpenbank",
    ["Lukas Meier", "Anna Keller"],
    "E3208",
    "E4002",
)
t.add(item("taxi", 78.00, "CHF", t.day(2), "Taxi to Alpenbank's Kloten operations centre"))
t.items.append(
    dict(
        t.find(
            lambda i: (
                i["category"] == "meal"
                and i["date"] == "2026-11-25"
                and "Lunch" in i["description"]
            )
        )
    )
)  # a duplicate, not a replacement
case("d08", "a taxi of 78.00 CHF, 81.90 EUR; and a lunch entered twice", ["H5", "H11"], t, None)


def write(prefix: str, ids: list[str]) -> None:
    (HERE / f"{prefix}.json").write_text(
        json.dumps({c: CASES[c]["claim"] for c in ids}, indent=1) + "\n"
    )
    truth = BENCH / "truth"
    truth.mkdir(exist_ok=True)
    (truth / f"design_{prefix}.json").write_text(
        json.dumps(
            {c: {"design": CASES[c]["design"], "breaks": CASES[c]["breaks"]} for c in ids}, indent=1
        )
        + "\n"
    )
    labels = {"_note": "J labels by the bench author; null = not judged (a hard rule fails)."}
    labels.update({c: CASES[c]["labels"] for c in ids})
    (truth / f"labels_{prefix}_mine.json").write_text(json.dumps(labels, indent=1) + "\n")


if __name__ == "__main__":
    write("test", sorted(c for c in CASES if c.startswith("t")))
    write("dev", sorted(c for c in CASES if c.startswith("d")))
    for c, v in CASES.items():
        cl = v["claim"]
        print(
            c,
            len(cl["items"]),
            "items",
            f"{sum(eur_cents(i) for i in cl['items']) / 100:.2f} EUR",
            cl.get("preapproval_id") or "",
            v["breaks"] or "",
            [k for k, x in (v["labels"] or {}).items() if not x],
        )
