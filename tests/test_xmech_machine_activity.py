"""Exercise per-Mac counts and failure handling for the Pages activity skill."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/adhoc"))
import xmech_machine_activity as machines
import xmech_pages_activity as activity

NAME = "ExampleMech"
REPO = "CultureBotAI/ExampleMech"
START = "2026-01-01T00:00:00Z"
SITE = "2026-01-02T00:00:00Z"
END = "2026-01-03T00:00:00Z"
A, B, C, D = (letter * 40 for letter in "abcd")
T = machines.epoch(SITE)
ROW = {"repo": REPO, "hub": {"revisions": [A], "opened_prs": [10, 11]},
       "deployment": {"since": SITE}, "pr_heads": {"10": C, "11": D}}
REMOTE = {"ssh": ["primary", "backup"], "host_key": "trusted.example"}


def git(path, *args, when=START):
    env = dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    return subprocess.check_output(
        ["git", "-C", str(path), "-c", "user.name=Fixture", "-c",
         "user.email=fixture@example.invalid", "-c", "commit.gpgSign=false",
         "-c", "core.hooksPath=/dev/null", *args],
        env=env, text=True, stderr=subprocess.PIPE).strip()


class MachineTests(unittest.TestCase):
    def hub_release_fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve()
        hub = home / "Documents/newera/CultureBotAI/CultureBotAI.github.io"
        worktree = hub / ".temp/onboarding"
        git(home, "init", "-b", "main", str(hub))
        git(hub, "commit", "--allow-empty", "-m", "hub")
        git(hub, "worktree", "add", "--detach", str(worktree), "HEAD")
        release = worktree / ".temp/claw/.temp" / NAME
        primary = home / "Documents/VIMSS/ontology/Mechs" / NAME
        for path in (primary, release):
            git(home, "init", "-b", "main", str(path))
            git(path, "remote", "add", "origin", "https://github.com/" + REPO + ".git")
            git(path, "commit", "--allow-empty", "-m", str(path.parent),
                when=START if path == primary else SITE)
        request = {"members": {NAME: {"repo": REPO, "start": START}}, "end": END}
        return home, hub, release, request

    def test_hub_release_under_aliased_ancestor(self):
        home, _, release, request = self.hub_release_fixture()
        alias = home / "alias"
        alias.mkdir()
        (alias / "Documents").symlink_to(home / "Documents", target_is_directory=True)
        with patch.object(Path, "home", return_value=alias):
            row = machines.collect(request)[NAME]
        self.assertEqual(set(row["records"]), {git(release, "rev-parse", "HEAD")})
        self.assertEqual(row["warnings"], [])

    def test_hub_release_survives_broken_earlier_worktrees(self):
        home, hub, release, request = self.hub_release_fixture()
        broken = [hub / ".temp" / name for name in ("broken-one", "broken-two")]
        for tree in broken:
            git(hub, "worktree", "add", "--detach", str(tree), "HEAD")
            (tree / ".temp/claw/.temp").mkdir(parents=True)
            (tree / ".git").write_text("gitdir: missing-git-directory\n")

        # Control only the order of the hub listing. All Git lookups on the
        # individual worktrees still exercise real broken and valid checkouts.
        real_git = machines.git_output

        def ordered_git(path, *args):
            listing = real_git(path, *args)
            if path == hub and args == ("worktree", "list", "--porcelain", "-z"):
                records = {entry.split("\0", 1)[0]: entry
                           for entry in listing.split("\0\0") if entry}
                order = [hub, *broken, hub / ".temp/onboarding"]
                return "".join(records[f"worktree {tree}"] + "\0\0" for tree in order)
            return listing

        with (patch.object(Path, "home", return_value=home),
              patch.object(machines, "git_output", ordered_git)):
            row = machines.collect(request)[NAME]
        self.assertEqual(set(row["records"]), {git(release, "rev-parse", "HEAD")})
        self.assertEqual(row["warnings"], ["Could not verify all hub release worktrees"])

    def test_hub_release_clone_adds_recent_history_but_not_archived_snapshots(self):
        home, hub, release, request = self.hub_release_fixture()
        archive = hub / ".temp/archive"
        git(home, "init", "-b", "main", str(archive))
        saved = archive / ".temp/claw/.temp" / NAME
        git(home, "init", "-b", "main", str(saved))
        git(saved, "remote", "add", "origin", "https://github.com/" + REPO + ".git")
        git(saved, "commit", "--allow-empty", "-m", "archive", when=SITE)
        with patch.object(Path, "home", return_value=home):
            row = machines.collect(request)[NAME]
            self.assertEqual(row["clones"], 2)
            self.assertEqual(set(row["records"]), {git(release, "rev-parse", "HEAD")})
            self.assertEqual(row["warnings"], [])

            # Even a registered worktree must not follow intermediate links.
            linked = hub / ".temp/linked"
            git(hub, "worktree", "add", "--detach", str(linked), "HEAD")
            (linked / ".temp").mkdir()
            (linked / ".temp/claw").symlink_to(archive / ".temp/claw", target_is_directory=True)
            self.assertEqual(machines.collect(request)[NAME], row)

            # A dependency can have a matching origin and a different HEAD.
            parent = hub / ".temp/dependencies"
            git(hub, "worktree", "add", "--detach", str(parent), "HEAD")
            claw = parent / ".temp/claw"
            git(home, "init", "-b", "main", str(claw))
            git(claw, "-c", "protocol.file.allow=always", "submodule", "add",
                str(archive / ".temp/claw/.temp" / NAME), ".temp/" + NAME)
            git(claw / ".temp" / NAME, "remote", "set-url", "origin", "https://github.com/" + REPO)
            self.assertEqual(machines.collect(request)[NAME], row)

    def test_nested_submodule_does_not_hide_independent_linked_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            primary = home / "Documents/VIMSS/ontology/Mechs" / NAME
            parent = home / "agent-work" / NAME
            dependency, shared = home / "dependency", home / "external.git"
            for path in (primary, parent, dependency):
                git(home, "init", "-b", "main", str(path))
                git(path, "commit", "--allow-empty", "-m", path.name)
            for path in (primary, parent):
                git(path, "remote", "add", "origin", "https://github.com/" + REPO + ".git")
            git(parent, "-c", "protocol.file.allow=always", "submodule", "add", str(dependency), "lib")
            self.assertTrue((parent / "lib/.git").is_file())
            git(home, "clone", "--bare", str(primary), str(shared))
            git(shared, "remote", "set-url", "origin", "https://github.com/" + REPO + ".git")
            linked = parent / "linked"
            git(shared, "worktree", "add", "--detach", str(linked), "main")
            git(linked, "commit", "--allow-empty", "-m", "recent", when=END)
            request = {"members": {NAME: {"repo": REPO, "start": START}}, "end": END}
            with patch.object(Path, "home", return_value=home):
                row = machines.collect(request)[NAME]
            self.assertEqual(row["warnings"], [])
            self.assertEqual(row["clones"], 3)
            self.assertEqual(set(row["records"]), {git(linked, "rev-parse", "HEAD")})

            # A real foreign clone beside the submodule must still warn.
            git(home, "clone", str(dependency), str(parent / "other"))
            with patch.object(Path, "home", return_value=home):
                row = machines.collect(request)[NAME]
            self.assertEqual(row["warnings"], ["Checkout origin differs from the public repository"])

    def test_unborn_head_preserves_other_branches_and_empty_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            primary = home / "Documents/VIMSS/ontology/Mechs" / NAME
            linked = home / "agent-work" / NAME / "new"
            request = {"members": {NAME: {"repo": REPO, "start": START}}, "end": END}
            git(home, "init", "-b", "main", str(primary))
            git(primary, "remote", "add", "origin", "https://github.com/" + REPO + ".git")
            with patch.object(Path, "home", return_value=home):
                empty = machines.collect(request)[NAME]
            self.assertEqual((empty["clones"], empty["worktrees"]), (1, 1))
            self.assertEqual(empty["records"], {})
            self.assertEqual(empty["warnings"], [])

            git(primary, "commit", "--allow-empty", "-m", "valid", when=SITE)
            valid = git(primary, "rev-parse", "HEAD")
            git(primary, "worktree", "add", "--detach", str(linked), "main")
            git(linked, "switch", "--orphan", "new")
            with patch.object(Path, "home", return_value=home):
                row = machines.collect(request)[NAME]
            self.assertEqual((row["clones"], row["worktrees"]), (1, 2))
            self.assertEqual(set(row["records"]), {valid})
            self.assertEqual(row["warnings"], [])

    def test_external_bare_repository_discovered_through_two_linked_worktrees(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            seed, shared = home / "seed", home / "external.git"
            parent = home / "agent-work" / NAME
            topic, detached = parent / "topic", parent / "second"

            git(home, "init", "-b", "main", str(seed))
            git(seed, "commit", "--allow-empty", "-m", "before both windows")
            git(home, "clone", "--bare", str(seed), str(shared))
            git(shared, "remote", "set-url", "origin", "https://github.com/" + REPO + ".git")
            git(shared, "worktree", "add", "-b", "topic", str(topic), "main")
            git(shared, "worktree", "add", "--detach", str(detached), "main")
            git(topic, "commit", "--allow-empty", "-m", "first", when=SITE)
            first = git(topic, "rev-parse", "HEAD")
            git(detached, "commit", "--allow-empty", "-m", "second", when=END)
            second = git(detached, "rev-parse", "HEAD")
            git(topic, "commit", "--allow-empty", "-m", "later", when="2026-01-04T00:00:00Z")
            request = {"members": {NAME: {"repo": REPO, "start": START}}, "end": END}
            with patch.object(Path, "home", return_value=home):
                row = machines.collect(request)[NAME]
            self.assertEqual(row["clones"], 1)
            self.assertEqual(row["worktrees"], 2)
            self.assertEqual(set(row["records"]), {first, second})
            self.assertEqual(machines.classify(ROW, row["records"], SITE)["commits"], [second])

            # The bare repository still lists the old path after a move outside Git.
            reused = parent / "third"
            git(shared, "worktree", "add", "--detach", str(reused), "main")
            reused.rename(home / "moved")
            git(home, "clone", str(seed), str(reused))
            git(reused, "remote", "set-url", "origin", "https://github.com/" + REPO + ".git")
            git(reused, "commit", "--allow-empty", "-m", "replacement", when=END)
            third = git(reused, "rev-parse", "HEAD")
            with patch.object(Path, "home", return_value=home):
                replacement = machines.collect(request)[NAME]
            self.assertEqual(replacement["clones"], 2)
            self.assertEqual(set(replacement["records"]), {first, second, third})

    def test_offline_tables_include_all_members_machines_and_distinct_counts(self):
        view = {"opened": 0, "merged": 0, "both": 0, "to_default": 0, "commits": 0}
        rows = {name: {"repo": "CultureBotAI/" + name, "errors": {}, "hub": dict(view),
                       "native": dict(view)} for name in (NAME, "IdleMech")}
        report = {"since": START, "end": END, "refresh": A, "rows": rows, "fleet_size": 2,
                  "total": activity.totals(list(rows.values())), "machines": {}}

        def machine(revisions):
            values = {name: {"commits": ids, "outside_main": ids, "since_site": [],
                             "opened_prs": [], "unmatched": ids}
                      for name, ids in [(NAME, revisions), ("IdleMech", [])]}
            return {"status": "verified", "rows": values, "observed": machines.summarize(values)}

        report["machines"] = {"First": machine([A, B]), "Second": machine([A, C]),
                              "Third": machine([A]), "Offline": {"status": "unavailable"}}
        report["machine_union"] = machine([A, B, C])
        output = io.StringIO()
        with patch.object(sys, "argv", ["activity", "--from-json", "input.json"]), \
                patch.object(Path, "read_text", return_value=json.dumps(report)), \
                patch.object(activity, "release") as release, patch.object(machines, "settings") as settings, \
                contextlib.redirect_stdout(output):
            self.assertEqual(activity.main(), 0)
        release.assert_not_called()
        settings.assert_not_called()
        text = output.getvalue()
        headings = [line for line in text.splitlines() if line.startswith("## ")]
        self.assertEqual(headings, ["## Overall", "## By Mech since the hub refresh",
                                    "## By MacBook since the hub refresh", "## Individual Pages deployments"])
        self.assertIn("| Hub refresh | 0 | 0 | 0 | 0 | 3 |", text)
        self.assertIn("| First | Second | Third | Offline | Distinct local | Outside default |", text)
        self.assertIn("ExampleMech) | 0 | 0 | 0 | 0 | 2 | 2 | 1 | ? | 3 | 3 |", text)
        self.assertIn("IdleMech) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | ? | 0 | 0 |", text)
        self.assertIn("| Distinct observed | 2/2 | 1 | 3 | 2 |", text)
        self.assertIn("multiple MacBooks · 1", text)
        self.assertIn("Offline (unavailable) | ?", text)

    def test_missing_machine_history_is_unknown_even_in_total(self):
        report = {"since": START, "end": END, "refresh": A, "fleet_size": 1,
                  "rows": {NAME: {"repo": REPO, "errors": {}}},
                  "machines": {"Offline": {"status": "unavailable"}},
                  "machine_union": {"rows": {}, "observed": machines.summarize({})}}
        report["total"] = activity.totals(list(report["rows"].values()))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            activity.markdown(report)
        self.assertIn("| Distinct observed | 0/1 | ? | ? |", output.getvalue())
        self.assertIn("| **Total** | ? | ? | ? | ? | ? | ? | ? |", output.getvalue())

    def test_duplicates_cross_hosts_and_offline_do_not_change_github(self):
        report = {"since": START, "end": END, "rows": {NAME: ROW}, "total": {"members": 1}}
        meta = {"clones": 1, "shallow": 0, "warnings": []}
        left = {NAME: {**meta, "records": {A: [T, []], B: [T + 1, [A]]}, "worktrees": 1}}
        right = {NAME: {**meta, "records": {B: [T + 1, [A]], C: [T + 2, [B]]}, "worktrees": 2}}
        with patch.object(machines, "read_machine", side_effect=[
                (left, None), (right, None), (None, "unavailable")]), contextlib.redirect_stderr(io.StringIO()):
            machines.check(report, {"Local": {"local": True}, "Host": REMOTE, "Offline": REMOTE})
        self.assertEqual(report["total"], {"members": 1})
        self.assertEqual(report["machine_union"]["observed"], {
            "commits": 3, "read": 1, "outside_main": 2, "unmatched": 0,
            "opened_prs": 1, "since_site": 2})
        self.assertEqual(report["machine_union"]["rows"][NAME]["opened_prs"], [10])
        self.assertNotIn("observed", report["machines"]["Offline"])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            machines.markdown(report)
        self.assertIn("Offline (unavailable) | ?", output.getvalue())

    def test_missing_evidence_does_not_turn_into_zero(self):
        records = {B: [T + 1, []]}
        row = machines.classify({}, records, START)
        self.assertEqual(row["commits"], [B])
        result = machines.summarize({NAME: row, "MissingMech": {"error": "missing"}})
        self.assertEqual(result["read"], 1)
        self.assertIsNone(result["outside_main"])
        self.assertIsNone(result["opened_prs"])
        self.assertIsNone(result["since_site"])
        self.assertIsNone(machines.summarize({})["commits"])

    def test_incomplete_reply_preserves_public_results(self):
        report = {"since": START, "end": END, "rows": {NAME: ROW}, "total": {"members": 1}}
        with patch.object(machines, "read_machine", return_value=({NAME: {}}, None)), \
                contextlib.redirect_stderr(io.StringIO()):
            machines.check(report, {"Host": REMOTE})
        self.assertEqual(report["machines"]["Host"]["status"], "unavailable")
        self.assertEqual(report["total"], {"members": 1})
        self.assertIsNone(report["machine_union"]["observed"]["commits"])

    def test_absent_pr_head_preserves_creation_and_merge_counts(self):
        api = Mock(side_effect=[{"private": False, "full_name": REPO, "default_branch": "main"},
                                {"sha": A, "commit": {"committer": {"date": END}}}, [],
                                [{"number": 10, "created_at": SITE, "updated_at": END,
                                  "merged_at": END, "head": None, "base": {"ref": "main"}}], []])
        result = activity.measure(NAME, {"repo": REPO, "pin": None, "site": None},
                                  START, END, api, match_heads=True)
        self.assertEqual(result["hub"]["opened"], 1)
        self.assertEqual(result["hub"]["merged"], 1)
        self.assertNotIn("pr_heads", result)
        self.assertIn("machine_warning", result)

    def test_shallow_copy_cannot_hide_a_known_parent(self):
        complete = {B: [T, []], C: [T + 1, [B]]}
        shallow = {C: [T + 1, []]}
        for first, last in [(complete, shallow), (shallow, complete)]:
            combined = dict(first)
            machines.combine(combined, last)
            self.assertEqual(machines.classify(ROW, combined, START)["unmatched"], [])

    def test_recent_branch_head_of_older_pr_is_match_but_not_new_pr(self):
        api = Mock(return_value=[{"number": 1, "created_at": START, "merged_at": None,
                                  "updated_at": END, "head": {"sha": B}, "base": {"ref": "main"}}])
        heads = {}
        events = activity.pull_events(REPO, "main", SITE, END, api, heads)
        hub = activity.counts(events, SITE, END)
        row = machines.classify({"hub": {**hub, "revisions": []}, "pr_heads": heads},
                                {B: [T + 1, []], C: [T + 2, []]}, SITE)
        self.assertEqual(row["opened_prs"], [])
        self.assertEqual(row["unmatched"], [C])

    def test_branch_and_detached_worktree_selection_and_dates(self):
        answers = ["https://github.com/" + REPO + ".git\n", "/main/.git\nfalse\n",
                   f"worktree /main\0HEAD {A}\0branch refs/heads/main\0\0worktree /other\0HEAD {B}\0detached\0",
                   f"{A}\n", f"{B}\n",
                   f"{T} {A}\n{T+1} {B} {A}\n{machines.epoch(END)+1} {D}\n"]
        with patch.object(Path, "exists", return_value=True), patch.object(
                subprocess, "check_output", side_effect=answers) as git:
            row = machines.checkout(Path("/test"), NAME, REPO, SITE, END)
        self.assertEqual(row, {"worktrees": 2, "records": {B: [T+1, [A]]}, "shallow": False,
                               "tips": [B], "empty": False})
        args = git.call_args.args[0]
        self.assertIn("--branches", args)
        self.assertIn(B, args)
        self.assertNotIn("--all", args)
        self.assertEqual(git.call_args.kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")

    def test_wrong_checkout_is_skipped(self):
        with patch.object(Path, "exists", return_value=True), patch.object(
                subprocess, "check_output", return_value="https://github.com/Other/ExampleMech.git") as git:
            with self.assertRaisesRegex(ValueError, "origin"):
                machines.checkout(Path("/test"), NAME, REPO, SITE, END)
        self.assertEqual(git.call_count, 1)

    def test_standalone_clones_deduplicate_and_keep_shallow_warning(self):
        request = {"members": {NAME: {"repo": REPO, "start": START}}, "end": END}
        with patch.object(machines, "checkouts", return_value=["first", "second"]), patch.object(
                machines, "checkout", side_effect=[
                    {"worktrees": 2, "shallow": True, "records": {B: [T, []]}},
                    {"worktrees": 1, "shallow": False, "records": {B: [T, []], C: [T+1, [B]]}}]):
            row = machines.collect(request)[NAME]
        self.assertEqual(row["shallow"], 1)
        self.assertEqual(row["clones"], 2)
        self.assertEqual(row["worktrees"], 3)
        self.assertEqual(len(row["records"]), 2)

    def test_ssh_fallback_checks_host_key_and_never_returns_raw_error(self):
        with patch.object(subprocess, "run", side_effect=[
                Mock(returncode=255, stderr=b"private hostname"), Mock(returncode=0, stdout=b"{}")]) as run:
            self.assertEqual(machines.read_machine(REMOTE, {"members": {}}), ({}, None))
        self.assertIn("backup", run.call_args.args[0])
        self.assertIn("StrictHostKeyChecking=yes", run.call_args.args[0])
        self.assertIn("HostKeyAlias=trusted.example", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["input"], Path(machines.__file__).read_bytes())

    def test_configuration_rejects_ssh_options(self):
        with patch.object(machines, "CONFIG") as config:
            config.read_text.return_value = '{"machine": {"ssh":["-V"], "host_key":"example"}}'
            with self.assertRaisesRegex(ValueError, "Invalid SSH"):
                machines.settings()


class WarningTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.primary = self.home / "Documents/VIMSS/ontology/Mechs" / NAME
        self.extra = self.home / "agent-work" / NAME
        self.request = {"members": {NAME: {"repo": REPO, "start": START}}, "end": END}
        self.url = "https://github.com/" + REPO + ".git"

    def seed(self, path, url=None, when=SITE):
        git(self.home, "init", "-b", "main", str(path))
        if url:
            git(path, "remote", "add", "origin", url)
        if when:
            git(path, "commit", "--allow-empty", "-m", "fixture", when=when)
        return path

    def read(self):
        with patch.object(Path, "home", return_value=self.home):
            row = machines.collect(self.request)[NAME]
        self.assertNotIn(str(self.home), json.dumps(row))
        return row

    def report(self, row, answer=None, two=False):
        report = {"rows": {NAME: ROW}, "since": START, "end": END}
        targets = {"First": {"local": True}}
        if two:
            targets["Second"] = REMOTE
        with patch.object(machines, "read_machine", return_value=({NAME: row}, None)), \
                patch.object(machines, "github_holds", return_value=answer) as lookup, \
                contextlib.redirect_stderr(io.StringIO()):
            machines.check(report, targets)
        return report, lookup

    def test_foreign_and_empty_are_notes_without_disclosing_checkout_paths(self):
        self.seed(self.primary, self.url)
        self.seed(self.extra / "private-label", "https://github.com/CultureBotAI/culturebotai-claw")
        self.seed(self.extra / "unrelated", "https://github.com/Knowledge-Graph-Hub/kg-microbe.git")
        self.seed(self.extra / "notes", when=None)
        row = self.read()
        self.assertEqual(row["warnings"], [])
        self.assertEqual(len(row["records"]), 1)
        self.assertIn("kg-microbe", str(row["notes"]))
        self.assertIn("culturebotai-claw", str(row["notes"]))
        self.assertIn("empty", str(row["notes"]).lower())
        self.assertNotIn("private-label", str(row))
        report, _ = self.report(row, set())
        self.assertEqual(report["machines"]["First"]["status"], "verified")

    def test_local_chain_file_url_and_missing_default(self):
        upstream = self.seed(self.home / "base", self.url)
        parent = self.seed(self.home / "middle", upstream.as_uri())
        child = self.seed(self.extra / "child", str(parent))
        row = self.read()
        self.assertEqual(row["warnings"], [])
        self.assertEqual(row["clones"], 1)
        self.assertIn(git(child, "rev-parse", "HEAD"), row["records"])
        self.assertIn("default", str(row["notes"]).lower())
        self.assertEqual(self.report(row, set())[0]["machines"]["First"]["status"], "verified")

    def test_cycle_bundle_and_broken_checkout_are_still_partial(self):
        self.seed(self.primary, self.url)
        first = self.seed(self.home / "first", str(self.extra / "loop"))
        self.seed(self.extra / "loop", str(first))
        bundle = self.home / "private.bundle"
        bundle.write_bytes(b"unverifiable")
        self.seed(self.extra / "bundle", str(bundle))
        broken = self.extra / "broken"
        broken.mkdir()
        (broken / ".git").write_text("gitdir: missing\n")
        row = self.read()
        self.assertEqual(len(row["warnings"]), 3)
        self.assertNotIn("private.bundle", str(row))
        self.assertEqual(self.report(row, set())[0]["machines"]["First"]["status"], "partial")

    def test_absent_sole_checkout_stays_partial(self):
        row = self.read()
        self.assertIn("error", row)
        self.assertEqual(self.report(row)[0]["machines"]["First"]["status"], "partial")

    def test_only_reachable_shallow_boundaries_inside_the_window_warn(self):
        source = self.seed(self.home / "source", self.url, START)
        git(source, "commit", "--allow-empty", "-m", "inside", when=SITE)
        git(source, "commit", "--allow-empty", "-m", "last", when=END)
        for depth, expected in [(3, 0), (2, 1)]:
            path = self.extra / str(depth)
            git(self.home, "clone", "--depth", str(depth), source.as_uri(), str(path))
            git(path, "remote", "set-url", "origin", self.url)
            row = self.read()
            self.assertEqual(row["shallow"], expected)
            self.assertEqual(len(row["records"]), 2)
            self.assertEqual(self.report(row, set())[0]["machines"]["First"]["status"],
                             "partial" if expected else "verified")

    def test_unlimited_tips_remote_ancestry_detached_and_duplicate_heads(self):
        path = self.seed(self.primary, self.url, START)
        git(path, "branch", "old")
        git(path, "commit", "--allow-empty", "-m", "tracked", when=START)
        git(path, "update-ref", "refs/remotes/upstream/main", "HEAD")
        git(path, "commit", "--allow-empty", "-m", "older local", when=START)
        git(path, "branch", "alias")
        local = git(path, "rev-parse", "HEAD")
        git(path, "switch", "--detach")
        git(path, "commit", "--allow-empty", "-m", "detached", when=START)
        detached = git(path, "rev-parse", "HEAD")
        row = self.read()
        self.assertEqual(row["records"], {})
        self.assertEqual(set(row["tips"]), {local, detached})
        report, lookup = self.report(row, {detached}, two=True)
        self.assertEqual(lookup.call_count, 1)
        self.assertEqual(report["machine_union"]["observed"]["unpublished_tips"], 1)
        self.assertEqual(report["machines"]["First"]["observed"]["commits"], 0)
        self.assertEqual(report["machines"]["Second"]["rows"][NAME]["unpublished_tips"], [local])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            machines.markdown(report)
        self.assertIn("Unpublished tips", output.getvalue())
        self.assertNotIn(str(self.home), output.getvalue())
        self.assertNotIn(local, output.getvalue())
        failed, _ = self.report(row, None)
        self.assertEqual(failed["machines"]["First"]["status"], "partial")
        self.assertIsNone(failed["machine_union"]["observed"]["unpublished_tips"])

    def test_github_batch_absence_is_distinct_from_errors(self):
        replies = [{"data": {"repository": {"a0": {"oid": A}, "a1": None}}},
                   {"data": {"repository": {"a0": None}}, "errors": [{"message": "unknown"}]},
                   {"data": {"repository": {}}}, {"data": {"repository": None}}]
        with patch.object(subprocess, "run", side_effect=[
                Mock(returncode=0, stdout=json.dumps(response)) for response in replies]) as run:
            self.assertEqual(machines.github_holds(REPO, {A, B}), {A})
            for _ in replies[1:]:
                self.assertIsNone(machines.github_holds(REPO, {A}))
            self.assertIn("graphql", run.call_args.args[0])
        with patch.object(subprocess, "run") as run:
            self.assertIsNone(machines.github_holds(REPO, {"not-an-object-id"}))
            run.assert_not_called()
