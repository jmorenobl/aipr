# Interpretations of the AIP 0.9 spec

aipr aims to be compatible with the AIP language, not with the reference tool. This file
records where the line is, how a doubt is settled, every decision aipr took where the spec is
silent, and the known divergences that are still to be fixed.

## What aipr follows

The spec is pinned at the AIP repository commit `fc820df` (2026-12-11). The spec changes
without changing its version number, so a later revision is adopted on purpose, never by
default.

| Level | Documents | For aipr |
|---|---|---|
| Normative | `docs/language/spec.md` | Syntax, what is rejected and with which code, what a run does. |
| Normative in part | `docs/language/runtime.md` | What it says about the state, the result and when a run fails. Not the record, pauses or the cache. |
| Free | `docs/cli-json.md`, the bundle, the console, the MCP server, the CLI | The reference tool's own interface. aipr may differ. |

## How a doubt is settled

1. **The spec says it clearly:** aipr follows the spec, even where the reference tool does
   something else. A difference in the tool can be reported upstream.
2. **The spec is silent or ambiguous:** aipr decides and adds an entry below, with the spec
   section and the scenario that fixes the decision. What the reference tool does, checked by
   hand, is the best hint of the intent. It is a witness, never an oracle: it does not run in CI
   and no scenario is written from its output alone.
3. **Codes:** a case the spec names keeps the spec's code. aipr has its own codes only for what
   is aipr's own: `unsupported`, `unclosed_step`, `unsafe_path`, `invalid_config`.

## Known divergences, still to be fixed

