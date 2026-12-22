"""Process adapters: the agent command and the scripts of a procedure folder."""

import json
import shlex
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from aipr.envelope import usage_of
from aipr.errors import AgentUnavailableError
from aipr.model import JsonObject
from aipr.ports import AgentReply, AgentRequest, PromptPort, ScriptResult, exit_reason
from aipr.resources import is_inside

AGENT_TIMEOUT_SECONDS = 600
SCRIPT_TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class SubprocessPrompt:
    """Runs the agent command (split with shlex, never a shell) with the prompt on stdin."""

    command: str
    cwd: Path | None = None

    def ask(self, prompt: str) -> str:
        try:
            done = subprocess.run(
                _words(self.command),
                input=prompt,
                cwd=self.cwd,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=AGENT_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            raise AgentUnavailableError(str(error)) from error
        return _answer_text(done)


def _words(command: str) -> list[str]:
    """The program of a command and its arguments; a ValueError when it names no program."""
    words = shlex.split(command)
    if not words:
        raise ValueError("the command is empty")
    return words


def _answer_text(done: "subprocess.CompletedProcess[str]") -> str:
    """What the agent printed; when it failed silently, its last stderr line, so the attempt
    log shows why (the text is no JSON object, so the attempt is still rejected and retried)."""
    if done.returncode == 0 or done.stdout.strip() or not done.stderr.strip():
        return done.stdout
    return exit_reason("the agent command", done.returncode, done.stderr)


@dataclass(frozen=True)
class PromptAgent:
    """The agent of a run on top of a prompt port: only the prompt goes out."""

    prompts: PromptPort

    def ask(self, request: AgentRequest) -> AgentReply:
        text = self.prompts.ask(request.prompt)
        return AgentReply(text=text, usage=usage_of(text))


@dataclass(frozen=True)
class SubprocessAgent:
    """An agent of a run that is a command, started once per question."""

    command: str

    def ask(self, request: AgentRequest) -> AgentReply:
        return PromptAgent(SubprocessPrompt(self.command)).ask(request)


@dataclass(frozen=True)
class SubprocessScripts:
    """Runs scripts of a procedure folder with the current interpreter."""

    folder: Path

    def interpreter_version(self) -> tuple[int, ...]:
        return tuple(sys.version_info[:3])

    def _resolved(self, argument: str) -> str:
        """A file of the procedure folder by its path from here; any other word as it is."""
        path = self.folder / argument
        try:
            found = is_inside(argument) and path.is_file()
        except OSError:  # a word too long to be a file name is no file
            found = False
        return str(path) if found else argument

    def run(self, script: str, payload: JsonObject, arguments: Sequence[str] = ()) -> ScriptResult:
        seconds = SCRIPT_TIMEOUT_SECONDS
        try:
            done = subprocess.run(
                [sys.executable, str(self.folder / script), *map(self._resolved, arguments)],
                input=json.dumps(payload),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=seconds,
                check=False,
            )
        except (OSError, ValueError) as error:
            return ScriptResult(ok=False, output=f"{script} did not run: {error}", exit_code=-1)
        except subprocess.TimeoutExpired as error:
            # Not error.timeout: after the pipes close it holds only the time that was left.
            return ScriptResult(
                ok=False,
                output=f"{script} did not run: {error}",
                exit_code=-1,
                timed_out=seconds,
            )
        return ScriptResult(
            ok=done.returncode == 0,
            output=done.stdout,
            exit_code=done.returncode,
            stderr=done.stderr,
        )
