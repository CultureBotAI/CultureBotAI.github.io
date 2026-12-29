"""Protect historical reports and reject ambiguous website checks (#819–822)."""

from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


HELPERS = Path(__file__).resolve().parents[1] / "scripts/adhoc"
sys.path.insert(0, str(HELPERS))
import compare_hub_20261220 as comparison
from verify_matrix_20261229 import DAY, checked_rows


class RefreshEvidenceTests(unittest.TestCase):
    def test_new_base_requires_separate_outputs_before_reading_sources(self):
        for tool, arguments, flag in [
            ("claims", ["--snapshot", "unused"], "--output"),
            ("claims", ["--snapshot", "unused", "--output",
                        "_fleet/reviews/refresh-20261220/claims.json"], "--output"),
            ("compare_hub", ["--write"], "--date"),
            ("compare_hub", ["--write", "--date", "2026-12-20"], "--date"),
        ]:
            with self.subTest(tool=tool, arguments=arguments):
                run = subprocess.run(
                    [sys.executable, "-B", HELPERS / f"{tool}_20261220.py",
                     "--base", "new-edition", *arguments],
                    cwd=HELPERS.parents[1], capture_output=True, text=True,
                )
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertIn(f"requires {flag}", run.stderr)

    def test_report_creates_the_edition_directory(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(comparison, "ROOT", Path(temp)):
            comparison.save_report(datetime(2026, 12, 29), "Review\n")
            path = Path(temp) / "_fleet/reviews/refresh-20261229/counts.md"
            self.assertEqual(path.read_text(), "Review\n")

    def test_website_evidence_requires_disjoint_dated_inputs(self):
        catalogue = {"mechs": {"AssayMech": {}}, "checked_on": DAY}
        dated = {"checked_on": DAY}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            checked_rows(catalogue, {"AssayMech": dated})
        for row in ({}, {"checked_on": "2026-12-28"}):
            with self.assertRaisesRegex(ValueError, "project date"):
                checked_rows(catalogue, {"GapMech": row})
        rows = checked_rows(catalogue, {"GapMech": dated})
        self.assertEqual(set(rows), {"AssayMech", "GapMech"})
