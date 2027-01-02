# AIPR — AIP Runner

**Your agent does the thinking. AIPR does the driving.**

AIPR runs procedures written in the **Agent Instruction Protocol (AIP)** 0.9, the language for agent
skills created by Zach Blumenfeld and Jim Webber at Neo4j. You write the procedure once. AIPR walks
it step by step, runs the scripts, asks a decision model the judgment questions, and calls your
agent (Claude Code, or any CLI that reads a prompt and prints JSON) only for the steps that really
need one. Every answer is checked before the run moves on, and every step is written down.

> **Status:** experimental. An independent implementation, not affiliated with Neo4j or the AIP
> project.

## Install

```bash
uv tool install aip-runner   # the command; or: pipx install aip-runner
uv add aip-runner            # the library; or: pip install aip-runner
```

The command is `aipr`, and the library is `import aipr`.

Python 3.12 or later, on Linux or macOS. Windows is not supported. AIPR uses only the standard
library at runtime.

## Use it

```bash
aipr validate my-procedure                        # is it valid AIP?
aipr graph my-procedure --format mermaid          # what does it look like?
aipr run my-procedure --inputs "$(cat inputs.json)" \
     --agent-cmd "claude -p --output-format json" # run it
aipr trace <run_id>                               # what happened, step by step?
```

`aipr make` writes a procedure from a description, with the agent you choose. A run can pause for an
answer, be cancelled and be resumed.

## More

- [Website](https://jmorenobl.github.io/aipr/)
- [README](https://github.com/jmorenobl/aipr#readme): what it is for, every command and the benchmarks
- [Using AIPR as a library](https://github.com/jmorenobl/aipr/blob/main/docs/api.md)
- [What of AIP it supports](https://github.com/jmorenobl/aipr/blob/main/docs/compatibility.md)
- [Changes of each version](https://github.com/jmorenobl/aipr/blob/main/CHANGELOG.md)
- [AIP itself](https://github.com/zach-blumenfeld/aip): the language, its compiler and its reference
  runtime

Apache License 2.0, the same as AIP.
