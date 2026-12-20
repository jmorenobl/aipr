# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Write cases/perturb.json: 10 test claims with the same meaning in another form (items in reverse
order, the claim's keys and each item's keys reordered). Their truth is their original's."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PICK = ["t03", "t07", "t10", "t11", "t12", "t17", "t19", "t21", "t26", "t30"]


def reorder(d: dict) -> dict:
    return {k: d[k] for k in sorted(d, reverse=True)}


def perturb(claim: dict) -> dict:
    items = [{k: i[k] for k in sorted(i)} for i in reversed(claim["items"])]
    return reorder({**claim, "items": items, "trip": reorder(claim["trip"])})


if __name__ == "__main__":
    test = json.loads((HERE / "test.json").read_text())
    out = {f"p-{cid}": perturb(test[cid]) for cid in PICK}
    (HERE / "perturb.json").write_text(json.dumps(out, indent=1) + "\n")
    print(len(out), "perturbed cases")
