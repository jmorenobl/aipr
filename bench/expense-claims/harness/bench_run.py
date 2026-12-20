# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Run the whole bench: 30 test cases x REPS x 3 arms, interleaved, in a seeded random order; then the
10 perturbations x 3 arms x 1; then arm D (the SOP on Sonnet) on the 30 test cases x 1. Stops if the
spend read from the ledgers passes the cap. Usage: uv run python -I bench_run.py [reps]
"""

import json
import os
import random
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BENCH, load_cases  # noqa: E402

CAP_USD = 15.0
ARMS_SCRIPT = BENCH / "harness" / "arms.py"


def spent() -> float:
    total = 0.0
    for ledger in (BENCH / "out").glob("*/*/*/ledger.jsonl"):
        for line in ledger.read_text().splitlines():
            total += json.loads(line).get("cost_usd") or 0.0
    return total


def run(arm: str, phase: str, case_set: str, case: str, rep: int, model: str = "haiku") -> None:
    if spent() > CAP_USD:
        print(f"cap reached: {spent():.2f} USD; stopping", flush=True)
        sys.exit(1)
    done = subprocess.run(
        ["uv", "run", "python", "-I", str(ARMS_SCRIPT), arm, phase, case_set, case, str(rep)],
        capture_output=True,
        text=True,
        env={**os.environ, "BENCH_MODEL": model},
    )
    print(done.stdout.strip() or f"FAILED {arm} {case} r{rep}: {done.stderr[-500:]}", flush=True)


def main(reps: int) -> None:
    rng = random.Random(20261220)
    triples = [(case, rep) for case in load_cases("test") for rep in range(1, reps + 1)]
    rng.shuffle(triples)
    for case, rep in triples:
        arms = ["sop", "aip", "aipr"]
        rng.shuffle(arms)
        for arm in arms:
            run(arm, "bench", "test", case, rep)
    for case in load_cases("perturb"):
        for arm in ("sop", "aip", "aipr"):
            run(arm, "perturb", "perturb", case, 1)
    for case in load_cases("test"):
        run("sop", "sonnet", "test", case, 1, model="sonnet")
    print(f"finished; spent {spent():.2f} USD", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
