# Keep the CSV report and the validation result

The exporter exits `0` whenever it writes a row, even if that row says `fail`.
Use `examples/check_with_csv.py` to pass the validator's JSON to the exporter
in memory and keep the validation result as the CI step's exit code.

| Exit code | Meaning |
| --- | --- |
| `0` | Validation passed and the CSV contains a `pass` row. |
| `1` | Validation failed and the CSV contains a `fail` row. |
| `2` | An input, subprocess or output error prevented a reliable report. Check stderr. |

## Run locally

Run from the repository root with Python 3.11 or newer. The example works
offline with the standard library. It uses argument lists without a shell
and keeps the raw JSON out of the logs.

Use a **new output path** each time. The script creates the file exclusively
after export succeeds. It refuses to overwrite an input, a link to it or an
earlier report. The parent directory must exist.

```sh
python examples/check_with_csv.py examples/clean.txt --baseline examples/baseline.txt --csv clean.csv
echo $?  # 0

python examples/check_with_csv.py examples/regression.txt --baseline examples/baseline.txt --csv regression.csv
echo $?  # 1
```

The regression fixture intentionally includes a protected domain and a public
suffix. Use it only for testing.

## GitHub Actions

After checkout and Python setup, give each attempt its own output path.
The following Bash step exposes the path for upload only when the script
finishes writing a report. It preserves the original exit code.

```yaml
- name: Check list and export counts
  id: check
  shell: bash
  run: |
    report="$RUNNER_TEMP/clean-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT.csv"
    status=0
    python examples/check_with_csv.py examples/clean.txt --baseline examples/baseline.txt --csv "$report" || status=$?
    if [ "$status" -le 1 ] && [ -s "$report" ]; then
      echo "report=$report" >> "$GITHUB_OUTPUT"
    fi
    exit "$status"
```

In the artifact upload step, use `if: ${{ always() && steps.check.outputs.report != '' }}`
and set `path` to `${{ steps.check.outputs.report }}`. This keeps the report
available after a failed validation. Ignore any file left after exit `2`,
since a write error can leave a partial file.
