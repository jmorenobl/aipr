# aipr — an orchestrator-driven runner for AIP procedures

> **Status:** experimental. Built spec-first with [Lictor](https://github.com/jmorenobl/lictor): the
> scenarios in [`features/`](features/) are the specification, and the code is generated and
> verified against them.

`aipr` runs procedures written in the **Agent Instruction Protocol (AIP)** language, created by
[Zach Blumenfeld](https://www.linkedin.com/in/zachblumenfeld) and Jim Webber at Neo4j. It is an
independent, experimental implementation that explores a different way of running the same
procedures. It is not affiliated with Neo4j or the AIP project.

## Credit where it is due

AIP is Zach Blumenfeld's and Jim Webber's work. If you want AIP itself, go there first:

- **AIP repository** (language, compiler, reference runtime, console, MCP server):
  [github.com/zach-blumenfeld/aip](https://github.com/zach-blumenfeld/aip)
- **Paper:** *AIP: A Graph Representation for Learning and Governing Agent Skills*,
  [arXiv:2606.04781](https://arxiv.org/abs/2606.04781)
- **Benchmark harness and run data:**
  [github.com/zach-blumenfeld/aip-skillbench](https://github.com/zach-blumenfeld/aip-skillbench)
- **Talk:** *Graph Programming*, AWS re:Invent 2026

aipr was written after reading Zach's post about that talk, because AIP shares its spirit with
what I was doing in Lictor: **do not trust the agent to follow instructions; make the harness
enforce them.**

## How aipr differs from the reference runtime

Both enforce the procedure. They put the control in different places, and they check different
things.

| | AIP reference runtime | aipr |
|---|---|---|
| **Who drives** | The agent calls `run` and `resume`; the runtime is a state machine that waits at each `Task_Agent` step. | The orchestrator walks the graph and launches the agent as a subprocess at each `Task_Agent` step. The agent never sees the whole procedure and never decides what runs next. |
| **Which agent** | Whoever calls the runtime: Claude Code over MCP, an SDK client, or `aip agent` (a chat model over an OpenAI-compatible endpoint). | Any agent CLI that reads a prompt on stdin and prints JSON: `claude -p`, `codex exec`, `opencode run`… with its own tools, and your subscription. |
| **What is checked** | The shape of the answer: keys, types, labels. | The shape first, then **verification gates** per step: deterministic checks, and an optional judge only if the checks pass. A rejected answer goes back to the agent with the reason. |
| **Scope** | The whole AIP 0.9 language, a catalog server, run records, audit queries and a console. | A subset of the language (see below), local run files and a trace. |

The gates come from Lictor's philosophy: deterministic checks as many as possible, an LLM judge
only for what needs judgement, and only after the deterministic checks pass.

## From a description to a procedure

`aipr make` turns a description in natural language into a procedure folder. An agent writes the
files and `aipr validate` judges them; the diagnostics go back to the agent until the folder
validates. It is the same loop as AIP's own `make_procedure`, with aipr's validator as the judge.
A procedure that validates is well formed; whether it does what you meant is still for a person
to review.

## Compatibility

aipr reads the same procedure folders as AIP 0.9 (`procedure.aip` plus `assets/`, `references/`
and `scripts/`), calls scripts with the same stdin/stdout JSON contract, and reuses the
reference compiler's diagnostic codes. The gates live in a separate `aipr.toml` beside
`procedure.aip`, so a procedure stays portable: the reference runtime ignores that file.

Supported today: `Start`, `Task_Agent`, `Execute`, `Route` and `End`, named strings, the header
clauses, keyword aliases and case-insensitive keywords. Not yet: `Decide`, `Aggregate`, `For` and
`Loop`, which aipr reports as `unsupported`.

The compatibility fixture in [`tests/fixtures/aip/`](tests/fixtures/aip/) is the
`billing-support-agent` example from the AIP repository, copied unchanged under the Apache
License 2.0 (see [`NOTICE`](NOTICE)).

## Commands

```bash
aipr make "<description>" --out <folder> --agent-cmd "claude -p --output-format json" [--context FILE]
aipr validate <folder> [--json]          # check a procedure
aipr graph <folder> [--format mermaid]   # steps, their kind and their flow
aipr run <folder> --inputs JSON --agent-cmd "claude -p --output-format json" [--max-attempts N]
aipr trace <run_id> [--step NAME] [--json]
```

Verification gates for a step, in `aipr.toml`:

```toml
[steps.reply]
checks = ["scripts/check_reply.py"]        # stdin: {"state": ..., "output": ...}; exit 0 passes
judge = "claude -p --output-format json"   # optional; answers {"pass": bool, "reason": str}
criteria = "The reply follows the refund policy and promises nothing it does not cover."
max_attempts = 3
```

## Roadmap

1. The MVP in `features/`: `make`, `validate`, `graph`, `run` with gates, `trace`.
2. `aipr bench`: the same procedure run N times by aipr and by an agent following it as a plain
   skill, comparing success, time and tokens.
3. `Decide`, `Aggregate`, `For` and `Loop`.
4. Writing runs in the reference runtime's record format, so they show up in the AIP console.

## License

Apache License 2.0, the same as AIP. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
