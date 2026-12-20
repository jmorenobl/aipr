# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Building blocks for bench 3 claims: a realistic clean trip, then the edits a case's design asks for.

A clean trip has the journey (flight, train or own car), taxis, one or two hotels, two meals a day
and local transport on working days, in the destination's currency. Every filler item passes every
hard rule with a margin and meets every judgment rule, so a case breaks exactly the rules its edits
break. A meal a case adds replaces the filler meal of the same kind on that day.
"""

import random
from datetime import date, timedelta

CURRENCY = {"London": "GBP", "Zurich": "CHF", "New York": "USD"}
# local prices: hotel per night, solo meal range, taxi range, metro ride
PRICES = {
    "Madrid": (128, (12, 22), (14, 28), 1.5),
    "Barcelona": (135, (12, 24), (15, 30), 2.4),
    "Lisbon": (98, (10, 19), (9, 18), 1.8),
    "Paris": (165, (16, 28), (18, 38), 2.1),
    "Berlin": (118, (12, 22), (14, 30), 3.5),
    "London": (168, (13, 21), (16, 34), 2.9),
    "Zurich": (195, (19, 34), (24, 44), 4.6),
    "New York": (255, (19, 34), (22, 48), 2.9),
    "Bilbao": (96, (11, 20), (10, 20), 1.7),
    "Seville": (92, (10, 18), (9, 18), 1.4),
}
# how the employee gets there from Valencia: (mode, fare in EUR one way, km by road)
JOURNEY = {
    "Madrid": ("train", 46.30, 357),
    "Barcelona": ("train", 58.90, 349),
    "Seville": ("train", 64.70, 655),
    "Lisbon": ("flight", 142.00, None),
    "Paris": ("flight", 168.50, None),
    "Berlin": ("flight", 176.20, None),
    "London": ("flight", 151.80, None),
    "Zurich": ("flight", 189.40, None),
    "New York": ("flight", 512.00, None),
    "Bilbao": ("flight", 98.60, None),
}
NO_RECEIPT_LIMIT = 19.0  # local units: stays under 25.00 EUR in every currency of the table
MILEAGE_RATE = 0.26


def iso(d: date) -> str:
    return d.isoformat()


def item(category, amount, currency, day, description, receipt=True, **extra):
    it = {
        "category": category,
        "amount": round(amount, 2),
        "currency": currency,
        "date": iso(day) if isinstance(day, date) else day,
        "receipt": receipt,
        "description": description,
    }
    it.update(extra)
    return it


def mileage(km, day, description):
    return item(
        "mileage", round(km * MILEAGE_RATE, 2), "EUR", day, description, receipt=False, km=km
    )


def possessive(name: str) -> str:
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def meal_kind(it):
    text = it["description"].lower()
    return "dinner" if "dinner" in text else "lunch" if "lunch" in text else None


class Trip:
    def __init__(
        self,
        seed,
        destination,
        start,
        days,
        purpose,
        client,
        contacts,
        employee,
        approver,
        submitted_after=12,
        hotels=1,
        dinners_with_client=1,
        drive=False,
    ):
        self.rng = random.Random(seed)
        self.destination = destination
        self.currency = CURRENCY.get(destination, "EUR")
        self.start = date.fromisoformat(start)
        self.days = days
        self.end = self.start + timedelta(days=days - 1)
        self.purpose = purpose
        self.client = client
        self.contacts = contacts
        self.employee, self.approver = employee, approver
        self.submitted = self.end + timedelta(days=submitted_after)
        self.drive = drive
        self.filler: list[dict] = []
        self.items = self._fill(hotels, dinners_with_client)

    def day(self, n):
        return self.start + timedelta(days=n)

    def amount(self, lo, hi):
        return round(self.rng.uniform(lo, hi), 2)

    def _journey(self, outbound: bool):
        mode, fare, km = JOURNEY[self.destination]
        rate, meal, taxi, metro = PRICES[self.destination]
        cur, d = self.currency, self.day(0 if outbound else self.days - 1)
        dest, leg = self.destination, "outbound" if outbound else "return"
        if self.drive:
            return [mileage(km, d, f"Drive Valencia-{dest} in own car, {leg}")]
        if mode == "train":
            home = item(
                "taxi",
                self.amount(11, 16),
                "EUR",
                d,
                "Taxi to Valencia Joaquín Sorolla station for the outbound train"
                if outbound
                else "Taxi from Valencia Joaquín Sorolla station after the return train",
            )
            there = item(
                "taxi",
                self.amount(*taxi),
                cur,
                d,
                f"Taxi from the station to the hotel in {dest}"
                if outbound
                else f"Taxi from the hotel to the station in {dest}",
            )
            ride = item("train", fare, "EUR", d, f"Valencia-{dest} train, {leg}")
            return [home, ride, there] if outbound else [there, ride, home]
        home = mileage(
            22,
            d,
            "Drive to Valencia airport for the outbound flight"
            if outbound
            else "Drive back from Valencia airport after the return flight",
        )
        there = item(
            "taxi",
            self.amount(*taxi),
            cur,
            d,
            f"Taxi from the airport to the hotel in {dest}"
            if outbound
            else f"Taxi from the hotel to the airport in {dest}",
        )
        fly = item("flight", fare, "EUR", d, f"Valencia-{dest} flight, economy, {leg}")
        return [home, fly, there] if outbound else [there, fly, home]

    def _fill(self, hotels, dinners_with_client):
        rng, cur = self.rng, self.currency
        rate, meal, taxi, metro = PRICES[self.destination]
        nights = self.days - 1
        items = self._journey(True)
        if nights:
            splits = [nights] if hotels == 1 or nights < 2 else [nights // 2, nights - nights // 2]
            first = 0
            for k, n in enumerate(splits):
                per = rate + rng.choice([-6, -3, 0, 4])
                name = ["Hotel Central", "Hotel Riverside"][k]
                items.append(
                    item(
                        "hotel",
                        per * n,
                        cur,
                        self.day(first),
                        f"{name}, standard room, {n} nights",
                        nights=n,
                    )
                )
                first += n
        if self.drive and nights:
            items.append(
                item("other", 18.0 * nights, cur, self.day(0), f"Hotel parking, {nights} nights")
            )
        for d in range(self.days):
            today = self.day(d)
            working = today.weekday() < 5
            site_taxi = working and d in (1, self.days - 2) and self.days > 3 and not self.drive
            if working and 0 < d < self.days - 1 and not site_taxi and not self.drive:
                items.append(
                    item(
                        "other",
                        round(metro * 2, 2),
                        cur,
                        today,
                        "Metro rides to the client's office",
                        receipt=False,
                    )
                )
            lunch = self.amount(*meal)
            at_client = working and 0 < d < self.days - 1
            items.append(
                item(
                    "meal",
                    lunch,
                    cur,
                    today,
                    "Lunch near the client's office" if at_client else "Lunch near the hotel",
                    attendees=1,
                    receipt=not (lunch <= NO_RECEIPT_LIMIT and rng.random() < 0.5),
                )
            )
            if d < self.days - 1:
                if dinners_with_client and d == 1 and self.contacts:
                    guests = self.contacts[:2]
                    n = len(guests) + 1
                    items.append(
                        item(
                            "meal",
                            round(self.rng.uniform(34, 44) * n, 2),
                            cur,
                            today,
                            f"Working dinner with {' and '.join(guests)} ({self.client}) on the next steps of the work",
                            attendees=n,
                        )
                    )
                else:
                    items.append(
                        item(
                            "meal",
                            self.amount(meal[0] + 6, meal[1] + 12),
                            cur,
                            today,
                            "Dinner near the hotel",
                            attendees=1,
                        )
                    )
            if site_taxi:
                items.append(
                    item(
                        "taxi",
                        self.amount(*taxi),
                        cur,
                        today,
                        f"Taxi to {possessive(self.client)} site",
                    )
                )
            if working and d == 2 and self.days > 4:
                items.append(
                    item(
                        "other",
                        self.amount(8, 14),
                        cur,
                        today,
                        f"Printing of meeting documents for {self.client}",
                        receipt=False,
                    )
                )
        items += self._journey(False)
        if not self.drive and JOURNEY[self.destination][0] == "flight":
            items.append(
                item(
                    "other",
                    9.0 * self.days,
                    "EUR",
                    self.day(self.days - 1),
                    f"Parking at Valencia airport, {self.days} days",
                )
            )
        for it in items:
            if (
                not it["receipt"]
                and it["amount"] > NO_RECEIPT_LIMIT
                and it["category"] != "mileage"
            ):
                it["receipt"] = True
        self.filler = list(items)
        return dedupe(items)

    def add(self, it):
        """Add an item; a meal replaces the filler meal of the same kind on the same day."""
        kind = meal_kind(it) if it["category"] == "meal" else None
        if kind:
            for old in self.items:
                if (
                    old in self.filler
                    and old["category"] == "meal"
                    and old["date"] == it["date"]
                    and meal_kind(old) == kind
                ):
                    self.items.remove(old)
                    break
        self.items.append(it)
        return it

    def find(self, pred):
        return next(i for i in self.items if pred(i))

    def claim(self, preapproval=None):
        c = {
            "submitted_on": iso(self.submitted),
            "employee_id": self.employee,
            "approver_id": self.approver,
            "trip": {
                "destination": self.destination,
                "start": iso(self.start),
                "end": iso(self.end),
            },
            "purpose": self.purpose,
        }
        if preapproval:
            c["preapproval_id"] = preapproval
        c["items"] = sorted(self.items, key=lambda i: i["date"])
        return c


def dedupe(items):
    """Nudge accidental duplicates (same category, date, amount, currency) apart by a cent."""
    seen = set()
    for it in items:
        key = (it["category"], it["date"], it["amount"], it["currency"])
        while key in seen and it["category"] != "mileage":
            it["amount"] = round(it["amount"] + 0.01, 2)
            key = (it["category"], it["date"], it["amount"], it["currency"])
        seen.add(key)
    return items
