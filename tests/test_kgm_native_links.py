"""Offline regression for PathwayMech #1132 and X-Mech #871, 2027-01-02."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/adhoc"))
import kgm_link_sites_20270102 as rollout  # noqa: E402


class NativeLinksTests(unittest.TestCase):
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
