"""Keep the CSV report and the validator's exit status in CI.

Run from the repository root with Python 3.11 or newer:

    python examples/check_with_csv.py LIST [--baseline FILE] --csv PATH

Use a new output file for each run. The exporter succeeds even on a failed
validation. Return the validator's 0 or 1 only after writing the row, and
return 2 for input, execution or output errors. Keep raw JSON in memory.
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
    parser.add_argument(
        "--csv",
        metavar="FILE",
        required=True,
        help="new file path for the CSV row (must not already exist)",
    )
    options = parser.parse_args(argv)

    validator_args = [
        sys.executable, "-B", "-m", "netblock_validator",
        options.list, "--format", "json",
    ]
    if options.baseline is not None:
        validator_args += ["--baseline", options.baseline]

    try:
        checked = run(validator_args)
        if checked.returncode == 2:
            # The CLI puts its input diagnostic on stderr and JSON on stdout.
            print(checked.stderr.decode("utf-8", errors="replace").rstrip(), file=sys.stderr)
            return 2
        if checked.returncode not in (0, 1):
            print("The validator failed unexpectedly.", file=sys.stderr)
            return 2

        exported = run([sys.executable, "-B", str(EXPORTER)], data=checked.stdout)
    except subprocess.TimeoutExpired:
        print("The validator or CSV exporter timed out.", file=sys.stderr)
        return 2
    except OSError:
        print("Could not run the validator or CSV exporter.", file=sys.stderr)
        return 2

    if exported.returncode != 0 or not exported.stdout.strip():
        print("The exporter failed to produce a CSV report.", file=sys.stderr)
        return 2

    # Exclusive creation also protects inputs reached through another name.
    try:
        with open(options.csv, "xb") as output:
            output.write(exported.stdout)
    except FileExistsError:
        print("CSV destination already exists. Use a new path for each run.", file=sys.stderr)
        return 2
    except (OSError, ValueError):
        print("Cannot write the CSV. Check the destination and permissions.", file=sys.stderr)
        return 2

    return checked.returncode


if __name__ == "__main__":
    raise SystemExit(main())
