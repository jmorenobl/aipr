# ruff: noqa
# Benchmark harness, not AIPR code: kept as it ran, outside the project's lint rules.
"""Write truth/truth.json from the hard-rule truth (harness/common.py) and the J labels.

J labels are the author's; where the blind labels (blind/labels_fable.json) exist and disagree, the
case is listed and the run fails until a person settles it in truth/settled.json.
"""

import json
import sys
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH / "harness"))
from common import expected  # noqa: E402

truth = {"_note": "missing is compared as a set: the policy fixes no order for it."}
settled = (
    json.loads((BENCH / "truth" / "settled.json").read_text())
    if (BENCH / "truth" / "settled.json").exists()
    else {}
)
blind_path = BENCH / "blind" / "labels_fable.json"
key = json.loads((BENCH / "truth" / "blind_key.json").read_text())
if not blind_path.exists():
    sys.exit("blind/labels_fable.json is missing: label the claims blind before writing the truth")
blind = {key[k]: v for k, v in json.loads(blind_path.read_text()).items()}
disagree = []
for prefix in ("dev", "test"):
    cases = json.loads((BENCH / "cases" / f"{prefix}.json").read_text())
    mine = json.loads((BENCH / "truth" / f"labels_{prefix}_mine.json").read_text())
    for cid, claim in cases.items():
        labels = mine[cid]
        if cid in settled:
            labels = settled[cid]["labels"]
        elif labels is not None and cid in blind:
            other = {k: blind[cid][k] for k in labels}
            if other != labels:
                disagree.append((cid, labels, other))
        truth[cid] = {**expected(claim, labels), "borderline": settled.get(cid, {}).get("why")}
perturb_path = BENCH / "cases" / "perturb.json"
if perturb_path.exists():
    for pid in json.loads(perturb_path.read_text()):
        truth[pid] = truth[pid.removeprefix("p-")]
for d in disagree:
    print("DISAGREE", *d)
if disagree:
    sys.exit(1)
(BENCH / "truth" / "truth.json").write_text(json.dumps(truth, indent=1) + "\n")
print(len(truth) - 1, "cases in truth.json")
