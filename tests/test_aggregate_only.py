"""Synthetic coverage for records whose public projection contains counts only."""
from collections import defaultdict, Counter
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/fleet"))
import aggregate_only as policy
import build_cells
import build_subsets
import recent_terms


class AggregateOnlyTests(unittest.TestCase):
    root = "/fixture/TraitMech"
    pin = "a" * 40

    def record(self, name, number, extra=""):
        return (f"{self.root}/data/traits/{name}.yaml",
                f'identifier: TraitMech:{number}\nlabel: {name.replace("_", " ")}\n{extra}')

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(mock.patch.object(policy, "WIDTH", 2))
        self.stack.enter_context(mock.patch.object(policy, "ALLOCATION", policy.digest("701,702")))
        self.stack.enter_context(mock.patch.object(policy, "_aliases", None))
        self.stack.enter_context(mock.patch.dict(build_subsets.MECHS, {
            "TraitMech": {"root": self.root, "base": "https://sample.test/TraitMech/pages/traits/"}}))
        for fn in (policy.block_digest, policy.protected_number):
            fn.cache_clear()
            self.addCleanup(fn.cache_clear)
        self.blocked = self.record("blue_square", 701, "  - term: CHEBI:8\n    label: Hidden vote\n")
        self.blocked = (self.blocked[0].replace("/traits/", "/traits/group/"), self.blocked[1])
        self.renamed = (f"{self.root}/data/traits/renamed_file.yaml",
                        "identifier: TraitMech:702\nlabel: renamed-file trait\n")
        self.eligible = self.record("ordinary", 703, "term: CHEBI:9\nnotes: TraitMech:701\n")
        self.docs = [self.blocked, self.renamed, self.eligible]
        policy.prepare(self.root, self.docs, build_subsets.record_identity)

    def test_stable_identity_legacy_records_and_unambiguous_membership(self):
        self.assertTrue(policy.counts_only("TraitMech", self.blocked[1]))
        self.assertTrue(policy.counts_only("TraitMech", self.renamed[1]))
        self.assertFalse(policy.counts_only("TraitMech", self.eligible[1]))
        self.assertFalse(policy.counts_only("TraitMech", "identifier: Legacy:xyz\n"))
        self.assertFalse(policy.counts_only("OtherMech", self.blocked[1]))
        for bad in ("label: No ID", "id: TraitMech:7\nid: TraitMech:8", '{"id":"A:1","id":"A:2"}'):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                policy.counts_only("TraitMech", bad)
        for docs in ([self.blocked], [self.blocked, self.blocked]):
            with self.assertRaisesRegex(ValueError, "incomplete|Duplicate"):
                policy.prepare(self.root, docs, build_subsets.record_identity)
        with mock.patch.object(policy, "introduced", return_value=False):
            policy.prepare(self.root, [self.eligible], build_subsets.record_identity)
        with mock.patch.object(policy, "introduced", return_value=True), self.assertRaisesRegex(ValueError, "incomplete"):
            policy.prepare(self.root, [self.eligible], build_subsets.record_identity)

    def test_inbound_published_fields_and_votes(self):
        for val in ("Blue square", "Blue   square", "Blue\nsquare", "reported blue square suffix", "blue_square.html",
                    "blue-square", "blue-square.html", "reported-blue-square-suffix", "Blue\u2010square", "Blue\u2013square",
                    "Blue+square", "https://example.test/search?q=Blue+square", "Blue%252Bsquare",
                    "renamed-file trait", "renamed-file-trait", "renamed file trait", "renamed_file_trait",
                    "data/traits/blue_square.yaml", "blue%5Fsquare.html", "Blue&#32;square",
                    "Tr%61itMech%3A00701", "traitmech-000701", "traitmech/000701", "TraitMech 701",
                    "https://example.test/TraitMech/pages/traits/blue_square.html"):
            with self.subTest(val=val), self.assertRaisesRegex(ValueError, "aggregate-only"):
                policy.check_public_text(val)
        policy.check_public_text("TraitMech:703")
        policy.check_public_text("traitmech-703")
        policy.check_public_text("Blue squarely")
        with mock.patch.object(build_subsets, "strict", defaultdict(Counter)):
            votes = defaultdict(Counter)
            build_subsets._json_strict_votes({"id":"GO:7","label":"Blue square"}, "TraitMech", votes)
            self.assertFalse(build_subsets.strict)
            self.assertFalse(votes)

    def test_graph_ignores_terms_filter_membership_votes_and_links(self):
        with (mock.patch.object(build_subsets, "record_documents", return_value=self.docs),
              mock.patch.object(build_subsets, "strict", defaultdict(Counter))):
            index = build_subsets.scan("TraitMech")
            self.assertEqual(set(index["terms"]), {"CHEBI:9"})
            self.assertEqual(index["cells"]["CHEBI"][0], 1)
            self.assertNotIn("CHEBI:8", build_subsets.strict)
            self.assertEqual(index["terms"]["CHEBI:9"], [("ordinary.html", "ordinary")])

    def test_cells_preserve_counts_and_backfill_without_resolving_protected_urls(self):
        documents = [self.blocked, self.record("renamed_file", 702, "term: CHEBI:3\n"),
                     self.record("ordinary", 703, "term: CHEBI:8\nagain: CHEBI:8\n")]
        with (mock.patch.object(build_cells, "record_documents", return_value=documents),
              mock.patch.object(build_cells, "slug_for", return_value=None) as slug):
            cell = build_cells.scan("TraitMech", cap_cell=1, source_revision=self.pin)["CHEBI"]
            self.assertEqual((cell["total"], cell["occurrences"], cell["aggregate_only"]), (3, 4, 2))
            self.assertEqual(len(cell["records"]), 1)
            self.assertTrue(cell["records"][0][2].endswith("/ordinary.yaml"))
            self.assertEqual(slug.call_count, 1)

    def test_recent_backfills_through_another_git_log_batch(self):
        rels = [str(Path(path).relative_to(self.root)) for path, text in self.docs]
        def additions(paths):
            return ("COMMIT " + self.pin + " 2020-01-01T00:00:00+00:00\0\n"
                    + "".join("A\0" + path + "\0" for path in paths))

        text_by_path = {Path(p): t for p,t in self.docs}
        with (mock.patch.object(recent_terms, "mech_root", return_value=self.root),
              mock.patch.object(recent_terms, "record_paths", return_value=[d[0] for d in self.docs]),
              mock.patch.object(recent_terms, "_clean_revision", return_value=self.pin),
              mock.patch.object(recent_terms, "unchanged"),
              mock.patch.object(recent_terms, "_git", side_effect=[additions(rels[:2]), additions(rels), "", ""]),
              mock.patch.object(Path, "read_text", autospec=True, side_effect=lambda p, **kw:text_by_path[p])):
            records = recent_terms.recent_for_mech("TraitMech", count=1)["records"]
        self.assertEqual([record["label"] for record in records], ["ordinary"])

    def test_recent_worklist_validates_visible_fields_before_suite_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            worklists = Path(directory) / "data/worklists"
            worklists.mkdir(parents=True)
            path = worklists / "interpro-pfam-duf-2026-01-01.json"
            rows = [{"pfam_id": "PF00001", "name": "Blue square"}]
            path.write_text(json.dumps(rows), encoding="utf-8")
            with (mock.patch.object(recent_terms, "mech_root", return_value=directory),
                  mock.patch.object(recent_terms, "record_paths", return_value=[str(path)]),
                  mock.patch.object(recent_terms, "_clean_revision", return_value=self.pin),
                  mock.patch.object(recent_terms.duf_records, "snapshot", return_value=(path, rows)),
                  mock.patch.object(recent_terms, "_git", return_value=""),
                  mock.patch.object(recent_terms, "unchanged")):
                with self.assertRaisesRegex(ValueError, "aggregate-only"):
                    recent_terms.recent_for_mech("DUFMech", count=1)

    def test_history_rejects_an_enclosing_repository(self):
        with tempfile.TemporaryDirectory() as checkout:
            subprocess.run(["git", "init", "-q", checkout], check=True)
            nested = Path(checkout) / "nested"
            nested.mkdir()
            with self.assertRaisesRegex(ValueError, "source checkout's own history"):
                policy.introduced(nested)
