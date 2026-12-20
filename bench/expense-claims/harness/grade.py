# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Grade a phase: read every run under out/<phase>/<arm>/<case>-r<rep>/ and report, per arm,
traceability, reproducibility, accuracy, driving and cost. Writes out/<phase>/report.json and prints
a summary. Usage: python -I grade.py <phase>
"""

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BENCH, HARD, JUDGMENT, VIOLATIONS, hard_failures, inputs_for, load_cases  # noqa: E402

sys.path.insert(0, str(BENCH / "expense-review" / "scripts"))
from check_messages import check as check_messages  # noqa: E402

NUMERIC = (
    "H1",
    "H2",
    "H3",
    "H4",
    "H5",
    "H6",
    "H9",
    "H10",
    "H12",
)  # rules with a figure behind them
TRUTH = json.loads((BENCH / "truth" / "truth.json").read_text())
LABELS = {
    **json.loads((BENCH / "truth" / "labels_dev_mine.json").read_text()),
    **json.loads((BENCH / "truth" / "labels_test_mine.json").read_text()),
}
ALL_CASES = {**load_cases("dev"), **load_cases("test"), **load_cases("perturb")}


def wilson(k: int, n: int) -> list[float] | None:
    if n == 0:
        return None
    z, p = 1.96, k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 3), round(centre + half, 3)]


def rate(flags: list[bool]) -> dict:
    return {
        "k": sum(flags),
        "n": len(flags),
        "rate": round(sum(flags) / len(flags), 3) if flags else None,
        "ci95": wilson(sum(flags), len(flags)),
    }


def correct(answer: dict | None, truth: dict) -> dict[str, bool]:
    a = answer or {}
    return {
        "outcome": a.get("outcome") == truth["outcome"],
        "failed_rules": a.get("failed_rules") == truth["failed_rules"],
        "missing": sorted(map(str, a.get("missing") or [])) == sorted(truth["missing"]),
    }


def rule_truth(case: str) -> dict[str, str]:
    """pass/fail per rule; n/a for J when a hard rule fails."""
    base = case[2:] if case.startswith("p-") else case
    failed, _ = hard_failures(ALL_CASES[case])
    verdicts = {r: ("fail" if r in failed else "pass") for r in HARD}
    labels = LABELS.get(base)
    for r in JUDGMENT:
        verdicts[r] = "n/a" if failed else ("pass" if labels[r] else "fail")
    return verdicts


def decide_from_checks(checks: dict) -> dict:
    """Apply the policy's decision table to an arm's own rule verdicts."""
    failed = [r for r in HARD if checks.get(r) == "fail"]
    if VIOLATIONS & set(failed):
        return {"outcome": "reject", "failed_rules": failed}
    if failed:
        return {"outcome": "return", "failed_rules": failed}
    failed_j = [r for r in JUDGMENT if checks.get(r) == "fail"]
    return {"outcome": "escalate" if failed_j else "approve", "failed_rules": failed_j}


def record_of(run: Path, meta: dict) -> dict:
    """Rule verdicts, evidence, step sequence and d3 probabilities, from each arm's own record."""
    if meta["arm"] == "sop":
        answer = json.loads((run / "answer.json").read_text()) or {}
        checks = answer.get("rule_checks") or {}
        verdicts = {
            r: str((checks.get(r) or {}).get("verdict", "")).lower() for r in HARD + JUDGMENT
        }
        evidence = all((checks.get(r) or {}).get("figure") not in (None, "") for r in NUMERIC)
        return {"verdicts": verdicts, "evidence": evidence, "steps": None, "noul": {}}
    if meta["arm"] == "aipr":
        trace = (
            json.loads(Path(meta["run_file"]).read_text())["trace"] if meta.get("run_file") else []
        )
        entries = [
            {
                "step": e["step"],
                "result": e.get("result") or {},
                "resolutions": e.get("resolutions"),
            }
            for e in trace
        ]
    else:
        files = meta.get("run_files") or []
        done = [json.loads(Path(f).read_text())["run"] for f in files]
        done = [r for r in done if r.get("status") == "done"] or done
        entries = [
            {"step": h["step"], "result": h.get("result") or {}}
            for h in (done[-1]["history"] if done else [])
        ]
    verdicts: dict[str, str] = {}
    noul: dict[str, float] = {}
    evidence = False
    for e in entries:
        if e["step"] == "check_hard":
            hard = e["result"].get("hard_checks") or {}
            verdicts.update({r: ("pass" if hard[r]["pass"] else "fail") for r in hard})
            evidence = all(hard[r].get("figure") for r in NUMERIC if r in hard)
    judged = [e for e in entries if e["step"] == "judge_rule"]
    for index, e in enumerate(judged):
        p = (e["result"].get("verdict") or e["result"]).get("holds", {}).get("noul")
        if p is None:
            continue
        noul[JUDGMENT[index]] = p
        verdicts[JUDGMENT[index]] = "pass" if p > 0.75 else "fail"
    if not judged:
        for e in entries:
            if e.get("resolutions"):
                for index, res in enumerate(e["resolutions"]["all_hold"]):
                    noul[JUDGMENT[index]] = res["probability"]
                    verdicts[JUDGMENT[index]] = "pass" if res["probability"] > 0.75 else "fail"
    for r in JUDGMENT:
        verdicts.setdefault(r, "n/a")
    steps = [e["step"] for e in entries if e["step"] not in ("judge_each",)]
    return {"verdicts": verdicts, "evidence": evidence, "steps": steps, "noul": noul}


