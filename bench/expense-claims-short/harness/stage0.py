# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Stage 0 (no money): run aipr with the scripted fake agent on every dev case, through the logging
proxy, and report each case's outcome against the truth and d3's verdict on each judgment rule.

Usage (from the aip-runner repo): uv run python -I <bench>/harness/stage0.py
Needs the proxy running on 127.0.0.1:11500 with --tag-file <bench>/out/stage0/current_run.txt.
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BENCH, JUDGMENT, PROCEDURE, expected, inputs_for, load_cases  # noqa: E402

OUT = BENCH / "out" / "stage0"
FAKE = f"{sys.executable} -I {BENCH / 'harness' / 'fake_agent.py'}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    labels = json.loads((BENCH / "truth" / "labels_dev_mine.json").read_text())
    per_rule = {r: [0, 0] for r in JUDGMENT}
    for case, claim in load_cases("dev").items():
        (OUT / "current_run.txt").write_text(f"stage0/{case}")
        done = subprocess.run(
            [
                "aipr",
                "run",
                str(PROCEDURE),
                "--inputs",
                json.dumps(inputs_for(claim)),
                "--agent-cmd",
                FAKE,
                "--runs-dir",
                str(OUT / "runs"),
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        answer = json.loads(done.stdout) if done.stdout.strip() else {"error": done.stderr}
        want = expected(claim, labels[case])
        got = answer.get("result") or {}
        ok = all(got.get(k) == want[k] for k in ("outcome", "failed_rules", "missing"))
        print(
            f"{case}: {'OK ' if ok else 'BAD'} want {want['outcome']} {want['failed_rules']}"
            f" got {got.get('outcome')} {got.get('failed_rules')} {'' if ok else answer.get('error', '')}"
        )
        trace = (
            json.loads((OUT / "runs" / f"{answer['run_id']}.json").read_text())
            if "run_id" in answer
            else {}
        )
        for entry in trace.get("trace", []):
            if entry.get("step") != "combine" or not labels[case]:
                continue
            for index, resolution in enumerate(entry["resolutions"]["all_hold"]):
                rule = JUDGMENT[index]
                noul = resolution["probability"]
                hit = (noul > 0.75) == labels[case][rule]
                per_rule[rule][0] += hit
                per_rule[rule][1] += 1
                print(
                    f"    {rule} p={noul:.3f} label={labels[case][rule]} {'ok' if hit else 'MISS'}"
                )
    print("d3 per rule:", {r: f"{h}/{n}" for r, (h, n) in per_rule.items()})


if __name__ == "__main__":
    main()
