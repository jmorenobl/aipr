"""How a command that ends a run tells its outcome: one JSON object and an exit code."""

import json

from aipr import api
from aipr.cli.exits import EXIT_OK, EXIT_PAUSED, EXIT_RUN_FAILED
from aipr.model import JsonObject


def _report(result: api.RunResult) -> str:
    done = result.status == "done"
    report: JsonObject = {"run_id": result.run_id, "done": done}
    if done:
        report["result"] = result.result
    elif result.pause is not None:
        report["pause"] = result.pause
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
    if result.status == "done":
        return EXIT_OK
    return EXIT_PAUSED if result.status == "paused" else EXIT_RUN_FAILED
