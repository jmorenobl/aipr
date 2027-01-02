# AIPR — AIP Runner

**Your agent does the thinking. AIPR does the driving.**

[![CI](https://github.com/jmorenobl/aipr/actions/workflows/ci.yml/badge.svg)](https://github.com/jmorenobl/aipr/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)
![Runtime dependencies: none](https://img.shields.io/badge/runtime%20deps-none-brightgreen.svg)
[![Built with Lictor](https://img.shields.io/badge/built%20with-Lictor-6f42c1.svg)](https://github.com/jmorenobl/lictor)

**🌐 [jmorenobl.github.io/aipr](https://jmorenobl.github.io/aipr/)**

**AIPR** runs procedures written in the **Agent Instruction Protocol (AIP)**, the language for agent
skills created by [Zach Blumenfeld](https://www.linkedin.com/in/zachblumenfeld) and Jim Webber at
Neo4j. You write the procedure once. AIPR walks it step by step, runs the scripts, asks a decision
model the judgment questions, and calls your agent (Claude Code, or any CLI that reads a prompt and
prints JSON) only for the steps that really need one. Every answer is checked before the run moves on, and every step is
written down.

> **Status:** experimental. An independent implementation, not affiliated with Neo4j or the AIP
> project.

---

## The problem with a skill in prose

Give an agent a procedure in prose and it will mostly follow it. Mostly is the catch:

- 🎲 **Two runs, two different paths.** The same input can be approved today and escalated tomorrow.
- 🧾 **The audit trail is whatever the agent says it did.** No record shows which rules it actually checked.
- 🧮 **Arithmetic by eye.** 86.95 USD is 79.99 EUR, just under an 80 EUR cap. An agent reading
  prose gets that right almost every time.
- 💸 **Every step costs a full agent**, including the steps a ten-line script could do.

## The AIPR way

```mermaid
flowchart LR
    subgraph skill["A skill in prose"]
        direction TB
        A1["🤖 agent reads the whole procedure"] --> A2["🤖 decides what to do next"]
        A2 --> A3["🤖 does the step, checks itself"]
        A3 --> A2
    end
    subgraph aipr["AIPR"]
        direction TB
        B1["⚙️ AIPR walks the graph"] --> B2["📜 scripts: the hard rules"]
        B1 --> B3["⚖️ decision model: the judgment calls"]
        B1 --> B4["🤖 agent: only where words are needed"]
        B4 --> B5["✅ gates check the answer"]
        B5 -- "rejected, with the reason" --> B4
    end
```

| | A skill in prose | AIPR |
|---|---|---|
| **Who decides what runs next** | the agent | the procedure graph |
| **Hard rules** (caps, dates, totals) | the agent, by reading | a script, exactly |
| **Judgment rules** | the agent | a decision model, with a probability |
| **Same input, same path** | usually | always |
| **Record of what happened** | the agent's own account | a run file written after every step |
| **Agent calls** | the whole procedure | only the `Task_Agent` steps |

---

## 📊 Results at a glance

We reviewed expense claims against a 17-rule policy: 30 claims with a known right answer, each run
5 times, with Claude **Haiku** as the agent. The rival is the setup most teams start with: Haiku
following a written SOP, with Bash to compute whatever it wants. The design follows the loan
benchmark Neo4j presented at AWS re:Invent 2026.

<table>
<tr>
<td align="center"><h2>0 / 45</h2>clean claims escalated<br><sub>the prose SOP: 5 / 45</sub></td>
<td align="center"><h2>30 / 30</h2>cases with the same outcome<br>and path in every repeat<br><sub>the prose SOP: 26 / 30</sub></td>
<td align="center"><h2>−46 %</h2>cost per review<br><sub>0.0045 $ vs 0.0084 $</sub></td>
<td align="center"><h2>4.5×</h2>faster<br><sub>5.5 s vs 24.7 s</sub></td>
</tr>
</table>

```mermaid
xychart-beta
    title "Cost per review, USD (Claude Haiku)"
    x-axis ["SOP in prose", "AIP reference + skill", "AIPR"]
    y-axis "USD" 0 --> 0.012
    bar [0.0084, 0.0102, 0.0045]
```

On accuracy the SOP comes out slightly ahead, within the noise: 95.3 % against 90.0 %, with
overlapping confidence intervals. Every miss AIPR makes is a judgment call by the decision model;
the rules a script checks were always right. **A better decision model raises AIPR's accuracy;
nothing else in it has to change.** The full tables and the method are in
[Benchmarks](#-benchmarks).

---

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
{"run_id": "2365da308eb3", "done": true, "result": {"message": "Third overcharge this year. Fix it or I cancel.", "ticket_id": 7404, "queue": "tier2"}}
```

Every step is recorded. The agent was called once, to classify the message; the graph chose the
branch and a script opened the ticket. An answer outside the declared labels would be rejected,
and the trace would show it with the reason:

```console
$ aipr trace 2365da308eb3
bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd
start start ok attempts=1
triage agent ok attempts=1
by_tone route ok attempts=1
escalate script ok attempts=1
end end ok attempts=1

$ aipr trace 2365da308eb3 --step triage
bundle fcca9bba6ccd3255e27cebce21937c3f12231375e2c4d25ceacaeab3f56c2cdd
triage agent ok attempts=1
  attempt 1: {"billing": true, "tone": "angry"} accepted
```

## How it works

```mermaid
flowchart LR
    P["procedure.aip<br/>+ aipr.toml"] --> O{{"AIPR<br/>orchestrator"}}
    O -- "Execute" --> S["scripts/*.py"]
    O -- "Decide" --> D["decision model<br/>(local, e.g. Ollama)"]
    O -- "Task_Agent:<br/>prompt on stdin" --> A["agent CLI<br/>e.g. claude -p"]
    A -- "JSON answer" --> G["gates<br/>1. type check<br/>2. deterministic checks<br/>3. judge (optional)"]
    G -- "rejected:<br/>the reason goes back" --> A
    G -- "accepted" --> O
    O -- "Route" --> O
    O -- "after every step" --> R[("run file")]
```

1. **The orchestrator drives.** It is a plain loop over a finite state machine. `Execute` steps run
   scripts, `Route` steps branch on a value, `Decide` steps ask the decision model, and only
   `Task_Agent` steps launch an agent.
2. **Any agent CLI works** if it reads a prompt on stdin and prints JSON, with its own tools, skills
   and your own subscription. The `claude -p --output-format json` envelope is understood, and so is
   JSON wrapped in a markdown code block.
3. **Gates run in order:** the answer's shape (keys, types, labels), then your deterministic
   checks, then an LLM judge only if every check passed. Deterministic checks first, judgment last.
4. **Every step is written to a run file**, so `aipr trace` shows what each attempt answered and
   why it was accepted or rejected. The run file also names the version it ran: `bundle_id`, the
   id the AIP reference compiler gives the procedure folder, and `config_id`, the hash of
   `aipr.toml` (null without one), which `aipr trace` prints first.

---

## 🌱 How AIPR came to be

```mermaid
timeline
    title From NL Compute to AIPR
    November 2025 : NL Compute, a compiler for natural language
                  : you say what you want, it compiles to a YAML program of primitive instructions
                  : a Python interpreter runs the program
                  : shelved, because the YAML layer and a home-made instruction set were too heavy
    2026 : AIP 0.9, by Zach Blumenfeld and Jim Webber (Neo4j)
         : the language the idea was missing, with a graph you can read, check and audit
    December 2026 : AIPR
                  : the interpreter idea, reborn on AIP
```

In November 2025 I started a project called **NL Compute**, short for *Natural Language Compute*.
The idea was a compiler for natural language. You describe what you want done, and the compiler
turns it into a program made of a small set of primitives, the way source code becomes CPU
instructions. The program was a YAML file, and a Python interpreter executed it step by step.

I shelved it after a few weeks. Writing programs in YAML was clumsy, and designing a good
instruction set on my own was a project in itself.

A year later I read about **AIP**. Zach Blumenfeld and Jim Webber had designed the language
NL Compute was missing: a readable, checkable graph of steps, with scripts for what must be exact,
a decision model for judgment calls and an agent only where you need one. So I picked the idea up
again on top of their protocol. AIPR keeps both halves of NL Compute:

- **`aipr make`** is the compiler: a description in natural language becomes a procedure, and
  AIPR's validator keeps sending the diagnostics back until the procedure is valid.
- **`aipr run`** is the interpreter: it executes the procedure step by step and checks every
  answer.

## Credit where it is due

AIP is Zach Blumenfeld's and Jim Webber's work. If you want AIP itself, go there first:

- **AIP website** (what it is, demo, benchmarks, blog): [aipgraph.org](https://aipgraph.org/)
- **AIP repository** (language, compiler, reference runtime, console, MCP server):
  [github.com/zach-blumenfeld/aip](https://github.com/zach-blumenfeld/aip)
- **Paper:** *AIP: A Graph Representation for Learning and Governing Agent Skills*,
  [arXiv:2606.04781](https://arxiv.org/abs/2606.04781)
- **Benchmark harness and run data:**
  [github.com/zach-blumenfeld/aip-skillbench](https://github.com/zach-blumenfeld/aip-skillbench)
- **Talk:** *Graph Programming*, AWS re:Invent 2026

---

## Quick start

```bash
uv tool install aip-runner   # or: pipx install aip-runner
aipr --help
```

Python 3.12 or later, on Linux or macOS; Windows is not supported. AIPR uses only the standard
library at runtime. What each version brings is in [`CHANGELOG.md`](CHANGELOG.md).

```bash
aipr validate my-procedure                       # is it valid AIP?
aipr graph my-procedure --format mermaid         # what does it look like?
aipr run my-procedure --inputs "$(cat inputs.json)" \
     --agent-cmd "claude -p --output-format json" # run it
aipr trace <run_id>                              # what happened, step by step?
```

## Commands

```bash
aipr validate <folder> [--json]          # check a procedure; codes follow the AIP 0.9 spec
aipr graph <folder> [--format mermaid|json]  # steps, their kind and their flow
aipr run <folder> --inputs JSON [--agent-cmd CMD] [--runs-dir DIR] [--max-attempts N] [--aip-home DIR]
aipr resume <folder> <run_id> [--agent-cmd CMD] [--runs-dir DIR] [--max-attempts N]
aipr resume <folder> <run_id> --pause N --answers JSON [--answered-by NAME] [--agent-cmd CMD] ...
aipr resume <folder> <run_id> --interrupted ...   # a run whose process died
aipr cancel <run_id> [--runs-dir DIR]    # a run that is paused
aipr trace <run_id> [--runs-dir DIR] [--step NAME] [--json]
aipr make "<description>" --out <folder> --agent-cmd CMD [--context FILE]... [--no-decisions] [--max-attempts N]
aipr bench <folder> --inputs JSON --agent-cmd CMD [--skill-cmd CMD] [--repeat N] [--check SCRIPT] [--json]
```

`aipr resume` goes on with a run that failed: the failed step runs again from the state before it, the
steps before it do not, and the run keeps its id and its run file. The folder has to be the version
the run started with; `aipr.toml` may have changed. A run that failed at the cap of a loop has no
step to run again and is refused.

Exit codes: `0` ok · `1` invalid procedure · `2` the run failed · `3` usage error or invalid input ·
`4` the run is paused.

### ⏸️ Pauses

A step can wait for a person, another agent or a program. Say so in `aipr.toml`:

```toml
[steps.approve]
pause = true
```

The run stops there, prints what it asks and exits with `4`. Nothing stays running: answer it now or
in a week, from any process that has the run file.

```bash
aipr resume refund 4f1c9a2e7b3d --pause 1 --answers '{"approved": true}' --agent-cmd "claude -p"
```

Answers are as strict as inputs, and go through the checks and the judge of the step. In a `For` the
passes that wait at one step are asked together, and answered by task: `{"0": {...}, "1": {...}}`. A
run or a resume with no `--agent-cmd` pauses at every `Task_Agent`. The agent never answers a pause: to hand it the
step, cancel the run, take `pause` out of `aipr.toml` and resume it.

If the process of a run dies, `aipr resume` with `--interrupted` goes on from its last save: no answer is
asked again, and only the step that was under way starts over. Use it when nothing runs it any more.

### 🐍 From Python

`aipr.api` does the same from another program: load a procedure, run it with your own agent, follow
it step by step, cancel it, resume it and export it. [`docs/api.md`](docs/api.md) has an example that works,
the contract and the version policy.

### ✅ Verification gates

Gates for a step live in `aipr.toml`, beside `procedure.aip`, so the procedure itself stays
portable: the AIP reference runtime ignores that file.

```toml
[steps.reply]
checks = ["scripts/check_reply.py"]        # stdin: {"state": ..., "output": ...}; exit 0 passes
judge = "claude -p --output-format json"   # optional without criteria; answers {"pass": bool, "reason": str}
criteria = "The reply follows the refund policy and promises nothing it does not cover."
max_attempts = 3
```

A check that fails prints its reason, and that reason goes back to the agent like a type error.
A key that a step of `aipr.toml` does not have is an error, so a misspelt gate is never skipped in silence.
`criteria` with no `judge` are an error too: nobody would check them.

### ⚖️ The decision model

A `Decide` step asks the decision model named in `aipr.toml`. That can be any endpoint with the
TypeSafe API shape, such as a decision model in a local Ollama:

```toml
decision_model = {url = "http://localhost:11434/v1/systemone", model = "nemotron-decision-b4k"}
```

The benchmarks use NVIDIA's **Nemotron 3.5 Decision** (8B), which fits on a 16 GB GPU. In
Ollama 0.40.25 it rejects inputs longer than 512 tokens unless its batch size is raised. The
variant above is built with this `Modelfile`:

```
FROM nemotron-3.5-decision:8b
PARAMETER num_batch 4096
```

Without a decision model, a run fails at the first `Decide` with `no_decision_model`.

### 🏗️ From a description to a procedure

`aipr make` turns a description in natural language into a procedure folder. An agent writes the
files and `aipr validate` judges them; the diagnostics go back to the agent until the folder
validates. It is the same loop as AIP's own `make_procedure`, with AIPR's validator as the judge.
With every attempt the agent gets a short reference of the language:

- the kinds of step, the order of a step's clauses, and when a judgement is a `Decide`, a
  `Task_Agent` or an `Execute`;
- a loop for a check and its fix, `For` with `Collect` to do the same for each item of a list, and
  a `Loop … Over` to build one thing up;
- five example procedures that the scenarios keep valid; they also run all but the first.

A procedure with a `Decide` needs a [decision model](#️-the-decision-model): `make`
says so when it writes one. With `--no-decisions` the agent is told that there is none, and a folder
with a `Decide` is rejected.

A procedure that validates is well formed; whether it does what you meant is still for a person
to review. `make` writes only inside the procedure folder and never overwrites a folder that is
not empty. It can also be called [from Python](docs/api.md#making-a-procedure), with rules of your
own for what is accepted.

### 🖥️ Runs in the AIP console

With `--aip-home DIR`, `aipr run` also writes the run as the AIP reference runtime records it, so
`aip runs` and the AIP console can show it:

```console
$ aipr run billing-support-agent --inputs '{"message": "..."}' \
    --agent-cmd "claude -p --output-format json" --aip-home ~/aip-runs
$ AIP_HOME=~/aip-runs npx aip-console billing-support-agent
```

This export is a convenience, not part of the language. It was built against the reference runtime
at commit `fc820df` and is frozen there.

### 🧪 Your own comparison

`aipr bench` runs the same procedure with the same inputs N times in two arms, taking turns:

- AIPR, as `aipr run` does;
- one agent call that gets `procedure.aip` as a plain skill and follows it on its own.

```console
$ aipr bench billing-support-agent --inputs '{"message": "..."}' \
    --agent-cmd "claude -p --output-format json" \
    --skill-cmd "claude -p --output-format json --allowedTools Bash" \
    --check bench/check_ticket.py
```

The report gives, per arm, the successes, the time, the agent calls, and the tokens and cost read
from the `claude -p` envelope. Keep `--check` outside the procedure folder, where the skill agent
cannot read it.

---

## 📈 Benchmarks

### The setup

The task is to review a travel expense claim against a written policy and decide: **approve**,
**return** (something is missing), **reject** (a hard rule is broken) or **escalate** (a judgment
rule is not clearly met). Then write a message to the employee and a note to the approver.

- **Hard rules** have an exact answer: receipts above 25 EUR, a 60-day deadline, caps on meals,
  hotels and taxis, the mileage rate, no alcohol, approver ≠ employee, pre-approval above 2000 EUR,
  dates within the trip, no duplicates, hotel nights ≤ trip nights.
- **Judgment rules** need a reading: is the business purpose concrete? Are guests at a meal named?
  Is an upgrade justified? Does every item fit the trip? Does anything look personal?

Three arms, all with **Claude Haiku** as the agent and the user's real Claude Code setup:

| Arm | What the agent gets |
|---|---|
| **SOP** | the policy and a step-by-step SOP in prose, the claim, and Bash |
| **AIP reference** | the procedure, the official AIP skill, and the reference runtime to drive |
| **AIPR** | only the `write_messages` step; AIPR runs everything else |

In AIP and AIPR the procedure is the same file: scripts check the hard rules, Nemotron 3.5 Decision
judges each judgment rule, scripts decide the outcome, and the agent writes the two messages.

How the bench was kept honest:

- The right answers for the hard rules come from two implementations written separately.
- The judgment labels were set by two labellers independently, one of them blind; they agreed on
  every label (95 of 95 on the long claims, 105 of 105 on the short ones).
- The cases and the truth were frozen in a commit before any arm ran.
- Every case was run 5 times, with the arms interleaved in a seeded order.

### Long claims: 16–28 items, four currencies, 17 rules

| | SOP (Haiku) | AIP reference | **AIPR** | SOP (Sonnet) |
|---|---|---|---|---|
| Fully correct (outcome, failed rules, missing items) | 95.3 % | 92.7 % | 90.0 % | 100 % |
| Clean claims escalated | 5 / 45 | 0 / 45 | **0 / 45** | 0 / 9 |
| Hard-rule verdicts wrong | 2 | 0 | **0** | 0 |
| Evidence (the figure behind each numeric rule) | 82.7 % | 100 % | **100 %** | 100 % |
| Same outcome in all 5 repeats | 26 / 30 | 29 / 30 | **30 / 30** | – |
| Same path in all 5 repeats | – | 29 / 30 | **30 / 30** | – |
| Cost per review | 0.0084 $ | 0.0102 $ | **0.0045 $** | 0.127 $ |
| Time per review | 24.7 s | 14.0 s | **5.5 s** | 15.8 s |

### Short claims: 1–4 items, 12 rules

| | SOP (Haiku) | AIP reference | **AIPR** |
|---|---|---|---|
| Fully correct | 98.7 % | 96.0 % | **96.7 %** |
| Clean claims escalated | 0 / 50 | 0 / 50 | 0 / 50 |
| Evidence | 90 % | 99.3 % | **100 %** |
| Same outcome in all 5 repeats | 28 / 30 | 29 / 30 | **30 / 30** |
| Cost per review | 0.0062 $ | 0.0086 $ | **0.0041 $** |
| Time per review | 13.4 s | 11.7 s | **5.1 s** |

### What the numbers say

- 🔁 **The same input takes the same path, every time.** AIPR makes the same decision through the
  same steps in all 5 repeats of every case. When it is wrong, it is wrong the same way every
  time, which makes the error easy to find and to fix.
- 🧾 **The trail is recorded, not told.** In AIPR, the runtime writes every rule's verdict and the
  figure behind it. The SOP's trail is the agent's own account, and that account left out the
  figure in 17 % of the long-claim reviews.
- 🧮 **Hard rules are exact.** The scripts got every hard rule right. Haiku is good at arithmetic,
  but not perfect: it rejected an 86.95 USD taxi (79.99 EUR) as over the 80 EUR cap.
- 🚦 **No false alarms.** The SOP escalated 11 % of the clean long claims to a person; AIPR escalated none.
- 💸 **A third to a half cheaper, and 2.5–4.5× faster**, because the agent runs once, for the one
  step that needs words.
- ⚖️ **Accuracy depends on the decision model.** Every AIPR miss is a judgment call by
  Nemotron: a meal whose guests are not named, or a vague purpose. With an older decision model
  (d3), AIPR scored 84 % on the short claims; with Nemotron it scores 96.7 %. A better model
  raises the ceiling without touching the procedure.
- 🤝 **Against the AIP reference runtime, with the same model**, AIPR misses the same cases for
  half the cost and in under half the time, with no driving failures. The one difference is a
  borderline case: the reference asks the decision model all its questions in one call, the
  probabilities wobble between repeats, and some repeats land on the right side of the bar. Once, the reference arm's agent
  never started the run, because Claude Code's permissions blocked a command it tried first.

Everything needed to rerun both benches, with the cases, the truth, the harness and every graded
run, is in [`bench/`](bench/).

Caveats: 30 cases per bench, one domain, one agent model. Both labellers of the judgment rules
are Claude models. Read the tables as a measured comparison, not as a universal law.

---

## How AIPR differs from the AIP reference runtime

Both enforce the procedure. They put the control in different places, and they check different
things.

| | AIP reference runtime | AIPR |
|---|---|---|
| **Who drives** | The agent calls `run` and `resume`; the runtime waits at each `Task_Agent` step. | The orchestrator walks the graph and launches the agent as a subprocess at each `Task_Agent` step. |
| **Which agent** | Whoever calls the runtime: Claude Code over MCP, an SDK client, or `aip agent`. | Any agent CLI that reads a prompt on stdin and prints JSON. |
| **What is checked** | The shape of the answer: keys, types, labels. | The shape first, then deterministic checks and an optional judge per step. A rejected answer goes back with the reason. |
| **Scope** | The whole AIP 0.9 language, a catalog server, run records, audit queries and a console. | A large subset of the language, local run files, a trace, and an export the AIP console can read. |

## Compatibility

AIPR aims to be compatible with the AIP 0.9 **language**, not with the reference tool: the same
procedure means the same thing in both.

- **Procedure folders:** it reads `procedure.aip` plus `assets/`, `references/` and `scripts/`.
- **Scripts:** it calls them with the JSON contract on stdin and stdout.
- **Diagnostics:** it uses the codes the spec names.
- **Where the spec is silent:** AIPR decides, and records the decision in
  [`docs/interpretations.md`](docs/interpretations.md).

**Supported today:**

- the step kinds `Start`, `Task_Agent`, `Execute`, `Route`, `Decide`, `Aggregate` and `End`;
- every loop form, nested to any depth;
- answer objects as the spec defines them, `Requires`, and the failure codes of `runtime.md`.

The full list is in [`docs/compatibility.md`](docs/compatibility.md). Six examples from the AIP
repository are copied unchanged in [`tests/fixtures/aip/`](tests/fixtures/aip/) under the Apache
License 2.0; all of them validate, and three of them run end to end in the tests.

## Built spec-first with Lictor

Nobody wrote AIPR's code by hand. A person wrote the contract, and
[Lictor](https://github.com/jmorenobl/lictor) had agents implement it scenario by scenario,
accepting a change only when deterministic checks passed. It is the same philosophy as AIPR's
gates: do not trust the agent to follow instructions; make the harness enforce them.

- **The specification is [`features/`](features/):** 1,342 Gherkin scenarios with IDs (`@RUN-005`,
  `@GAT-010`…).
- **Every change passes the same gates:** ruff, mypy `--strict`, unit and acceptance tests,
  complexity and duplication limits, and protected architecture tests (the core never prints,
  never launches processes and has no mutable globals).
- **The tests are checked too:** mutation testing kills 94 % of the mutants (12,485 of 13,304, run
  weekly in CI), and line and branch coverage is 97 %.
- **The suite is fast:** 3,539 tests in about 30 seconds, with no model called.

### Map of the code

| In `src/aipr/` | What it does |
|---|---|
| [`cli/`](src/aipr/cli/) | the command line, one module per command: parses arguments, wires adapters, prints |
| [`api.py`](src/aipr/api.py) | the library: load, run, check and export from another program |
| [`language/`](src/aipr/language/) | the text of `procedure.aip` and `aipr.toml`, read into the model |
| [`validation/`](src/aipr/validation/) | every check of a procedure, and its diagnostics |
| [`loading/`](src/aipr/loading/) | a folder on disk, parsed, validated and versioned |
| [`execution/`](src/aipr/execution/) | the state machine, the step executors and the gates |
| [`runs/`](src/aipr/runs/) | what a run leaves behind: its id, version, entries and AIP record |
| [`views/`](src/aipr/views/) | what `aipr graph` and `aipr trace` show |
| [`authoring/`](src/aipr/authoring/) | `aipr make` |
| [`examples/`](src/aipr/examples/) | small procedures with their answers, to check a program that embeds AIPR |
| [`benchmark/`](src/aipr/benchmark/) | `aipr bench` |
| [`adapters/`](src/aipr/adapters/) | the only code that launches processes, speaks HTTP or touches the run files |

The other modules at the root (`model.py`, `errors.py`, `ports.py`…) are the vocabulary every
package shares. What each package may import is fixed by a test,
[`test_package_dependencies.py`](tests/architecture/test_package_dependencies.py).

## Roadmap

1. ~~The MVP: `make`, `validate`, `graph`, `run` with gates, `trace`.~~ Done.
2. ~~`aipr bench`: AIPR against a plain skill.~~ Done.
3. ~~`Decide`, `Aggregate`, conditions in `Until`, nested loops.~~ Done.
4. ~~Runs in the AIP console (`--aip-home`).~~ Frozen at the reference's `fc820df`.
5. ~~The language as the AIP 0.9 spec defines it.~~ Done.
6. ~~A real-agent validation and the robustness it called for.~~ Done.
7. ~~A benchmark against a prose SOP and the AIP reference runtime, in the regime Neo4j
   measures.~~ Done.
8. ~~A hash of the procedure in AIPR's own run file, so every run says which version it ran.~~
   Done: `bundle_id` and `config_id`.
9. ~~Resume a failed run: the failed step runs again from the state before it, as `runtime.md`
   says (`loop_cap` is not resumable), and only on the procedure the run started with.~~ Done:
   `aipr resume`.
10. ~~Pauses: a run that stops to wait for answers and goes on with `aipr resume`, the answers
    checked as strictly as inputs (`runtime.md`, "Pauses").~~ Done.
11. A cache of steps, so a resumed or repeated run does not pay again for what it already has.
12. Scripts in other interpreters than Python, and every shape of `Command`.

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
