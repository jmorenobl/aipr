# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Re-run arms B (AIP) and C (aipr) of bench 2 with Nemotron as the decision model, in the same seeded
order as bench_run.py, into phases bench-nemo and perturb-nemo. The SOP arm does not use the decision
model, so its bench results stand. Stops when the new spend passes CAP_USD.
Usage: uv run python -I nemo_run.py [reps]   (proxy on 11500 started with --model nemotron-decision-b4k)
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_run  # noqa: E402
from common import load_cases  # noqa: E402

BASELINE = bench_run.spent()
bench_run.CAP_USD = BASELINE + 4.0


def main(reps: int) -> None:
    rng = random.Random(20261220)
    triples = [(case, rep) for case in load_cases("test") for rep in range(1, reps + 1)]
    rng.shuffle(triples)
    for case, rep in triples:
        arms = ["sop", "aip", "aipr"]
        rng.shuffle(arms)
        for arm in arms:
            if arm != "sop":
                bench_run.run(arm, "bench-nemo", "test", case, rep)
    for case in load_cases("perturb"):
        for arm in ("aip", "aipr"):
            bench_run.run(arm, "perturb-nemo", "perturb", case, 1)
    print(f"finished; new spend {bench_run.spent() - BASELINE:.2f} USD", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
