"""aipr run: run a procedure folder."""

import argparse
import json
from pathlib import Path

from aipr import api
from aipr.adapters import clock
from aipr.adapters.aiphome import AipHomeStore
from aipr.cli.exits import EXIT_OK, EXIT_RUN_FAILED
from aipr.cli.options import Command, add_run_options, inputs_of
from aipr.cli.wiring import prepared_store, run_options, run_ports
from aipr.model import JsonObject


def _configure(parser: argparse.ArgumentParser) -> None:
    add_run_options(parser)
    parser.add_argument("--aip-home", type=Path)


def _run(args: argparse.Namespace) -> api.RunResult:
    inputs = inputs_of(args)
    loaded = api.load(args.folder)
    store = prepared_store(args)
    ports = run_ports(args, store)
    if args.aip_home is None:
        return api.run(loaded, inputs, ports, run_options(args, record_times=False))
    home = AipHomeStore(args.aip_home)
    home.prepare()
    created = clock.now()
    result = api.run(loaded, inputs, ports, run_options(args, record_times=True))
    record = api.aip_record(
        loaded,
        store.load(result.run_id),
        workdir=str(Path.cwd().resolve()),
        created=created,
        finished=clock.now(),
    )
    home.save(result.run_id, record)
    return result


def _report(result: api.RunResult) -> str:
    done = result.status == "done"
    report: JsonObject = {"run_id": result.run_id, "done": done}
    if done:
        report["result"] = result.result
    elif result.failure is not None:
        failure = result.failure
        report |= {
            "failed_step": failure.step or failure.loop or "",
            "reason": failure.message,
            "code": failure.code,
        }
    return json.dumps(report)


def _execute(args: argparse.Namespace) -> int:
    result = _run(args)
    print(_report(result))
    return EXIT_OK if result.status == "done" else EXIT_RUN_FAILED


COMMAND = Command("run a procedure folder", _configure, _execute)
