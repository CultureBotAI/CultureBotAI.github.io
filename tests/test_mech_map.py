"""The million-record X-Mech map is a release artifact. CI needs no model or network."""

# ruff: noqa: E402
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
import check_text_map as release
import map_assets
import map_inputs
import participation


class MapTests(unittest.TestCase):
    def test_schema_links_come_from_the_fleet_comparison(self):
        notes = map_assets.schema_notes()
        self.assertEqual(
            len(notes), (ROOT / "_fleet/fleet_fragment.html").read_text().count('relationship: "schema"')
        )
        self.assertTrue(
            any(
                n["from"] == "ProteinTraitsMech"
                and n["to"] == "RNATraitsMech"
                and "/docs/DOMAIN.md" in n["url"]
                for n in notes
            )
        )
        self.assertFalse(any("EdgeMech" in (n["to"], n["from"]) for n in notes))

    def test_hamap_display_macro_keeps_the_native_symbol(self):
        raw = "ribosome biogenesis protein \x40gn(BOP1) [BOP1]"
        self.assertTrue(release.UNSAFE.search(raw))
        self.assertEqual(
            map_assets.public_label("ProteinTraitsMech", raw), "ribosome biogenesis protein [BOP1]"
        )
        self.assertTrue(release.UNSAFE.search("user" + chr(64) + "example.test"))

    def test_landing_page_link_and_local_reader(self):
        text = (ROOT / "mechs.md").read_text()
        nav = text.split('<nav class="fleet-section-nav"', 1)[1].split("</nav>", 1)[0]
        self.assertEqual(nav.count('href="/mechs/map/"'), 1)
        self.assertRegex(nav, r'href="/mechs/map/".*?<svg .*?</svg><span>Text map</span>')
        page = (ROOT / "mech-map.html").read_text()
        self.assertIn("permalink: /mechs/map/", page)
        self.assertIn('id="map-help"', page)
        self.assertIn('id="projects"', page)
        self.assertIn('id="records"', page)
        js = (ROOT / "assets/mech-map.js").read_text()
        self.assertNotIn("innerHTML", js)
        self.assertNotIn("eval(", js)
        self.assertNotIn("fetch('https", js)
        for name in participation.eligible("map_profiles"):
            self.assertIn(name + ':"#', js)
        for target in set(re.findall(r'\$\("([\w-]+)"\)', js)):
            self.assertEqual(page.count('id="' + target + '"'), 1, target)

    def test_coverage_urls_and_every_matching_record(self):
        total, catalogues, profiles, files = release.validate()
        self.assertEqual(catalogues, len(participation.eligible("census")))
        self.assertEqual(profiles, len(participation.eligible("directory")))
        self.assertEqual(
            total,
            sum(map_inputs.CENSUS[m]["files"] for m in map_inputs.PINS) - release.aggregate_only.WIDTH,
        )
        self.assertGreater(files, catalogues)

    def test_rna_destinations_and_sample_exclusion(self):
        folder = map_assets.OUT
        meta = json.loads((folder / "index.json").read_bytes())
        self.assertNotIn("EdgeMech", meta["sources"])
        self.assertTrue({"EdgeMech", "GapMech", "ScaleupMech"} <= {p["name"] for p in meta["projects"]})
        rna = meta["sources"]["RNATraitsMech"]
        self.assertEqual(rna["count"], map_inputs.CENSUS["RNATraitsMech"]["files"])
        import gzip

        ids = set()
        for chunk in rna["shards"]:
            for record in json.loads(gzip.decompress(release.checked_bytes(folder, chunk))):
                self.assertTrue(
                    record[2].startswith("https://culturebotai.github.io/RNATraitsMech/records/records/")
                )
                ids.add(record[0])
        self.assertEqual(len(ids), rna["count"])

    def test_examples_open_the_corresponding_recent_records(self):
        import gzip

        folder = map_assets.OUT
        meta = json.loads((folder / "index.json").read_text())
        recent = json.loads((ROOT / "_fleet/data/recent_terms.json").read_text())
        self.assertEqual(
            [r["mech"] for r in meta["examples"]], [r["mech"] for r in recent["latest_across_suite"]]
        )
        for example, row in zip(meta["examples"], recent["latest_across_suite"]):
            group = meta["sources"][example["mech"]]
            shard, n = divmod(example["local"], meta["chunk"])
            blob = release.checked_bytes(folder, group["shards"][shard])
            item = json.loads(gzip.decompress(blob))[n]
            self.assertEqual(example["label"], item[1])
            from urllib.parse import quote

            url = group["base"] + quote(item[0], safe="") if group["base"] else item[2]
            self.assertEqual(url, row["url"])

    def test_neighbor_validation_rejects_same_source_out_of_range_and_bad_order(self):
        group = {"base": "", "start": 4}

        def test(indices):
            release.group_rank(group, 20, [0, 4, 7, 15], ["id", "name", "url", *indices])

        test([1, 900, 19, 800])
        for pair in [
            [5, 900, 19, 800],
            [1, 900, 3, 800],
            [1, 900, 20, 800],
            [1, 500, 19, 800],
            [1.0, 700, 19, 500],
        ]:
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                test(pair)

    def test_untrusted_asset_basename_and_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            asset = map_assets.write_asset(folder, "sample", b"data")
            self.assertEqual(release.checked_bytes(folder, asset), b"data")
            for bad in (
                dict(asset, path="../" + asset["path"]),
                dict(asset, bytes=2),
                dict(asset, sha256="0" * 64),
            ):
                with self.assertRaises(ValueError):
                    release.checked_bytes(folder, bad)
            (folder / asset["path"]).write_bytes(b"bad!")
            with self.assertRaisesRegex(ValueError, "changed"):
                release.checked_bytes(folder, asset)

    def test_scope_text_excludes_citation_and_lineage_ancestors(self):
        text = "name: x\ndefinition: >-\n  the first\n  two lines\nreferences:\n  description: unrelated"
        self.assertEqual(map_inputs.context(text, "TraitMech").split(), ["the", "first", "two", "lines"])
        self.assertEqual(map_inputs.context('{"name":"X","description":"method"}', "AssayMech"), "method")
        lines = "".join("  taxon_label: " + s + "\n" for s in ["root", "order", "family", "genus"])
        self.assertEqual(map_inputs.context(lines, "TaxonMech"), "order family genus")