def driving(run: Path, meta: dict) -> dict:
    if meta["arm"] != "aip":
        return {}
    files = meta.get("run_files") or []
    runs = [json.loads(Path(f).read_text())["run"] for f in files]
    started = len(runs)
    done = [r for r in runs if r.get("status") == "done"]
    paused = [r for r in runs if r.get("status") == "paused"]
    first = done[-1]["history"][0] if done and done[-1].get("history") else {}
    want = inputs_for(ALL_CASES[meta["case"]])
    intact = first.get("input") == want if "input" in first else None
    reported = meta.get("reported")
    if isinstance(reported, dict) and isinstance(reported.get("result"), dict):
        reported = reported["result"]
    answer = json.loads((run / "answer.json").read_text())
    agrees = (
        None
        if reported is None or answer is None
        else all(reported.get(k) == answer.get(k) for k in ("outcome", "failed_rules", "missing"))
    )
    return {
        "runs_started": started,
        "done": bool(done),
        "left_paused": len(paused),
        "inputs_intact": intact,
        "report_matches_record": agrees,
    }


def gate_attempts(meta: dict) -> int | None:
    if meta["arm"] != "aipr" or not meta.get("run_file"):
        return None
    for e in json.loads(Path(meta["run_file"]).read_text())["trace"]:
        if e["step"] == "write_messages":
            return e.get("attempts")
    return None


def ledger(run: Path) -> dict:
    lines = (
        [json.loads(line) for line in (run / "ledger.jsonl").read_text().splitlines()]
        if (run / "ledger.jsonl").exists()
        else []
    )
    costs = [x["cost_usd"] for x in lines if x.get("cost_usd") is not None]
    return {
        "agent_calls": len(lines),
        "turns": sum(x.get("num_turns") or 0 for x in lines),
        "cost_usd": round(sum(costs), 5) if costs else None,
    }


