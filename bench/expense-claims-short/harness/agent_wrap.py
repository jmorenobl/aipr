# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Run an agent command, pass stdin and stdout through unchanged, and append its claude -p envelope
(cost, tokens, turns, duration) as one JSON line to the file named by BENCH_LEDGER."""

import json
import os
import shlex
import subprocess
import sys
import time

command = shlex.split(sys.argv[1])
started = time.time()
done = subprocess.run(command, input=sys.stdin.read(), capture_output=True, text=True)
sys.stdout.write(done.stdout)
sys.stderr.write(done.stderr)
try:
    envelope = json.loads(done.stdout)
except json.JSONDecodeError:
    envelope = {}
with open(os.environ["BENCH_LEDGER"], "a") as ledger:
    ledger.write(
        json.dumps(
            {
                "seconds": round(time.time() - started, 3),
                "exit": done.returncode,
                "cost_usd": envelope.get("total_cost_usd"),
                "usage": envelope.get("usage"),
                "num_turns": envelope.get("num_turns"),
                "duration_ms": envelope.get("duration_ms"),
                "is_error": envelope.get("is_error"),
            }
        )
        + "\n"
    )
sys.exit(done.returncode)
