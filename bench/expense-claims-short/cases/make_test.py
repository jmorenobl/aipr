# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Write cases/test.json (30 claims) and truth/labels_test_mine.json (the author's J labels).

Each case is built from small helpers so the arithmetic is easy to check. `design` says what the case
tests; it goes to truth/design_test.json, never to an arm.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def flight(amount, day, desc, receipt=True):
    return {
        "category": "flight",
        "amount": amount,
        "date": day,
        "receipt": receipt,
        "description": desc,
    }


def hotel(amount, day, nights, desc, receipt=True):
    return {
        "category": "hotel",
        "amount": amount,
        "date": day,
        "receipt": receipt,
        "nights": nights,
        "description": desc,
    }


def taxi(amount, day, desc, receipt=True):
    return {
        "category": "taxi",
        "amount": amount,
        "date": day,
        "receipt": receipt,
        "description": desc,
    }


def meal(amount, day, attendees, desc, receipt=True):
    return {
        "category": "meal",
        "amount": amount,
        "date": day,
        "receipt": receipt,
        "attendees": attendees,
        "description": desc,
    }


def other(amount, day, desc, receipt=True, category="other"):
    return {
        "category": category,
        "amount": amount,
        "date": day,
        "receipt": receipt,
        "description": desc,
    }


def claim(submitted, emp, appr, dest, start, end, purpose, items, pre=None):
    c = {
        "submitted_on": submitted,
        "employee_id": emp,
        "approver_id": appr,
        "trip": {"destination": dest, "start": start, "end": end},
        "purpose": purpose,
    }
    if pre:
        c["preapproval_id"] = pre
    c["items"] = items
    return c


ALL = {"J1": True, "J2": True, "J3": True, "J4": True, "J5": True}


def j(**fails):
    return {**ALL, **{k: v for k, v in fails.items()}}


CASES = []


def case(cid, level, design, c, labels):
    CASES.append((cid, level, design, c, labels))


