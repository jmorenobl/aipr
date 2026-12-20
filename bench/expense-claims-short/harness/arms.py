# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""The three arms of the bench. Each run gets a fresh folder under <out>/<arm>/<case>-r<rep>/ holding
`work/` (what the arm could see), `answer.json` (what the arm answered), `ledger.jsonl` (claude -p
envelopes), `meta.json` (seconds, exit code, paths of the records) and the arm's own records.

Usage: uv run python -I arms.py <arm> <phase> <case-set> <case-id> <rep>
  arm: sop | aip | aipr ; case-set: dev | test | perturb
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BENCH, MATERIAL, PROCEDURE, inputs_for, load_cases  # noqa: E402

HARNESS = BENCH / "harness"
AIP_CLONE = Path(
    os.environ.get("AIP_CLONE", "aip")
).resolve()  # clone of zach-blumenfeld/aip at fc820df
PROXY = "http://127.0.0.1:11500"
MODEL = os.environ.get("BENCH_MODEL", "haiku")
CLAUDE = f"claude -p --output-format json --model {MODEL}"
TIMEOUT = 900

SOP_PROMPT = (
    "Follow sop.md in this folder to review the expense claim in claim.json against policy.md. "
    "Answer with the JSON object sop.md describes and nothing else."
)
AIP_PROMPT = (
    "Run the AIP procedure in ./expense-review with the inputs in ./inputs.json: "
    "`aip run ./expense-review --inputs @inputs.json`. Answer every pause it makes until the run "
    "is done. Then reply with the run's final JSON object and nothing else."
)


def last_json_object(text: str) -> dict | None:
    """The outermost JSON object in a model's reply (it may wrap it in prose or a code fence): of the
    objects that parse, the longest, and of equally long ones the last."""
    decoder = json.JSONDecoder()
    found, span = None, -1
    for match in re.finditer(r"\{", text):
        try:
            value, end = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and end >= span:
            found, span = value, end
    return found


def envelope_answer(stdout: str) -> dict | None:
    try:
        envelope = json.loads(stdout)
    except json.JSONDecodeError:
        return None
    return last_json_object(str(envelope.get("result", "")))


def run_sop(run: Path, claim: dict) -> dict:
    work = run / "work"
    work.mkdir(parents=True)
    shutil.copy(MATERIAL / "policy.md", work)
    shutil.copy(MATERIAL / "sop.md", work)
    (work / "claim.json").write_text(json.dumps(claim, indent=1))
    command = f"{CLAUDE} --allowedTools Read,Bash"
    done = subprocess.run(
        [sys.executable, "-I", str(HARNESS / "agent_wrap.py"), command],
        input=SOP_PROMPT,
        capture_output=True,
        text=True,
        cwd=work,
        timeout=TIMEOUT,
        env={**os.environ, "BENCH_LEDGER": str(run / "ledger.jsonl")},
    )
    (run / "stdout.txt").write_text(done.stdout)
    (run / "stderr.txt").write_text(done.stderr)
    return {"exit": done.returncode, "answer": envelope_answer(done.stdout)}


