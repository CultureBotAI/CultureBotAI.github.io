"""Offline regression for PathwayMech #1132 and X-Mech #871, 2027-01-02."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/adhoc"))
import kgm_link_sites_20270102 as rollout  # noqa: E402
import kgm_check_links_20270102 as checks  # noqa: E402


class NativeLinksTests(unittest.TestCase):
    def test_legacy_statuses(self):
        from contextlib import redirect_stdout
        from io import StringIO
        import json

        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "hub-pr").write_text(
                "https://github.com/CultureBotAI/CultureBotAI.github.io/pull/866"
            )
            contexts = [
                {"context": "passing", "state": "SUCCESS"},
                {"context": "waiting", "state": "PENDING"},
                {"name": "failing", "conclusion": "FAILURE"},
            ]
            roll = {"contexts": {"nodes": contexts}}
            pr = {
                "state": "OPEN",
                "isDraft": True,
                "mergeable": "MERGEABLE",
                "headRefOid": "tip",
                "commits": {"nodes": [{"commit": {"statusCheckRollup": roll}}]},
            }
            data = json.dumps({"data": {"hub": {"pullRequest": pr}}})
            output = StringIO()
            with (
                patch.object(checks.subprocess, "check_output", side_effect=[data, "tip"]),
                redirect_stdout(output),
            ):
                checks.check(work, ["hub"])
            self.assertIn("waiting", output.getvalue())
            self.assertIn("failing", output.getvalue())
            self.assertNotIn("passing", output.getvalue())

    def test_generator_wrap_repeat_and_rejection_of_drift(self):
        name = "PathwayMech"
        source, anchor, build, landing = rollout.TARGETS[name]
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            repo = work / "sites-src" / name
            (work / "matched").mkdir()
            (work / "matched" / f"{name}.json").write_text('{"included":true}')
            for path in (source, landing, "data/pathways/record", "history/event"):
                (repo / path).parent.mkdir(parents=True, exist_ok=True)
                (repo / path).touch()
            original = anchor + "</p>"
            (repo / source).write_text(original)

            def git(args, **kwargs):
                if args[1] == "branch":
                    return rollout.BRANCH
                if args[1] == "ls-tree":
                    return (
                        b"history/event\x00" if args[-1] == "history" else b"data/pathways/record\x00"
                    )
                self.assertEqual(args[1], "diff")
                return changes

            def render(directory, *args):
                if args == ("just", build):
                    text = (directory / source).read_text()
                    (directory / landing).write_text(text.replace("\\" + "\n", ""))

            with (
                patch.object(rollout.subprocess, "check_output", git),
                patch.object(rollout, "run", render),
            ):
                changes = ""
                with self.assertRaisesRegex(ValueError, "expected changes"):
                    rollout.update(work, name, True)
                (repo / source).write_text(original)
                changes = f"{source}\n{landing}\n"
                rollout.update(work, name, True)
                self.assertLessEqual(max(map(len, (repo / source).read_text().splitlines())), 100)
                expected = original[:-4] + f' · <a href="{rollout.BASE}{name}">KG-Microbe map</a></p>'
                self.assertEqual((repo / landing).read_text(), expected)
                changes = ""
                rollout.update(work, name, True)
                self.assertEqual((repo / landing).read_text(), expected)
                for changes in (source, landing, "pages/other.html"):
                    with self.assertRaisesRegex(ValueError, "expected changes"):
                        rollout.update(work, name, True)