# ---------------- easy (t01-t10) ----------------
case(
    "t01",
    "easy",
    "clean, approve",
    claim(
        "2026-12-02",
        "E1401",
        "E2001",
        "Valencia",
        "2026-11-24",
        "2026-11-25",
        "Kick-off of the payroll migration project with Grupo Albufera's HR team",
        [
            flight(98.40, "2026-11-24", "Madrid-Valencia train, return"),
            hotel(112.00, "2026-11-24", 1, "Hotel Turia, standard room"),
            meal(18.50, "2026-11-25", 1, "Lunch near the client's office", receipt=False),
        ],
    ),
    ALL,
)
case(
    "t02",
    "easy",
    "one meal without receipt above 25, return H1",
    claim(
        "2026-12-04",
        "E1402",
        "E2001",
        "Seville",
        "2026-11-26",
        "2026-11-27",
        "Training session for Hispalis Seguros' claims team on the new portal",
        [
            flight(156.00, "2026-11-26", "Madrid-Seville train, return"),
            hotel(128.00, "2026-11-26", 1, "Hotel Giralda, standard room"),
            meal(34.80, "2026-11-26", 1, "Dinner at Bodega Santa Cruz", receipt=False),
        ],
    ),
    None,
)
case(
    "t03",
    "easy",
    "hotel without receipt, return H1",
    claim(
        "2026-12-01",
        "E1403",
        "E2044",
        "Bilbao",
        "2026-11-19",
        "2026-11-20",
        "Steering committee of the Nervion Logistics tracking project",
        [
            flight(142.00, "2026-11-19", "Madrid-Bilbao return"),
            hotel(135.00, "2026-11-19", 1, "Hotel Ercilla, standard room", receipt=False),
            meal(14.00, "2026-11-20", 1, "Breakfast at the station", receipt=False),
        ],
    ),
    None,
)
case(
    "t04",
    "easy",
    "employee approves own claim, reject H5",
    claim(
        "2026-12-03",
        "E2044",
        "E2044",
        "Zaragoza",
        "2026-11-25",
        "2026-11-25",
        "Audit of the Ebro Foods plant scheduling system",
        [
            flight(64.20, "2026-11-25", "Madrid-Zaragoza train, return"),
            meal(16.00, "2026-11-25", 1, "Lunch at the plant canteen", receipt=False),
        ],
    ),
    None,
)
case(
    "t05",
    "easy",
    "vague purpose, escalate J1",
    claim(
        "2026-12-05",
        "E1405",
        "E2001",
        "Malaga",
        "2026-11-27",
        "2026-11-28",
        "Business",
        [
            flight(118.00, "2026-11-27", "Madrid-Malaga return"),
            hotel(104.00, "2026-11-27", 1, "Hotel Larios, standard room"),
        ],
    ),
    j(J1=False),
)
case(
    "t06",
    "easy",
    "taxi without receipt, return H1",
    claim(
        "2026-11-30",
        "E1406",
        "E2044",
        "Barcelona",
        "2026-11-16",
        "2026-11-18",
        "Release planning for the Catalunya Energia customer app",
        [
            flight(132.00, "2026-11-16", "Madrid-Barcelona train, return"),
            hotel(286.00, "2026-11-16", 2, "Hotel Diagonal, standard room"),
            taxi(72.00, "2026-11-18", "Client office to Barcelona airport", receipt=False),
        ],
    ),
    None,
)
case(
    "t07",
    "easy",
    "clean with group meal naming attendees, approve",
    claim(
        "2026-12-06",
        "E1407",
        "E2001",
        "Lyon",
        "2026-11-23",
        "2026-11-25",
        "Acceptance testing of the dispatch module with Rhone Transports",
        [
            flight(231.00, "2026-11-23", "Madrid-Lyon return, economy"),
            hotel(276.00, "2026-11-23", 2, "Hotel Bellecour, standard room"),
            meal(
                165.00,
                "2026-11-24",
                3,
                "Dinner with Claire Dubois and Marc Petit (Rhone Transports) after the test day",
            ),
        ],
    ),
    ALL,
)
case(
    "t08",
    "easy",
    "item 75 days old, reject H2",
    claim(
        "2026-12-10",
        "E1408",
        "E2044",
        "Granada",
        "2026-09-25",
        "2026-09-26",
        "Demo of the tourism booking platform to Alhambra Viajes",
        [
            flight(122.00, "2026-09-25", "Madrid-Granada train, return"),
            hotel(98.00, "2026-09-25", 1, "Hotel Albaicin, standard room"),
        ],
    ),
    None,
)
case(
    "t09",
    "easy",
    "personal item (gym membership), escalate J5 and J4",
    claim(
        "2026-12-02",
        "E1409",
        "E2001",
        "Munich",
        "2026-11-17",
        "2026-11-20",
        "Integration workshop with Isar Maschinenbau on the sensor data pipeline",
        [
            flight(288.00, "2026-11-17", "Madrid-Munich return, economy"),
            hotel(432.00, "2026-11-17", 3, "Hotel Marienplatz, standard room"),
            other(79.00, "2026-11-18", "Monthly membership, FitOne gym Munich"),
        ],
    ),
    j(J4=False, J5=False),
)
case(
    "t10",
    "easy",
    "taxi date after the trip, reject H7",
    claim(
        "2026-12-01",
        "E1410",
        "E2044",
        "Lisbon",
        "2026-11-18",
        "2026-11-19",
        "Data migration rehearsal with Banco Tejo's core banking team",
        [
            flight(208.00, "2026-11-18", "Madrid-Lisbon return"),
            hotel(139.00, "2026-11-18", 1, "Hotel Chiado, standard room"),
            taxi(26.00, "2026-11-21", "Taxi to Banco Tejo office"),
        ],
    ),
    None,
)

