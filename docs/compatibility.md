# Compatibility with the AIP 0.9 language

AIPR aims to be compatible with the AIP 0.9 **language**, not with the reference tool: the same
procedure must mean the same thing in both. It reads the same procedure folders
(`procedure.aip` plus `assets/`, `references/` and `scripts/`), calls scripts with the stdin/stdout
JSON contract, and uses the diagnostic codes the spec names. How a run is driven, what is
checked and what the user sees are AIPR's own. Where the spec is silent, AIPR decides and
records the decision in [`docs/interpretations.md`](interpretations.md), with the scenario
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
first script a run reaches, AIPR checks that the Python that runs scripts meets it
(`requires_unmet`); AIPR runs Python scripts only, so another interpreter, or a `Command` that is not `python <its Run_Script>` and its arguments, is `unsupported`, and so is a prompt file or an asset that is not UTF-8 text. The
parser reads tokens, not lines, so line breaks carry no meaning: a clause or a list may wrap and
steps may share a line; strings decode `\"`, `\\`, `\n` and `\t`, may span lines, and may be
triple-quoted or named. `score` answers speak labels like `choice` (the decision model's levels
are mapped to their labels), and `History true` sends the decision model the run so far. A loop's name is a key a step can
read: `<loop>.index` inside its body, `<loop>.iterations` after it, and the bare `index` and
`iterations`. Named strings that are defined twice, used without a definition or never used
are reported, and so is a procedure whose shape is wrong (no `Start`, a step that says nowhere to
go, a Route that reads two keys, a type that is not one of the language's). A `Read` may say the type it expects (`Read name: string "…"`) and a `Produce` may name several keys separated by commas; a name has one type in a file (the labels of a `choice` in any order, the levels of a `score` in theirs); the item of a loop over a collected list is what was collected, so a Route or an `Until` may be on it; an `Until` whose answer may already be there when the loop is reached may end with no pass run, so a key only its body writes cannot be read after it; a key only a pass of a `For` wrote is free again after the `For`, for a later step or a later item. A run checks its inputs against the types `Start` declares before it starts, and what each step reads before the step runs; a failed run says why with a code (`loop_cap`, `invalid_input`, `invalid_output`, `script_failed`, `timeout`…), in `aipr run`'s output and in `aipr trace --json`.

The compatibility fixtures in [`tests/fixtures/aip/`](../tests/fixtures/aip/) are the
`billing-support`, `billing-support-agent`, `dynamic-policy`, `fixed-policy`, `make_procedure` and
`ticket-triage` examples from the AIP repository, copied unchanged under the Apache
License 2.0 (see [`NOTICE`](../NOTICE)). All six validate, and the scenarios run `ticket-triage`,
`dynamic-policy` and `fixed-policy` end to end with test agents and a fake decision model.
