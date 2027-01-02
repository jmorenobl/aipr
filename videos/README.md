# Videos

Three short videos and an image that present AIPR, without sound. The videos are in Spanish and
English. The Spanish files are in `renders/`. The English ones, compressed, are in `site/video/`
(`run.mp4`, `taxi.mp4` and `graph.mp4`), where the website uses them. Each of the other folders is
a [HyperFrames](https://hyperframes.heygen.com) project.

| File | What it shows |
|---|---|
| `aipr-run.mp4` | An expense claim reviewed from the command line, and its trace |
| `aipr-taxi.mp4` | An agent rejects a valid claim one time in five; with AIPR a script does the sum |
| `aipr-grafo.mp4` | The same claim as `aipr-run.mp4`, walking the procedure graph |
| `aipr-tabla.png` | The benchmark: AIPR against a procedure in prose |

## What is real

The claims are the made-up ones of the benchmark. The results are real.

- **Run and graph:** run `0379fd4c8bc1` of case t26, in `datos/`, with Claude Haiku and a local
  Nemotron 3.5 Decision. It took 7.6 s; the clock on screen runs faster. The output is shortened:
  the `bundle` and `config` lines are left out and long values end in "…".
- **Same path five times:** case t26 in `bench/expense-claims/results/bench/report.json`.
- **Taxi:** case t04 in the same report. The agent with the policy in prose rejected the claim in
  its third repeat, on rule H5; AIPR approved it in all five. It is a chosen case: the prose agent
  gave the same outcome in all five repeats of 26 of the 30 claims.
- **Table:** the long claims in `bench/expense-claims/RESULTS.md`.

## Changing one

Edit `index.html` (Spanish) or `en.html` (English), then run `hyperframes check` and
`hyperframes render` in its folder; `hyperframes render -c en.html` renders the English one.
