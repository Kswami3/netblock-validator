# Keeping the CSV row and the validation result

`examples/report_to_csv.py` exits `0` whenever it writes a row, even when that
row says `fail`. In CI, running only the exporter hides a failed blocklist check.

`examples/check_with_csv.py` runs the validator with `--format json`, hands the
JSON straight to the exporter in memory, writes the CSV row, and then exits with
the validator's own code: `0` passed, `1` validation failed, `2` input or usage
error. The raw JSON is never logged. All subprocesses are called with argument
lists and no shell. Python 3.11+ standard library only; no network access.

## Run from the repository root

A clean comparison writes a `pass` row and exits `0`:

```sh
python examples/check_with_csv.py examples/clean.txt --baseline examples/baseline.txt --csv clean.csv
echo $?  # 0
```

A failing comparison still writes a `fail` row, but exits `1` so CI fails:

```sh
python examples/check_with_csv.py examples/regression.txt --baseline examples/baseline.txt --csv regression.csv
echo $?  # 1
```

A missing input exits `2` and writes no CSV row.

## Minimal CI step

```yaml
- run: python examples/check_with_csv.py examples/clean.txt --baseline examples/baseline.txt --csv report.csv
```

To inspect the CSV after a failed step, use a separate step that always runs
(`if: always()`) and uploads `report.csv` as an artifact. The CSV records the
verdict; the step exit code enforces it.

All example lists use synthetic `.test` names.
