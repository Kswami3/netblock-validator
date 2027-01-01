"""Run this action's validator on files in the caller's checkout."""

import os
import runpy
import secrets
import sys
from pathlib import Path


def workspace_file(root: Path, name: str) -> str:
    path = Path(name)
    if path.anchor or ".." in path.parts:
        raise ValueError
    target = (root / path).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError
    return str(target)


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
    sys.argv = ["netblock-validator", *args, "--", candidate]
    # A list or filename may contain text that looks like runner commands.
    token = secrets.token_hex(24)
    print(f"::stop-commands::{token}", flush=True)
    try:
        runpy.run_module("netblock_validator", run_name="__main__")
    finally:
        print(f"::{token}::", flush=True)


if __name__ == "__main__":
    main()
