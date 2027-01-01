"""aipr bench: compare aipr with a plain skill run."""

import argparse
import json
from dataclasses import replace
from pathlib import Path

from aipr import api
from aipr.adapters import SubprocessScripts, UrllibDecisionClient, clock
from aipr.adapters.counting import CallLog, CountingAgent, CountingDecisions
from aipr.adapters.processes import PromptAgent, SubprocessPrompt
from aipr.adapters.workspace import copy_procedure, relative_files
from aipr.benchmark.bench import ArmExecutor, ArmRun, Check, check_reason, run_bench
from aipr.benchmark.skill import build_skill_prompt, read_skill_answer
from aipr.cli.exits import EXIT_OK
from aipr.cli.options import Command, add_run_options, at_least_one, command_line, inputs_of
from aipr.cli.wiring import prepared_store, run_options, run_ports
from aipr.errors import AgentUnavailableError, UsageError
from aipr.execution.executors import refuse_missing_inputs
from aipr.model import JsonObject, Procedure

DEFAULT_REPEAT = 5


def _configure(parser: argparse.ArgumentParser) -> None:
    add_run_options(parser, agent_required=True)
    parser.add_argument("--skill-cmd", type=command_line)
    parser.add_argument("--repeat", type=at_least_one("--repeat"), default=DEFAULT_REPEAT)
    parser.add_argument("--check")
    parser.add_argument("--json", action="store_true")


def _failure_reason(result: api.RunResult) -> str:
    return result.failure.message if result.failure is not None else ""


def _refuse_pausing(loaded: api.LoadedProcedure, ports: api.RunPorts) -> None:
    pausing = api.first_pausing_step(loaded, ports)
    if pausing is not None:
        raise UsageError(
            f"aipr bench runs only procedures that cannot pause: step {pausing} pauses"
        )


def _aipr_arm(
    args: argparse.Namespace,
    loaded: api.LoadedProcedure,
    inputs: JsonObject,
    ports: api.RunPorts,
) -> ArmExecutor:
    has_decide = any(step.kind == "decide" for step in api.content_of(loaded).procedure.steps)

    def execute() -> ArmRun:
        log = CallLog()

        def counted(command: str) -> PromptAgent:
            return PromptAgent(CountingAgent(SubprocessPrompt(command), log))

        counting = replace(
            ports,
            agent=counted(args.agent_cmd),
            decisions=CountingDecisions(UrllibDecisionClient(), log),
            judge_for=counted,
        )
        run = api.run(loaded, inputs, counting, run_options(args, record_times=False))
        return ArmRun(
            run.status == "done",
            _failure_reason(run),
            run.result,
            tuple(log.outputs),
            run_id=run.run_id,
            decisions=log.decisions if has_decide else None,
        )

    return execute


def _skill_arm(args: argparse.Namespace, procedure: Procedure, inputs: JsonObject) -> ArmExecutor:
    source = (args.folder / "procedure.aip").read_text(encoding="utf-8")
    command = args.skill_cmd or args.agent_cmd

    def execute() -> ArmRun:
        log = CallLog()
        with copy_procedure(args.folder) as copy:
            agent = CountingAgent(SubprocessPrompt(command, copy), log)
            prompt = build_skill_prompt(procedure, source, relative_files(copy), inputs)
            try:
                raw = agent.ask(prompt)
            except AgentUnavailableError as error:
                return ArmRun(False, str(error), None, tuple(log.outputs), answer="")
        answer = read_skill_answer(procedure, raw)
        return ArmRun(
            answer.result is not None, answer.reason, answer.result, tuple(log.outputs), answer=raw
        )

    return execute


def _check(path: str | None, inputs: JsonObject) -> Check | None:
    if path is None:
        return None
    if not Path(path).is_file():
        raise UsageError(f"check {path} is not a file")
    scripts = SubprocessScripts(Path())

    def run_check(result: JsonObject) -> str | None:
        return check_reason(scripts.run(path, {"inputs": inputs, "result": result}))

    return run_check


def _execute(args: argparse.Namespace) -> int:
    inputs = inputs_of(args)
    loaded = api.load(args.folder)
    procedure = api.content_of(loaded).procedure
    ports = run_ports(args, prepared_store(args))
    _refuse_pausing(loaded, ports)
    refuse_missing_inputs(procedure.steps[0], inputs)
    check = _check(args.check, inputs)
    report = run_bench(
        procedure.name,
        args.repeat,
        args.check,
        (
            _aipr_arm(args, loaded, inputs, ports),
            _skill_arm(args, procedure, inputs),
        ),
        clock.monotonic,
        check,
    )
    print(json.dumps(report.to_json()) if args.json else report.to_text())
    return EXIT_OK


COMMAND = Command("compare aipr with a plain skill run", _configure, _execute)
