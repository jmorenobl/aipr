# Design: expense claims, short (bench 2)

Date: 2026-12-20. This bench replaces a first one (2026-12-16) that compared on the wrong ground:

- it ran on Sonnet, with procedures of 1–10 steps;
- the rival agent already had the procedure;
- the rival could read the check script;
- only the final answer was measured.

## What it sets out to show, in order

1. **Traceability.** Every rule is in the record, with its verdict and its evidence, and an audit
   question is answered by reading the record, with no model reading transcripts.
2. **Reproducibility.** The same case, repeated or reworded without changing its meaning, takes the
   same steps to the same outcome with the same failed rules.
3. **Accuracy.** The outcome and the failed rules against a known truth.
4. **Cost and time.** Measured and published, not optimised. The agent is the user's full Claude
   Code setup (configuration, skills, hooks), because that is the real environment.

In AIP and AIPR, rule coverage and the stability of the outcome follow from the construction:
scripts are deterministic, and so is the decision model, once checked. They are reported as "by
construction, verified", not as findings. What is measured for real:

- whether the record is faithful: does the answer follow from the verdicts, and is the evidence there?
- whether equivalent rewordings change the outcome;
- whether AIP and AIPR agree, a compatibility test of AIPR against the reference;
- whether driving holds up: the AIP arm needs an agent to start the run and answer the pauses;
- what the AIPR gate adds.

## The model for the comparison

The loan benchmark Neo4j presented at AWS re:Invent 2026:

- a written policy with hard and judgment rules;
- a rival agent that follows the SOP in prose;
- AIP with scripts for the hard rules, `Decide` for the judgment rules, and the agent writing only
  the messages;
- Haiku at low effort, 30 cases with a known truth, and every run isolated.

Their repository is not public, so this bench is our own, in another domain, with nothing copied.

## Domain: expense claims

A claim has `submitted_on`, `employee_id`, `approver_id`, `trip` (`destination`, `start`, `end`), a
`purpose`, an optional `preapproval_id`, and 1 to 4 items. Each item has a category (meal, hotel,
taxi, flight, alcohol or other), an amount in EUR, a date, a receipt flag, attendees for a meal,
nights for a hotel, and a description.

Hard rules, each with an exact answer, checked by a script:

| Rule | What it checks |
|---|---|
| H1 | a receipt above 25.00 |
| H2 | 60 days at most from the item's date to submission |
| H3 | caps: a meal at 60 per attendee, a hotel at 150 per night, a taxi at 80 |
| H4 | no alcohol |
| H5 | approver ≠ employee |
| H6 | pre-approval above 2000 |
| H7 | items within the trip |

Judgment rules, labelled by hand and judged by `Decide`:

| Rule | What it asks |
|---|---|
| J1 | Is the purpose concrete? |
| J2 | Are the guests at a meal named, and is the meal plausible? |
| J3 | Is an upgrade justified? |
| J4 | Does every item fit the trip? |
| J5 | Does anything look personal? |

Judgment rules are judged only when every hard rule passes. The outcome is the first that applies:

1. **reject** when H2, H3, H4, H5 or H7 fails;
2. **return** when H1 or H6 fails;
3. **escalate** when a judgment rule is not clearly met;
4. **approve** otherwise.

In the procedure, "clearly met" is `noul > 0.75`, strictly.

## The procedure

`expense-review/procedure.aip`, AIP 0.9:

1. `check_hard` runs a script that writes each hard rule's verdict and figure, the status and a
   compact summary of the claim.
2. A `Route` sends the claim on by status.
3. A `For` with a `Decide` asks one question per judgment rule.
4. An `Aggregate` with `All … With Probability_Above 0.75` combines the answers.
5. A `Route` picks the outcome, and one script with an argument writes it.
6. A `Task_Agent` writes the two messages. AIPR's gate checks them: at most 120 words each, and every
   failed rule cited.

The AIP reference ignores `aipr.toml`, so the AIP arm has no gate. To keep the comparison fair,
the messages of all three arms are graded with the same check, and AIPR's first-attempt rate is
published.

## Arms

All three run `claude -p --output-format json --model haiku` with the user's real setup.

- **SOP:** a fresh folder with `policy.md`, `sop.md` and `claim.json`, and Bash allowed. The arm is
  asked for `rule_checks` (a verdict, a reason and a figure per rule), so that traceability can be
  compared. That favours the rival.
- **AIP reference** (`fc820df`): Claude Code with the `aip` skill and `--allowedTools "Bash(aip:*)"`.
  It is graded on its run record's `result`, not on what the agent says at the end. Its `Decide`
  calls go through a local proxy that adapts the reference's request shape and logs every call.
- **AIPR:** `aipr run` with `aipr.toml`, its `Decide` calls through the same proxy.
- **Quality reference:** the SOP on Sonnet, 1 repeat.

## Metrics (`harness/grade.py`)

1. **Traceability:**
   - rule coverage;
   - self-consistency: the decision table applied to the arm's own verdicts gives its own outcome;
   - per-rule accuracy;
   - evidence: the figure behind each numeric verdict.
2. **Reproducibility:** the same steps, outcome and failed rules across repeats; the outcome under
   perturbation; AIP against AIPR.
3. **Accuracy:** the outcome, the failed rules and the missing items, each matched exactly; clean
   claims escalated, counted apart.
4. **Driving:**
   - whether the run record is `done`;
   - the runs started per case, and the runs left paused;
   - whether the inputs are intact;
   - whether the agent's report matches the record;
   - gate attempts, and the validity of the messages.
5. **Cost and time:** from the `claude -p` envelope. The decision model runs locally and is not
   counted.

Intervals are Wilson intervals. With 30 cases, a difference of 1–2 cases says nothing.

## Known risks

- AIP equal to AIPR is the expected result: it shows compatibility, not a disappointing tie.
- The gate may add little with Haiku. It is published as it is, without hardening the check later.
- A small decision model can misjudge subtle judgment rules. That affects AIP and AIPR equally, and
  per-rule accuracy is reported.
- The environment is not hermetic, because the user's configuration applies to all three arms.
- The reference is pinned at `fc820df`.
