# aipr — an orchestrator-driven runner for AIP procedures

[![CI](https://github.com/jmorenobl/aipr/actions/workflows/ci.yml/badge.svg)](https://github.com/jmorenobl/aipr/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)
![Runtime dependencies: none](https://img.shields.io/badge/runtime%20deps-none-brightgreen.svg)
[![Built with Lictor](https://img.shields.io/badge/built%20with-Lictor-6f42c1.svg)](https://github.com/jmorenobl/lictor)

> **Status:** experimental. Built spec-first with [Lictor](https://github.com/jmorenobl/lictor): the
> scenarios in [`features/`](features/) are the specification, and the code is generated and
> verified against them.

`aipr` runs procedures written in the **Agent Instruction Protocol (AIP)** language, created by
[Zach Blumenfeld](https://www.linkedin.com/in/zachblumenfeld) and Jim Webber at Neo4j. It is an
independent, experimental implementation that explores a different way of running the same
procedures. It is not affiliated with Neo4j or the AIP project.

**The idea in one line:** the agent never sees the whole procedure and never decides what runs
next. aipr walks the graph, calls the agent only where a step needs one, and checks every answer
before the run moves on.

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

## See it run

The [`billing-support-agent`](tests/fixtures/aip/billing-support-agent/) example from the AIP
repository, unchanged: an agent classifies a customer message, angry customers get a tier-2
ticket from a script, calm ones get a reply drafted by the agent.

```console
$ aipr graph billing-support-agent --format mermaid
```

```mermaid
flowchart TD
    start --> triage
    triage --> by_tone
    by_tone -->|angry| escalate
    by_tone -->|calm| reply
    escalate --> End
    reply --> End
    End([end])
```

```console
$ aipr run billing-support-agent \
    --inputs '{"message": "Third overcharge this year. Fix it or I cancel."}' \
    --agent-cmd "claude -p --output-format json"
{"run_id": "ac4c16d6ce1e", "done": true, "result": {"message": "Third overcharge this year. Fix it or I cancel.", "ticket_id": 7404, "queue": "tier2"}}
```

Every step is recorded. Here the agent first answered with a label the procedure does not
declare; aipr rejected it, sent the reason back, and the second answer went through:

```console
$ aipr trace ac4c16d6ce1e
start start ok attempts=1
triage agent ok attempts=2
by_tone route ok attempts=1
escalate script ok attempts=1
end end ok attempts=1

$ aipr trace ac4c16d6ce1e --step triage
triage agent ok attempts=2
  attempt 1: {"billing": true, "tone": "furious"} rejected: tone: 'furious' is not one of the labels ['angry', 'calm']
  attempt 2: {"billing": true, "tone": "angry"} accepted
```

## How it works

```mermaid
flowchart LR
    P["procedure.aip<br/>+ aipr.toml"] --> O{{"aipr<br/>orchestrator"}}
    O -- "Task_Agent:<br/>prompt on stdin" --> A["agent CLI<br/>claude -p · codex exec · opencode run"]
    A -- "JSON answer" --> G["gates<br/>1. type check<br/>2. deterministic checks<br/>3. judge (optional)"]
    G -- "rejected:<br/>the reason goes back" --> A
    G -- "accepted" --> O
    O -- "Execute" --> S["scripts/*.py"]
    O -- "Route" --> O
    O -- "after every step" --> R[("run file")]
```

- **The orchestrator drives.** It is a plain loop over a finite state machine. `Execute` steps run
  scripts, `Route` steps branch on a value, and only `Task_Agent` steps launch an agent.
- **Any agent CLI works** if it reads a prompt on stdin and prints JSON, with its own tools and
  your own subscription. The `claude -p --output-format json` envelope is understood, and so is
  JSON wrapped in a markdown code block.
- **Gates run in order:** the answer's shape (keys, types, labels), then your deterministic
  checks, then an LLM judge only if every check passed. Deterministic first, judgement last.
- **Every step is written to a run file**, so `aipr trace` can show what each attempt answered and
  why it was accepted or rejected.

## How aipr differs from the reference runtime

Both enforce the procedure. They put the control in different places, and they check different
things.

| | AIP reference runtime | aipr |
|---|---|---|
| **Who drives** | The agent calls `run` and `resume`; the runtime is a state machine that waits at each `Task_Agent` step. | The orchestrator walks the graph and launches the agent as a subprocess at each `Task_Agent` step. The agent never sees the whole procedure and never decides what runs next. |
| **Which agent** | Whoever calls the runtime: Claude Code over MCP, an SDK client, or `aip agent` (a chat model over an OpenAI-compatible endpoint). | Any agent CLI that reads a prompt on stdin and prints JSON: `claude -p`, `codex exec`, `opencode run`… with its own tools, and your subscription. |
| **What is checked** | The shape of the answer: keys, types, labels. | The shape first, then **verification gates** per step: deterministic checks, and an optional judge only if the checks pass. A rejected answer goes back to the agent with the reason. |
| **Scope** | The whole AIP 0.9 language, a catalog server, run records, audit queries and a console. | A subset of the language (see below), local run files, a trace, and an export of runs the AIP console can read (frozen). |

The gates come from Lictor's philosophy: deterministic checks as many as possible, an LLM judge
only for what needs judgement, and only after the deterministic checks pass.

## Install

```bash
uv tool install git+https://github.com/jmorenobl/aipr   # or: pipx install git+https://…
aipr --help
```

Python 3.12 or later. aipr uses only the standard library at runtime.

## Commands

```bash
aipr validate <folder> [--json]          # check a procedure; codes follow the AIP 0.9 spec
aipr graph <folder> [--format mermaid]   # steps, their kind and their flow
aipr run <folder> --inputs JSON --agent-cmd CMD [--runs-dir DIR] [--max-attempts N] [--aip-home DIR]
aipr trace <run_id> [--runs-dir DIR] [--step NAME] [--json]
aipr make "<description>" --out <folder> --agent-cmd CMD [--context FILE]... [--max-attempts N]
aipr bench <folder> --inputs JSON --agent-cmd CMD [--skill-cmd CMD] [--repeat N] [--check SCRIPT] [--json]
```

Exit codes: `0` ok · `1` invalid procedure · `2` the run failed · `3` usage error or invalid input.

### Verification gates

Gates for a step live in `aipr.toml`, beside `procedure.aip`:

```toml
[steps.reply]
checks = ["scripts/check_reply.py"]        # stdin: {"state": ..., "output": ...}; exit 0 passes
judge = "claude -p --output-format json"   # optional; answers {"pass": bool, "reason": str}
criteria = "The reply follows the refund policy and promises nothing it does not cover."
max_attempts = 3
```

A check that fails prints its reason, and that reason goes back to the agent like a type error.

### Runs in the AIP console

With `--aip-home DIR`, `aipr run` also writes the run as the AIP reference runtime records it,
in `DIR/runs/<run_id>.json`, once the run is done or has failed. `aip runs` reads it, and so
does the AIP console started on the procedure folder:

```console
$ aipr run billing-support-agent --inputs '{"message": "..."}' \
    --agent-cmd "claude -p --output-format json" --aip-home ~/aip-runs
$ AIP_HOME=~/aip-runs npx aip-console billing-support-agent
```

The record names the folder and the working folder by their absolute paths and carries the
same bundle id the reference compiler gives the folder. aipr's own run file and `aipr trace`
do not change. Each step's entry outside loops carries when it was written, its own time,
what it read and produced, and the fields of its kind.

This export is a convenience, not part of the language: it was built against the reference
runtime at commit `fc820df` and is frozen there. aipr does not follow later changes to the
record format, and it does not write the loops' own entries, the fields of each failure code,
or anything an AIP server needs.

### The decision model

A `Decide` step asks the decision model named in `aipr.toml`, any endpoint with the TypeSafe API
shape, such as `d3` in a local Ollama:

```toml
decision_model = {url = "http://localhost:11434/v1/systemone", model = "d3"}
```

Without it, a run fails at the first `Decide` with `no_decision_model`.

### aipr against a plain skill

`aipr bench` runs the same procedure with the same inputs N times (`--repeat`, 5 by default) in
two arms, taking turns: aipr as `aipr run` does, and one agent call that gets `procedure.aip` as a
plain skill and follows it on its own, in a fresh copy of the folder without `aipr.toml`.

```console
$ aipr bench billing-support-agent --inputs '{"message": "..."}' \
    --agent-cmd "claude -p --output-format json" \
    --skill-cmd "claude -p --output-format json --allowedTools Bash" \
    --check bench/check_ticket.py
```

A run succeeds when it completes (an aipr run ends `done`; a skill answer is a JSON object with
the keys `End` reads, of the declared types) and, with `--check`, when that script exits 0 on
`{"inputs": ..., "result": ...}`. Keep the check outside the procedure folder: the skill agent
can read that folder. The report gives, per arm, the successes, the median and mean time, the
agent calls (retries and judges included) and the tokens and cost read from the
`claude -p --output-format json` envelope; tokens in count the cache. An agent that prints no
envelope leaves its runs unmeasured rather than at zero. `--json` prints every run.

#### Measured with a real agent

On 2026-12-16, with `claude -p --output-format json --model sonnet` in both arms (the skill arm
with `--allowedTools Bash`), `d3` in a local Ollama for `Decide`, and a `--check` per procedure
that tests the result itself (the ticket id the script computes, each commit's kind and the
line's rules, which tickets were escalated and which replies quote the policy). Cost is the
notional cost the envelope reports.

| Procedure | aipr: ok, mean time, mean cost | skill: ok, mean time, mean cost |
|---|---|---|
| `billing-support-agent`, an angry message | 5/5, 1.4 s, $0.07 | 5/5, 7.5 s, $0.11 |
| a changelog: a `For` over 5 commits, a `Loop … Until` a script accepts each line | 5/5, 11.9 s, $0.63 | 5/5, 11.3 s, $0.12 |
| `ticket-triage` as written, 3 tickets | 0/10, 17.5 s, $0.36 | 10/10, 29.5 s, $0.16 |
| the same, with a check in `aipr.toml` on `draft` and `fix` | 10/10, 19.4 s, $0.34 | 7/10, 28.3 s, $0.16 |

What it says: aipr's agent sees only what a step tells it, so `ticket-triage`, whose policy check
wants the policy's first sentence without saying so, hits its loop cap every time, while the skill
agent reads the check script and passes; one check in `aipr.toml` that says why it rejects fixes
that, and then aipr completes every run while the skill agent three times rewrote the reply
the escalation script produced. aipr costs more where it makes many agent calls, since each call
starts a fresh agent. What it does not say: 5 or 10 runs of four procedures on one model are not
statistics, and the skill arm's failures may owe something to the check file it could read.

### From a description to a procedure

`aipr make` turns a description in natural language into a procedure folder. An agent writes the
files and `aipr validate` judges them; the diagnostics go back to the agent until the folder
validates. It is the same loop as AIP's own `make_procedure`, with aipr's validator as the judge.
The agent is handed a short reference of the language with every attempt: the five basic kinds
of step, the order of a step's clauses, one loop (`Loop … Until … At_Most`) for a check and its
fix, and three example procedures that the scenarios keep valid, the third one also run.
A procedure that validates is well formed; whether it does what you meant is still for a person
to review. `make` writes only inside the procedure folder and never overwrites a folder that is
not empty.

## Compatibility

aipr aims to be compatible with the AIP 0.9 **language**, not with the reference tool: the same
procedure must mean the same thing in both. It reads the same procedure folders
(`procedure.aip` plus `assets/`, `references/` and `scripts/`), calls scripts with the stdin/stdout
JSON contract, and uses the diagnostic codes the spec names. How a run is driven, what is
checked and what the user sees are aipr's own. Where the spec is silent, aipr decides and
records the decision in [`docs/interpretations.md`](docs/interpretations.md), with the scenario
that fixes it; that file also lists the known divergences that are still to be fixed. The gates live in a separate `aipr.toml` beside
`procedure.aip`, so a procedure stays portable: the reference runtime ignores that file.

Supported today: `Start`, `Task_Agent`, `Execute`, `Route` and `End`, named strings, the header
clauses, keyword aliases and case-insensitive keywords, and loops: `Loop … Until … At_Most`
(with `Else_Fail`/`Else_Exit`), `Loop … Times` and `Loop … Over` folds, `For … Over` with
independent passes and `Collect … Into` (also `For_Each`), `Continue` from a step or a `Route`
branch, `<loop>.iterations`, and loops nested in loops to any depth; an `Over` may go over a list a `For` collected or over the item of a loop around it, and a `For` may collect the list of a `For` nested in it; the item of that loop may be named like the key that was collected (`Collect reply Into replies`, then `For … Over replies As reply`); `aipr graph` draws each
loop (a Mermaid subgraph in `--format mermaid`, nested like the loops). `Aggregate` combines answers from agents, scripts, inputs, other
aggregations or a list a `For` collected, with `All`, `Any` and `None`, `==`/`!=` and strict
`With Probability_Above` bars, and a `Route` reads one aggregation (`summary.all_hold`). `Decide` asks a decision model over HTTP (`true_or_false` and `choice`
questions, criteria, `{key}` in a question), and a `Route` may check an answer's confidence with
`Confidence_Below`. A `Loop … Until` takes a condition on one answer (`== v`, `!= v`,
`With Probability_Above p`), and an `Aggregate` also reads a whole decision, one of its answers,
a question through a list of decisions or the whole key of another `Aggregate`. Answers are
answer objects, as the spec defines them: an agent's, a script's or an input's `choice`, `score` or
`true_or_false` answer is stored as `{"value": ...}` (with the confidence a script measured), each aggregation as
`{"value": true}` or `{"value": false}`, and a step receives what it reads under the last word of
the path (`Read tone.value` gives `{"value": "angry"}`); a `Task_Agent` template names a field
(`{tone.value}`), and checks and the judge see the state the step reads. A procedure with an
`Execute` declares `Requires python <version>` (`missing_requires` otherwise), and before the
first script a run reaches, aipr checks that the Python that runs scripts meets it
(`requires_unmet`); aipr runs Python scripts only, so another interpreter, or a `Command` that is not `python <its Run_Script>` and its arguments, is `unsupported`, and so is a prompt file or an asset that is not UTF-8 text. The
parser reads tokens, not lines, so line breaks carry no meaning: a clause or a list may wrap and
steps may share a line; strings decode `\"`, `\\`, `\n` and `\t`, may span lines, and may be
triple-quoted or named. `score` answers speak labels like `choice` (the decision model's levels
are mapped to their labels), and `History true` sends the decision model the run so far. A loop's name is a key a step can
read: `<loop>.index` inside its body, `<loop>.iterations` after it, and the bare `index` and
`iterations`. Named strings that are defined twice, used without a definition or never used
are reported, and so is a procedure whose shape is wrong (no `Start`, a step that says nowhere to
go, a Route that reads two keys, a type that is not one of the language's). A `Read` may say the type it expects (`Read name: string "…"`) and a `Produce` may name several keys separated by commas; a name has one type in a file (the labels of a `choice` in any order, the levels of a `score` in theirs); the item of a loop over a collected list is what was collected, so a Route or an `Until` may be on it; an `Until` whose answer may already be there when the loop is reached may end with no pass run, so a key only its body writes cannot be read after it; a key only a pass of a `For` wrote is free again after the `For`, for a later step or a later item. A run checks its inputs against the types `Start` declares before it starts, and what each step reads before the step runs; a failed run says why with a code (`loop_cap`, `invalid_input`, `invalid_output`, `script_failed`, `timeout`…), in `aipr run`'s output and in `aipr trace --json`.

The compatibility fixtures in [`tests/fixtures/aip/`](tests/fixtures/aip/) are the
`billing-support`, `billing-support-agent`, `dynamic-policy`, `fixed-policy`, `make_procedure` and
`ticket-triage` examples from the AIP repository, copied unchanged under the Apache
License 2.0 (see [`NOTICE`](NOTICE)). All six validate, and the scenarios run `ticket-triage`,
`dynamic-policy` and `fixed-policy` end to end with test agents and a fake decision model.

## Built spec-first with Lictor

Nobody wrote aipr's code by hand. A person wrote the contract, and
[Lictor](https://github.com/jmorenobl/lictor) had agents implement it scenario by scenario,
accepting a change only when deterministic checks passed.

- **The specification is [`features/`](features/):** 1011 Gherkin scenarios with IDs (`@RUN-005`,
  `@GAT-010`…), covering validation, the graph, runs, loops, aggregates, decisions, gates, traces,
  records in the reference format, `make` and `bench`.
- **Every change passes the same gates:** ruff, mypy `--strict`, unit and acceptance tests,
  complexity and duplication limits, and protected architecture tests (the core never prints,
  never launches processes and has no mutable globals).
- **The tests are checked too**, with mutation testing: 91 % of the mutants are killed, and line
  and branch coverage is 96 %.
- **The suite is fast:** 2412 tests run in about a minute. The test agents are small scripts and the
  decision model is a fake HTTP server on 127.0.0.1, so no model is called.

| Layer | Where | What it does |
|---|---|---|
| CLI (composition root) | [`src/aipr/cli.py`](src/aipr/cli.py) | parses arguments, wires adapters, prints |
| Core | [`src/aipr/`](src/aipr/) | parser and validator, runner, step executors, gates |
| Adapters | [`src/aipr/adapters/`](src/aipr/adapters/) | the only code that launches processes or touches the disk |

## Roadmap

1. ~~The MVP in `features/`: `make`, `validate`, `graph`, `run` with gates, `trace`.~~ Done.
2. ~~`aipr bench`: the same procedure run N times by aipr and by an agent following it as a plain
   skill, comparing success, time and tokens.~~ Done.
3. ~~`Decide`, `Confidence_Below`, conditions in `Until` and a `Decide` as an `Aggregate`
   source, and nested loops.~~ Done.
4. ~~Writing runs in the reference runtime's record format (`--aip-home`), so they show up in
   the AIP console.~~ Frozen after the record's frame and each step's entry outside loops.
5. ~~The language as the AIP 0.9 spec defines it: answers as answer objects, `Requires`, a parser
   where line breaks carry no meaning, `score` and `History` in `Decide`, the loop keys and
   `Times, At_Most`, the diagnostics the spec names, and what a run does when it fails, as
   `runtime.md` defines it.~~ Done.
6. ~~The card order of a step, the typed `Read` and the commas of a `Produce` in the
   `LANGUAGE_REFERENCE` that `aipr make` hands its agent.~~ Done.
7. ~~A real-agent validation (`aipr bench`, `aipr make`), and the robustness it called for: files
   that are not UTF-8, a path missing after `Run_Script`, an `Until` on a field, a script past its
   time, and a loop in `make`'s reference.~~ Done.

## Development

```bash
uv sync
uv run pytest                                    # acceptance + unit + architecture tests
uv run ruff check . && uv run ruff format --check .
uv run mypy src
```

New behaviour starts as a scenario in `features/`; see [`AGENTS.md`](AGENTS.md) for the rules the
implementation follows.

## License

Apache License 2.0, the same as AIP. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
