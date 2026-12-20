# Benchmarks

Two benchmarks of the same task, an expense claim reviewed against a written policy. Each one
compares three ways to run it with Claude Haiku:

| Arm | What the agent gets |
|---|---|
| **SOP** | the policy and a step-by-step SOP in prose, the claim, and Bash |
| **AIP reference** | the procedure, the official AIP skill, and the AIP reference runtime to drive |
| **AIPR** | only the step that writes the two messages; AIPR runs everything else |

| Folder | Claims | Rules | Results |
|---|---|---|---|
| [`expense-claims-short/`](expense-claims-short/) | 1–4 items, euros only | 7 hard + 5 judgment | [RESULTS.md](expense-claims-short/RESULTS.md) |
| [`expense-claims/`](expense-claims/) | 16–28 items, four currencies | 12 hard + 5 judgment | [RESULTS.md](expense-claims/RESULTS.md) |

The short bench ran first, with the decision model d3. Its SOP arm won clearly, and every miss of
the AIP and AIPR arms was a d3 verdict, so the AIP and AIPR arms were run again with NVIDIA
Nemotron 3.5 Decision. The long bench was then designed to test what the short one could not
answer: whether moving the hard rules into scripts pays off when the arithmetic is the arithmetic
of real claims. In the result files the short bench is called "bench 2" and the long one
"bench 3".

## How each bench is built

```
expense-review/      the AIP procedure: procedure.aip, scripts/, assets/, aipr.toml (the gate)
material/            policy.md and sop.md (what the SOP arm reads), judgment_rules.json
cases/               the claims (dev.json, test.json, perturb.json) and the scripts that make them
truth/               the right answer for every case, and the labels behind it
blind/               what the blind labeller saw, and its labels
harness/             arms.py (one run of one arm), bench_run.py (the whole bench), grade.py,
                     proxy.py (logs every decision-model call), stage0.py (a free dry run)
results/<phase>/     report.json: every run graded, and the summary per arm
DESIGN.md · TUNING.md · RESULTS.md
```

The protocol, the same in both benches:

- **Two sets of claims.** Tuning happened only on the dev cases. The test cases and their truth
  were frozen in a commit before any arm ran.
- **Hard-rule truth from two implementations.** The procedure's script and `harness/common.py`
  were written separately, and they agree on every case.
- **Judgment-rule labels from two labellers, one of them blind.** They agreed on every label: 105
  of 105 in the short bench, 95 of 95 in the long one. Both labellers are Claude models.
- **Repeats.** Every test case ran 5 times per arm, with the arms interleaved in a seeded order,
  each run in a fresh folder that holds neither the truth nor the grader.
- **Perturbations.** 10 test cases were rewritten without changing their meaning (items reversed,
  keys reordered) and run once per arm.

## Reproducing a bench

You need:

- Claude Code, logged in: the agents run as `claude -p --output-format json --model haiku`.
- Ollama 0.40.23 or later with the decision model. Build the variant with
  `ollama create nemotron-decision-b4k -f Modelfile`, using this `Modelfile`:

  ```
  FROM nemotron-3.5-decision:8b
  PARAMETER num_batch 4096
  ```

  Without the larger batch, Ollama rejects any input above 512 tokens.
- For the AIP reference arm, a clone of [zach-blumenfeld/aip](https://github.com/zach-blumenfeld/aip)
  at commit `fc820df`, named in `AIP_CLONE`.

From the repository root (`uv run` puts `aipr` on the path). The proxy listens on port 11501 for
the long bench and 11500 for the short one, the ports each bench's `aipr.toml` names:

```bash
B=bench/expense-claims                       # or bench/expense-claims-short
mkdir -p $B/out/stage0

# free dry run: AIPR with a scripted agent on the dev cases
python3 -I $B/harness/proxy.py --model nemotron-decision-b4k \
    --log $B/out/stage0/calls.jsonl --tag-file $B/out/stage0/current_run.txt &
uv run python -I $B/harness/stage0.py
kill %1

# the whole bench (it stops at its cap), then the grades
python3 -I $B/harness/proxy.py --model nemotron-decision-b4k \
    --log $B/out/calls.jsonl --tag-file $B/out/current_run.txt &
AIP_CLONE=~/src/aip uv run python -I $B/harness/bench_run.py
python3 -I $B/harness/grade.py bench        # also: perturb, sonnet
```

`bench_run.py` stops by itself when the spend read from the agents' envelopes passes its cap. The
long bench cost 7.57 USD, and the Nemotron rerun of the short one 2.03 USD.

Numbers will not match to the decimal, because the agents run with each user's own Claude Code
setup, and the reference runtime may have moved on since `fc820df`.
