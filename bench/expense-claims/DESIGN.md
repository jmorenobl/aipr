# Design: expense claims, long (bench 3)

Date: 2026-12-20. It follows the short bench ([`../expense-claims-short`](../expense-claims-short)),
with the same protocol, the same arms, the same metrics and the same grader. This page records what
changes and why.

## Why a second bench

The short bench went to the SOP on Haiku (98.7 % against 84–86 % with d3). Haiku got every hard rule
right on claims of 1 to 4 items, so moving those rules into scripts had nothing to fix, and every
miss of AIP and AIPR came from the decision model on a judgment rule.

This bench asks the question the short one could not answer: **does moving the hard rules into
scripts pay off when the arithmetic is the arithmetic of real claims?** It is harder only in the ways
real claims are hard, with nothing only a script could catch.

## What changes

- **Long claims:** trips of 3 to 8 days with 16–28 items each: a flight, train or own car, taxis,
  one or two hotels, two meals a day, and local transport on working days.
- **Four currencies** (EUR, GBP, USD, CHF), with a rate table and rounding half up to the cent. Every
  rule that names an amount is judged in euros.
- **12 hard rules** instead of 7:

  | Rule | What it checks |
  |---|---|
  | H1 | a receipt, judged on the euro value; mileage needs none |
  | H2 | the 60-day deadline |
  | H3 | the meal cap per attendee |
  | H4 | the hotel cap of the destination city |
  | H5 | the taxi cap |
  | H6 | mileage at 0.26 EUR per km |
  | H7 | no alcohol |
  | H8 | approver ≠ employee |
  | H9 | pre-approval above 2000 EUR |
  | H10 | items within the trip's dates |
  | H11 | no duplicates |
  | H12 | hotel nights ≤ trip nights |

- **The same 5 judgment rules**, with one new sentence in J4: a personal expense is judged under J5,
  not under J4. Without it, the exact match on `failed_rules` punished an ambiguity in the policy.
- **Outcomes:** `return` when H1 or H9 fails; `reject` when any other hard rule fails.

## Cases

- **8 dev and 30 test claims.** The test claims split into 9 approve, 5 return, 9 reject and 7
  escalate. In test, every hard rule fails at least once on its own, except H5 and H10, which fail
  together in t21.
- **Traps in claims that pass:**
  - a hotel exactly at its city's cap;
  - a meal worth 60.00 EUR after rounding;
  - 21.37 GBP without a receipt, which is 25.0029 EUR and so 25.00 EUR: the rounding decides;
  - exactly 60 days, and exactly 25.00 EUR;
  - a total of 1998.40 EUR;
  - a business-class flight with its business need stated;
  - a city outside the cap table.
- **Traps in claims that fail:**
  - 22 GBP without a receipt, which is 25.74 EUR;
  - 51.50 GBP a head, which is 60.26 EUR;
  - a 70 GBP taxi, which is 81.90 EUR;
  - a 135 EUR hotel in Lisbon, over its 130 EUR cap but under Berlin's 150 EUR;
  - a total in CHF that is above 2000 only once it is converted to euros;
  - 6 hotel nights on a 5-night trip.
- **10 perturbed claims**, with the items reversed and the keys reordered: t03, t07, t10, t11, t12,
  t17, t19, t21, t26 and t30.
- **How the claims are made:** `cases/build.py` builds a clean trip, and `cases/make_cases.py`
  defines each case with its design, the rules it breaks and its judgment labels. The build fails if
  the independent truth does not break exactly the rules of the design.
- **Hard-rule truth:** `harness/common.py`, in integer arithmetic on cents, written apart from
  `expense-review/scripts/check_hard.py`, which uses `Decimal`. They agree on all 38 cases.
- **Judgment truth:** the author's labels and a blind labeller's (`blind/`). `cases/make_truth.py`
  stops on any disagreement until it is settled in `truth/settled.json`.

## Decision model

NVIDIA Nemotron 3.5 Decision, in the `nemotron-decision-b4k` variant (see [TUNING.md](TUNING.md)).
It replaced d3 after a comparison on the short bench and on this bench's dev cases. It was picked
after the freeze and before any arm ran.

## Cost

The cap was 15 USD for this bench. It cost 7.57 USD for 510 runs, the SOP on Sonnet included.
