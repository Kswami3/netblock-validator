"""Checks of the CI example that keeps both the CSV row and the verdict."""

import contextlib
import csv
import io
import os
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

    def assert_failed_run(self, args):
        from examples import check_with_csv

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(check_with_csv.main(args), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertTrue(err.getvalue().strip())
        self.assertNotIn("Traceback", err.getvalue())
        self.assertNotIn("schema_version", err.getvalue())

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
            self.assertIn("Could not find the candidate file.", err)
            self.assertNotIn("schema_version", err)
            self.assertFalse(csv_path.exists())

    def test_exporter_failure_or_empty_output_writes_no_csv(self):
        from examples import check_with_csv

        with TemporaryDirectory() as directory:
            folder = Path(directory)
            exporter = folder / "export.py"
            csv_path = folder / "report.csv"
            for status in (0, 3):
                with self.subTest(status=status), mock.patch.object(
                    check_with_csv, "EXPORTER", exporter
                ):
                    exporter.write_text(
                        "import sys\nsys.stderr.write('schema_version')\n"
                        f"if {status}: print('incomplete output')\n"
                        f"raise SystemExit({status})\n", encoding="utf-8"
                    )
                    self.assert_failed_run(["examples/clean.txt", "--csv", str(csv_path)])
                    self.assertFalse(csv_path.exists())

    def test_existing_destinations_preserve_inputs_and_reports(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            candidate = folder / "candidate.txt"
            baseline = folder / "baseline.txt"
            report = folder / "report.csv"
            original = {
                candidate: b"keep.test\nnew.test\n",
                baseline: b"keep.test\n",
                report: b"prior report\n",
            }
            for path, contents in original.items():
                path.write_bytes(contents)
            for dest in original:
                with self.subTest(destination=dest.name):
                    err = self.invoke(
                        str(candidate), "--baseline", str(baseline), "--csv", str(dest), expected=2,
                    )
                    self.assertTrue(err.strip())
                    self.assertNotIn("schema_version", err)
                    for path, contents in original.items():
                        self.assertEqual(path.read_bytes(), contents)

    def test_refuses_hard_link_to_candidate(self):
        with TemporaryDirectory() as directory:
            candidate = Path(directory) / "list.txt"
            linked = Path(directory) / "alias.csv"
            candidate.write_bytes(b"keep.test\n")
            try:
                os.link(candidate, linked)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"hard links unavailable: {exc}")
            self.invoke(str(candidate), "--csv", str(linked), expected=2)
            self.assertEqual(candidate.read_bytes(), b"keep.test\n")
            self.assertTrue(linked.samefile(candidate))

    def test_missing_output_parent_is_an_operational_error(self):
        with TemporaryDirectory() as directory:
            dest = Path(directory) / "missing" / "report.csv"
            for example in ("clean", "regression"):
                with self.subTest(example=example):
                    err = self.invoke(f"examples/{example}.txt", "--csv", str(dest), expected=2)
                    self.assertTrue(err.strip())
                    self.assertFalse(dest.exists())

    def test_subprocess_errors_do_not_log_reports(self):
        report = b'{"schema_version": 1}'
        checked = subprocess.CompletedProcess([], 0, stdout=report)
        with TemporaryDirectory() as directory:
            dest = Path(directory) / "report.csv"
            for stage in ("validator", "exporter"):
                for error in (subprocess.TimeoutExpired("test", 30, output=report), OSError()):
                    with self.subTest(stage=stage, error=type(error).__name__):
                        results = [error] if stage == "validator" else [checked, error]
                        with mock.patch("subprocess.run", side_effect=results) as run:
                            self.assert_failed_run(["examples/clean.txt", "--csv", str(dest)])
                        self.assertEqual(run.call_count, len(results))
                        self.assertFalse(dest.exists())

    def test_write_failure_overrides_validation_status(self):
        from examples import check_with_csv

        checked = subprocess.CompletedProcess([], 1, stdout=b'{"schema_version": 1}')
        exported = subprocess.CompletedProcess([], 0, stdout=b"verdict\nfail\n")
        writer = mock.mock_open()
        writer.return_value.write.side_effect = OSError("write failed")
        with mock.patch.object(check_with_csv, "run", side_effect=[checked, exported]):
            with mock.patch("builtins.open", writer):
                self.assert_failed_run(["examples/regression.txt", "--csv", "report.csv"])
        writer.return_value.write.assert_called_once_with(exported.stdout)


if __name__ == "__main__":
    unittest.main()
