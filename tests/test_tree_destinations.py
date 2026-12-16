"""Check native export shapes and invalid record destinations for hub #726."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "adhoc"))
from check_tree_destinations import verify


class TreeDestinationsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.tree = self.root / "tree.html"
        self.site = "https://CultureBotAI.GitHub.io/GapMech"
        record = self.root / "records" / "example_record.html"
        record.parent.mkdir()
        record.write_text("Example record", encoding="utf-8")
        self.gap = {"id": "gapmech:example", "label": "Example knowledge gap", "group": "Curation status",
                    "categories": ["DRAFT"], "url": "records/example_record.html"}

    def write(self, payload, script_id="gap-records"):
        self.tree.write_text(f'<script type="application/json" id="{script_id}">{json.dumps(payload)}</script>',
                             encoding="utf-8")

    def test_native_payload_shapes_and_origin(self):
        self.write([self.gap])
        self.assertEqual(verify(self.tree, self.root, self.site), (1, 1))
        record = dict(self.gap, url="https://culturebotai.github.io:443/GapMech/records/example_record.html")
        self.write({"records": [record]}, "mech-tree-data")
        self.assertEqual(verify(self.tree, self.root, self.site), (1, 1))

    def test_bad_rows_and_destinations(self):
        for field, values in {"id": [" "], "label": [""], "group": [" "], "categories": [[], [""], ["ok", " "], "DRAFT"],
                              "url": [" ", "#record", "?record=2", "tree.html", "missing.html",
                                      "https://elsewhere.invalid/GapMech/records/example_record.html"]}.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.write([dict(self.gap, **{field: value})])
                    verify(self.tree, self.root, self.site)
        self.write([self.gap, dict(self.gap, id=" gapmech:example ")])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            verify(self.tree, self.root, self.site)

    def test_project_url_requires_an_http_directory(self):
        self.write([self.gap])
        for site in ("GapMech", "file:///GapMech", self.site + "?q=1", self.site + "#section",
                     "https://user@example.org/GapMech", "https://example.org:bad/GapMech"):
            with self.subTest(site=site), self.assertRaises(ValueError):
                verify(self.tree, self.root, site)

    def test_project_home_requires_a_record_selector(self):
        (self.root / "index.html").write_text("Record browser", encoding="utf-8")
        for home in ("./", "/GapMech/", self.site, "/GapMech/index.html", "index.html"):
            for suffix in ("", "?", "#", "#%20"):
                with self.subTest(home=home, suffix=suffix), self.assertRaisesRegex(ValueError, "homepage"):
                    self.write([dict(self.gap, url=home + suffix)])
                    verify(self.tree, self.root, self.site)
            for suffix in ("?record=gapmech%3Aexample", "#gapmech%3Aexample"):
                with self.subTest(home=home, suffix=suffix):
                    self.write([dict(self.gap, url=home + suffix)])
                    self.assertEqual(verify(self.tree, self.root, self.site), (1, 1))

    def test_empty_is_explicit(self):
        self.write({"records": []}, "tree-records")
        with self.assertRaises(ValueError):
            verify(self.tree, self.root, self.site)
        self.assertEqual(verify(self.tree, self.root, self.site, allow_empty=True), (0, 0))
        self.tree.write_text("<main><p>GapMech has 0 curated records.</p></main>", encoding="utf-8")
        with self.assertRaises(ValueError):
            verify(self.tree, self.root, self.site)
        self.assertEqual(verify(self.tree, self.root, self.site, allow_empty=True), (0, 0))
        self.tree.write_text("<p>Catalogue unavailable</p>", encoding="utf-8")
        with self.assertRaises(ValueError):
            verify(self.tree, self.root, self.site, allow_empty=True)


if __name__ == "__main__":
    unittest.main()
