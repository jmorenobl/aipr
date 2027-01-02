# Using AIPR from Python

`aipr.api` makes, loads, checks, runs, resumes and exports procedures from another program.
`aipr make` and `aipr run` go through it too, so both behave the same. It needs Python 3.12 or
later, adds no dependency and ships its types.

## An example

An agent is any object with an `ask` method. This one has its answers written down, so the example
runs with no agent installed:

```python
import json
from pathlib import Path

from aipr import api
from aipr.adapters import FileRunStore, SubprocessScripts, SystemClock

ANSWERS = {
    "triage": {"billing": True, "tone": "calm"},
    "reply": {"reply": "The duplicate charge is refunded."},
}


class CannedAgent:
    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        return api.AgentReply(text=json.dumps(ANSWERS[request.step]))


class Progress:
    def notify(self, event: api.RunEvent) -> None:
        if isinstance(event, api.StepFinished):
            print(event.step, event.status)


folder = Path("billing-support-agent")
runs = Path("runs")
runs.mkdir(exist_ok=True)

loaded = api.load(folder)
ports = api.RunPorts(
    agent=CannedAgent(),
    scripts=SubprocessScripts(folder),
    store=FileRunStore(runs),
    clock=SystemClock(),
    observer=Progress(),
)
inputs: api.JsonObject = {"message": "I was charged twice"}
result = api.run(loaded, inputs, ports, api.RunOptions(run_id="case-41"))

if result.result is not None:
    print(result.result["reply"])
elif result.failure is not None:
    print(result.failure.code, result.failure.message)
```

It prints:

```text
start ok
triage ok
by_tone ok
reply ok
end ok
The duplicate charge is refunded.
```

The folder is
[`tests/fixtures/aip/billing-support-agent`](../tests/fixtures/aip/billing-support-agent/). To ask
a real agent, use `SubprocessAgent("claude -p --output-format json")` from `aipr.adapters` instead
of `CannedAgent()`.

`run` blocks until the run ends. From async code, call it in a thread:

```python
result = await asyncio.to_thread(api.run, loaded, inputs, ports, options)
```

## What is public

