# Results of bench 3 (2026-12-20)

Haiku for the agents; Nemotron 3.5 Decision (`nemotron-decision-b4k`) as the decision model for AIP and
aipr. 30 test cases × 5 reps × 3 arms; 10 perturbed cases × 3 arms; the SOP on Sonnet × 30. Spend:
7.57 USD. Cases and truth were frozen in commit `f2d51a6` of the bench's private working repository before any arm ran. The files in `cases/` and `truth/` here are byte-identical to that commit; the four `cases/*.py` scripts differ only in formatting (the same syntax tree) and a lint header.

| | SOP Haiku | AIP + skill | aipr | SOP Sonnet |
|---|---|---|---|---|
| all three correct | 143/150 (95.3%) [90.7–97.7] | 139/150 (92.7%) [87.3–95.9] | 135/150 (90.0%) [84.2–93.8] | 30/30 |
| clean claim escalated | **5/45** | 0/45 | 0/45 | 0/9 |
| hard-rule verdicts wrong | 2 (H5, H6) | 0 | 0 | 0 |
| every rule reported | 147/150 | 150/150 | 150/150 | 30/30 |
| evidence on numeric rules | 82.7% | 100% | 100% | 100% |
| same outcome across 5 reps | 26/30 | 29/30 | **30/30** | – |
| same path across 5 reps | – | 29/30 | **30/30** | – |
| cost per run | $0.0084 | $0.0102 | **$0.0045** | $0.1271 |
| time per run | 24.7 s | 14.0 s | **5.5 s** | 15.8 s |
| perturbed, all correct | 9/10 | 9/10 | 9/10 | – |

Where each arm fails (test, out of 5 reps):

- **SOP Haiku:**
  - t01 is escalated 4/5 times: it rejects the stated reason for the business-class flight.
  - t04 is rejected once on H5: the 86.95 USD taxi is 79.99 EUR, under the cap.
  - t05 is escalated once on J4: the mileage to Toledo.
  - t24 is approved once, despite its vague purpose.
- **AIP:**
  - t24: J4 fails as well as J1, 5/5.
  - t30 is approved 5/5: a meal for 4 that names only one of the others.
  - t25 is approved 1/5: a meal for 3 that names nobody. Batching the questions makes the
    probabilities wobble (J2 between 0.703 and 0.767), so most reps land on the right side of 0.75.
- **aipr:**
  - t24 and t30, 5/5 each, the same as AIP.
  - t25 is approved 5/5: J2 is always exactly 0.768, just over the 0.75 bar.

Every AIP and aipr error is a Nemotron verdict on a judgment rule. aipr makes each error the same way
in every rep.