| What | Spec | aipr today | Plan |
|---|---|---|---|
| Interpreters other than python, and `Command` | The glossary launches a script with the interpreter from `Requires`, or with `Command` | Python scripts only: another interpreter is `unsupported`; `Command` is not read | A batch of its own |
| A `Start` input of type `choice`, `score` or `true_or_false` | §2.2 treats it as an answer (`confidence_on_input`); the reference accepts `Read approved.value` on one | Stored as it arrives; a field read on it is not supported | To decide, with a scenario |
| A field an answer does not carry at run time (`Read tone.confidence` on an agent's answer) | Silent; the reference compiles it and fails the run at the step (`invalid_input`) | Compiles; the step does not receive the field | To decide, with a scenario |
| `Read name: string "…"` and several keys in one `Produce` (`Produce a: string "…", b: string "…"`) | Valid (§2.1) | A `syntax_error` | A batch of its own |
| The order of a step's clauses, and which clauses each kind of step admits | A `syntax_error` when broken (§2.1, "Steps") | Not checked | A batch of its own |
| A list a `For` collects, read by a step in a later loop | Available after the `For` (the reference accepts it) | `unavailable_key` | To fix, with a scenario |
| `unused_name` for a named string used as the description of a field | The spec counts any use where a string would go; the reference reports `unused_name` (info) | Batch 6 adds `unused_name`; such a use will count | Roadmap 5, batch 6 |
| Types written in another case (`TRUE_OR_FALSE`, `SCORE`) | Types are lowercase identifiers, never keywords (§6) | Accepted | To fix, with a scenario |
| A `{key}` in a `Task_Agent` prompt | An interpolation is a read (§2.1), checked like one | Not validated; a key the step's view lacks is left as written | To fix, with a scenario |
| The alias `Max` for `At_Most` | In the spec's alias table (§6, `At_Most` row) | Not accepted | Roadmap 5, batch 6c, with the other missing aliases |
| Twelve aliases of §6 (`Agent_Task`, `Input`, `Go_To`, `Run`, `Script`, `Template`, `Uses`, `Asset`, `Reference`, `When`, `Next_Pass`, `Max`) | Accepted | Not accepted | Roadmap 5, batch 6c |
| The gates' type check for `float`, `boolean`, `list`, `object`, `array` | An answer of the declared type (§2.4) | Any value passes | To fix, with a scenario |
| `Collect <loop key>` | Ambiguous: a loop's key follows the rules of any key, but no step produces it; the reference accepts the `For`'s own key, an inner loop's and bare `iterations`, and refuses bare `index` and an outer loop's | `unknown_key` | None until the spec says |
| A source written exactly as the read (`Read classification.polite` with `All classification.polite`, `Read polish.iterations` with `All polish.iterations`) | Valid (the reference compiles it) | `source_not_read` | To fix, with a scenario |
| A key declared with different labels or types on two arms of a Route | `type_mismatch` (§2.2) | The last declaration wins | With the `type_mismatch` batch |
| Whether a loop key used as an `Over` list or an `Aggregate` source is readable at that point | Availability applies (the reference gives `unavailable_key` for `For apply Over apply`) | Not judged: the loop key is refused for what it is | To fix, with a scenario |

## Decisions

| Doubt | Decision | Fixed by |
|---|---|---|
| Who drives a run | The orchestrator walks the graph and launches the agent at each `Task_Agent`; the agent never sees the procedure. The runtime contract is unchanged: same state, same result. | `features/run.feature` |
| A rejected answer | aipr's gates (type check, checks, judge) may retry a `Task_Agent` with the reason; the spec's type check is the first gate. Retries are aipr's own. | `features/gates.feature` |
| aipr-only configuration | Lives in `aipr.toml`, never in `procedure.aip`, so the procedure stays portable. | `features/gates.feature` |
| Answers of a `Task_Agent` or an `Execute` | Stored as answer objects (§2.4): a bare value as `{"value": v}`, a script's object as written; each aggregation as `{"value": bool}`. The same shape in the state, the run file, `aipr run`'s result, `trace --json`, a script's stdin and the prompt's `State:` line. | `features/answers.feature` (ANS-001, ANS-007, ANS-008), AGR-001..009, AGR-015, ASR-001/003/005/007, LRN-001/002/004/011/012, RUN-004, RUN-021, UNR-001, UNR-010, REC-019, REC-025 |
| What a step receives | What it read, as it is, under the last word of the path (§2.4): `Read tone.value` gives `{"value": ...}`, also `<decision>.<question>.value` and `<aggregate>.<aggregation>.value`; `End` returns what it read the same way. Two different reads that end in the same word are `ambiguous_read`; a field an answer or a key does not have is `unknown_field`. | ANS-009..011, ANS-017..024 |
| `{tone}` in a `Task_Agent` template, without a field | The spec is silent. aipr writes the object as JSON (`{"value": "angry"}`), as the reference does; any value that is not a string is written as JSON (`true`, `0.8`), a string as it is, and a path the state does not hold is left as written. | ANS-012, ANS-018 |
| What the gates see | aipr's own. A check and the judge see the state the step reads, as a script would, and the agent's answer once normalised to answer objects. A check no longer sees keys the step does not read. | ANS-014, ANS-015, ANS-016, ANS-025 |
| `Requires` | A header line, `Requires <interpreter> <version>`, keyword and interpreter in any case, the version a dotted number. It may be repeated, every line must be met (the spec does not say it repeats; the reference accepts it). A malformed one is a `syntax_error` on its own line; a header line after the first step, also inside a step, is a `syntax_error` that says it belongs in the header (the reference says, inside a step, that it is not a clause of the step). `missing_requires` once, at the first `Execute`. | `features/requires.feature` (REQ-001..012, REQ-018) |
| When `Requires` is checked | Just before the first `Execute` a run reaches (runtime.md): the Python that runs the scripts must be at least every version named, compared number by number. Otherwise the step fails with `requires_unmet`, the reference's name for a case the spec does not name, before the script runs. A run that reaches no `Execute` checks nothing. The record's `requires_checked` is true only when the check passed, as in the reference. | REQ-013..017, REC-029 |
| Line breaks | They carry no meaning (§2.1): a tokenizer reads the whole file and a parser reads clauses from the tokens, so a clause, a list or a step may wrap or share a line. A word where a name is expected is a name even when it spells a keyword; the only exception, to report a trailing comma, is a keyword written with a capital letter as an item of a `Read` or `Use` list. | `features/parser.feature` (PAR-001..010, PAR-045) |
| A key named like a keyword (`read`, `task`, `output`) | §2.1 lets a key be called like a keyword, so a word where a name is expected is a name, also `read: string` as a `Start` input; the reference rejects that input. | REQ-018, PAR-045 |
| The line of a diagnostic | The line of the first token of its clause (the keyword, or the name of an input, branch, question, criterion or aggregation); a token error is on the line of the character or of the opening quote. The reference sometimes uses the line of the token at fault (the key inside a wrapped `Read`); aipr keeps one line per clause. | PAR-011..014, PAR-046, PAR-047 |
| Multi-line double-quoted strings | Keep their line breaks and indentation as written: no trimming, no dedent, as the reference does. | PAR-013, PAR-015, PAR-016, PAR-022 |
| Escapes | `\"`, `\\`, `\n`, `\t` are decoded, left to right; any other backslash stays as written with the character after it (`\d`, `C:\dir`), as the reference does: the spec lists four escapes and calls nothing else an error. Triple-quoted strings are taken as written. | PAR-017..020 |
| A string never closed | `syntax_error` "unterminated string…" on the line of the opening quote of the string that reaches the end of the file; when a quote is missing earlier, the later ones pair up shifted and that is the last quote of the file. | PAR-031..033 |
| Text that does not parse | A `syntax_error` "expected <what>, got <found>" (§2.1 table: "the file does not parse"); `unknown_key` is only a key no step produces. `unclosed_step` stays for a step left open where a clause would start. | PAR-034..044, VAL-012 |
| Named strings | Only at top level (above `Procedure` or between steps and loops), anywhere in the file, used where a string would go, also before their definition; inside a step or a loop body a `syntax_error`. The header ends at the first step, loop or named string below `Procedure`. | PAR-023..030 |
| `score` | An answer type with labels, as `choice`, wherever `choice` goes: Decide questions, declared keys of `Execute`, `Task_Agent` and `Start`, Routes, conditions, `Confidence_Below`. Readable fields stay `value` and `confidence`. | `features/score.feature`, `features/score_run.feature` |
| A `score` reply from the decision model | The request sends the rubric as an array in level order (a level without a criterion sends its label). The answer stores `value` = the most probable level's label (the first in rubric order on a tie: the spec is silent, the reference does the same), `confidence` and `score` as the model gives them, `probabilities` keyed by label; `legend` is dropped. No maximum of levels: that is the model's limit (d3: 2 to 10), which fails the step with its HTTP error. | SCR-001..006, SCR-018 |
| Labels of a declared key | `question_labels` also for a key declared on `Produce` or `Start`: a `choice` or `score` key needs two labels, other types take none, no label twice (§2.2 table). | SCO-020..023 |
| `History true` | `History` is a keyword in any case; `true`/`false` are values, lowercase only (`History TRUE` is a `syntax_error`, as in the reference). With `History true` the request's `state` is `{"state": <reads>, "history": [...]}`: inside `state`, because d3 ignores unknown top-level fields, and not mixed with the reads, because a key may be called `history`. Without it the request is unchanged (the reference always double-wraps `state`). | HIS-001..005, HIS-010, REC-030 |
| What the history holds | One entry per step that ended ok before the `Decide`, in trace order, with the six keys of runtime.md's record entry: `step`, `kind`, `pass`, `passes`, `input`, `result`. No timings (runtime.md: batching changes only timings, so a result must not depend on them), no prompts or stdin (they repeat `input`), no loop-exit entries. A `For` pass sees what was written before that run of the `For` and its own pass, never a sibling (§2.6); a `Loop` pass sees earlier passes; after a `For`, all its passes. | HIS-006..009, HIS-011 |
| Loop keys | Each loop's name is a runtime key: `{"index": n}` (from 0) inside its body, `{"iterations": n}` once it has exited (0 when it exited at its head), never both. Read in a `Read` (any step, `End` included), a `Task_Agent` template or a `Decide` question, under the last word of the path; kept beside the state, never in it; in `result` only when `End` reads them. `<loop>.iterations` inside the body and `<loop>.index` after it are `unknown_field`; a loop neither running nor behind on every path is `unavailable_key` (`End` keeps its exemption, §2.2). A loop, item, `Into` list or `Start` input called `index`/`iterations` is `reserved_key`; one named like a loop is `duplicate_name`. | `features/loop_keys.feature`, `features/loop_keys_run.feature` |
| Bare `index` and `iterations` | `index` is the innermost running loop's, and the enclosing pass's again once a nested loop exits (runtime.md «The state»; the reference refuses it there). `iterations` is the last loop that exited in the actual run; statically it needs some loop exited on every path, not the same one. A `For` pass never sees its siblings' loops; after the `For`, `iterations` is the `For`'s. | LKR-005..011, LKY-010, LKY-011, LKY-024 |
| `Times, At_Most` | Allowed by omission (§2.6: a counted loop's count is its cap) and it changes nothing: `3 Times, At_Most 2` runs 3 passes, as in the reference. The comma is required (the reference also accepts `Times At_Most`). | LFM-021..023 |
| Named strings | Defined twice is `duplicate_name` (second definition); used and not defined, `unknown_name` (line of the clause that uses it); defined and not used, `unused_name`, an info. Every place a string may be written counts as a use, field descriptions and criterion texts included (the reference counts neither). `{name}` in a template is not a use: a name is not a key. Inside `Answer_Questions`, after `<word> :`, a word that spells a type opens a question; any other word followed by neither `[` nor a string, once a question exists, is a criterion's named string. | `features/names.feature` |
| Infos and warnings | Printed by `validate` only, sorted by line, before the `ok` line, and only for a procedure that validates: aipr reports one error at a time, the first, alone (the reference prints the infos beside the error). `--json` carries them with their severity. | NAM-007..009, NAM-012, NAM-014 |
| Where a procedure starts | At its `Start`, wherever it is written (§2.1 «Flow»: file order means nothing); no `Start` is `missing_start`, with no line, as `missing_end` (the reference gives line 1). `Start` and `End` have no name: the word after them is their description by name. | STR-001, STR-002, SRU-001, SRU-002, NAM-010 |
| The shape of a step | `start_in_loop` (wins over `duplicate_step`, as `end_in_loop`); `missing_type` for any typed `Produce` whose key is not followed by `:`; `missing_next_step` at the step's line, never followed by `unreachable_step`; `missing_clause` for an `Execute` without `Run_Script`; `route_reads_one`; `duplicate_branch` at the second branch, before `missing_branch` (the reference reports both). `unknown_step` carries the line of its flow clause, and a flow into `start` is `unknown_step`, not a cycle. | STR-003..013, STR-017..023 |
| Types | One of §6's lowercase words (`string`, `integer`, `float`, `number`, `boolean`, `list`, `array`, `object`, `true_or_false`, `choice`, `score`, `decision`, `aggregation`); anything else, capitals included, is a `syntax_error` that expects a type. | STR-014..016, STR-021 |
| The values of a Route | One rule for the five answer classes (a `choice`, `score` or `true_or_false` key of an `Execute`, a `Task_Agent` or a `Start` input, a decision's question, an aggregation): its labels, or `true` and `false`. `unknown_label` on the first wrong branch, `<v> is not a label of <read> (<values>)`; `missing_branch` and `condition_on_plain_value` on the `Read`. | ROU-001..007, ROU-010..012 |
| Several wrong branches | One `unknown_label` naming them all in file order (`<v1>, <v2> are not labels of …`), on the first wrong line, and never the `missing_branch` it causes (§2.2, one mistake, one error). | ROU-003, ROU-005..007 |
| `TRUE`, `Angry` as branch values | Compared as written: `unknown_label`, where the reference gives `syntax_error`. Same rule as `== TRUE`; unlike `History TRUE`, whose grammar admits only `true` and `false`. | ROU-008, ROU-009 |
| A Route's error against the `unreachable_step` it causes | The Route's own error comes first; `question_labels` and `duplicate_question` still come before the Route that reads them. | ROU-013, ROU-014, ROU-020 |
| What a Route cannot branch on | Anything that is not an answer is `condition_on_plain_value`: plain types, a `boolean`, `.value` or `.confidence`, an `Into` list, a loop item. | ROU-015..019, ROU-021 |
| A loop key as a source or a list | As an `Aggregate` source, `condition_on_plain_value`; as an `Over` or `For` list, `type_mismatch` on the header, with the loop's own word (`… is the list of For recount but it is not a list`). | LKY-025..028 |
| The record of a run | aipr's own run file and `aipr trace`. The reference-format export (`--aip-home`) is frozen at `fc820df`. | `features/record*.feature` |
