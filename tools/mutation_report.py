"""Run mutmut and leave its counts where Lictor reads them.

Usage: uv run python tools/mutation_report.py OUT.json

Lictor launches control commands without a shell, so this chains the three mutmut steps:
run the mutants, export the counts (the JSON Lictor's "mutation" report reads), and print
every surviving mutant with its diff, so a failed `lictor check` says which test is missing.
"""

import shutil
import subprocess
import sys
from pathlib import Path

STATS = Path("mutants") / "mutmut-cicd-stats.json"


def _mutmut(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["mutmut", *args], capture_output=True, text=True, check=False)


def _survivors() -> list[str]:
    listing = _mutmut("results").stdout.splitlines()
    return [line.split(":")[0].strip() for line in listing if line.rstrip().endswith("survived")]


def main(out: Path) -> int:
    run = _mutmut("run")
    if run.returncode != 0:
        sys.stderr.write(run.stdout + run.stderr)
        return run.returncode
    exported = _mutmut("export-cicd-stats")
    if exported.returncode != 0 or not STATS.exists():
        sys.stderr.write(exported.stdout + exported.stderr)
        return exported.returncode or 1
    shutil.copyfile(STATS, out)
    sys.stdout.write(STATS.read_text(encoding="utf-8") + "\n")
    for name in _survivors():
        sys.stdout.write(f"\nSurvived: {name}\n{_mutmut('show', name).stdout}")
    return 0


if __name__ == "__main__":
    match sys.argv[1:]:
        case [out]:
            raise SystemExit(main(Path(out)))
        case _:
            sys.stderr.write(__doc__ or "")
            raise SystemExit(3)