def run_aip(run: Path, claim: dict) -> dict:
    work = run / "work"
    shutil.copytree(
        PROCEDURE,
        work / "expense-review",
        ignore=shutil.ignore_patterns("aipr.toml", "__pycache__"),
    )
    (work / "inputs.json").write_text(json.dumps(inputs_for(claim)))
    shutil.copytree(AIP_CLONE / "skills" / "aip", work / ".claude" / "skills" / "aip")
    home, bindir = run / "aiphome", run / "bin"
    home.mkdir()
    bindir.mkdir()
    wrapper = bindir / "aip"
    wrapper.write_text(f'#!/bin/sh\nexec uv run --quiet --project {AIP_CLONE} aip "$@"\n')
    wrapper.chmod(0o755)
    env = {
        **os.environ,
        "BENCH_LEDGER": str(run / "ledger.jsonl"),
        "PATH": f"{bindir}:{os.environ['PATH']}",
        "AIP_HOME": str(home),
        "AIP_SERVER": "none",
        "AIP_CONFIG": str(run / "aipconfig.json"),
        "AIP_DECISION_MODEL": PROXY,
        "AIP_DECISION_MODEL_KEY": "local",
    }
    command = f'{CLAUDE} --allowedTools "Bash(aip:*)"'
    done = subprocess.run(
        [sys.executable, "-I", str(HARNESS / "agent_wrap.py"), command],
        input=AIP_PROMPT,
        capture_output=True,
        text=True,
        cwd=work,
        timeout=TIMEOUT,
        env=env,
    )
    (run / "stdout.txt").write_text(done.stdout)
    (run / "stderr.txt").write_text(done.stderr)
    run_files = sorted((home / "runs").glob("*.json")) if (home / "runs").exists() else []
    records = [json.loads(f.read_text()) for f in run_files]
    finished = [r for r in records if r.get("run", {}).get("status") == "done"]
    answer = finished[-1]["run"].get("result") if finished else None
    return {
        "exit": done.returncode,
        "answer": answer,
        "reported": envelope_answer(done.stdout),
        "run_files": [str(f) for f in run_files],
    }


def run_aipr(run: Path, claim: dict) -> dict:
    work = run / "work"
    shutil.copytree(
        PROCEDURE, work / "expense-review", ignore=shutil.ignore_patterns("__pycache__")
    )
    inner = os.environ.get("BENCH_AGENT_CMD", CLAUDE)
    agent = f"{sys.executable} -I {HARNESS / 'agent_wrap.py'} '{inner}'"
    done = subprocess.run(
        [
            "aipr",
            "run",
            str(work / "expense-review"),
            "--inputs",
            json.dumps(inputs_for(claim)),
            "--agent-cmd",
            agent,
            "--runs-dir",
            str(run / "runs"),
            "--aip-home",
            str(run / "aiphome"),
        ],
        capture_output=True,
        text=True,
        cwd=work,
        timeout=TIMEOUT,
        env={**os.environ, "BENCH_LEDGER": str(run / "ledger.jsonl")},
    )
    (run / "stdout.txt").write_text(done.stdout)
    (run / "stderr.txt").write_text(done.stderr)
    out = json.loads(done.stdout) if done.stdout.strip().startswith("{") else {}
    return {
        "exit": done.returncode,
        "answer": out.get("result"),
        "run_id": out.get("run_id"),
        "run_file": str(run / "runs" / f"{out.get('run_id')}.json") if out.get("run_id") else None,
    }


ARMS = {"sop": run_sop, "aip": run_aip, "aipr": run_aipr}


def main(arm: str, phase: str, case_set: str, case_id: str, rep: int) -> None:
    claim = load_cases(case_set)[case_id]
    run = BENCH / "out" / phase / arm / f"{case_id}-r{rep}"
    if run.exists():
        shutil.rmtree(run)
    run.mkdir(parents=True)
    (BENCH / "out" / "current_run.txt").write_text(f"{phase}/{arm}/{case_id}-r{rep}")
    started = time.time()
    result = ARMS[arm](run, claim)
    meta = {
        "arm": arm,
        "phase": phase,
        "case_set": case_set,
        "case": case_id,
        "rep": rep,
        "model": MODEL,
        "started": started,
        "seconds": round(time.time() - started, 3),
        **{k: v for k, v in result.items() if k != "answer"},
    }
    (run / "answer.json").write_text(json.dumps(result.get("answer"), indent=1))
    (run / "meta.json").write_text(json.dumps(meta, indent=1))
    print(
        json.dumps(
            {
                "arm": arm,
                "case": case_id,
                "rep": rep,
                "seconds": meta["seconds"],
                "exit": meta["exit"],
                "outcome": (result.get("answer") or {}).get("outcome"),
            }
        )
    )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]))
