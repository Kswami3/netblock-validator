# Review exception changes under a strict removal limit

These synthetic lists use only invented `.test` names. Run the commands from
the repository root with Python 3.11 or later; no DNS or network access is
needed.

| File | Rules |
| --- | --- |
| `examples/exceptions-before.txt` | `keep.test`, `@@\|\|ok.test^` |
| `examples/exceptions-after.txt` | `keep.test` |
| `examples/exceptions-replaced.txt` | `new.test`, `@@\|\|ok.test^` |

## Remove the exception

```sh
python -m netblock_validator examples/exceptions-after.txt --baseline examples/exceptions-before.txt --strict --max-removed 0 --format json
```

Exit 0: the block remains, but the exception was removed. In the JSON,
`passed` is true, `comparison.removed` is 0 and
`comparison.exceptions_removed` is 1.

## Restore the exception

```sh
python -m netblock_validator examples/exceptions-before.txt --baseline examples/exceptions-after.txt --strict --max-removed 0 --format json
```

Exit 0: `passed` is true, `comparison.removed` is 0 and
`comparison.exceptions_added` is 1.

## Replace the block without changing the list size

```sh
python -m netblock_validator examples/exceptions-replaced.txt --baseline examples/exceptions-before.txt --strict --max-removed 0 --format json
```

Exit 1: `passed` is false. The same number of distinct blocks remains, so
`comparison.drop_percent` is 0.0, but `comparison.removed` is 1 and
`comparison.removed_percent` is 100.0. The finding code is `removed-limit`.
Both exception-change counts are 0.

## Review before approval

`--max-removed` limits removals of distinct block rules, not exception rules.
A strict pass does not mean that no exception changed: inspect
`comparison.exceptions_added` and `comparison.exceptions_removed` separately.
These are list-comparison counts, not predictions of DNS resolution or actual
traffic. Review the intended exception changes before approving an update.
