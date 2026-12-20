# Travel and expense claim policy

Every expense claim is reviewed against the rules below. A claim is a JSON object with
`submitted_on`, `employee_id`, `approver_id`, `trip` (`destination`, `start`, `end`), `purpose`,
an optional `preapproval_id` and a list of `items`. Each item has `category` (one of `meal`,
`hotel`, `taxi`, `flight`, `alcohol`, `other`), `amount` (EUR), `date`, `receipt` (true or false)
and `description`; a meal also has `attendees` (the number of people, the employee included) and a
hotel has `nights`. Dates are `YYYY-MM-DD`.

## Hard rules

- **H1 Receipts.** Every item with an `amount` above 25.00 has `receipt: true`. An item of exactly
  25.00 needs no receipt.
- **H2 Deadline.** Every item is submitted within 60 calendar days of its date: `submitted_on`
  minus `date` is at most 60 days. Exactly 60 days is on time.
- **H3 Caps.** A meal costs at most 60.00 per attendee (`amount / attendees ≤ 60.00`). A hotel
  costs at most 150.00 per night (`amount / nights ≤ 150.00`). A taxi costs at most 80.00.
  Each item is judged on its own.
- **H4 No alcohol.** No item has the category `alcohol`.
- **H5 Separate approver.** `approver_id` is not the same as `employee_id`.
- **H6 Pre-approval.** A claim whose total is strictly above 2000.00 has a `preapproval_id`.
- **H7 Trip dates.** Every item's `date` is between `trip.start` and `trip.end`, both included.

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
- **J4 Fits the trip.** Every item fits the trip's destination and the stated purpose.
- **J5 Nothing personal.** No item looks like a personal expense presented as a business one.

A judgment rule fails when it is not clearly met.

## Outcome

Decide the outcome in this order; the first that applies wins.

1. **reject** if any of H2, H3, H4, H5 or H7 fails. `failed_rules` lists every hard rule that
   fails (H1 and H6 included, if they fail too). `missing` lists what H1 and H6 lack, if anything.
2. **return** if H1 or H6 fails. `failed_rules` lists them. `missing` lists the `description` of each
   item that lacks a receipt and, for H6, the string `"preapproval_id"`.
3. **escalate** if any judgment rule fails. `failed_rules` lists the judgment rules that fail.
   `missing` is empty.
4. **approve** otherwise. `failed_rules` and `missing` are empty.

`failed_rules` holds rule ids (`"H1"`, `"J3"`…) in the order H1–H7, then J1–J5.

## Messages

Every decision comes with a message to the employee and a note to the approver, each at most 120
words. Each one cites every id in `failed_rules`.
