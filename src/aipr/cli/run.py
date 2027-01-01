"""aipr run: run a procedure folder."""

import argparse
from pathlib import Path

from aipr import api
from aipr.adapters import clock
from aipr.adapters.aiphome import AipHomeStore
from aipr.cli.options import Command, add_run_options, inputs_of
from aipr.cli.report import report_run
from aipr.cli.wiring import prepared_store, run_options, run_ports
from aipr.errors import UsageError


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
    pausing = api.first_pausing_step(loaded, ports)
    if pausing is not None:
        raise UsageError(f"--aip-home records only runs that cannot pause: step {pausing} pauses")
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
    return report_run(_run(args))


COMMAND = Command("run a procedure folder", _configure, _execute)
