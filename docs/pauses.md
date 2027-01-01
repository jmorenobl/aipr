# Pauses: the design

Roadmap, item 10. A proposal until its scenarios are accepted; then what it says moves to
`docs/api.md`, `docs/interpretations.md` and `README.md`, and this file goes.

`runtime.md` (AIP `fc820df`), "Pauses", becomes normative for AIPR, together with what "Loops" and
"Batching `For` passes" say of a run that waits. Each decision says who settled it: **spec** (it
says so), **witness** (the spec is silent and the reference tool does it) or **aipr** (neither).

## Who answers

1. In AIP every `Task_Agent` pauses, and whoever drives the run answers. In AIPR the agent command
   is the one that answers by default, so a step pauses in two cases (aipr):
   - `aipr.toml` says so: `[steps.approve]` with `pause = true`.
   - the run has no agent: no `--agent-cmd`, or `RunPorts(agent=None)`. Then every `Task_Agent`
     pauses, which is what AIP describes.
2. Nothing new goes in `procedure.aip`.
3. A key of a step that `aipr.toml` does not know becomes `invalid_config` (aipr). Today it is
   ignored, so `pauses = true` would let the agent answer for the person without a word.

## The pause

The process ends with the run `paused`, exit code 4 (aipr; the reference uses 0, which in AIPR means
done). The run file, `RunResult.pause` and `aipr trace --json` have the same object under `pause`, and
`aipr run` and `aipr resume` print `{"run_id": R, "done": false, "pause": {...}}`:

    {"id": 1, "kind": "task", "step": "approve", "since": "2027-01-01T10:00:00.000+00:00",
     "tasks": [{"index": 0, "pass": 1, "passes": [{"loop": "each", "pass": 1}],
                "prompt": "...", "state": {...}, "references": [{"path", "description"}],
                "answer_with": {"approved": "true_or_false"}, "labels": {},
                "descriptions": {"approved": "Whether ..."}}]}

- The fields are those of `runtime.md` (spec), plus `id`, `since` (witness) and `descriptions`,
  what `Produce` says of each key, which a person needs and the prompt does not carry (aipr).
- Outside a loop `pass` is null and `passes` empty (witness). `pass_of` and `last_pass` are there
  when the innermost loop is an `Until` or a `Times` (spec; the witness leaves `Over` out).
- `index` and the passes of a task count from 0 (spec). The trace of AIPR still counts them from 1.
- `id` is how many times the run has been resumed, plus 1: it never repeats in a run.

## Answering

`aipr resume FOLDER RUN --pause ID --answers JSON [--answered-by NAME] [--agent-cmd CMD]`, and
`api.resume(loaded, run_file, ports, options, answers=api.PauseAnswers(pause_id, answers, answered_by))`.

4. The answers name their pause. In a loop two pauses can ask the same thing, and a late answer to
   the first must not count for the second (aipr).
5. `answers` is keyed by task index, `{"0": {...}, "1": {...}}`, or the one object when there is
   one task (spec). Every task at once. They are by index when every key is a whole number and every
   value an object.
6. Refused whole, naming every wrong key and task: a key missing, a key not asked for, a type or a
   label that does not fit, a field beside `value`, a task left out, a task that does not exist
   (spec). `AnswersRefusedError`, a `UsageError` whose `problems` are data (`task`, `key`, `gate`,
   `message`); exit code 3, as bad inputs. The agent command still may add keys, which are left out. Nothing is saved and the pause stands. There is no limit of attempts.
7. The checks and the judge of the step run on an answer from outside too, whoever gave it (aipr):
   a gate that is configured is never skipped. First the types of every task, then the checks of
   every task, then the judge. A rejection is a refusal like the others. A judge that
   cannot run rejects nothing: `AgentUnavailableError`, exit code 3, and the pause stands. Every try pays for its
   judge, and a refused try leaves no record.
8. An accepted answer is in the trace at once (spec), one entry per task: `attempts` 1, its `log`,
   `answered_by` `{"agent": NAME, "session": null}` (what the caller says, not verified; null if nothing),
   `waited_seconds` and `pause`, the id of its pause.
9. `resume` with no answers on a paused run is refused: the agent never answers a pause on its own.
   To hand the step to the agent, cancel the run and resume it.

## A `For`

10. `runtime.md` lets a runtime run the passes of a `For` together and send out as one pause the
    ones that wait at one step. AIPR runs them one after another; when a pass waits, it leaves it
    there and goes on with the next. When all have finished or wait, the run pauses at the step of
    the first that waits, with a task for each that waits at that step, also across nested `For`s.
    The ones that wait at another step come in the next pause (spec, witness).
11. The batch is the whole list, up to `At_Most`. There is no batch option (aipr).
12. A `For` in which nothing waits runs as today.
13. A pass that fails stops the run as `failed`; the ones that wait stay as they are and no other
    starts (spec). `resume` runs the failed step again and, when the rest is done, the run pauses.
14. An accepted answer whose pass has not gone on yet, because another one failed or the run was
    cancelled, is kept in `position`. Nobody is asked twice (aipr).
15. The trace is in input order, pass by pass: a pass that goes on writes after its own entries and
    before those of the passes after it (spec). No entry changes or goes. `resumes[].entries` is
    still how many entries there were, but inside such a `For` it does not say which ones.

## Two at once, cancelling, and the time

16. A pause has no end date. The run file keeps the pause and nobody is waiting, so two may answer. The port gains an
    optional method, `save_if_paused(run_id, record, pause_id) -> bool`: save only if the stored run
    is paused at that pause, in one step. The one that arrives second gets a `UsageError`: "pause 1
    of run R is over: it was answered or cancelled". `FileRunStore` does it with a lock of the system on the
    folder, which goes when its process dies. A store with no such method is refused when the run
    starts or goes on, if a step can pause; every other run needs nothing new. The lock needs Linux
    or macOS and a local disk: elsewhere `FileRunStore` refuses only the runs that can pause.
17. That first save has the accepted answers in the trace, before any step runs.
18. `aipr cancel RUN`, and `api.cancel(run_file, store)`, leave a paused run `cancelled` and return its `RunResult`, through the
    same door, so an answer and a cancel at once have one winner. As today, a cancelled run
    can be resumed: with no answers it pauses again, with a new `id` and a new `since`. Only a
    paused run can be cancelled this way.
19. A procedure that changed while the run waited is refused, as in any resume ("ran another bundle:
    load the version it ran"), and the pause stands. `aipr.toml` may change: the new one counts.
20. `waited_seconds` is from `since` to the accepted answer; `seconds` has only the work. In the
    entries without `pause`, `waited_seconds` is still what the agent command took.

## What stays

- `format_version` is still 1: there are new keys and one new status. A run file from before is read
  and resumed as it was. An AIPR from before refuses to resume a run with passes that wait, because the
  `For` in `position` then has `passes` instead of `collected`.
- `RunFinished` is still the last event of a call, now also with status `paused`. A step that
  waits has no events until it is answered.
- `aipr bench` and `aipr run --aip-home` refuse a run that can pause: neither has anybody to answer,
  and the record of the reference console is only for runs that ended.
- A run whose process dies between two steps stays `running` and cannot be resumed, also after an
  answer: the answer is in its trace, but the run has to start again. It is a gap of every run, not
  of pauses, and it needs a design of its own.
