# Tuning log: expense claims, long (bench 3)

Everything here happened on the dev cases or in review. No arm ran on the test cases before the
freeze.

1. **First version, 36 cases.**
   - A design review found 12 issues.
   - The blind labelling agreed on 19 of 20 claims and found template artefacts: an "airport" taxi on
     train trips, two dinners on the same day, printing for a workshop that did not exist, and an
     impossible mileage claim in Berlin.
2. **Second version, 38 cases.**
   - Policy:
     - H12 now has a worked example;
     - the per-head and per-night quotients are compared unrounded;
     - J4 leaves personal expenses to J5.
   - The trip generator was rewritten: trains, own cars, weekends, and an added meal now replaces
     the filler meal of its kind on that day.
   - The test set was rebalanced to 9/5/9/7. H2, H7 and H11 now fail on their own, and new cases
     cover a trap where the rounding decides, a justified upgrade and two more dev cases.
   - The blind labelling agreed on all 95 labels.
3. **Dry run with d3 on dev.**
   - d3 failed J5 on clean claims, with probabilities of 0.13 to 0.20. An ablation on d01 traced it to
     the word "home" in "Drive from home to Valencia airport" and its return leg. Without that word,
     J5 rose to 0.73–0.80.
   - The filler was reworded just as realistically: "Drive to Valencia airport for the outbound
     flight", and the same for the station taxis.
   - This touches no rule and neither helps nor hurts the SOP arm. It is recorded here because the
     decision model motivated it.
4. **Second design review.** Five issues, all fixed, and the own-car trips grew to 6 days:
   - t07 claimed local transport twice;
   - own-car trips carried metro rides and taxis;
   - t21's lunch in Valencia was in pounds;
   - t01's flight time did not add up;
   - `make_truth.py` did not stop when the blind labels were missing.
5. **Final dry run with d3 on dev: 6 of 8 cases right.**
   - d01 is clean and was escalated, with J5 at 0.634.
   - In d06, d3 does not apply J4's sentence on personal expenses (J4 at 0.350).
   - No further tuning: what was left was to compare decision models.

Known gaps: H5 and H10 fail only together (t21), and no hotel goes over its cap in a foreign
currency.

## Decision model: Nemotron (2026-12-20, after the freeze)

- **The variant.** On Ollama 0.40.25, `nemotron-3.5-decision:8b` rejects inputs above 512 tokens. It
  uses bidirectional attention and must take its whole input in one batch, and Ollama loads it with
  batches of 512. Hence the variant `nemotron-decision-b4k` (`FROM nemotron-3.5-decision:8b`,
  `PARAMETER num_batch 4096`), which gives the same answers as the original on the short bench.
- **Against d3**, each asked the procedure's own question:

  | | d3 | Nemotron |
  |---|---|---|
  | short bench test: J verdicts right | 80/85 | 84/85 |
  | short bench test: clean claims escalated | 3/10 | 0/10 |
  | this bench's dev: J verdicts right | 13/15 | 14/15 |

- **Dry run on dev with AIPR and Nemotron: 7 of 8 cases right.** d01 is clean and was escalated on
  J4 (p = 0.684). The ablation found no single item behind it, so nothing was tuned.
- **One question per call (AIPR) against all questions in one call (the reference).** Both give the
  same verdicts on the short bench's test and this bench's dev, but the probabilities differ by up
  to 0.13. AIP and AIPR can therefore part ways on claims near the bar; the bench measures it.
