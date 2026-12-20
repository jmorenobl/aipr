# Tuning log: expense claims, short (bench 2)

Tuning happened only on the 6 dev cases and on synthetic probes, never on the test cases.

## Questions to the decision model (AIP and AIPR arms)

- **Iteration 0:** the first wording. d3 got 19 of 20 judgment verdicts right on dev. It failed J3
  on d06, a business-class flight justified by a night flight and a meeting on arrival (p = 0.40).
- **J3:** six wordings were tried against d06, d01, d04 and d05, and against four synthetic probes:
  - business class with no reason;
  - a suite with no reason;
  - business class "more comfortable";
  - a suite used as a workshop room.

  The sixth wording was adopted: 8 of 8 with a margin. The same wording went into `policy.md`, which
  the SOP arm reads.
- **Determinism:** the same request sent to d3 5 times gave the same `noul` each time.

## Grader changes after the paid pilot, before the bench

- **Answer extraction:** the outermost JSON object in the text. It used to take the last one, which
  was a nested verdict when the answer came in a code block. That affected the SOP arm and the AIP
  arm's report.
- **AIP report:** when the agent returns the run object (`{"done", "result", …}`), its `result` is
  compared.
- **Evidence:** a figure is required only on the rules that have a number (H1, H2, H3, H6, H7). H4
  and H5 have none.

## Dry run, before any paid run

- **Procedure:** valid in AIPR and in the reference (`aip compile --check`, `fc820df`) at the first
  attempt.
- **AIPR with a scripted agent:** 6 of 6 dev cases right end to end.
- **The reference, driven by hand on d01 through the proxy:**
  - it paused at `write_messages`, and `aip resume` took it to done with the same result;
  - it batches the 5 questions into one call, while AIPR makes 5 calls;
  - d3 returned the same `noul` values for both, to the last decimal.
- **Test truth:** computed by an implementation apart from the procedure's script; the two agree on
  all 30 cases.
- **Blind labelling:** the author and a blind labeller agreed on 105 of 105 judgment labels over
  21 claims. 7 cases were marked borderline (d04, t05, d05, d06, t27, t29, t30), as noted in
  `truth.json`.
- **Freeze:** the truth was frozen before any arm ran. `missing` is compared as a set, because the
  policy fixes no order for it.

## The Nemotron rerun

After the bench, the AIP and AIPR arms were rerun with Nemotron 3.5 Decision as the decision model
(`harness/nemo_run.py`, phases `bench-nemo` and `perturb-nemo`), in the same seeded order. The SOP
arm does not use the decision model, so its results stand. See [RESULTS.md](RESULTS.md).
