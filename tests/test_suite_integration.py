"""All suite projects are measured without inventing governance declarations."""
import datetime
import json
import re
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from assemble_page import assemble, capability_rows
from card_markup import card_figures
import check_cards
import roots


class SuiteIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.template = (ROOT / "_fleet/mechs_template.md").read_text()
        self.fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        self.inputs = [json.loads((ROOT / "_fleet/data" / name).read_text()) for name in
                       ("fleet_data.json", "manifest.json", "mech_stats.json", "prefix_census.json",
                                     "site_features.json")]

    def test_membership_copy_tracks_the_published_snapshot(self):
        snapshot = self.inputs[1]["mechs"]
        for filename in ("index.md", "resources.md", "CLAUDE.md", "_fleet/AGENT_NOTES.md", "_fleet/README.md"):
            with self.subTest(filename=filename):
                self.assertIn(f"{len(snapshot)} public CLAW members", (ROOT / filename).read_text())
        for filename, target in (("CLAUDE.md", "_fleet/data/manifest.json"),
                                 ("_fleet/AGENT_NOTES.md", "data/manifest.json")):
            guide = ROOT / filename
            self.assertIn(f"[membership snapshot]({target}) records the CLAW commit in `source.revision`",
                          guide.read_text())
            self.assertEqual(json.loads((guide.parent / target).read_text())["source"], self.inputs[1]["source"])

    def render(self):
        return assemble(self.template, self.fragment, *self.inputs)

    def test_resources_roster_names_each_public_member_once(self):
        resources = (ROOT / "resources.md").read_text()
        roster = next(p for p in resources.split("\n\n") if p.startswith("The **[X-Mech directory]"))
        self.assertCountEqual(re.findall(r"\b[A-Z][A-Za-z0-9]*Mech\b", roster), self.inputs[1]["mechs"])

    def test_seed_families_are_measured_without_inventing_claw_admission(self):
        page = self.render()
        figures = card_figures(self.template)
        self.assertEqual(set(figures), set(roots.ORDER))
        self.assertGreater(figures["DUFMech"], 0)
        self.assertIn(f"<b>{sum(figures.values()):,}</b>", page)
        self.assertIn("records, seed families and concepts", page)
        self.assertIn("all sixteen corpus catalogues", page)
        members = set(self.inputs[1]["mechs"])
        self.assertEqual(page.count('<span class="badge">in fleet manifest</span>'), len(members))
        self.assertEqual(page.count('<span class="badge">not yet in fleet manifest</span>'),
                         len(set(figures) - members))
        self.assertIn(f"lists {len(members)} public members.", page)
        self.assertIn("The pinned CLAW manifest lists all 20 public projects.", page)
        self.assertNotIn("Dashed circles mark", page)
        self.assertNotIn('not declared in CLAW', page)

    def test_undeclared_duf_fixture_retains_a_seed_card_and_unknown_capabilities(self):
        self.inputs[1]["mechs"].pop("DUFMech", None)
        page = self.render()
        self.assertIn('<span class="badge">not yet in fleet manifest</span>', page)
        self.assertIn("The support matrix has no CLAW declaration for DUFMech.", page)
        rows = capability_rows(self.inputs[1], ["DUFMech"])
        self.assertEqual(rows.count('class="u"'), len(self.inputs[1]["capability_catalogue"]))
        self.assertIn("not declared in CLAW manifest", rows)
        self.assertNotIn('class="d"', rows)
        self.assertNotIn('class="n"', rows)

    def test_sixteen_member_fixture_declares_duf_without_upgrading_website_verdicts(self):
        # Synthetic declarations exercise admission, not a claim about CLAW main.
        snapshot = self.inputs[1]
        snapshot["mechs"]["DUFMech"] = {
            "key": "dufmech", "github": "CultureBotAI/DUFMech",
            "capabilities": {
                key: {"status": "disabled", "reason": "Synthetic admission fixture."}
                for key in snapshot["capability_catalogue"]
            },
        }
        snapshot["mechs"]["DUFMech"]["capabilities"]["strict_validation"] = {"status": "enabled"}
        feature_data = json.dumps(self.inputs[4], sort_keys=True)
        page = self.render()
        self.assertEqual(page.count('<span class="badge">in fleet manifest</span>'), len(snapshot["mechs"]))
        self.assertNotIn('<span class="badge">not yet in fleet manifest</span>', page)
        self.assertIn(f'lists {len(snapshot["mechs"])} public members.', page)
        self.assertNotIn("All rows in the support matrix have a manifest declaration.", page)
        self.assertNotIn("The support matrix has no CLAW declaration for ", page)
        rows = capability_rows(snapshot, ["DUFMech"])
        self.assertNotIn('class="u"', rows)
        self.assertIn('class="e"', rows)
        self.assertIn('class="d"', rows)
        self.assertEqual(json.dumps(self.inputs[4], sort_keys=True), feature_data)
        self.assertEqual("Site-specific rechecks:" in page,
                         any("checked_on" in row for row in self.inputs[4]["mechs"].values()))
        self.assertNotIn("DUFMech's worklist has no schema", page)

    def test_absent_stub_never_becomes_a_disabled_declaration(self):
        snapshot = {"mechs": {}, "capability_catalogue": {"testing": {}, "schema_sync": {}}}
        rows = capability_rows(snapshot, ["UndeclaredStubMech"])
        self.assertEqual(rows.count('class="u"'), 2)
        self.assertIn("UndeclaredStubMech", rows)
        self.assertNotIn('class="d"', rows)

    def test_a_missing_new_mech_stat_cannot_be_silently_omitted(self):
        for name in ("PathwayMech", "DUFMech", "AIMech", "CofactorMech", "AssayMech"):
            original = self.inputs[2]["mechs"]
            self.inputs[2]["mechs"] = [row for row in original if row["mech"] != name]
            with self.assertRaisesRegex(ValueError, "Mech stats"):
                self.render()
            self.inputs[2]["mechs"] = original

    def test_the_census_and_heatmap_must_cover_the_same_members(self):
        self.inputs[3].pop("DUFMech")
        with self.assertRaisesRegex(ValueError, "Census members"):
            self.render()

    def test_record_list_counts_only_unique_complete_record_links(self):
        item = '<li><a href="records/a.html">A</a></li>'
        outside = '<li><a href="records/outside.html">Outside</a></li>'
        self.assertEqual(check_cards.published("record-list", outside + '<ul class="record-list">' + item + '</ul>', "record-list"), 1)
        for body in (item + item, '<li>No link</li>', '<li><a href="other.html">Other</a></li>'):
            self.assertIsNone(check_cards.published("record-list", '<ul class="record-list">' + body + '</ul>', "record-list"))
        self.assertIsNone(check_cards.published("record-list", '<ul class="changed"></ul>', "record-list"))

    def test_record_list_accepts_the_pathway_browser_id_attribute(self):
        # PathwayMech added this id for browser filtering without changing its records.
        body = ('<ul class="record-list" id="pathway-list">'
                '<li><a href="records/a.html"><strong>A</strong><span>Edges</span></a></li>'
                '<li><a href="records/b.html">B</a></li></ul>')
        result = check_cards.read_source("PathwayMech", *check_cards.SOURCES["PathwayMech"],
                                         fetcher=lambda _: body)
        self.assertEqual(result, ("value", 2))

    def test_record_list_accepts_ordinary_attributes_and_class_tokens(self):
        item = ('<li data-record="a"><a title="A > B" href=\'records/a.html\'>'
                '<strong>A</strong><br><span>Edges</span></a></li>')
        for opening in ('<ul class="record-list">',
                        '<ul id="pathway-list" class="record-list" aria-label="Pathways">',
                        "<ul class='filtered record-list compact' id='pathway-list'>",
                        '<UL id=pathway-list CLASS=record-list>',
                        '<ul data-class="unrelated" title="A > B" class="record-list">'):
            with self.subTest(opening=opening):
                self.assertEqual(check_cards.published("record-list", opening + item + '</ul>', "record-list"), 1)
        self.assertEqual(check_cards.published("record-list", '<ul class="record-list"></ul>', "record-list"), 0)

    def test_record_list_does_not_confuse_attribute_names_or_partial_classes(self):
        item = '<li><a href="records/a.html">A</a></li>'
        for opening in ('<ul data-class="record-list">', '<ul class="not-record-list">',
                        '<ul data-class="record-list" class="other">'):
            with self.subTest(opening=opening):
                self.assertIsNone(check_cards.published("record-list", opening + item + '</ul>', "record-list"))
        bad_link = '<ul class="record-list"><li><a data-href="records/a.html">A</a></li></ul>'
        self.assertIsNone(check_cards.published("record-list", bad_link, "record-list"))

    def test_record_list_rejects_duplicate_lists_and_ambiguous_attributes(self):
        item = '<li><a href="records/a.html">A</a></li>'
        first = '<ul class="record-list">' + item + '</ul>'
        second = '<ul id="pathway-list" class="record-list">' + item + '</ul>'
        for body in (first + second,
                     '<ul class="other" class="record-list">' + item + '</ul>',
                     '<ul class="record-list"><li><a href="records/a.html" href="records/b.html">A</a></li></ul>'):
            with self.subTest(body=body):
                self.assertIsNone(check_cards.published("record-list", body, "record-list"))

    def test_record_list_requires_one_unique_record_link_in_every_item(self):
        for items in ('<li><a href="records/a.html">A</a></li><li><a href="records/&#97;.html">A again</a></li>',
                      '<li>No link</li><li><a href="records/a.html">A</a><a href="records/b.html">B</a></li>',
                      '<li><a href="records/a.html">A</a><a href="other.html">Other</a></li>'):
            with self.subTest(items=items):
                self.assertIsNone(check_cards.published("record-list", '<ul class="record-list">' + items + '</ul>', "record-list"))

    def test_record_list_rejects_incomplete_or_nested_markup(self):
        for body in ('<ul class="record-list"><li><a href="records/a.html">A</a></li>',
                     '<ul class="record-list"><li><a href="records/a.html">A</li></ul>',
                     '<ul class="record-list"><li><a href="records/a.html">A</a></ul>',
                     '<ul class="record-list"><ul><li><a href="records/a.html">A</a></li></ul></ul>',
                     '<ul class="record-list"/>',
                     '<ul class="record-list"><li><a href="records/a.html"/></li></ul>'):
            with self.subTest(body=body):
                self.assertIsNone(check_cards.published("record-list", body, "record-list"))

    def test_record_list_ignores_comment_script_and_outside_link_decoys(self):
        decoy = '<ul class="record-list"><li><a href="records/decoy.html">Decoy</a></li></ul>'
        outside = '<a href="records/outside.html">Outside</a>'
        real = '<ul class="record-list"><li><a href="records/a.html">A</a></li></ul>'
        body = '<!--' + decoy + '--><script>const example = \'' + decoy + '\';</script>' + outside + real
        self.assertEqual(check_cards.published("record-list", body, "record-list"), 1)

    def test_duf_worklist_card_uses_the_same_pin_validation_as_other_cards(self):
        now = datetime.datetime.now(datetime.timezone.utc)
        audit = {"pinned_at_utc": (now - datetime.timedelta(days=2)).isoformat(),
                 "repositories": [{"repo": "DUFMech", "figure_at_pin": 3}]}
        template = '<article data-mech="DUFMech"><div class="num"><b>3</b></div></article>'
        source = check_cards.SOURCES["DUFMech"]
        def fetch(url):
            if url == check_cards.DUF_WORKLISTS:
                return json.dumps([{"name": "interpro-pfam-duf-2026-10-01" + suffix, "type": "file"}
                                   for suffix in (".json", ".manifest.json")])
            return '[{}, {}, {}]'
        with mock.patch.dict(check_cards.SOURCES, {"DUFMech": source}, clear=True):
            rows = check_cards.check(template, fetch, audit, now)
            self.assertEqual([(status, name) for status, name, _ in rows], [("ok", "DUFMech")])
            audit["repositories"][0]["figure_at_pin"] = 2
            rows = check_cards.check(template, fetch, audit, now)
            self.assertEqual([(status, name) for status, name, _ in rows], [("WRONG", "DUFMech")])

    def test_duf_nightly_counts_the_newest_dated_worklist_instead_of_its_pin(self):
        source = check_cards.SOURCES["DUFMech"]
        audit = {"pinned_at_utc": "2026-10-01T22:44:02Z",
                 "repositories": [{"repo": "DUFMech", "figure_at_pin": 2}]}
        now = datetime.datetime(2026, 11, 1, tzinfo=datetime.timezone.utc)
        template = '<article data-mech="DUFMech"><div class="num"><b>2</b></div></article>'
        latest = check_cards.DUF_RAW + "interpro-pfam-duf-2026-10-02.json"
        payloads = {source[1]: '[{}, {}]', latest: '[{}, {}, {}]'}
        listing = [{"name": f"interpro-pfam-duf-{date}{suffix}", "type": "file"}
                   for date in ("2026-10-02", "2026-10-01") for suffix in (".manifest.json", ".json")]
        fetched = []
        def fetch(url):
            fetched.append(url)
            return json.dumps(listing) if url == check_cards.DUF_WORKLISTS else payloads[url]
        with mock.patch.dict(check_cards.SOURCES, {"DUFMech": source}, clear=True):
            rows = check_cards.check(template, fetch, audit, now)
        self.assertEqual([(status, name) for status, name, _ in rows], [("STALE", "DUFMech")])
        self.assertEqual(fetched, [check_cards.DUF_WORKLISTS, latest])
        self.assertEqual(check_cards.SOURCES["DUFMech"], source)

    def test_duf_nightly_does_not_fall_back_from_an_incomplete_newest_snapshot(self):
        source = check_cards.SOURCES["DUFMech"]
        listing = [{"name": "interpro-pfam-duf-2026-10-01" + suffix, "type": "file"}
                   for suffix in (".manifest.json", ".json")]
        listing.append({"name": "interpro-pfam-duf-2026-10-02.manifest.json", "type": "file"})
        status, reason = check_cards.read_source("DUFMech", *source, fetcher=lambda _: json.dumps(listing))
        self.assertEqual(status, "CHANGED")
        self.assertIn("newest DUF manifest has no matching payload", reason)

    def test_stats_count_logical_families_not_worklist_files(self):
        import mech_stats
        self.assertEqual(set(mech_stats.MEMBERS), set(roots.ORDER))
        docs = [("worklist.json", "id: Pfam:PF00001"), ("worklist.json", "id: Pfam:PF00002"),
                ("worklist.json", "id: Pfam:PF00003")]
        with (mock.patch.object(mech_stats, "record_paths", return_value=["manifest.json", "worklist.json"]),
              mock.patch.object(mech_stats, "record_documents", return_value=iter(docs)),
              mock.patch.object(mech_stats, "revision", return_value="a" * 40),
              mock.patch.object(mech_stats, "unchanged"),
              mock.patch.object(mech_stats, "review_slot", return_value=None)):
            self.assertEqual(mech_stats.review_census("DUFMech"), (3, None, None, "a" * 40))

    def test_native_schema_does_not_add_review_status_to_seed_worklists(self):
        import mech_stats
        with tempfile.TemporaryDirectory() as folder:
            schema = Path(folder) / "src/native/schema/native.yaml"
            schema.parent.mkdir(parents=True)
            schema.write_text("slots:\n  curation_status:\n    range: Status\n"
                              "enums:\n  Status:\n    permissible_values:\n      REVIEWED: {}\n")
            with mock.patch.object(mech_stats, "mech_root", return_value=folder):
                self.assertEqual(mech_stats.review_slot("TraitMech"), "curation_status")
                self.assertIsNone(mech_stats.review_slot("DUFMech"))


if __name__ == "__main__":
    unittest.main()
