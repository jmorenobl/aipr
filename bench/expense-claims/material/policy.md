# Travel and expense claim policy

Every expense claim is reviewed against the rules below. A claim is a JSON object with
`submitted_on`, `employee_id`, `approver_id`, `trip` (`destination`, `start`, `end`), `purpose`,
an optional `preapproval_id` and a list of `items`. Each item has `category` (one of `meal`,
`hotel`, `taxi`, `flight`, `train`, `mileage`, `alcohol`, `other`), `amount`, `currency`, `date`,
`receipt` (true or false) and `description`. A meal also has `attendees` (the number of people,
the employee included), a hotel has `nights` and a mileage item has `km`. Dates are `YYYY-MM-DD`.

## Amounts in euros

Every rule that names an amount is judged in euros. An item's euro value is its `amount` times the
rate of its `currency` below, rounded to the cent (half up). The claim's total is the sum of its
items' euro values.

| currency | rate to EUR |
|---|---|
| EUR | 1.00 |
| GBP | 1.17 |
| USD | 0.92 |
| CHF | 1.05 |

## Hotel caps by city

The cap is per night, in euros. A city not in the table has a cap of 120.00.

| city | cap per night |
|---|---|
| Madrid | 160.00 |
| Barcelona | 170.00 |
| Lisbon | 130.00 |
| Paris | 200.00 |
| Berlin | 150.00 |
| London | 220.00 |
| Zurich | 230.00 |
| New York | 260.00 |

The cap that applies is the one of the trip's `destination`.

## Hard rules

- **H1 Receipts.** Every item whose euro value is above 25.00 has `receipt: true`. An item of
  exactly 25.00 needs no receipt. A mileage item never needs a receipt.
- **H2 Deadline.** Every item is submitted within 60 calendar days of its date: `submitted_on`
  minus `date` is at most 60 days. Exactly 60 days is on time.
- **H3 Meal cap.** A meal costs at most 60.00 per attendee: its euro value divided by `attendees`
  is at most 60.00. The quotient is compared as it is, not rounded.
- **H4 Hotel cap.** A hotel costs at most the city's cap per night: its euro value divided by
  `nights` is at most the cap. The quotient is compared as it is, not rounded.
- **H5 Taxi cap.** A taxi costs at most 80.00, in euros, per item.
- **H6 Mileage rate.** A mileage item is paid at 0.26 EUR per km: its `amount` is in EUR and equals
  `km` times 0.26, rounded to the cent. Any other amount breaks this rule.
- **H7 No alcohol.** No item has the category `alcohol`.
- **H8 Separate approver.** `approver_id` is not the same as `employee_id`.
- **H9 Pre-approval.** A claim whose total is strictly above 2000.00 has a `preapproval_id`.
- **H10 Trip dates.** Every item's `date` is between `trip.start` and `trip.end`, both included.
- **H11 No duplicates.** No two items have the same `category`, `date`, `amount` and `currency`.
- **H12 Hotel nights.** The hotel items' `nights` add up to at most the trip's nights: `trip.end`
  minus `trip.start`, in days (a trip from the 16th to the 21st has 5 nights).

## Judgment rules

These are judged only when every hard rule passes.

- **J1 Concrete purpose.** The business purpose is concrete: it names a specific client, project,
  event or deliverable, not a vague word such as "meeting", "business" or "misc".
- **J2 Meal attendees.** Every meal with more than one attendee names the other attendees in its
  description, and the meal is plausible for the stated purpose. A claim with no such meal meets
  this rule.
- **J3 Upgrades justified.** For each upgrade (a suite or premium room, business or first class),
  the item's description explains the business need for it: what it was used for, or why the work
  required it. An upgrade with no explanation, or only comfort as the explanation, breaks this rule.
  A claim with no upgrade meets this rule.
- **J4 Fits the trip.** Every item fits the trip's destination and the stated purpose: it belongs to
  this place and this work, not to another city or another job. A personal expense is judged under
  J5, not under this rule.
- **J5 Nothing personal.** No item looks like a personal expense presented as a business one.

A judgment rule fails when it is not clearly met.

## Outcome

Decide the outcome in this order; the first that applies wins.

1. **reject** if any of H2, H3, H4, H5, H6, H7, H8, H10, H11 or H12 fails. `failed_rules` lists
   every hard rule that fails (H1 and H9 included, if they fail too). `missing` lists what H1 and
   H9 lack, if anything.
2. **return** if H1 or H9 fails. `failed_rules` lists them. `missing` lists the `description` of
   each item that lacks a receipt, in the claim's order, and, for H9, the string `"preapproval_id"`.
3. **escalate** if any judgment rule fails. `failed_rules` lists the judgment rules that fail.
   `missing` is empty.
4. **approve** otherwise. `failed_rules` and `missing` are empty.

`failed_rules` holds rule ids (`"H1"`, `"J3"`…) in the order H1–H12, then J1–J5.

## Messages

Every decision comes with a message to the employee and a note to the approver, each at most 120
words. Each one cites every id in `failed_rules`.
