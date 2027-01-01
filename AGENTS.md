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
- `tests/architecture/` — the architecture rules as tests. Protected in `lictor.json`
  (`paths.protected`, each file in `blind_spots.accepted`): a run never changes them. A rule
  changes in a commit of its own, outside a run.
- `pyproject.toml`, `uv.lock` — dependencies are decided by a person, not by an agent.
- `LICENSE`, `NOTICE`, the credits in `README.md`.

## Rules of the implementation

- **Python ≥3.12, standard library only** at runtime (`argparse`, `json`, `tomllib`,
  `subprocess`, `shlex`, `pathlib`, `urllib`). No LangGraph: a procedure is a finite state machine and the
  runner is a plain loop that writes the run file after every step.
- **CLI:** `aipr.cli:main(argv: list[str] | None = None) -> int`. Tests call it in-process.
- **Exit codes:** 0 ok · 1 invalid procedure · 2 run failed · 3 usage or invalid input · 4 run paused.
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
  the scenarios and `lictor.json`, and use the diagnostic codes the AIP 0.9 spec names
  (`missing_end`, `unknown_step`, `unreachable_step`, `unknown_key`, `missing_branch`,
  `missing_file`, `syntax_error`…) for the cases it names. aipr's own codes are `unsupported`
  (valid AIP that aipr does not run yet: today an interpreter other than python in `Requires`,
  a `Command` that is not `python <its Run_Script> <arguments>` and a prompt file or an asset
  that is not UTF-8 text; text that is not AIP is a
  `syntax_error`, never `unsupported`), `unclosed_step`,
  `unsafe_path` and `invalid_config` (a value in `aipr.toml` with the wrong type or shape). A
  new aipr code is allowed only for something that is aipr's own (gates, `aipr.toml`, the CLI),
  with a scenario that fixes it and an entry in `docs/interpretations.md`; never as a new name
  for a case the spec already names.
  The code of a failed run (`aipr run`, the run file, `trace`) is the one `runtime.md` names,
  or the reference runtime's name where `runtime.md` names none (`invalid_input`,
  `script_failed`, `requires_unmet`), never a new aipr code.

## Compatibility with the AIP language

aipr is compatible with the AIP 0.9 language, not with the reference tool: the same procedure
means the same thing in both. The spec is pinned at AIP commit `fc820df`;
`docs/interpretations.md` says which documents are normative and records every decision where
the spec is silent.

- Read procedure folders as the AIP 0.9 spec defines them: `procedure.aip`, `assets/`,
  `references/`, `scripts/`. Keywords are case-insensitive and accept the documented aliases.
- Scripts get `{"state": ..., "assets": ..., "expects": ...}` on stdin and print one JSON object,
  as the spec defines it: what the step read, as it is, answers included as answer objects.
- Never put aipr-only configuration inside `procedure.aip`. It goes in `aipr.toml`, so the same
  procedure still runs on any AIP runtime.
- To settle a doubt, read the language spec
  ([docs/language/spec.md](https://github.com/zach-blumenfeld/aip/blob/main/docs/language/spec.md))
  and the parts of `docs/language/runtime.md` on the state, the result and failures. The
  reference tool (`aip compile --check --json`, `aip run`) is a witness to check by hand where
  the spec is silent, never an oracle: a scenario follows the spec, and a decision where the
  spec is silent goes to `docs/interpretations.md`. **Do not copy code from the AIP
  repository**: aipr is an independent implementation, and `NOTICE` says so.

## Safety

- `aipr make` writes only `procedure.aip`, `aipr.toml` and files under `assets/`,
  `references/` and `scripts/`. Reject absolute paths and `..`. Validate in a temporary
  directory and copy to `--out` only when the folder validates. A caller of the library can
  narrow those directories.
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
