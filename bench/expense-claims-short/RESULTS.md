# Results of bench v2 (2026-12-20)

Haiku, low effort. 30 test cases × 5 reps × 3 arms; 10 perturbed cases × 3 arms; SOP on Sonnet × 30. Spend: $6.27. Graded by `harness/grade.py`; reports in `out/{bench,perturb,sonnet}/report.json`.

| | SOP Haiku | AIP + skill | aipr | SOP Sonnet |
|---|---|---|---|---|
| all three correct | 148/150 (98.7%) | 129/150 (86.0%) | 126/150 (84.0%) | 30/30 |
| clean claim escalated | 0/50 | 11/50 | 14/50 | 0/10 |
| hard rules right | 100% | 100% | 100% | 100% |
| judgment rules wrong | 2 | 21 | 24 | 0 |
| evidence on numeric rules | 90% | 100% | 100% | 100% |
| same outcome across 5 reps | 28/30 | 29/30 | 29/30 | – |
| same path across 5 reps | – | 29/30 | 29/30 | – |
| cost per run | $0.0062 | $0.0086 | $0.0042 | $0.1045 |
| time per run | 13.4 s | 13.4 s | 5.3 s | 9.9 s |

- Every AIP and aipr error is a d3 verdict on J2, J4 or J5:
  - t01 and t28 are escalated in every rep (J2 at 0.61, J5 at 0.74).
  - t20 flips between reps, because J4 moves between 0.735 and 0.753 around the 0.75 threshold.
  - t30 is approved where the truth is escalate (a borderline case).
  - t29 fails J4 and J5 but not J2 (a borderline case).
- AIP and aipr get the same d3 verdicts. Their only difference is t20.
- d3 is not exactly deterministic: under load it jitters by about ±0.02.
- AIP driving: 1/150 runs left an orphan paused run (t25), and 1/150 runs had invalid messages that no gate caught (t29).
- aipr gate: passed on the first attempt in 150/150 runs.

## Decision model used

`d3:latest` from the Ollama library, digest `2c571f91caf6`, on Ollama 0.40.18; to reproduce, run
`ollama pull d3`. On 2026-12-20 it was compared with `nemotron-3.5-decision:8b`, which bench 3 uses
in the `nemotron-decision-b4k` variant (`num_batch 4096`), by asking both the procedure's own question,
rule by rule:

| | d3 | Nemotron |
|---|---|---|
| bench 2 test: J verdicts right | 80/85 | 84/85 |
| bench 2 test: clean claims escalated | 3/10 | 0/10 |
| bench 3 dev: J verdicts right | 13/15 | 14/15 |

d3 was then deleted from the machine.

## Rerun of arms B and C with Nemotron (2026-12-20)

Phases `bench-nemo` and `perturb-nemo`. The SOP arm is the one above, because it does not use the
decision model. New spend: 2.03 USD.

| | SOP Haiku | AIP + Nemotron | aipr + Nemotron |
|---|---|---|---|
| all three correct | 148/150 (98.7%) | 144/150 (96.0%) | 145/150 (96.7%) |
| clean claim escalated | 0/50 | 0/50 | 0/50 |
| evidence on numeric rules | 90% | 99.3% | 100% |
| same outcome across 5 reps | 28/30 | 29/30 | 30/30 |
| cost per run | $0.0062 | $0.0086 | $0.0041 |
| time per run | 13.4 s | 11.7 s | 5.1 s |

- Errors of AIP and aipr: t30 in 5/5 reps, a borderline case. AIP also had one driving failure on t25:
  Claude Code's permissions blocked the agent's `ls && aip --help`, and it never started the run.
- Perturbed cases: 8/10 for each arm; both miss t29 and t30, the borderline cases.
