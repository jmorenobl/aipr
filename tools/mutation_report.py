"""Run mutmut and leave its counts where Lictor reads them.

Usage: uv run python tools/mutation_report.py OUT.json

Lictor launches control commands without a shell, so this chains the three mutmut steps:
run the mutants, export the counts (the JSON Lictor's "mutation" report reads), and print
every surviving mutant with its diff, so a failed `lictor check` says which test is missing.

mutmut runs pytest once per mutant in a forked process that exits without pytest's cleanup, so
every run leaves its basetemp behind, locked, and pytest never rotates it: one check left 1826
folders and 1.5 million inodes in /tmp/pytest-of-<user>, and a few checks filled the disk's
inodes (every mutant then died with ENOSPC and counted as "suspicious"). So mutmut's pytest
runs get a temporary root of their own (PYTEST_DEBUG_TEMPROOT), removed when this script ends.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

STATS = Path("mutants") / "mutmut-cicd-stats.json"


def _mutmut(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["mutmut", *args], capture_output=True, text=True, check=False)


def _run_in_own_temproot(out: Path) -> int:
    """main(), with pytest's temporary folders under a root that is removed afterwards."""
    with tempfile.TemporaryDirectory(prefix="aipr-mutation-") as root:
        os.environ["PYTEST_DEBUG_TEMPROOT"] = root
        return main(out)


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
            raise SystemExit(_run_in_own_temproot(Path(out)))
        case _:
            sys.stderr.write(__doc__ or "")
            raise SystemExit(3)
