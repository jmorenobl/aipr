"""Process adapters: the agent command and the scripts of a procedure folder."""

import json
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from aipr.errors import StepFailedError
from aipr.model import JsonObject
from aipr.ports import ScriptResult

AGENT_TIMEOUT_SECONDS = 600
SCRIPT_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class SubprocessAgent:
    """Runs the agent command (split with shlex, never a shell) with the prompt on stdin."""

    command: str
    cwd: Path | None = None

    def ask(self, prompt: str) -> str:
        try:
            done = subprocess.run(
                shlex.split(self.command),
                input=prompt,
                cwd=self.cwd,
                capture_output=True,
                text=True,
                timeout=AGENT_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise StepFailedError("agent", f"the agent command did not run: {error}") from error
        return done.stdout


@dataclass(frozen=True)
class SubprocessScripts:
    """Runs scripts of a procedure folder with the current interpreter."""

    folder: Path

    def interpreter_version(self) -> tuple[int, ...]:
        return tuple(sys.version_info[:3])

    def run(self, script: str, payload: JsonObject) -> ScriptResult:
        try:
            done = subprocess.run(
                [sys.executable, str(self.folder / script)],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                timeout=SCRIPT_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            return ScriptResult(False, f"{script} did not run: {error}", -1)
        return ScriptResult(done.returncode == 0, done.stdout, done.returncode, done.stderr)
