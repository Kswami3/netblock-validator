"""Run the validator in CI and export a CSV row without hiding the verdict.

This offline example keeps both artefacts: the CSV row from
``examples/report_to_csv.py`` and the validator's own exit code (0 passed,
1 validation failed, 2 input or usage error). The exporter still exits 0
whenever it manages to write a row, so a CI step that runs only the exporter
would silently pass on a failed blocklist.

Usage (from the repository root, Python 3.11+ standard library only)::

    python examples/check_with_csv.py LIST --baseline BASELINE --csv OUT.csv

Arguments are passed as lists without a shell. The raw JSON report stays in
memory and is never written to stdout or stderr. The CSV file is only written
after both the validator and the exporter succeed at their own jobs; on a
missing input or any exporter failure the run fails and no CSV row is written.
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPORTER = ROOT / "examples" / "report_to_csv.py"


def run(arguments: list[str], *, data: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        arguments,
        cwd=ROOT,
        input=data,
        capture_output=True,
        timeout=30,
        check=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export a validator CSV row while preserving the validation exit code."
    )
    parser.add_argument("list", metavar="LIST", help="blocklist to validate")
    parser.add_argument("--baseline", metavar="FILE", help="previous revision to compare with")
    parser.add_argument("--csv", metavar="FILE", required=True, help="destination for the CSV row")
    options = parser.parse_args(argv)

    validator_args = [
        sys.executable, "-B", "-m", "netblock_validator",
        options.list, "--format", "json",
    ]
    if options.baseline is not None:
        validator_args += ["--baseline", options.baseline]

    checked = run(validator_args)
    if checked.returncode == 2:
        # Input or usage error: never export a row, and do not log the raw JSON.
        sys.stderr.write(checked.stderr.decode("utf-8", errors="replace"))
        return 2
    if checked.returncode not in (0, 1):
        sys.stderr.write("The validator failed unexpectedly.\n")
        return 2

    exported = run([sys.executable, "-B", str(EXPORTER)], data=checked.stdout)
    if exported.returncode != 0:
        sys.stderr.write(exported.stderr.decode("utf-8", errors="replace"))
        return 2
    if not exported.stdout:
        sys.stderr.write("The exporter produced no CSV.\n")
        return 2

    destination = Path(options.csv)
    if destination.exists() and not destination.is_file():
        sys.stderr.write("Cannot write the CSV destination.\n")
        return 2
    destination.write_bytes(exported.stdout)
    return checked.returncode


if __name__ == "__main__":
    raise SystemExit(main())