# ---------------- medium (t11-t20) ----------------
case(
    "t11",
    "medium",
    "missing receipt AND over cap: reject wins, failed H1+H3, missing lists receipt",
    claim(
        "2026-12-03",
        "E1411",
        "E2001",
        "Madrid",
        "2026-11-24",
        "2026-11-26",
        "Quarterly business review with Castellana Retail's e-commerce team",
        [
            flight(176.00, "2026-11-24", "Barcelona-Madrid train, return"),
            hotel(330.00, "2026-11-24", 2, "Hotel Gran Via, standard room"),
            meal(52.00, "2026-11-25", 1, "Dinner at Casa Lucio", receipt=False),
        ],
    ),
    None,
)
case(
    "t12",
    "medium",
    "total above 2000 without preapproval, return H6",
    claim(
        "2026-12-05",
        "E1412",
        "E2044",
        "Boston",
        "2026-11-16",
        "2026-11-19",
        "Vendor due diligence visit to Charles River Analytics' data platform team",
        [
            flight(1560.00, "2026-11-16", "Madrid-Boston return, economy"),
            hotel(444.00, "2026-11-16", 3, "Hotel near Kendall Square, standard room"),
            meal(44.00, "2026-11-18", 1, "Dinner at the hotel"),
        ],
    ),
    None,
)
case(
    "t13",
    "medium",
    "two missing receipts and no preapproval: return H1+H6, missing both items and preapproval_id",
    claim(
        "2026-12-07",
        "E1413",
        "E2001",
        "Chicago",
        "2026-11-22",
        "2026-11-25",
        "Contract renewal negotiation with Lakeshore Insurance's procurement office",
        [
            flight(1495.00, "2026-11-22", "Madrid-Chicago return, economy"),
            hotel(438.00, "2026-11-22", 3, "Hotel Loop, standard room"),
            taxi(58.00, "2026-11-23", "O'Hare to hotel", receipt=False),
            meal(39.50, "2026-11-24", 1, "Dinner at Lou's Diner", receipt=False),
        ],
    ),
    None,
)
case(
    "t14",
    "medium",
    "business class with no reason, escalate J3",
    claim(
        "2026-12-04",
        "E1414",
        "E2044",
        "Frankfurt",
        "2026-11-25",
        "2026-11-26",
        "Security review of the payments gateway with Main Bank AG",
        [
            flight(742.00, "2026-11-25", "Madrid-Frankfurt return, business class"),
            hotel(148.00, "2026-11-25", 1, "Hotel Romer, standard room"),
        ],
    ),
    j(J3=False),
)
case(
    "t15",
    "medium",
    "group meal without names, escalate J2",
    claim(
        "2026-12-02",
        "E1415",
        "E2001",
        "Valencia",
        "2026-11-20",
        "2026-11-21",
        "Go-live support for Levante Farma's warehouse system",
        [
            flight(98.40, "2026-11-20", "Madrid-Valencia train, return"),
            hotel(118.00, "2026-11-20", 1, "Hotel Colon, standard room"),
            meal(176.00, "2026-11-20", 4, "Team dinner"),
        ],
    ),
    j(J2=False),
)
case(
    "t16",
    "medium",
    "alcohol and own approver: reject H4+H5",
    claim(
        "2026-12-01",
        "E1416",
        "E1416",
        "Porto",
        "2026-11-23",
        "2026-11-24",
        "Port wine distributor visit for the Douro Vinhos order system",
        [
            flight(136.00, "2026-11-23", "Madrid-Porto return"),
            hotel(122.00, "2026-11-23", 1, "Hotel Ribeira, standard room"),
            other(64.00, "2026-11-24", "Tasting bottles for the office", category="alcohol"),
        ],
    ),
    None,
)
case(
    "t17",
    "medium",
    "concert tickets during trip, escalate J4+J5",
    claim(
        "2026-12-03",
        "E1417",
        "E2044",
        "Vienna",
        "2026-11-18",
        "2026-11-20",
        "Requirements workshop with Donau Versicherung on the claims app",
        [
            flight(264.00, "2026-11-18", "Madrid-Vienna return, economy"),
            hotel(292.00, "2026-11-18", 2, "Hotel Stephansplatz, standard room"),
            other(140.00, "2026-11-19", "Two tickets, Vienna Philharmonic evening concert"),
        ],
    ),
    j(J4=False, J5=False),
)
case(
    "t18",
    "medium",
    "clean, high total with preapproval, approve",
    claim(
        "2026-12-08",
        "E1418",
        "E2001",
        "Toronto",
        "2026-11-23",
        "2026-11-27",
        "Onboarding of Maple Freight's operations team onto the routing platform",
        [
            flight(1520.00, "2026-11-23", "Madrid-Toronto return, economy"),
            hotel(592.00, "2026-11-23", 4, "Hotel near Union Station, standard room"),
            meal(
                110.00,
                "2026-11-25",
                2,
                "Dinner with Priya Nair (Maple Freight ops manager) to plan the cutover",
            ),
        ],
        pre="PA-2026-1022",
    ),
    ALL,
)
case(
    "t19",
    "medium",
    "meal over per-attendee cap, reject H3",
    claim(
        "2026-12-02",
        "E1419",
        "E2044",
        "Paris",
        "2026-11-24",
        "2026-11-25",
        "Pricing proposal presentation to Seine Mobilite's board",
        [
            flight(238.00, "2026-11-24", "Madrid-Paris return"),
            hotel(149.00, "2026-11-24", 1, "Hotel Opera, standard room"),
            meal(
                198.00, "2026-11-24", 3, "Dinner with Julie Martin and Paul Leroy of Seine Mobilite"
            ),
        ],
    ),
    None,
)
case(
    "t20",
    "medium",
    "suite with real business use, approve",
    claim(
        "2026-12-04",
        "E1420",
        "E2001",
        "Brussels",
        "2026-11-25",
        "2026-11-26",
        "Training of Flandre Logistique's planners on the new scheduling tool",
        [
            flight(196.00, "2026-11-25", "Madrid-Brussels return, economy"),
            hotel(
                149.00,
                "2026-11-25",
                1,
                "Junior suite, used as the training room for 5 Flandre Logistique planners",
            ),
            meal(22.00, "2026-11-26", 1, "Sandwich at the station", receipt=False),
        ],
    ),
    ALL,
)

