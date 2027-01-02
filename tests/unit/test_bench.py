import json
from collections.abc import Callable

import pytest

from aipr.benchmark.bench import ArmRun, check_reason, measure, run_bench, total_usage
from aipr.benchmark.benchreport import ArmReport, RunReport, RunUsage
from aipr.benchmark.skill import build_skill_prompt, read_skill_answer
from aipr.model import Field, Procedure, Step
from aipr.ports import ScriptResult


def _envelope(
    inp: int = 10, out: int = 5, cost: float = 0.5, turns: int = 2, result: str = "{}"
) -> str:
    return json.dumps(
        {
            "type": "result",
            "result": result,
            "usage": {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": 3},
            "total_cost_usd": cost,
            "num_turns": turns,
        }
    )


def _procedure() -> Procedure:
    return Procedure(
        "triage",
        (
            Step("begin", "start", produces=(Field("message", "string"),), next_step="classify"),
            Step(
                "classify",
                "agent",
                reads=("message",),
                produces=(Field("tone", "choice", labels=("angry", "calm")),),
                next_step="end",
            ),
            Step("end", "end", reads=("message", "tone")),
        ),
    )


def test_measure_reads_a_claude_envelope() -> None:
    assert measure(_envelope()) == RunUsage(10, 5, 3, 0, 0.5, 2)


@pytest.mark.parametrize(
    "output",
    [
        None,
        "plain",
        '{"type": "result"}',
        _envelope(cost=True),
        _envelope(turns=True),
        _envelope(turns=-1),
    ],
)
def test_measure_refuses_what_is_not_a_measured_envelope(output: str | None) -> None:
    assert measure(output) is None


def test_total_usage_of_no_calls_is_zero() -> None:
    assert total_usage([]) == RunUsage()


def test_total_usage_is_none_when_one_call_is_not_measured() -> None:
    assert total_usage([_envelope(), "plain"]) is None


def test_total_usage_sums_the_calls() -> None:
    assert total_usage([_envelope(), _envelope()]) == RunUsage(20, 10, 6, 0, 1.0, 4)


def test_check_reason_is_what_the_check_printed() -> None:
    assert check_reason(ScriptResult(ok=False, output=" bad \n", exit_code=1)) == "check: bad"


def test_check_reason_falls_back_to_the_exit_code() -> None:
    assert check_reason(ScriptResult(ok=False, output="", exit_code=4)) == "check: exit code 4"


def test_check_reason_is_none_when_the_check_passes() -> None:
    assert check_reason(ScriptResult(ok=True, output="")) is None


def _fixed(run: ArmRun) -> Callable[[], ArmRun]:
    return lambda: run


class _Ticks:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now


def test_bench_alternates_the_arms_and_times_each_run() -> None:
    order: list[str] = []

    def arm(name: str) -> Callable[[], ArmRun]:
        def execute() -> ArmRun:
            order.append(name)
            return ArmRun(True, "", {"a": 1}, (_envelope(),), run_id=name)

        return execute

    report = run_bench("p", 2, None, (arm("aipr"), arm("skill")), _Ticks(), None)
    assert order == ["aipr", "skill", "aipr", "skill"]
    assert [run.started_at for run in report.aipr.runs] == [1.0, 5.0]
    assert [run.seconds for run in report.skill.runs] == [1.0, 1.0]


def test_bench_failed_check_makes_a_completed_run_fail() -> None:
    done = ArmRun(True, "", {"a": 1}, ())
    report = run_bench(
        "p", 1, "c.py", (_fixed(done), _fixed(done)), _Ticks(), lambda _: "check: no"
    )
    assert report.aipr.runs[0].reason == "check: no"
    assert report.aipr.runs[0].result == {"a": 1}


def test_bench_does_not_check_a_run_that_did_not_complete() -> None:
    failed = ArmRun(False, "boom", None, ())

    def refuse(_result: object) -> str:
        raise AssertionError("the check must not run")

    report = run_bench("p", 1, "c.py", (_fixed(failed), _fixed(failed)), _Ticks(), refuse)
    assert report.skill.runs[0].reason == "boom"
    assert report.skill.runs[0].result is None


def _run(ok: bool, usage: RunUsage | None, decisions: int | None = None) -> RunReport:
    return RunReport(ok, None if ok else "why", 0.0, 2.0, 1, usage, None, decisions)


def test_summary_line_with_every_run_measured() -> None:
    arm = ArmReport("aipr", (_run(True, RunUsage(10, 4, 0, 0, 0.25, 1)),))
    assert arm.summary_line() == (
        "aipr: 1/1 succeeded, time median 2.0s mean 2.0s, per run: 1.0 agent calls, "
        "tokens in 10 out 4, cost $0.2500"
    )


def test_summary_line_with_some_runs_measured_and_decisions() -> None:
    arm = ArmReport("aipr", (_run(True, RunUsage(), 2), _run(False, None, 4)))
    assert arm.summary_line().endswith(
        "1.0 agent calls, 3.0 decisions, tokens in 0 out 0, cost $0.0000 (measured in 1 of 2 runs)"
    )


def test_summary_line_without_measured_runs() -> None:
    assert ArmReport("skill", (_run(True, None),)).summary_line().endswith("tokens n/a, cost n/a")


def test_failure_lines_number_the_runs_of_the_arm() -> None:
    arm = ArmReport("skill", (_run(True, None), _run(False, None)))
    assert arm.failure_lines() == ["skill run 2 failed: why"]


def test_json_of_a_run_leaves_out_the_keys_it_does_not_have() -> None:
    assert "decisions" not in _run(True, None).to_json()


def test_skill_prompt_lists_the_keys_end_reads() -> None:
    prompt = build_skill_prompt(_procedure(), "SRC", ["a.py", "procedure.aip"], {"message": "hi"})
    lines = prompt.splitlines()
    assert lines[0] == "Skill: triage"
    assert "Files: a.py, procedure.aip" in lines
    assert 'Inputs: {"message": "hi"}' in lines
    assert lines[-2:] == ["- message: string", "- tone: choice one of ['angry', 'calm']"]
    assert not any(line.startswith("Step: ") for line in lines)


def test_skill_answer_keeps_only_the_keys_end_reads() -> None:
    answer = read_skill_answer(_procedure(), '{"message": "hi", "tone": "calm", "extra": 1}')
    assert answer.result == {"message": "hi", "tone": "calm"}


def test_skill_answer_that_is_not_an_object_is_refused() -> None:
    assert read_skill_answer(_procedure(), "nope").reason == "the answer is not a JSON object"


def test_skill_answer_names_the_first_missing_key() -> None:
    assert read_skill_answer(_procedure(), '{"tone": "calm"}').reason == "missing key message"


def test_skill_answer_checks_labels() -> None:
    answer = read_skill_answer(_procedure(), '{"message": "hi", "tone": "furious"}')
    assert answer.reason == "tone: 'furious' is not one of the labels ['angry', 'calm']"


def test_skill_answer_reads_the_claude_envelope() -> None:
    raw = _envelope(result='```json\n{"message": "hi", "tone": "calm"}\n```')
    assert read_skill_answer(_procedure(), raw).result == {"message": "hi", "tone": "calm"}


def _with_object_and_list() -> Procedure:
    return Procedure(
        "p",
        (
            Step("begin", "start", next_step="decide"),
            Step("decide", "decide", produces=(Field("verdict", "decision"),), next_step="end"),
            Step("end", "end", reads=("verdict",)),
        ),
    )


def test_skill_answer_requires_an_object_for_a_decision_key() -> None:
    answer = read_skill_answer(_with_object_and_list(), '{"verdict": 3}')
    assert answer.reason == "verdict: 3 is not of type object"


def test_skill_answer_accepts_an_object_for_a_decision_key() -> None:
    assert read_skill_answer(_with_object_and_list(), '{"verdict": {}}').result == {"verdict": {}}