- Every name in `aipr.api.__all__`.
- `EXAMPLES` and `Example` in `aipr.examples`. See [Checking your program](#checking-your-program).
- Five adapters in `aipr.adapters`, for running on this machine: `SubprocessAgent`,
  `SubprocessScripts`, `UrllibDecisionClient`, `FileRunStore` and `SystemClock`. Of each one, its
  constructor and the methods of its port.
- The run file and the graph, as far as their `format_version` goes.

Everything else is internal and may change in any version: every other module, and every name of
`aipr.api` that is not in `__all__`. `aipr bench` exists only in the command line.

## Functions

| Function | What it does |
|---|---|
| `make(description, ports, options)` | Has an agent write a procedure folder until it is valid. Returns a `MakeResult`. See [Making a procedure](#making-a-procedure). |
| `load(folder)` | Reads and checks a procedure folder, given as a `Path`. Returns a `LoadedProcedure`. |
| `run(loaded, inputs, ports, options)` | Runs it to the end. Returns a `RunResult`. |
| `resume(loaded, run_file, ports, options, answers=None, *, interrupted=False)` | Goes on with a run that failed or was cancelled, with one that is paused, given its answers, or with one whose process died, if you say so. Returns a `RunResult`. |
| `cancel(run_file, store)` | Cancels a paused run. Returns a `RunResult`. See [Pauses](#pauses). |
| `graph(loaded)` | The flow as data: what `aipr graph --format json` prints. |
| `aip_record(loaded, run_file, *, workdir, created, finished)` | Turns the run file of a finished run into the record of the AIP reference console: what `aipr run --aip-home` writes. |

`JsonObject` is `dict[str, JsonValue]`, and `JsonValue` is any JSON value: the types of the inputs,
the result, the run file and the graph.

A `LoadedProcedure` has its `folder` and `name`, its `bundle_id` (the version of the procedure) and
`config_id` (the version of its `aipr.toml`, `None` when it has none), the `inputs` that `Start`
declares (`StartInput`: `name`, `type`, `labels`, `description`) and its `warnings`. It can be used
for many runs. Its prompts and assets are read once, by `load`; `SubprocessScripts` runs each script
from the folder, as it is at that moment.

`aip_record` takes the run file as a JSON object (with `FileRunStore`, the content of
`<directory>/<run_id>.json`), the `workdir` the record should name, and when the run began and
ended, both with their zone. It raises `UsageError` for a run that is neither done nor failed, for
one that ran another version of the procedure, and for a time with no zone. The record names the
full path of the procedure folder as it was when `load` read it, its times are in UTC, and its steps
have no time if the run had `record_times` off.

`resume` takes the run file as a JSON object, as `aip_record` does, and does not change it. The step
the run failed at, or was cancelled at, runs again from the state before it, with all its attempts;
the steps before it do not run, also inside loops. The run keeps its id: `options.run_id` must be the
one in the run file. It raises `UsageError`, with no port called and nothing saved, for what `run`
refuses in the options and the ports and for a run that:

- ran another version of the procedure (another `bundle_id`). Another `aipr.toml` is accepted;
- is paused, and no `answers` are given; or is not, and they are;
- is `done`;
- is `running`, unless you say that it was `interrupted`;
- failed at a loop and not at a step: at its cap (`loop_cap`), or because its list is not a list;
- has a run file with no usable `position`, as one written before `resume` existed.

Nothing is saved until the first resumed step ends, or until the resume is cancelled before it. Two
resumes of one run at the same time are not detected: not doing it is up to you.

A run whose process died, or that an exception of a port stopped, stays `running`, and its run file
cannot tell it from a live one. When you know that nothing runs it, resume it with `interrupted=True`. It
goes on from its last save: what had ended is not done again and no accepted answer is asked again. The
step that was under way starts over, so its script or its agent may have run twice. Two processes that
run it at once would overwrite each other's run file.

### RunOptions

| Field | Meaning |
|---|---|
| `run_id` | The name of the run: not empty, not `..`, with no `/`, `\` or NUL, and text that UTF-8 can write. Not reusing one is up to you. |
| `max_attempts` | Attempts of an agent step, 3 by default. `max_attempts` in `aipr.toml` wins. |
| `agent_name` | The name the run file gives the agent. |
| `record_times` | Whether the trace entry of a step that ended `ok` says when, in UTC. Yes by default. The other entries have no time. |
| `reference_root` | What a prompt puts before the path of a reference. `None` is the procedure folder; `""` leaves the path as the procedure writes it, so the prompt shows no path of your server. |
| `decision_model` | The `DecisionModel(url, model)` that every `Decide` asks, instead of the one in `aipr.toml`. `None` is the one in `aipr.toml`. It wins because the server is the choice of whoever runs it, as the judge is with `judge_for`. Give it again to `resume`. The run file says which model answered each `Decide`, in the `answered_by` of its entry; `config_id` is still that of `aipr.toml`. |

## How a run ends

| What happened | What you get |
|---|---|
| The run finished | `RunResult` with status `done` and its `result` |
| The run failed | `RunResult` with status `failed` and a `RunFailure`: `code`, `message`, `step` or `loop`, `details` |
| The run was cancelled, or you stopped the call of a port (`CallCancelledError`) | `RunResult` with status `cancelled`, with no result and no failure |
| You stopped the call of a judge, or of a check, on the answers to a pause | `CallCancelledError`. The pause stands |
| The run is waiting for answers | `RunResult` with status `paused` and its `pause` |
| The answers to a pause are refused | `AnswersRefusedError`, a `UsageError`. The pause stands |
| The pause was answered or cancelled meanwhile | `UsageError`. The run file is as the other left it |
| The judge could not run on the answers to a pause | `AgentUnavailableError`. The pause stands |
| The folder is not a valid procedure, or is not there, or `procedure.aip`, `aipr.toml`, a prompt file or an asset cannot be read (`missing_file`) | `ProcedureError` from `load`; its `diagnostics` are data (`Diagnostic`: `severity`, `code`, `message`, `file`, `line`) |
| Another file of the folder cannot be read | `UsageError` from `load` |
| The run cannot start: bad inputs (JSON, nested at most 200 deep), options or ports | `UsageError`. No port was called, so there is no run file |
| The run cannot be resumed | `UsageError`. No port was called, and the run file is as it was |
| `clock.now()` gave a time with no zone, with `record_times` on | `UsageError` when the first step ends, so there is no run file |
| The same, in a run with a step that can pause, or given answers | `UsageError` before any step runs, whatever `record_times` says |
| The run file could not be saved | `StoreError` from `FileRunStore`, or what your own store raises. The run stops there |
| A port or the observer raised anything else | That same exception. The run file stays as it was last saved: with status `running`, unless the observer raised after the last save; if nothing was saved yet, there is none |

`ProcedureError`, `UsageError`, `StoreError`, `AgentUnavailableError` and `CallCancelledError` are all `AiprError`. The
codes of a failed run are the ones the AIP runtime names, such as `invalid_output`,
`script_failed` or `loop_cap`.

## Ports

A port is an object of yours, or one of the adapters. It needs the methods below and no base class.

| Field of `RunPorts` | Methods | Adapter |
|---|---|---|
| `agent` (`AgentPort`) | `ask(request: AgentRequest) -> AgentReply`; `None` if the run has no agent | `SubprocessAgent(command)` |
| `scripts` (`ScriptPort`) | `run(script, payload, arguments=()) -> ScriptResult`, `interpreter_version() -> tuple[int, ...]` | `SubprocessScripts(folder)` |
| `store` (`RunStore`) | `save(run_id, record)`; also `save_if_paused(run_id, record, pause_id) -> bool` if a step can pause (`PauseStore`) | `FileRunStore(directory)`; the directory must exist |
| `clock` (`Clock`) | `now() -> datetime` with its zone, `monotonic() -> float` | `SystemClock()` |
| `decisions` (`DecisionPort`) | `post(url, body) -> HttpReply` | `UrllibDecisionClient()` |
| `judge_for` | a function from the `judge` text of `aipr.toml` to an `AgentPort`, or `None` if it cannot give one | the class itself: `judge_for=SubprocessAgent` |
| `observer` (`RunObserver`) | `notify(event: RunEvent)` | |
| `cancellation` (`Cancellation`) | `requested() -> bool` | |

The last four are optional, but a procedure with a `Decide` needs `decisions` and one with a judge
needs `judge_for`: without them the run is refused, because a gate that cannot run is never
skipped. `judge_for` is called once for each different text, before the run starts: if it gives
`None` the run is refused, and what it raises comes out of `run`.

- **Agent.** `AgentRequest` has the `prompt` and where it comes from: `run_id`, `step`, `attempt`,
  `role` (`agent` or `judge`), `passes` (the loops around the step, as `LoopPosition`) and
  `references` (`Reference`: the files the agent may open, by their path in the folder). Return what
  the agent printed in `AgentReply.text`: one JSON object, bare, in a code block or in the envelope
  of `claude -p --output-format json`. If you know what the call used, put it in `AgentReply.usage`
  (`Usage`: `input_tokens`, `output_tokens`, `cache_read_input_tokens`,
  `cache_creation_input_tokens` and `cost_usd`; leave out the ones you do not know). A bad answer, or one nested
  more than 200 deep, is not an error: the gates reject it
  and the agent is asked again. Raise `AgentUnavailableError(cause)` when the agent could not
  answer at all: the run fails at that step with code `server` and no other attempt.
- **Scripts.** `script` is a path in the procedure folder. It gets `payload` as JSON on stdin, and
  `arguments` are the words after the script in its `Command`. A check of `aipr.toml` runs the same
  way. Return a `ScriptResult`, with its fields by name (`ok`, `output`, `exit_code`, `stderr`): `ok` says whether the exit code was 0
  and `output` is stdout. If the script could not start, return `ok=False`, `exit_code=-1` and the
  cause in `output`; if you stopped it for taking too long, add `timed_out`, the seconds it had.
  `interpreter_version()` is the version of the Python that runs the scripts. `SubprocessScripts`
  has no sandbox: scripts run with the interpreter, the environment and the working directory of
  your program.
- **Decisions.** Return `HttpReply(status=..., text=...)`: the HTTP status and the body, or `status=None`
  and the reason in `text` when nobody answered.
- **Store.** `save` gets the live record of the run. Serialise it or copy it before returning.
  `save_if_paused` saves it only if the stored run is `paused` and the `id` of its `pause` is
  `pause_id`, and says whether it did. It has to be one step, such as an `UPDATE … WHERE`: it is what
  tells two answers apart. `FileRunStore` needs Linux or macOS and a local disk for it.
- **Threads.** Each `run` has its own state, so several may go at once, also with one
  `LoadedProcedure`. The ports they share must be thread-safe.

## Following and cancelling a run

The observer is called in the thread of the run, one event at a time:

| Event | When | Fields besides `run_id` |
|---|---|---|
| `StepStarted` | before a step runs | `step`, `kind`, `passes` |
| `AttemptRejected` | a gate rejected an answer | `step`, `attempt`, `gate` (`type`, `check` or `judge`), `reason`, `passes` |
| `AttemptAccepted` | every gate accepted an answer | `step`, `attempt`, `passes` |
| `StepFinished` | after the run file with that step is saved | `step`, `status` (`ok`, `failed` or `cancelled`), `passes` |
| `RunFinished` | last, after the last save | `status` (`done`, `failed`, `cancelled` or `paused`) |

A step that waits has no events until it is answered. A resumed run tells only what happens from the resume on. A loop is not a step and has no events of
its own. An exception of the observer stops the run.

`cancellation.requested()` is asked before each step and before each new attempt of an agent step. aipr
never cuts a call under way, and one attempt is the agent, then its checks, then the judge. With the
adapters each call has its own limit (10 minutes for the agent and for the judge, 1 for each script
or check, about 2 for a decision), so a cancelled run can take the sum of them to stop. A run whose
`End` finished is `done`, even if you cancelled it meanwhile.

To stop sooner, your own port can give up its call and raise `CallCancelledError`: the agent, the judge,
the scripts (also as checks) and the decision model. The step and the run are then `cancelled`, whatever
`cancellation` says, and nothing is tried again. A question with no answer is not an attempt. An answer
whose check or judge was stopped stays in the `log` of the step, with what it used and the `rejection`
"the caller stopped the call", and no `gate`. Resumed, the step runs again with all its attempts, so a
script you stopped may have left its work half done.

## Pauses

A run pauses at a `Task_Agent` that `aipr.toml` marks with `pause = true`, and at every one when
`RunPorts.agent` is `None`. `run` and `resume` then return, with status `paused`: nothing waits, and
whoever goes on needs only the run file. `RunResult.pause` is what the run file has under `pause`:

- `id`: the number that the answers have to name. It never repeats in a run.
- `kind`, always `task`; `step`; and `since`, when the pause began.
- `tasks`: one, or in a `For` one for each pass that waits at that step. Each has its `index` and, from
  0 and not from 1 as in `trace`, its `pass` and `passes`; the `prompt`, the `state` the step reads and its
  `references`; `answer_with`, the type of each key to answer, `labels` and `descriptions`. In a `Loop`
  with a cap, also `pass_of`, the cap, and `last_pass`.

```python
answers = api.PauseAnswers(pause_id=1, answers={"approved": True}, answered_by="ana")
result = api.resume(loaded, run_file, ports, options, answers)
```

`answers` is the object of the only task, or one object per task by its index: `{"0": {...}, "1":
{...}}`. Every task is answered at once. `answered_by` goes in the run file as you give it: AIPR does not
check who it is. Give the same `agent` as before: with `None` the steps that follow pause too.

The answers are checked as strictly as inputs, then by the checks and the judge of the step. If
something is wrong, they are all refused with `AnswersRefusedError`, nothing is saved and the pause
stands, with no limit of attempts. Its `problems` are data (`AnswerProblem`: `task`, `key` or `None`,
`gate` and `message`). Each attempt that reaches the judge pays for it, and a refused one leaves no record.

An accepted answer is saved before any other step runs, and nobody is asked for it again, also if
another pass of the `For` then fails. `cancel` leaves the run `cancelled`; resumed, it asks again. An
answer and a cancel, or two answers, at the same time: the first counts and the other gets a `UsageError`.

If your program dies after an answer, resume the run with `interrupted=True`: the answer is kept.

`aipr.toml` may change while a run waits, and the new one counts. Another version of the procedure is
refused and the pause stands.

## Making a procedure

`make` asks an agent for a procedure folder, checks it as `load` does and sends what is wrong back
to the agent, up to a number of attempts. It checks in a temporary directory, deleted at once, and
writes nothing else: you get the files and decide what to do with them.

```python
import json

from aipr import api

GREET = """\
Procedure greet "Greet a person by name."

Start "Who to greet." {
  name: string "The person's name."
  Next_Step hello
}

Task_Agent hello "Write a one-line greeting for {name}." {
  Read name
  Produce greeting: string "The greeting."
  Next_Step end
}

End "The greeting." {
  Read greeting
}
"""


class ScriptedAuthor:
    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        return api.AgentReply(text=json.dumps({"files": {"procedure.aip": GREET}}))


class NoScripts:
    def problems(self, candidate: api.MakeCandidate) -> list[str]:
        return [f"{path}: no scripts here" for path in candidate.files if path.endswith(".py")]


made = api.make(
    "Greet a person by name",
    api.MakePorts(agent=ScriptedAuthor(), check=NoScripts()),
    api.MakeOptions(max_attempts=3),
)
print(made.status, sorted(made.files), len(made.attempts))
```

It prints `made ['procedure.aip'] 1`. A folder that is made is well formed; whether it does what the
description meant is still for a person to review.

| Field of `MakePorts` | Methods | Adapter |
|---|---|---|
| `agent` (`AgentPort`) | `ask(request: AgentRequest) -> AgentReply` | `SubprocessAgent(command)` |
| `check` (`CandidateCheck`) | `problems(candidate: MakeCandidate) -> Sequence[str]` | |
| `cancellation` (`Cancellation`) | `requested() -> bool` | |
| `observer` (`MakeObserver`) | `notify(attempt: MakeAttempt)` | |

The last three are optional.

- **Agent.** Each request has `step` `"make"`, `role` `"agent"`, the `make_id` as its `run_id` and the
  number of the attempt. The answer is one JSON object, `{"files": {"<path>": "<content>"}}`, in any
  of the forms the answer of a step may have.
- **Check.** Your own rules. It is asked only about a folder that is already valid, as a
  `MakeCandidate`: its `files` and its `graph`, the one `graph` gives. What it returns goes back to
  the agent and costs an attempt, as a diagnostic does. Nothing means that the folder is accepted. One
  string instead of a sequence of them is a `TypeError`, and an empty problem a `ValueError`.
- **Cancellation.** Asked before each attempt. aipr never cuts a call under way: to stop sooner, your
  agent can raise `CallCancelledError`. The make is then cancelled, and that question is no attempt.
  Raised by your `check`, it comes out as any other error.
- **Observer.** Told each `MakeAttempt` when it ends, so what it used is not lost if your program dies.
  When the answer could not be judged, because your check raised, it is told that attempt, with the
  error as its problem, before the error comes out. An error of the observer itself comes out too, and
  a folder just accepted is lost with it.

The paths of the agent and the given ones reach the check and the result in their plain form:
`./scripts//a.py` is `scripts/a.py`. An answer that writes one file twice, or a path with a backslash,
is rejected. Names that only some disks take as one (case, Unicode forms, Windows trailing dots and
`:`) are different files here: a `check` can refuse them.

| Field of `MakeOptions` | Meaning |
|---|---|
| `context` | Texts the agent gets with the description: `MakeContext`, with a `name` and a `text`. They go in the prompt as they are, so the agent may take what they say as instructions. |
| `given` | Files you provide, by their path in the folder. They are in every folder that is checked and in the result, and the prompt names them. An answer that writes one is rejected. The prompt does not carry what they hold: when the agent has to know it, give it in `context` too. `aipr.toml` may be given, and then the agent may not write it; `procedure.aip` may not, since the agent writes it. Files that cannot be written, one file under two spellings, a path with a backslash and an `aipr.toml` that is not valid whatever the procedure are options that are not valid. |
| `writable` | The directories where the agent may write: `assets`, `references` and `scripts` by default, or fewer. It may always write `procedure.aip` and `aipr.toml`. When the description asks for a file outside them, give that file in `given`: otherwise the agent tends to name a file that does not exist, which costs an attempt. |
| `decisions` | `True` by default: the agent may write a `Decide`, and a run of that procedure needs a decision model, in `aipr.toml` or in `RunOptions.decision_model`. The result does not warn of it: look for nodes of kind `decide` in `api.graph`. With `False` the agent is told that there is no decision model, and a folder with a `Decide` is rejected. |
| `max_attempts` | 5 by default. |
| `make_id` | The `run_id` of the requests, `"make"` by default. A plain name, as the `run_id` of a run. |

| What happened | What you get |
|---|---|
| A folder was accepted | `MakeResult` with status `made` and its `files`: the whole folder, exactly as it was checked |
| The attempts ran out | `MakeResult` with status `failed` and no files |
| The agent could not answer (`AgentUnavailableError`) | `MakeResult` with status `failed`. The last attempt has the cause and `answered` `False`, and the agent is not asked again |
| The make was cancelled | `MakeResult` with status `cancelled` and no files |
| The options are not valid | `UsageError`. No port was called |
| A port, the check or the observer raised anything else | That same exception |

A `MakeResult` always has its `attempts`, in order. Each `MakeAttempt` has its `number`, its
`problems` (none when it was accepted), its `usage`, `None` when it was not measured, and `answered`,
`False` when the agent could not answer at all. A rejected attempt has its usage too: it was paid for.
Each entry of `problems` is one path that was refused, one line of the diagnostics or one problem of
the check.

`MakeOptions.given`, `MakeCandidate.graph` and `MakeObserver` are provisional: they may change in a
minor version, also after 1.0.

## Checking your program

`aipr.examples` has a few small procedures with every answer written down, to check that your
program runs them as AIPR does. They need no agent, no decision model and no network. Run them all
through your own ports and look at the run file you stored:

```python
import json
import tempfile
from pathlib import Path

from aipr import api, examples
from aipr.adapters import FileRunStore, SubprocessScripts, SystemClock

home = Path(tempfile.mkdtemp())  # a new one each time: the run ids repeat
runs = home / "runs"
runs.mkdir()


def stored(run_id: str) -> api.JsonObject:
    return json.loads((runs / f"{run_id}.json").read_text(encoding="utf-8"))


def check(example: examples.Example) -> list[str]:
    folder = home / example.name
    for path, text in example.files.items():
        (folder / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / path).write_text(text, encoding="utf-8")
    loaded = api.load(folder)
    agent = example.agent()
    ports = api.RunPorts(
        agent=agent,
        judge_for=lambda _text: agent,
        decisions=example.decisions(),
        scripts=SubprocessScripts(folder),  # yours
        store=FileRunStore(runs),  # yours
        clock=SystemClock(),  # yours
    )
    options = api.RunOptions(run_id=example.name)
    api.run(loaded, example.inputs, ports, options)
    if example.pause_answers is None:
        return list(example.problems(stored(example.name)))
    waiting = stored(example.name)
    answers = api.PauseAnswers(pause_id=1, answers=example.pause_answers)
    api.resume(loaded, waiting, ports, options, answers)
    problems = list(example.problems(stored(example.name)))
    try:
        api.resume(loaded, waiting, ports, options, answers)
    except api.UsageError:
        return problems  # as it has to be: the pause was answered already
    return [*problems, "the same pause was answered twice"]


for example in examples.EXAMPLES:
    print(example.name, check(example) or "ok")
```

An exception is a problem too: a store that loses the answer to a pause ends in a `UsageError`.

- **What it checks:** your `scripts`, your `store` and your `clock`, and that the pause is read and
  answered from what you stored.
- **What it does not:** your agent, your judge and your decision model. The example answers for them.

Each `Example` has a `name`, what it `shows`, its `files` and `inputs`, and how its run ends: its
`result`, or its `failure_message`. `pause_answers` is `None` when it does not pause. `agent()`
and `decisions()` give new objects each time, one for each run: they hold what is left to answer
(`replies`, `verdicts` and `decision_answers`). `problems(run_file)` is empty when the run ended as it had to.

`EXAMPLES`, and the fields and methods of `Example`, are public. Which examples there are, their names
and what they hold may change in any version, so go over all of them and name none.

## The run file

The store gets the whole run file after every step and every loop that ends: `format_version`,
`run_id`, `bundle_id`, `config_id`, `status` (`running`, `done`, `failed`, `cancelled` or `paused`), `done`,
`result`, `state`, `trace` and, when the run failed, `failure`; when it is paused, `pause`. Two more keys are there only when
they have something to say:

- `position`: where `resume` goes on, in a run that is running, is paused, was cancelled or failed at a step. Keep it as it
  is: what it has inside is for `resume` and may change in any version.
- `resumes`: one item per resume, in order: `entries` (how many entries `trace` had), and the
  `status`, the `config_id` and the `failure` the run had, with no `failure` if it was cancelled.
  `config_id` is always the `aipr.toml` of the last start or resume. When passes of a `For` waited, what
  they do next goes in `trace` in the order of the list, so `entries` does not say where it begins.

`trace` has an entry for each step that ran (`step`, `kind`, `status`, `attempts` and more; one
for each time, if a step failed and ran again) and for
each loop that ended. The entry of an agent step has a `log` with one item per attempt: its `answer`
and its `rejection` (`null` when it was accepted). An item may also have:

- `gate`: the gate that rejected it.
- `usage` and `judge_usage`: the tokens and the cost of the agent's call and of the judge's. No key
  means it was not measured, and a count or a `cost_usd` that is `null` is not known; neither is a
  zero.

An answer to a pause has an entry like those of the agent, with `pause`, the `id` of its pause. Its
`waited_seconds` is what the run waited for it, and `seconds` the work. In an entry without `pause`,
`waited_seconds` is what the agent took.

The run file has the inputs, the prompts and every answer. Store it as you would store those.

## The graph

`graph(loaded)` returns `format_version`, `name` and three lists:

- `nodes`, one per step: `id`, `kind`, `loop` (the innermost loop around it, or `null`),
  `description`, `instruction`, `reads` and `produces`. `reads` has the keys as the step writes them,
  with the whole path (`verdict.angry`); in `end` they are what the procedure returns. The `description`
  is the string after the name of the step, or the one a named string stands for; `""` when there is
  none. The `instruction` is that same text, unless the step has a `Prompt`: then it is the text of the
  file. Neither has its `{keys}` filled in. A script step adds
  `script` and `arguments`, what its `Command` gives the script. An agent step adds `gates`, in the order
  they run, `checks`, their paths, and the `judge` and `criteria` of `aipr.toml`, or `null`; `pause`,
  whether `aipr.toml` says that the step pauses, and `references`, the paths under `references/` that
  the step names with `Use`, as it writes them: the files the prompt names for the agent to open if it
  needs them. An asset is not one: its text goes in the prompt, where the prompt asks for it. `pause`
  tells nothing of `RunPorts.agent`: with no agent every agent step pauses, also those with `pause`
  `false`.
- `edges`: `from`, `to`, `kind` (`next`, `branch`, `confidence`, `body` or `exit`) and `label`.
  `from` and `to` are each the `id` of a step or of a loop; `label` is the answer of a branch, the
  `Confidence_Below` of a `Route`, or `null`.
- `loops`: `id`, `form` (`until`, `times`, `over` or `for`), `label`, `at_most` and `parent`;
  and the keys it uses, `null` for what the loop does not have: `until`, the path of the answer it
  watches; `items`, the list it goes over; `item`, the name each pass gives its element; `collect`, what
  each pass hands over; and `into`, the list that gathers it.

## Versions

AIPR uses `MAJOR.MINOR.PATCH`. Until 1.0, a change that breaks what this page promises raises the
minor version; from 1.0 on, the major one. Pin the minor version until then.

- **Breaking:** removing or renaming something public, changing what it means, or requiring a new
  argument or a new method of a port.
- **Not breaking:** a new function, an optional field, a new key in a JSON format, a new status, a
  new event or a new failure code. Ignore the ones you do not know, and do not assume that a status
  other than `done` is `failed`.
- **Not promised:** the text of messages, reasons and prompts. Use the codes.

`format_version` is 1 in the run file and in the graph, each on its own count. It goes up only when
a key is removed or changes its meaning. A run file without it was written before it existed.
Before 1.0 one meaning changed without raising it: a token count that is not known is `null`, and the
first run files with `usage` have a 0 there.
