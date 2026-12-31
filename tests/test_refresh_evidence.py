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
import claims_20261220 as claims
import refresh_hub_pins_20261204 as pins
from verify_matrix_20261229 import DAY, checked_rows


class RefreshEvidenceTests(unittest.TestCase):
    def test_source_audit_and_refresh_include_kg_microbe(self):
        self.assertIn("kg-microbe.md", pins.FILES)
        self.assertEqual(claims.SOURCES, pins.FILES)

    def test_pin_captions_with_shared_prefixes_are_independent(self):
        old, new = "a" * 40, "b" * 40
        plan = {old: ("example", new, Path("Example"))}
        before, after = "docs/a.md@" + old, "docs/a.md@" + new
        with patch.object(pins, "git"), patch.object(
            pins, "translated_line", side_effect=lambda *args: args[-1] + 1
        ):
            for suffix in ("", ":2"):
                text = f"{before}{suffix} {before}:22"
                result = pins.CAPTION.sub(lambda m: pins.advance_caption(m, plan), text)
                self.assertEqual(result, f"{after}{':3' if suffix else ''} {after}:23")

    def test_current_anchors_use_new_line_numbers_and_validate_the_end(self):
        path = "docs/DOMAIN.md"
        url = f"https://github.com/CultureBotAI/Example/blob/{'a' * 40}/{path}#L2-L4"
        anchor = claims.line_numbers(claims.LINK.search(f"[domain]({url})")[5])
        self.assertIsNone(claims.line_numbers(claims.LINK.search(url.split("#")[0])[5]))
        with patch.object(claims, "read", return_value="intro\none\nextra\ntwo") as read:
            self.assertEqual(claims.check_anchor(".", path, "new", "new", anchor), {2: 2, 4: 4})
            read.assert_called_once_with(".", "new", path)
            for invalid in ("0", "2-L5", "3-L2"):
                with self.assertRaisesRegex(ValueError, "Invalid anchor"):
                    claims.check_anchor(".", path, "new", "new", invalid)
        with patch.object(claims, "read", side_effect=["intro\none\nextra\ntwo", "one\ntwo"]):
            self.assertEqual(claims.check_anchor(".", path, "old", "new", "1-L2"), {1: 2, 2: 4})

    def test_refresh_translates_both_range_endpoints_independently(self):
        old, new = "a" * 40, "b" * 40
        source = f"https://github.com/CultureBotAI/Example/blob/{old}/docs/DOMAIN.md"
        plan = {old: ("example", new, Path("Example"))}
        data = {old: b"one\ntwo\nthree\n", new: b"intro\none\nextra\ntwo\nthree\n"}

        def read(_repo, action, *args):
            if action == "show":
                return data[args[-1].split(":")[0]]
            return b""

        pins.translated_line.cache_clear()
        self.addCleanup(pins.translated_line.cache_clear)
        with patch.object(pins, "git", side_effect=read):
            def advance(text):
                return pins.LINK.sub(lambda m: pins.advance_link(m, plan), text)

            target = source.replace(old, new)
            for fragment in ("#L", "#L0", "#L1C1-L3C5", "#L1-3", "#L1-L3-L5"):
                text = f"[domain]({source}{fragment})"
                with self.assertRaisesRegex(ValueError, "Unsupported GitHub"):
                    advance(text)
                with self.assertRaisesRegex(ValueError, "Unsupported GitHub"):
                    claims.line_numbers(claims.LINK.search(text)[5])
            self.assertEqual(advance(f"{source}#L1 {source}#L1-L3"),
                             f"{target}#L2 {target}#L2-L5")
            with self.assertRaisesRegex(ValueError, "Reversed"):
                advance(source + "#L3-L1")
            with self.assertRaisesRegex(ValueError, "Evidence line changed"):
                advance(source + "#L1-L4")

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
