"""Turn one NetBlock Validator JSON report into a CSV header and one row of counts.

Usage: python report_to_csv.py [REPORT]    REPORT is a file, or - for standard input (default).

A failed validation still gives a row and exit code 0, because the export worked.
Exit code 2 means the input isn't a schema version 1 report. No row is written then.
"""

import csv
import json
import sys

COMPARED = (
    "added",
    "removed",
    "exceptions_added",
    "exceptions_removed",
    "duplicates_new",
    "duplicates_existing",
    "duplicates_resolved",
)


class ReportError(Exception):
    """The input is not a report this script can use."""


def member(parent: dict, name: str, where: str = "") -> object:
    if name not in parent:
        raise ReportError(f"{where}{name} is missing")
    return parent[name]


def section(report: dict, name: str, *, optional: bool = False) -> dict | None:
    value = member(report, name)
    if value is None and optional:
        return None
    if not isinstance(value, dict):
        raise ReportError(f"{name} must be an object")
    return value


def count(parent: dict, name: str, where: str = "") -> int:
    value = member(parent, name, where)
    # True is an int in Python, and text such as "=1+1" would be a formula in a spreadsheet.
    if type(value) is not int or value < 0:
        raise ReportError(f"{where}{name} must be a nonnegative integer")
    return value


def summary(report: object) -> dict[str, object]:
    """Return the CSV columns in order. None is an empty cell: there was nothing to compare."""
    if not isinstance(report, dict):
        raise ReportError("the report must be a JSON object")
    version = member(report, "schema_version")
    if type(version) is not int or version != 1:
        raise ReportError("schema_version must be 1")
    passed = member(report, "passed")
    if not isinstance(passed, bool):
        raise ReportError("passed must be true or false")

    row: dict[str, object] = {"verdict": "pass" if passed else "fail"}
    # These totals include the findings that --max-findings left out.
    for name in ("errors", "warnings", "omitted"):
        row[name] = count(report, name)
    candidate = section(report, "candidate")
    for name in ("blocks", "exceptions", "duplicates", "conflicts"):
        row[name] = count(candidate, name, "candidate.")
    baseline = section(report, "baseline", optional=True)
    row["baseline_blocks"] = None if baseline is None else count(baseline, "blocks", "baseline.")
    comparison = section(report, "comparison", optional=True)
    for name in COMPARED:
        row[name] = None if comparison is None else count(comparison, name, "comparison.")
    return row


def main(args: list[str]) -> int:
    if len(args) > 1:
        print("Usage: python report_to_csv.py [REPORT]", file=sys.stderr)
        return 2
    name = args[0] if args else "-"
    try:
        if name == "-":
            data = sys.stdin.buffer.read()
        else:
            with open(name, "rb") as file:
                data = file.read()
    except OSError as error:
        print(f"Cannot read the report: {error.strerror}.", file=sys.stderr)
        return 2
    try:
        report = json.loads(data)
    except (ValueError, RecursionError):
        print("Cannot use the report: it isn't valid JSON.", file=sys.stderr)
        return 2
    try:
        row = summary(report)
    except ReportError as error:
        print(f"Cannot use the report: {error}.", file=sys.stderr)
        return 2
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(row)
    writer.writerow(row.values())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
