"""aipr run: run a procedure folder."""

import argparse
from pathlib import Path

from aipr import api
from aipr.adapters import clock
from aipr.adapters.aiphome import AipHomeStore
from aipr.cli.options import Command, add_run_options, inputs_of
from aipr.cli.report import run_exit_code, run_report
from aipr.cli.wiring import prepared_store, run_options, run_ports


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


def _execute(args: argparse.Namespace) -> int:
    result = _run(args)
    print(run_report(result))
    return run_exit_code(result)


COMMAND = Command("run a procedure folder", _configure, _execute)
