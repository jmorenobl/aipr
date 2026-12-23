"""How a command that ends a run tells its outcome: one JSON object and an exit code."""

import json

from aipr import api
from aipr.cli.exits import EXIT_OK, EXIT_RUN_FAILED
from aipr.model import JsonObject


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


def report_run(result: api.RunResult) -> int:
    """Print how the run ended and return the exit code of the command."""
    print(_report(result))
    return EXIT_OK if result.status == "done" else EXIT_RUN_FAILED
