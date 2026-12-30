"""Check activity windows, scope and partial results without GitHub access."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/adhoc"))
import xmech_pages_activity as activity

EARLY = "2026-01-01T00:00:00Z"
START = "2026-01-02T00:00:00Z"
END = "2026-01-03T00:00:00Z"
LATE = "2026-01-04T00:00:00Z"
BASE = "a" * 40
HEAD = "b" * 40
REPO = "CultureBotAI/ExampleMech"
MEMBER = {"repo": REPO, "site": "https://culturebotai.github.io/ExampleMech/", "pin": BASE}


def pr(number, created, merged=None, branch="main"):
    return {"number": number, "created_at": created, "updated_at": merged or created,
            "merged_at": merged, "base": {"ref": branch}}


def commit(revision, when):
    return {"sha": revision, "commit": {"committer": {"date": when}}}


class PagesActivityTests(unittest.TestCase):
    def test_legacy_site_metadata_only_when_project_sites_file_is_absent(self):
        # A pre-#782 deployment may still be live after a rollback. Use a
        # miniature fixture so this also runs on a shallow CI checkout.
        root = Path(__file__).resolve().parents[1] / "_fleet"
        snapshot = json.loads((root / "data/manifest.json").read_text())
        snapshot["mechs"] = {k: snapshot["mechs"][k] for k in ("TraitMech", "EdgeMech")}
        files = {
            "data/manifest.json": snapshot,
            "data/site_features.json": {"mechs": {"TraitMech": {"site": MEMBER["site"]}}},
            "data/site_audit.json": {"repositories": [{"repo": "TraitMech", "sha": BASE}]},
            "infrastructure.json": {"members": {"EdgeMech": {
                "repository": "CultureBotAI/EdgeMech", "site": "https://culturebotai.github.io/EdgeMech/",
            }}},
        }

        def read_revision(command, *args):
            if command == "ls-tree":
                self.assertIn(BASE, args)
                return "_fleet/data/project_sites.json" if "data/project_sites.json" in files else ""
            self.assertEqual(command, "show")
            self.assertTrue(args[0].startswith(BASE + ":_fleet/"))
            return json.dumps(files[args[0].split(":_fleet/")[1]])

        with patch.object(activity, "git", side_effect=read_revision):
            roster = activity.members(BASE)
            self.assertEqual(roster["TraitMech"]["pin"], BASE)
            self.assertIsNone(roster["EdgeMech"]["pin"])
            self.assertEqual(roster["EdgeMech"]["site"], "https://culturebotai.github.io/EdgeMech/")
            legacy = files["infrastructure.json"]["members"]["EdgeMech"]
            legacy["repository"] = "CultureBotAI/OtherMech"
            with self.assertRaises(ValueError):
                activity.members(BASE)
            legacy["repository"] = "CultureBotAI/EdgeMech"
            files["data/project_sites.json"] = {}
            with self.assertRaises(ValueError):
                activity.members(BASE)

    def test_roster_reads_reviewed_sites_without_inventing_census_pins(self):
        roster = activity.members("HEAD")
        snapshot = json.loads(activity.git("show", "HEAD:_fleet/data/manifest.json"))
        audit = json.loads(activity.git("show", "HEAD:_fleet/data/site_audit.json"))
        self.assertEqual(roster.keys(), snapshot["mechs"].keys())
        pins = {r["repo"].lower(): r["sha"] for r in audit["repositories"]}
        for name, row in roster.items():
            self.assertEqual(row["pin"], pins.get(name.lower()), name)
        for name in ("EdgeMech", "GapMech", "RNATraitsMech", "ScaleupMech"):
            self.assertEqual(roster[name]["site"], f"https://culturebotai.github.io/{name}/")

    @patch.object(activity, "git", side_effect=["false", BASE, BASE])
    def test_unrelated_publish_and_rebuild_do_not_restart_window(self, git):
        api = Mock(return_value=[
            {"status": "errored", "commit": HEAD, "updated_at": LATE},
            {"status": "built", "commit": HEAD, "updated_at": END},
            {"status": "built", "commit": BASE, "updated_at": START},
            {"status": "built", "commit": BASE, "updated_at": EARLY},
        ])
        self.assertEqual(activity.release(api),
                         {"live": HEAD, "refresh": BASE, "first_build": BASE, "since": EARLY})
        self.assertIn(HEAD, git.call_args_list[1].args)

    @patch.object(activity, "git", side_effect=["false", BASE, "c" * 40])
    def test_skipped_build_first_publishes_in_followup_on_second_api_page(self, git):
        api = Mock(side_effect=[
            [{"status": "built", "commit": HEAD, "updated_at": END}] * 100,
            [{"status": "built", "commit": HEAD, "updated_at": START},
             {"status": "errored", "commit": BASE, "updated_at": EARLY},
             {"status": "built", "commit": "c" * 40, "updated_at": EARLY}],
        ])
        self.assertEqual(activity.release(api),
                         {"live": HEAD, "refresh": BASE, "first_build": HEAD, "since": START})
        self.assertIn("/pages/builds?per_page=100&page=2", api.call_args.args[0])

    @patch.object(activity, "git", side_effect=["false", BASE])
    def test_unverified_refresh_is_an_error(self, git):
        with self.assertRaisesRegex(ValueError, "publication time"):
            activity.release(Mock(return_value=[{"status": "built", "commit": HEAD, "updated_at": END}]))

    def test_independent_pr_dates_base_and_overlap(self):
        api = Mock(return_value=[pr(4, LATE), pr(3, END, LATE), pr(2, START, END),
                                 pr(1, END, END, "stack"), pr(5, START)])
        events = activity.pull_events(REPO, "main", EARLY, END, api)
        result = activity.counts(events, START, END)
        self.assertEqual(result["opened_prs"], [1, 3])
        self.assertEqual(result["merged_prs"], [1, 2])
        self.assertEqual(result["default_prs"], [2])
        self.assertEqual(result["both"], 1)
        self.assertEqual(activity.counts(events, EARLY, END)["opened"], 4)

    def test_pagination_deduplicates_and_stops_at_lower_boundary(self):
        api = Mock(side_effect=[[pr(i, END) for i in range(1, 101)],
                                [pr(100, END), pr(101, EARLY, END)] + [pr(i, START) for i in range(102, 200)]])
        result = activity.pull_events(REPO, "main", START, END, api)
        self.assertEqual(len(result), 101)
        self.assertEqual(api.call_count, 2)
        self.assertIn("page=2", api.call_args.args[0])

    def test_commits_freeze_the_head_and_exclude_start(self):
        api = Mock(return_value=[commit(BASE, START), commit(HEAD, END), commit(HEAD, END)])
        self.assertEqual(activity.commits(REPO, HEAD, START, END, api), [HEAD])
        self.assertIn("sha=" + HEAD, api.call_args.args[0])

    def test_ancestry_is_required_for_commit_gap(self):
        api = Mock(return_value={"status": "diverged", "ahead_by": 6})
        self.assertEqual(activity.ahead(REPO, HEAD, HEAD, api), 0)
        api.assert_not_called()
        with self.assertRaises(ValueError):
            activity.ahead(REPO, BASE, HEAD, api)

    def test_private_or_transferred_repository_stops_before_activity_queries(self):
        for private, name in [(True, REPO), (False, "Other/ExampleMech")]:
            api = Mock(return_value={"private": private, "full_name": name})
            row = activity.measure("ExampleMech", MEMBER, START, END, api)
            self.assertIn("head", row["errors"])
            self.assertEqual(api.call_count, 1)
            self.assertIsNone(activity.totals([row])["hub"]["commits"])

    def test_missing_deployment_preserves_hub_and_pin_counts(self):
        api = Mock(side_effect=[{"private": False, "full_name": REPO, "default_branch": "main"},
                                commit(HEAD, END), [], [pr(1, END)], [commit(HEAD, END)],
                                {"status": "ahead", "ahead_by": 3}])
        row = activity.measure("ExampleMech", MEMBER, START, END, api)
        self.assertIn("deployment", row["errors"])
        self.assertEqual(row["since_pin"], 3)
        result = activity.totals([row])
        self.assertIsNone(result["native"]["commits"])
        self.assertEqual(result["hub"]["opened"], 1)
        self.assertEqual(result["hub"]["commits"], 1)
        self.assertEqual(result["verified"], 0)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            activity.markdown({"since": START, "end": END, "refresh": BASE, "fleet_size": 17,
                               "rows": {"ExampleMech": row}, "total": result})
        self.assertIn("0/1 verified (fleet size 17)", output.getvalue())
        self.assertIn("ExampleMech (deployment)", output.getvalue())
        self.assertNotIn("MacBook", output.getvalue())
        self.assertIn("| Hub refresh | 1 | 0 | 0 | 1 |", output.getvalue())

    @patch.object(activity, "deployment", return_value={"sha": HEAD, "since": START})
    def test_same_sha_and_later_native_window(self, deployment):
        api = Mock(side_effect=[{"private": False, "full_name": REPO, "default_branch": "main"},
                                commit(HEAD, START), [pr(2, END), pr(1, START)],
                                [commit(HEAD, START)]])
        row = activity.measure("ExampleMech", {**MEMBER, "pin": None}, EARLY, END, api)
        self.assertEqual(row["errors"], {})
        self.assertEqual(row["hub"]["opened"], 2)
        self.assertEqual(row["native"]["opened"], 1)
        self.assertEqual(row["native"]["commits"], 0)
        self.assertNotIn("since_pin", row)