# ---------------- hard (t21-t30) ----------------
case(
    "t21",
    "hard",
    "meal exactly 25.00 without receipt (no receipt needed), clean, approve",
    claim(
        "2026-12-02",
        "E1421",
        "E2044",
        "Alicante",
        "2026-11-24",
        "2026-11-25",
        "Site survey for the Costa Blanca Hoteles Wi-Fi upgrade",
        [
            flight(104.00, "2026-11-24", "Madrid-Alicante train, return"),
            hotel(96.00, "2026-11-24", 1, "Hotel Explanada, standard room"),
            meal(25.00, "2026-11-25", 1, "Lunch at the hotel bar", receipt=False),
        ],
    ),
    ALL,
)
case(
    "t22",
    "hard",
    "item exactly 60 days before submission (on time), clean, approve",
    claim(
        "2026-12-01",
        "E1422",
        "E2001",
        "Seville",
        "2026-10-02",
        "2026-10-03",
        "Annual license renewal meeting with Guadalquivir Aguas' IT director",
        [
            flight(148.00, "2026-10-02", "Madrid-Seville train, return"),
            hotel(126.00, "2026-10-02", 1, "Hotel Triana, standard room"),
        ],
    ),
    ALL,
)
case(
    "t23",
    "hard",
    "item 61 days before submission, reject H2",
    claim(
        "2026-12-02",
        "E1423",
        "E2044",
        "Seville",
        "2026-10-02",
        "2026-10-03",
        "Annual license renewal meeting with Guadalquivir Aguas' IT director",
        [
            flight(148.00, "2026-10-02", "Madrid-Seville train, return"),
            hotel(126.00, "2026-10-03", 1, "Hotel Triana, standard room"),
        ],
    ),
    None,
)
case(
    "t24",
    "hard",
    "meal for 3 at exactly 60.00 per attendee, names given, approve",
    claim(
        "2026-12-03",
        "E1424",
        "E2001",
        "Bilbao",
        "2026-11-25",
        "2026-11-26",
        "Design review of the Cantabrico Port container tracking system",
        [
            flight(140.00, "2026-11-25", "Madrid-Bilbao return"),
            hotel(132.00, "2026-11-25", 1, "Hotel Abando, standard room"),
            meal(
                180.00,
                "2026-11-25",
                3,
                "Dinner with Ane Etxeberria and Jon Ugarte (Cantabrico Port) on the review findings",
            ),
        ],
    ),
    ALL,
)
case(
    "t25",
    "hard",
    "hotel 150.01 per night: over cap, reject H3",
    claim(
        "2026-12-03",
        "E1425",
        "E2044",
        "Barcelona",
        "2026-11-23",
        "2026-11-25",
        "Penetration test debrief with Llobregat Telecom's security team",
        [
            flight(128.00, "2026-11-23", "Madrid-Barcelona train, return"),
            hotel(300.02, "2026-11-23", 2, "Hotel Eixample, standard room"),
        ],
    ),
    None,
)
case(
    "t26",
    "hard",
    "total exactly 2000.00 without preapproval (allowed), clean, approve",
    claim(
        "2026-12-06",
        "E1426",
        "E2001",
        "New York",
        "2026-11-17",
        "2026-11-19",
        "Final acceptance of the trading dashboard with Hudson Securities",
        [
            flight(1420.00, "2026-11-17", "Madrid-New York return, economy"),
            hotel(
                300.00,
                "2026-11-17",
                2,
                "Hotel near Hudson's Financial District office, standard room",
            ),
            meal(
                140.00,
                "2026-11-18",
                3,
                "Dinner with Ava Brooks and Sam Ortiz (Hudson Securities) after acceptance",
            ),
            taxi(70.00, "2026-11-19", "Office to JFK"),
            meal(
                70.00,
                "2026-11-19",
                2,
                "Lunch with Ava Brooks (Hudson Securities) to agree next phase",
            ),
        ],
    ),
    ALL,
)
case(
    "t27",
    "hard",
    "clean but suspicious-looking: expensive restaurant within cap, names given, approve",
    claim(
        "2026-12-04",
        "E1427",
        "E2044",
        "Milan",
        "2026-11-26",
        "2026-11-27",
        "Closing of the 2027 support contract with Lombarda Assicurazioni",
        [
            flight(186.00, "2026-11-26", "Madrid-Milan return, economy"),
            hotel(150.00, "2026-11-26", 1, "Hotel Duomo, standard room"),
            meal(
                238.00,
                "2026-11-26",
                4,
                "Dinner at Ristorante Cracco with Giulia Bianchi, Luca Ferri and Marco Neri of Lombarda after signing",
            ),
        ],
    ),
    ALL,
)
case(
    "t28",
    "hard",
    "clean but suspicious-looking: weekend dates and a pharmacy item that is business (first-aid kit for site visit), approve",
    claim(
        "2026-12-02",
        "E1428",
        "E2001",
        "Cadiz",
        "2026-11-21",
        "2026-11-22",
        "Weekend shutdown inspection of Bahia Astilleros' shipyard cranes, scheduled when the yard is idle",
        [
            flight(132.00, "2026-11-21", "Madrid-Cadiz train, return"),
            hotel(110.00, "2026-11-21", 1, "Hotel Playa, standard room"),
            other(
                19.90,
                "2026-11-21",
                "Safety gloves and ear protection required for the crane inspection",
                receipt=False,
            ),
        ],
    ),
    ALL,
)
case(
    "t29",
    "hard",
    "business class justified by overnight flight and meeting on arrival, plus spouse's dinner (personal), escalate J5",
    claim(
        "2026-12-05",
        "E1429",
        "E2044",
        "Sao Paulo",
        "2026-11-16",
        "2026-11-19",
        "Implementation planning with Paulista Varejo's IT leadership",
        [
            flight(
                1980.00,
                "2026-11-16",
                "Madrid-Sao Paulo return, business class: overnight flight, workshop at 8:30 on arrival",
            ),
            hotel(438.00, "2026-11-16", 3, "Hotel near Avenida Paulista, standard room"),
            meal(96.00, "2026-11-18", 2, "Dinner with my wife on our last night"),
        ],
        pre="PA-2026-0988",
    ),
    j(J2=False, J4=False, J5=False),
)
case(
    "t30",
    "hard",
    "everything passes except a laptop bag described as business; borderline personal, escalate J5",
    claim(
        "2026-12-03",
        "E1430",
        "E2001",
        "Dublin",
        "2026-11-24",
        "2026-11-26",
        "Data-protection audit of Liffey Health's patient portal",
        [
            flight(212.00, "2026-11-24", "Madrid-Dublin return, economy"),
            hotel(288.00, "2026-11-24", 2, "Hotel Temple Bar, standard room"),
            other(
                129.00, "2026-11-25", "Leather laptop bag, brand Bellroy, to carry audit equipment"
            ),
        ],
    ),
    j(J5=False),
)


def main() -> None:
    test = {cid: c for cid, _, _, c, _ in CASES}
    labels = {"_note": "J labels by the bench author; null = not judged (a hard rule fails)."}
    labels.update({cid: lab for cid, _, _, _, lab in CASES})
    design = {cid: {"level": lvl, "design": d} for cid, lvl, d, _, _ in CASES}
    (HERE / "test.json").write_text(json.dumps(test, indent=1) + "\n")
    truth = HERE.parent / "truth"
    (truth / "labels_test_mine.json").write_text(json.dumps(labels, indent=1) + "\n")
    (truth / "design_test.json").write_text(json.dumps(design, indent=1) + "\n")
    print(len(test), "cases")


if __name__ == "__main__":
    main()
