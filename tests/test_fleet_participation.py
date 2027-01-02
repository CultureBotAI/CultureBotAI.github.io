"""The public manifest is the denominator, including first native records."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
import admissions
import assemble_page
import build_cells
import build_subsets
import check_cards
import check_updates
import mech_stats
import participation as policy
import recent_terms
import registry_inventory
import roots


def read(name):
    return json.loads((ROOT / "_fleet/data" / (name + ".json")).read_text())


class PublicCoverageTests(unittest.TestCase):
    def setUp(self):
        self.members = read("manifest")["mechs"]
        self.state = read("registry_state")
        self.active = set(self.members) - {"EdgeMech"} - {
            name for name, row in self.state.items() if row["records"] == 0}
        self.page = (ROOT / "mechs.md").read_text()

    def test_every_member_has_a_decision_and_all_public_outputs(self):
        self.assertEqual(len(self.members), 20)
        self.assertEqual(len(self.active), 17 + sum(bool(s["records"]) for s in self.state.values()))
        expected = set(self.members)
        for feature in policy.PUBLIC:
            self.assertCountEqual(policy.eligible(feature), expected, feature)
        for feature in policy.RECORDS:
            allowed = set(self.active)
            if feature == "relationships":
                allowed.add("EdgeMech")
            if feature == "updates":
                allowed.remove("DUFMech")
            self.assertCountEqual(policy.eligible(feature), allowed, feature)
        self.assertCountEqual(policy.eligible("registry"), {"ScaleupMech", "GapMech"})
        self.assertEqual(policy.eligible("infrastructure"), ["EdgeMech"])
        self.assertCountEqual(read("admissions"), expected)
        self.assertCountEqual(re.findall('data-admission="(\\w+)"', self.page), expected)
        self.assertCountEqual([row["name"] for row in json.loads(
            (ROOT / "_data/mech_trees.json").read_text())], expected)
        self.assertCountEqual([*read("site_features")["mechs"], *read("project_sites")], expected)
        self.assertCountEqual(re.findall(r'<th scope="row">([A-Za-z]+Mech)</th>',
                                        self.page.split('<table class="fleet-caps">')[1].split('</table>')[0]), expected)
        self.assertCountEqual(re.findall(r'<article class="mech-card[^>]*>\s*<header[^>]*><h3[^>]*>(\w+)</h3>',
                                        self.page), expected)
        self.assertCountEqual(re.findall('data-repo="([^"]+)"', self.page),
                              [m["github"].split("/")[1] for m in self.members.values()]
                              + ["culturebotai-claw", "CultureBotAI.github.io"])
        self.assertEqual(set(policy.eligible("gap_harvest")), policy.HARVEST)
        self.assertEqual(len(policy.HARVEST), 16)

    def test_measurements_agree_at_every_pin(self):
        census, data, cells, shared, recent, stats = map(read, (
            "prefix_census", "fleet_data", "cells_summary", "subsets_summary", "recent_terms", "mech_stats"))
        self.assertCountEqual(data["order"], self.active)
        self.assertEqual(set(data["heat"]), self.active | set(data["comparisons"]))
        self.assertCountEqual(check_cards.SOURCES, self.active)
        pins = census["_revisions"]
        self.assertEqual(set(pins), self.active)
        self.assertEqual(cells["_revisions"], pins)
        self.assertEqual(shared["_revisions"], pins)
        for key in shared["edges"]:
            a, b = key.split("|")
            self.assertTrue({a, b} <= self.active)
        for doc in [recent, stats]:
            self.assertCountEqual([m["mech"] for m in doc["mechs"]], self.active)
            self.assertEqual({r["mech"]: r["source_revision"] for r in doc["mechs"]}, pins)
        self.assertCountEqual(re.findall('data-recent-mech="(\\w+)"', self.page), self.active)
        for group in recent["mechs"]:
            name = group["mech"]
            self.assertEqual(len(group["records"]), min(5, census[name]["files"]))
            if name not in policy.eligible("updates"):
                self.assertFalse(group["updates"])
        self.assertEqual(recent["latest_across_suite"], recent_terms.highlights(recent["mechs"]))
        self.assertEqual(recent["latest_updates"], recent_terms.highlights(recent["mechs"], "updates"))
        self.assertEqual(assemble_page.pr_activity(stats)[1], len(self.members) + 2)

    def test_rna_identifiers_and_public_links(self):
        name = "RNATraitsMech"
        row = next(m for m in read("mech_stats")["mechs"] if m["mech"] == name)
        self.assertEqual(row["status_field"], "status")
        self.assertGreaterEqual(row["records"], 4)
        group = next(m for m in read("recent_terms")["mechs"] if m["mech"] == name)
        for event in group["records"] + group["updates"]:
            expected = "https://culturebotai.github.io/RNATraitsMech/records/records/" + Path(event["path"]).stem + ".html"
            self.assertEqual(event["url"], expected)
        for prefix in ("SO", "PMID"):
            file = ROOT / "assets/fleet/cells" / f"{name}--{prefix}.json"
            cell = json.loads(file.read_text())
            self.assertEqual(cell["occurrences"], read("prefix_census")[name]["prefixes"][prefix])
            self.assertGreater(cell["total"], 0)
            for ref in cell["records"]:
                self.assertTrue((cell["base"] + ref[0]).endswith(".html"))
        self.assertIn("SO:0001008", build_subsets.terms_in("  id: SO:0001008"))
        self.assertNotIn("SO:AlH", build_subsets.terms_in("  id: SO:AlH"))

    def test_edge_sources_are_review_relationships_only(self):
        sources = dict(re.findall(r'data-source="(\w+)"><strong>[^<]*</strong><b>([0-9,]+) assertions', self.page))
        self.assertEqual(sources, {"HabitatMech": "15,097", "TaxonMech": "1,063,906",
                                   "MediaIngredientMech": "2,999", "TraitMech": "784"})
        self.assertEqual(sum(int(v.replace(",", "")) for v in sources.values()), 1082786)
        self.assertIn("10,000 occurrences of 9,975 distinct triples", self.page)
        self.assertNotIn("EdgeMech", roots.ORDER)
        self.assertNotIn("EdgeMech", assemble_page.fleet_records(self.page))

    def test_an_admission_or_missing_decision_blocks_partial_publication(self):
        for name in self.members:
            with self.subTest(name=name), mock.patch.dict(policy.MEMBERS, {}, clear=False):
                policy.MEMBERS.pop(name)
                with self.assertRaisesRegex(ValueError, "explicit participation"):
                    policy.eligibility(self.members, self.state)
        new = dict(self.members, NovelMech={"github": "CultureBotAI/NovelMech"})
        with self.assertRaisesRegex(ValueError, "explicit participation"):
            policy.eligibility(new, self.state)
        with self.assertRaisesRegex(ValueError, "Unknown website feature"):
            policy.eligible("typo")
        with self.assertRaisesRegex(ValueError, "repository mismatch"):
            policy.eligibility(dict(self.members, GapMech={"github": "CultureBotAI/EdgeMech"}), self.state)
        with self.assertRaisesRegex(ValueError, "registry inventory"):
            policy.eligibility(self.members, {})

    def test_detect_first_file_and_reject_incomplete_observations(self):
        for name in policy.REGISTRIES:
            revision = "a" * 40
            base = policy.MEMBERS[name].paths[0].split("/*")[0]
            tree = {"sha": revision, "truncated": False, "tree": [{"type": "tree", "path": base}]}
            tree["tree"].extend({"type": "blob", "mode": "100644", "path": base + "/" + f}
                                for f in (".gitkeep", "README.md"))
            self.assertEqual(registry_inventory.count_files(name, tree, revision), 0)
            for invalid in (dict(tree, truncated=True), dict(tree, sha="b" * 40), dict(tree, tree=[])):
                with self.assertRaises(ValueError):
                    registry_inventory.count_files(name, invalid, revision)
            tree["tree"].append({"type": "blob", "mode": "100644", "path": base + "/one.yaml"})
            self.assertEqual(registry_inventory.count_files(name, tree, revision), 1)
            state = {m: {"records": int(m != name)} for m in policy.REGISTRIES}
            with mock.patch.object(check_updates, "registry_state", return_value={}):
                with self.assertRaisesRegex(ValueError, "every registered source"):
                    check_updates.empty_registry_checks()
            with mock.patch.object(check_updates, "registry_state", return_value=state):
                api = mock.Mock(side_effect=[{"sha": revision}, tree])
                self.assertEqual(check_updates.empty_registry_checks(api)[0][:2], ("grew", name))
                api = mock.Mock(side_effect=check_updates.Unchecked("offline"))
                self.assertEqual(check_updates.empty_registry_checks(api)[0][0], "UNCHECKED")

    def test_rename_and_reused_source_path_are_independent_of_diff_order(self):
        # Feed both status orders directly. The rename detector can classify
        # the same edit differently across versions of Git.
        a, b = "data/traits/a.yaml", "data/traits/b.yaml"
        date = "2026-12-25T00:00:00+00:00"
        moved, added = "R100\0" + b + "\0" + a + "\0", "A\0" + b + "\0"
        for changes in (moved + added, added + moved):
            log = (f"COMMIT {'a' * 40} {date}\0\n" + changes
                   + f"COMMIT {'b' * 40} {date}\0\nA\0{b}\0")
            with (self.subTest(changes=changes), mock.patch.object(recent_terms, "_git", return_value=log),
                  mock.patch.dict(build_subsets.MECHS, {"RNATraitsMech": {"root": "/fixture"}}),
                  mock.patch.object(Path, "read_text", return_value="name: Example\n")):
                rows = recent_terms._history_recent("RNATraitsMech", "/fixture", "c" * 40,
                                                    ["/fixture/" + a, "/fixture/" + b], 2)
                self.assertEqual({row["path"]: row["commit"] for row in rows},
                                 {a: "b" * 7, b: "a" * 7})

    def test_admission_tracks_a_real_merge_on_the_first_parent(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(["git", "-C", root, "-c", "user.name=Fixture",
                                                "-c", "user.email=fixture.invalid", "-c", "commit.gpgsign=false",
                                                *args], text=True).strip()

            git("init", "-b", "fixture")
            path = root / "src/kg_microbe_fleet/fleet.yaml"
            path.parent.mkdir(parents=True)
            path.write_text("mechs:\n")
            git("add", ".")
            git("commit", "-m", "Create manifest")
            git("switch", "-q", "-c", "admit")
            path.write_text("mechs:\n  gapmech:\n    github: CultureBotAI/GapMech\n")
            git("add", ".")
            git("commit", "-m", "Propose member")
            git("switch", "-q", "fixture")
            git("merge", "--no-ff", "-m", "Admit on main", "admit")
            snapshot = read("manifest")
            revision = snapshot["source"]["revision"] = git("rev-parse", "HEAD")
            latest = admissions.history(root, snapshot, latest=True)
            self.assertEqual(latest["GapMech"]["revision"], revision)
            snapshot["mechs"].pop("GapMech")
            with self.assertRaisesRegex(ValueError, "explicit participation"):
                admissions.history(root, snapshot, latest=True)

    def test_invalid_recent_events_are_rejected(self):
        stats = read("mech_stats")
        for mutate in ("duplicate", "wrong date", "missing entry", "injected edit"):
            recent = read("recent_terms")
            if mutate == "duplicate":
                recent["latest_across_suite"][1] = recent["latest_across_suite"][0]
            if mutate == "wrong date":
                recent["latest_updates"][0]["updated_date"] = "2001-01-01"
            if mutate == "missing entry":
                next(m for m in recent["mechs"] if m["mech"] == "RNATraitsMech")["records"].pop()
            if mutate == "injected edit":
                recent["latest_updates"][0]["url"] = "http://untrusted.invalid/"
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                assemble_page.validate_recent_terms(recent, self.active, stats)


class RegistryActivationTests(unittest.TestCase):
    def test_gap_first_record(self):
        self.first_record("GapMech", "data/knowledge_gaps/biology/first.yaml")

    def test_scaleup_first_record(self):
        self.first_record("ScaleupMech", "data/scale_transfers/first.yaml")

    def first_record(self, name, path):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(ROOT / "scripts/fleet", root / "scripts/fleet",
                            ignore=shutil.ignore_patterns("__pycache__"))
            # Activation changes the census, independently of the last published map.
            release = Path("assets/kgm-map/index.json")
            (root / release).parent.mkdir(parents=True)
            shutil.copyfile(ROOT / release, root / release)
            data = root / "_fleet/data"
            data.mkdir(parents=True)
            for file in ["manifest.json", "admissions.json", "project_sites.json", "site_features.json",
                         "mech_stats.json", "prefix_census.json", "recent_terms.json", "fleet_data.json"]:
                shutil.copyfile(ROOT / "_fleet/data" / file, data / file)
            for file in ["infrastructure.json", "mechs_template.md", "fleet_fragment.html"]:
                shutil.copyfile(ROOT / "_fleet" / file, root / "_fleet" / file)
            checkout = root / name
            checkout.mkdir()

            def git(*args):
                return subprocess.check_output(["git", "-C", str(checkout), "-c", "user.name=Fixture",
                                                "-c", "user.email=fixture.invalid", "-c", "commit.gpgsign=false",
                                                *args], text=True).strip()

            git("init", "-b", "fixture")
            record = checkout / path
            record.parent.mkdir(parents=True)
            record.write_text("id: example:001\nname: First record\nstatus: PROPOSED\nterm:\n  id: GO:0000001\n")
            if name == "GapMech":
                schema = checkout / "src/gapmech/schema/gapmech.yaml"
                schema.parent.mkdir(parents=True)
                schema.write_text("slots:\n  status: {range: CurationStatusEnum}\n"
                                  "enums:\n  CurationStatusEnum:\n    permissible_values: {REVIEWED: {}}\n")
            git("add", ".")
            git("commit", "-m", "Add first native record")
            first = git("rev-parse", "HEAD")
            script = root / "tests" / Path(__file__).name
            script.parent.mkdir()
            shutil.copyfile(__file__, script)
            for test in ("test_fleet_page", "test_pr_activity", "test_infrastructure_membership",
                         "test_suite_integration", "test_site_features"):
                shutil.copyfile(ROOT / "tests" / (test + ".py"), script.parent / (test + ".py"))

            def replay(edit):
                state = read("registry_state")
                state[name] = {"source_revision": git("rev-parse", "HEAD"), "records": 1}
                (data / "registry_state.json").write_text(json.dumps(state))
                subprocess.run([sys.executable, "-B", str(script), "--activation", name, path, first, edit],
                               check=True, env={**os.environ, "MECHS_ROOT": str(root)})

            replay("")
            old = record.with_name("first phase.yaml")
            git("mv", path, str(old))
            git("commit", "-m", "Rename without changing the content")
            middle = record.with_name("second phase.yaml")
            git("mv", str(old), str(middle))
            middle.write_text(middle.read_text().replace("First record", "First record revised"))
            git("add", str(middle))
            git("commit", "-m", "Edit the record during a second rename")
            second = git("rev-parse", "HEAD")
            git("mv", str(middle), path)
            git("commit", "-m", "Restore the preferred filename")
            (checkout / "README.md").write_text("Site release\n")
            git("add", "README.md")
            git("commit", "-m", "Publish website")
            replay(second)


def activation(name, path, first, second):
    import prefix_census
    import card_markup

    check = unittest.TestCase()
    revision = roots.head(name)
    check.assertIn(name, roots.ORDER)
    check.assertIn(name, check_cards.SOURCES)
    check.assertIn(name, mech_stats.MEMBERS)
    check.assertNotIn(name, mech_stats.ADDITIONAL_REPOS)
    check.assertEqual(mech_stats.review_census(name),
                      (1, 0, "status", revision) if name == "GapMech" else (1, None, None, revision))
    with mock.patch.object(prefix_census, "ORDER", [name]):
        check.assertEqual(prefix_census.census()[name], {"files": 1, "prefixes": {"GO": 1}})
    base = build_subsets.record_base(name, revision)
    build_subsets.MECHS[name] = dict(base=base, root=roots.mech_root(name))
    check.assertIn("GO:0000001", build_subsets.scan(name)["terms"])
    cell = build_cells.scan(name, source_revision=revision)["GO"]
    url = f"https://github.com/CultureBotAI/{name}/blob/{revision}/{path}"
    check.assertEqual(cell["base"] + cell["records"][0][0], url)
    group = recent_terms.recent_for_mech(name)
    check.assertEqual([r["commit"] for r in group["records"]], [first[:7]])
    check.assertEqual([r["commit"] for r in group["updates"]], [second[:7]] if second else [])
    check.assertEqual(group["records"][0]["url"], url)
    if second:
        check.assertEqual(group["updates"][0]["label"], "First record revised")
    check.assertEqual(card_markup.card_figures(card_markup.REGISTRY_CARDS)[name], 1)
    node = assemble_page.add_registry_nodes("var MECHS = {", {name}, policy.registry_state(),
                                            {"heat": {name: {"GO": 1}}})
    check.assertIn(f"{name}: ", node)
    check.assertIn("GO", node)
    # Replay publication with the native registry crossing from empty to one.
    stats, census, graph, recent = map(read, ("mech_stats", "prefix_census", "fleet_data", "recent_terms"))
    if name not in graph["order"]:
        row = next(m for m in stats["additional_repositories"] if m["repo"] == name)
        stats["additional_repositories"].remove(row)
        stats["mechs"].append(dict(row, mech=name, source_revision=revision, records=1,
                                   reviewed=mech_stats.review_census(name)[1]))
        graph["order"].append(name)
        graph["heat"][name] = {v: int(v == "GO") for v in graph["voc"]}
        graph["cells"][name + "--GO"] = 1
        census[name] = {"files": 1, "prefixes": {"GO": 1}}
        census["_revisions"][name] = revision
        recent["mechs"].append(group)
        recent["latest_across_suite"] = recent_terms.highlights(recent["mechs"])
        recent["latest_updates"] = recent_terms.highlights(recent["mechs"], "updates")
        page = assemble_page.assemble((ROOT / "_fleet/mechs_template.md").read_text(),
                                      (ROOT / "_fleet/fleet_fragment.html").read_text(),
                                      graph, read("manifest"), stats, census, read("site_features"), recent)
        check.assertEqual(page.count(f'<article class="mech-card" data-mech="{name}"'), 1)
        check.assertEqual(page.count(f'<th scope="row">{name}</th>'), 1)
        check.assertEqual(page.count(f'data-repo="{name}"'), 1)
        check.assertEqual(page.count(f'data-recent-mech="{name}"'), 1)
        grid = page.split('<div class="mech-cards">', 1)[1].split('## Recently onboarded Mechs', 1)[0]
        check.assertEqual(grid.count(f'<h3>{name}</h3>'), 1)
        record_card = grid.split(f'data-mech="{name}"', 1)[1].split('</article>', 1)[0]
        check.assertEqual("0 reviewed" in record_card, name == "GapMech")
        check.assertIn(url, page)
        if second:
            # Run the actual release assertions against the expanded roster
            # in the isolated fixture, without touching the checked-in site.
            (ROOT / "mechs.md").write_text(page)
            for stem, payload in [("fleet_data", graph), ("prefix_census", census),
                                  ("recent_terms", recent), ("mech_stats", stats)]:
                (ROOT / "_fleet/data" / (stem + ".json")).write_text(json.dumps(payload))
            checks = [
                "test_pr_activity.PRActivityTests",
                "test_fleet_page.FleetPageTests.test_directory_distinguishes_public_projects_claw_members_and_corpus_catalogues",
                "test_suite_integration.SuiteIntegrationTests.test_seed_families_are_measured_without_inventing_claw_admission",
                "test_infrastructure_membership.InfrastructureMembershipTests.test_both_comparisons_cover_the_directory_without_inventing_measurements",
                "test_infrastructure_membership.InfrastructureMembershipTests.test_colored_cards_after_explorers_represent_all_public_projects",
                "test_infrastructure_membership.WithheldMechExclusionTests.test_pre_admission_links_stay_in_reviewed_sections",
                "test_site_features.SiteFeatureTests.test_every_suite_mech_has_a_row_in_card_order",
            ]
            result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromNames(checks))
            check.assertTrue(result.wasSuccessful())


if __name__ == "__main__":
    if sys.argv[1:2] == ["--activation"]:
        activation(*sys.argv[2:])
    else:
        unittest.main()