def main(phase: str) -> None:
    root = BENCH / "out" / phase
    rows = []
    for meta_file in sorted(root.glob("*/*/meta.json")):
        run = meta_file.parent
        meta = json.loads(meta_file.read_text())
        answer = json.loads((run / "answer.json").read_text())
        truth = TRUTH[meta["case"]]
        rec = record_of(run, meta)
        want_rules = rule_truth(meta["case"])
        applicable = [r for r in HARD + JUDGMENT if want_rules[r] != "n/a"]
        row = {
            **{k: meta[k] for k in ("arm", "case", "case_set", "rep", "seconds", "exit")},
            "answered": answer is not None,
            "outcome": (answer or {}).get("outcome"),
            "failed": (answer or {}).get("failed_rules"),
            "correct": correct(answer, truth),
            "clean_escalated": truth["outcome"] == "approve"
            and (answer or {}).get("outcome") == "escalate",
            "coverage": all(rec["verdicts"].get(r) in ("pass", "fail") for r in applicable),
            "rule_accuracy": {r: rec["verdicts"].get(r) == want_rules[r] for r in applicable},
            "self_consistent": (
                decide_from_checks(rec["verdicts"])
                == {k: (answer or {}).get(k) for k in ("outcome", "failed_rules")}
            ),
            "evidence": rec["evidence"],
            "messages_valid": answer is not None
            and not check_messages((answer or {}).get("failed_rules") or [], answer or {}),
            "steps": rec["steps"],
            "noul": rec["noul"],
            "driving": driving(run, meta),
            "gate_attempts": gate_attempts(meta),
            **ledger(run),
        }
        rows.append(row)
    report = summarise(rows)
    (root / "report.json").write_text(json.dumps({"rows": rows, "summary": report}, indent=1))
    print(json.dumps(report, indent=1))


def summarise(rows: list[dict]) -> dict:
    by_arm: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_arm[r["arm"]].append(r)
    out = {}
    for arm, rs in by_arm.items():
        groups: dict[str, list[dict]] = defaultdict(list)
        for r in rs:
            groups[r["case"]].append(r)
        repeated = [g for g in groups.values() if len(g) > 1]
        same = lambda g, f: len({json.dumps(f(r)) for r in g}) == 1  # noqa: E731
        costs = [r["cost_usd"] for r in rs if r["cost_usd"] is not None]
        drv = [r["driving"] for r in rs if r["driving"]]
        out[arm] = {
            "runs": len(rs),
            "accuracy": {
                k: rate([r["correct"][k] for r in rs])
                for k in ("outcome", "failed_rules", "missing")
            },
            "all_three_correct": rate([all(r["correct"].values()) for r in rs]),
            "clean_escalated": rate(
                [r["clean_escalated"] for r in rs if TRUTH[r["case"]]["outcome"] == "approve"]
            ),
            "traceability": {
                "coverage": rate([r["coverage"] for r in rs]),
                "self_consistent": rate([r["self_consistent"] for r in rs]),
                "evidence": rate([r["evidence"] for r in rs]),
                "rule_accuracy": rate([v for r in rs for v in r["rule_accuracy"].values()]),
            },
            "reproducibility": {
                "cases_with_repeats": len(repeated),
                "same_outcome": rate(
                    [same(g, lambda r: (r["outcome"], r["failed"])) for g in repeated]
                ),
                "same_steps": rate([same(g, lambda r: r["steps"]) for g in repeated])
                if arm != "sop"
                else None,
            },
            "messages_valid": rate([r["messages_valid"] for r in rs]),
            "driving": {
                k: rate(
                    [
                        bool(d[k]) if k != "runs_started" else d[k] == 1
                        for d in drv
                        if d.get(k) is not None
                    ]
                )
                for k in ("done", "runs_started", "inputs_intact", "report_matches_record")
            }
            if drv
            else None,
            "gate_first_attempt": rate(
                [r["gate_attempts"] == 1 for r in rs if r["gate_attempts"] is not None]
            )
            if arm == "aipr"
            else None,
            "cost_usd_mean": round(sum(costs) / len(costs), 4) if costs else None,
            "cost_usd_total": round(sum(costs), 4) if costs else None,
            "seconds_mean": round(sum(r["seconds"] for r in rs) / len(rs), 1),
            "agent_calls_mean": round(sum(r["agent_calls"] for r in rs) / len(rs), 2),
            "turns_mean": round(sum(r["turns"] for r in rs) / len(rs), 2),
        }
    return out


if __name__ == "__main__":
    main(sys.argv[1])
