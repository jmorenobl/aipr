# Changelog

What counts as a breaking change, and which version it raises, is in
[`docs/api.md`](docs/api.md#versions).

## Unreleased

- **Breaking:** `criteria` with no `judge` in a `[steps.<name>]` table of `aipr.toml` is an
  `invalid_config` error. They were accepted and never checked. Add a `judge`, or remove them: a run
  that waits to be resumed can go on after either.
- Each node of `aipr.api.graph` and of `aipr graph --format json` has a `description`: the string the
  step has in `procedure.aip`, also when its `Prompt` is a file.

## 0.1.0

The first published version. On PyPI it is `aip-runner`; the command and the package are `aipr`.

- **The command:** `aipr validate`, `graph`, `run`, `resume`, `cancel`, `trace`, `make` and `bench`.
- **The language:** AIP 0.9, pinned at commit `fc820df`. What is supported is in
  [`docs/compatibility.md`](docs/compatibility.md).
- **The library:** `aipr.api`, with what it promises in [`docs/api.md`](docs/api.md), and
  `aipr.examples`, five procedures to check a program that embeds AIPR.

If you installed AIPR from the repository before this version, two things may have changed for you:

- `aipr run` and `aipr resume` exit with code 4 when the run is paused. Do not read it as a failure.
- An unknown key in a `[steps.<name>]` table of `aipr.toml` is an `invalid_config` error.
