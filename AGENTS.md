# AGENTS.md

Guidance for coding agents (and people) working in this repository.

## What this is

`aipr` is an orchestrator-driven runner for procedures written in the Agent Instruction Protocol
(AIP) language 0.9, created by Zach Blumenfeld and Jim Webber (Neo4j). The orchestrator walks the
procedure graph itself, launches an agent CLI only at `Task_Agent` steps, and checks every answer
with verification gates before the run moves on. See [README.md](README.md) for the why.

## Source of truth

- **`features/*.feature` is the specification.** Each scenario has an ID tag (`@VAL-001`,
  `@RUN-005`…). Do not edit, delete or weaken scenarios to make tests pass. If a scenario looks
  wrong or contradicts another one, stop and report it.
- **`lictor.json`** holds the build conventions (`hints`) that the scenarios rely on: CLI
  signature, exit codes, how test agents work, message wording. Read it before writing code.
- This repo is built with [Lictor](https://github.com/jmorenobl/lictor). `lictor run` implements
  the scenarios; `lictor status` and `lictor report` show where it stands.

## Do not touch

- `features/` — the contract.
- `tests/fixtures/` — fixtures, including a verbatim copy of an AIP example under Apache-2.0.
- `pyproject.toml`, `uv.lock` — dependencies are decided by a person, not by an agent.
- `LICENSE`, `NOTICE`, the credits in `README.md`.

## Rules of the implementation

- **Python ≥3.12, standard library only** at runtime (`argparse`, `json`, `tomllib`,
  `subprocess`, `shlex`, `pathlib`, `urllib`). No LangGraph: a procedure is a finite state machine and the
  runner is a plain loop that writes the run file after every step.
- **CLI:** `aipr.cli:main(argv: list[str] | None = None) -> int`. Tests call it in-process.
- **Exit codes:** 0 ok · 1 invalid procedure · 2 run failed · 3 usage or invalid input.
- **Code lives in `src/aipr/`.** Keep the layers apart:
  - parsing and validation of `procedure.aip` and `aipr.toml` (no I/O beyond reading files)
  - the runner (state machine, run file)
  - step executors: script, agent, route
  - gates: type check → deterministic checks → judge, in that order; the judge runs only if
    every check passes
  - agent invocation (subprocess, prompt on stdin, JSON on stdout, the `claude -p --output-format
    json` envelope)
  - the CLI, which only parses arguments and prints
- **Messages** (diagnostics, rejection reasons, trace lines) are in English, follow the wording in
  the scenarios and `lictor.json`, and use the reference compiler's diagnostic codes
  (`missing_end`, `unknown_step`, `unreachable_step`, `unknown_key`, `missing_branch`,
  `missing_file`, `syntax_error`…). aipr's own codes are `unsupported` (for a step kind or a
  loop form aipr does not support yet), `unclosed_step`, `unsafe_path` and `invalid_config` (a
  value in `aipr.toml` with the wrong type or shape). No other code may be invented.

## Compatibility with AIP

- Read procedure folders exactly as AIP 0.9 does: `procedure.aip`, `assets/`, `references/`,
  `scripts/`. Keywords are case-insensitive and accept the documented aliases.
- Scripts get `{"state": ..., "assets": ..., "expects": ...}` on stdin and print one JSON object,
  the same contract as the reference runtime.
- Never put aipr-only configuration inside `procedure.aip`. It goes in `aipr.toml`, so the same
  procedure still runs on the reference runtime.
- To check what AIP itself does, read the language spec at
  [docs/language/spec.md](https://github.com/zach-blumenfeld/aip/blob/main/docs/language/spec.md)
  or run its compiler (`aip compile --check --json <folder>`). **Do not copy code from the AIP
  repository**: aipr is an independent implementation, and `NOTICE` says so.

## Safety

- `aipr make` writes only `procedure.aip`, `aipr.toml` and files under `assets/`,
  `references/` and `scripts/`. Reject absolute paths and `..`. Validate in a temporary
  directory and copy to `--out` only when the folder validates.
- Never overwrite a non-empty `--out` folder.
- Agent and judge commands are split with `shlex` and run without a shell.

## Commands

```bash
uv sync                                   # install
uv run pytest                             # acceptance + unit tests
uv run ruff check . && uv run ruff format --check .
uv run mypy src
lictor doctor                             # check the Lictor setup
lictor run                                # implement pending scenarios
```

## Commits

Small commits, one scenario or one refactor at a time, conventional style
(`feat: …`, `fix: …`, `refactor: …`, `test: …`), with the scenario ID when there is one
(`feat(RUN-005): retry rejected answers with the reason`).
