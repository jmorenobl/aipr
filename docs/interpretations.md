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
| An agent's or script's `choice` or `true_or_false` answer | §2.4: stored as `{"value": v}`; a script receives `state["tone"]["value"]`; `Read tone.value` gives the plain value | Stored and sent to scripts as the plain value; REC-025 pins it | Roadmap 5, first batch |
| `Requires` | §2.2: `missing_requires`, checked before the first `Execute` | Not checked | Roadmap 5 |
| Line breaks | Carry no meaning | The parser reads line by line | Roadmap 5 |
| `score` questions and `History` in `Decide` | Defined | `unsupported` | Roadmap 5 |
| `<loop>.index` | Defined | Not supported | Roadmap 5 |
| `<loop>.iterations` read inside its own body | `unknown_field` in the reference | `unavailable_key` | To check against the spec |

## Decisions

| Doubt | Decision | Fixed by |
|---|---|---|
| Who drives a run | The orchestrator walks the graph and launches the agent at each `Task_Agent`; the agent never sees the procedure. The runtime contract is unchanged: same state, same result. | `features/run.feature` |
| A rejected answer | aipr's gates (type check, checks, judge) may retry a `Task_Agent` with the reason; the spec's type check is the first gate. Retries are aipr's own. | `features/gates.feature` |
| aipr-only configuration | Lives in `aipr.toml`, never in `procedure.aip`, so the procedure stays portable. | `features/gates.feature` |
| The record of a run | aipr's own run file and `aipr trace`. The reference-format export (`--aip-home`) is frozen at `fc820df`. | `features/record*.feature` |
