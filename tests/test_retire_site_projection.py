"""Cleanup subprocess groups cannot outlive the surrounding site lease (#608)."""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/adhoc"))
from retire_site_projection_603 import run  # noqa: E402 - load the retained standalone helper


class CleanupProcessTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="site-cleanup-process-")
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.ready = root / "ready"
        self.marker = root / "late-side-effect"
        self.release = root / "release-child"
        self.parent_pid = root / "parent-pid"
        self.child = root / "child.py"
        self.child.write_text(
            "import os, sys, time\nfrom pathlib import Path\n"
            "Path(sys.argv[1]).write_text(str(os.getpid()))\n"
            "while not Path(sys.argv[3]).exists(): time.sleep(0.01)\n"
            "Path(sys.argv[2]).write_text('survived')\n"
        )
        self.parent = root / "parent.py"
        self.parent.write_text(
            "import os, subprocess, sys, time\nfrom pathlib import Path\n"
            "Path(sys.argv[4]).write_text(str(os.getpid()))\n"
            "subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[5]],\n"
            "                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
            "time.sleep(60)\n"
        )
        self.command = (sys.executable, str(self.parent), str(self.child),
                        str(self.ready), str(self.marker), str(self.parent_pid), str(self.release))
        self.addCleanup(self.stop_fixture)

    def stop_fixture(self):
        if self.parent_pid.exists():
            try:
                os.killpg(int(self.parent_pid.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass

    def wait_for_file(self, path):
        deadline = time.monotonic() + 10
        while not path.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(path.exists(), f"Timed out waiting for fixture file {path.name}")

    def assert_child_stopped(self):
        self.assertTrue(self.ready.exists(), "Real child must have started before the stop")
        # Release the child's write only after run() has returned or raised.
        self.release.touch()
        time.sleep(0.8)
        self.assertFalse(self.marker.exists(), "Child survived and wrote after command failure")

    def test_timeout_stops_delayed_child_before_returning(self):
        communicate = subprocess.Popen.communicate

        def communicate_after_start(process, input=None, timeout=None):
            if timeout is not None:
                self.wait_for_file(self.ready)
            return communicate(process, input, timeout)

        with mock.patch.object(subprocess.Popen, "communicate", communicate_after_start):
            with self.assertRaises(subprocess.TimeoutExpired):
                run(*self.command, timeout=0.4)
        self.assert_child_stopped()

    def test_surviving_fixture_child_can_write_after_its_parent_is_reaped(self):
        # Negative control for the two group-cleanup tests. Kill only the fixture parent.
        with subprocess.Popen(self.command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              start_new_session=True) as parent:
            try:
                self.wait_for_file(self.ready)
                parent.kill()
                parent.communicate(timeout=5)
                self.release.touch()
                self.wait_for_file(self.marker)
            finally:
                parent.kill()
        # The parent was reaped and the child's final write completed. An old
        # process-group ID must not be signalled later by the failure cleanup.
        self.parent_pid.unlink()

    def test_interruption_stops_delayed_child_before_returning(self):
        communicate = subprocess.Popen.communicate
        interrupted = False

        def interrupt_once(process, *args, **kwargs):
            nonlocal interrupted
            if not interrupted:
                interrupted = True
                self.wait_for_file(self.ready)
                raise KeyboardInterrupt
            return communicate(process, *args, **kwargs)

        with mock.patch.object(subprocess.Popen, "communicate", interrupt_once):
            with self.assertRaises(KeyboardInterrupt):
                run(*self.command)
        self.assert_child_stopped()

    def test_success_and_nonzero_exit_keep_the_command_contract(self):
        self.assertEqual(run(sys.executable, "-c", "print('finished')"), "finished")
        with self.assertRaises(subprocess.CalledProcessError) as raised:
            run(sys.executable, "-c", "raise SystemExit(7)")
        self.assertEqual(raised.exception.returncode, 7)


if __name__ == "__main__":
    unittest.main()
