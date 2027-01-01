"""Run this action's validator on files in the caller's checkout."""

import os
import secrets
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from netblock_validator.validator import Report


def workspace_file(root: Path, name: str) -> str:
    path = Path(name)
    if path.anchor or ".." in path.parts:
        raise ValueError
    target = (root / path).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError
    return str(target)


def append_summary(report: "Report") -> None:
    rows = [
        ("Verdict", "Passed" if report.passed else "Failed"),
        ("Errors", report.errors),
        ("Warnings", report.warnings),
        ("Blocks", report.candidate.blocks),
    ]
    if report.baseline is not None:
        rows.append(("Baseline blocks", report.baseline.blocks))
    if diff := report.comparison:
        rows.extend(
            [
                ("Comparison", "Completed"),
                ("Added blocks", diff.added),
                ("Removed blocks", diff.removed),
                ("Added exceptions", diff.exceptions_added),
                ("Removed exceptions", diff.exceptions_removed),
            ]
        )
    else:
        rows.append(("Comparison", "Unavailable"))
    table = "\n| Metric | Value |\n| --- | --- |\n"
    table += "".join(f"| {label} | {value} |\n" for label, value in rows)
    try:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
            stream.write(table)
    except (KeyError, OSError, ValueError):
        print("Warning: could not append the validation job summary.", file=sys.stderr)


def main() -> None:
    # Composite actions can be run directly without package metadata checks.
    if sys.version_info < (3, 11):  # noqa: UP036
        print("NetBlock Validator requires Python 3.11 or later.", file=sys.stderr)
        raise SystemExit(2)

    try:
        root = Path(os.environ["GITHUB_WORKSPACE"]).resolve(strict=True)
        candidate = workspace_file(root, os.environ["NB_CANDIDATE"])
        baseline = os.environ.get("NB_BASELINE")
        args = ["--baseline", workspace_file(root, baseline)] if baseline else []
    except (KeyError, OSError, RuntimeError, ValueError):
        print("Expected a relative file path inside the workspace for each list.", file=sys.stderr)
        raise SystemExit(2) from None

    for line in os.environ.get("NB_PROTECT", "").splitlines():
        host = line.strip()
        if host:
            args.append("--protect=" + host)
    strict = os.environ.get("NB_STRICT", "false").lower()
    if strict not in {"true", "false"}:
        print("The strict input must be true or false.", file=sys.stderr)
        raise SystemExit(2)
    summary = os.environ.get("NB_SUMMARY", "false").lower()
    if summary not in {"true", "false"}:
        print("The summary input must be true or false.", file=sys.stderr)
        raise SystemExit(2)
    if strict == "true":
        args.append("--strict")
    max_drop = os.environ.get("NB_MAX_DROP", "50")
    if baseline or max_drop != "50":
        args.append("--max-drop=" + max_drop)
    if max_removed := os.environ.get("NB_MAX_REMOVED"):
        args.append("--max-removed=" + max_removed)
    args.append("--format=" + os.environ.get("NB_FORMAT", "text"))

    # Python starts isolated. Import from the action, never the caller's checkout.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    # A list or filename may contain text that looks like runner commands.
    token = secrets.token_hex(24)
    print(f"::stop-commands::{token}", flush=True)
    try:
        from netblock_validator.cli import main as cli_main

        raise SystemExit(
            cli_main(
                [*args, "--", candidate],
                on_report=append_summary if summary == "true" else None,
            )
        )
    finally:
        print(f"::{token}::", flush=True)


if __name__ == "__main__":
    main()
