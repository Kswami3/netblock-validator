"""Checks of the CI example that keeps both the CSV row and the verdict."""

import csv
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "check_with_csv.py"
HEADER = (
    "verdict,errors,warnings,omitted,blocks,exceptions,duplicates,conflicts,"
    "baseline_blocks,added,removed,exceptions_added,exceptions_removed,"
    "duplicates_new,duplicates_existing,duplicates_resolved"
)


class CheckWithCsvTests(unittest.TestCase):
    def invoke(self, *args, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", str(EXAMPLE), *args],
            cwd=ROOT,
            capture_output=True,
            timeout=30,
            check=False,
        )
        out = result.stdout.decode("utf-8")
        err = result.stderr.decode("utf-8")
        self.assertEqual(result.returncode, expected, out + err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(out, "")
        return err

    def read_row(self, path: Path) -> dict[str, str]:
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], HEADER)
        rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_clean_update_keeps_pass_and_exit_zero(self):
        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "clean.csv"
            err = self.invoke(
                "examples/clean.txt", "--baseline", "examples/baseline.txt",
                "--csv", str(csv_path), expected=0,
            )
            self.assertEqual(err, "")
            row = self.read_row(csv_path)
            self.assertEqual(row["verdict"], "pass")
            self.assertEqual(row["added"], "1")
            self.assertEqual(row["removed"], "0")
            # The JSON report is piped in memory, never logged.
            self.assertNotIn('"schema_version"', err)
            self.assertNotIn('"passed"', err)

    def test_regression_writes_fail_row_but_propagates_exit_one(self):
        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "regression.csv"
            err = self.invoke(
                "examples/regression.txt", "--baseline", "examples/baseline.txt",
                "--csv", str(csv_path), expected=1,
            )
            self.assertEqual(err, "")
            row = self.read_row(csv_path)
            self.assertEqual(row["verdict"], "fail")
            self.assertEqual(row["errors"], "3")
            self.assertEqual(row["warnings"], "1")
            self.assertNotIn('"schema_version"', err)

    def test_synthetic_list_without_baseline_passes(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            hosts = folder / "synthetic.txt"
            hosts.write_text("alpha.example.test\nbeta.example.test\n", encoding="utf-8")
            csv_path = folder / "synthetic.csv"
            err = self.invoke(str(hosts), "--csv", str(csv_path), expected=0)
            self.assertEqual(err, "")
            row = self.read_row(csv_path)
            self.assertEqual(row["verdict"], "pass")
            self.assertEqual(row["blocks"], "2")
            self.assertEqual(row["baseline_blocks"], "")

    def test_missing_input_exits_two_and_writes_no_csv_row(self):
        with TemporaryDirectory() as directory:
            csv_path = Path(directory) / "missing.csv"
            err = self.invoke(
                str(Path(directory) / "does-not-exist.txt"),
                "--baseline", "examples/baseline.txt",
                "--csv", str(csv_path),
                expected=2,
            )
            self.assertTrue(err)
            self.assertNotIn('"schema_version"', err)
            self.assertFalse(csv_path.exists())

    def test_exporter_failure_fails_the_run_with_no_csv_row(self):
        from examples import check_with_csv

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            broken = folder / "broken_exporter.py"
            broken.write_text("import sys\nsys.stderr.write('export broke\\n')\nraise SystemExit(3)\n", encoding="utf-8")
            csv_path = folder / "broken.csv"
            with mock.patch.object(check_with_csv, "EXPORTER", broken):
                code = check_with_csv.main([
                    "examples/clean.txt", "--baseline", "examples/baseline.txt",
                    "--csv", str(csv_path),
                ])
            self.assertEqual(code, 2)
            self.assertFalse(csv_path.exists())

    def test_exporter_empty_output_fails_the_run(self):
        from examples import check_with_csv

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            silent = folder / "silent_exporter.py"
            silent.write_text("raise SystemExit(0)\n", encoding="utf-8")
            csv_path = folder / "silent.csv"
            with mock.patch.object(check_with_csv, "EXPORTER", silent):
                code = check_with_csv.main([
                    "examples/clean.txt", "--baseline", "examples/baseline.txt",
                    "--csv", str(csv_path),
                ])
            self.assertEqual(code, 2)
            self.assertFalse(csv_path.exists())


if __name__ == "__main__":
    unittest.main()
