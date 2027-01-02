"""KGM release integrity without access to private embedding files."""

# ruff: noqa: E402
import gzip
import hashlib
from importlib.util import find_spec
import json
from collections import Counter
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fleet"))

from check_text_map import checked_bytes, UNSAFE
from kgm_coverage import (
    EDGE,
    EDGE_PIN,
    EDGE_SHA,
    FIELDS,
    MAPPINGS,
    classify,
    qualifies,
    report,
    verified_report,
)
from kgm_inputs import terms, receipt
from kgm_map import DEST, LIMIT, labels, positions
from kgm_reference import SOURCE, DIM, MODEL, RELEASE
from map_assets import OUT, SHARD, SEED
from map_inputs import PINS, CENSUS
from participation import eligible, registry_state


class KgmTests(unittest.TestCase):
    @unittest.skipUnless(find_spec("numpy"), "optional private projection dependency")
    def test_reference_lookup_accepts_iterables_and_rejects_missing_ids(self):
        import kgm_reference as ref

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            row = ("CHEBI:15377" + "\t1" * DIM + "\n").encode()
            keys = f"CHEBI:15377\t0\t{len(row)}\n".encode()
            (folder / "keys.tsv").write_bytes(keys)
            (folder / "rows.tsv").write_bytes(row)
            (folder / "verified.json").write_text(json.dumps({"source": SOURCE}))
            with patch.multiple(
                ref, KEY_SHA=hashlib.sha256(keys).hexdigest(), ROWS_SHA=hashlib.sha256(row).hexdigest()
            ):
                for requested in (["CHEBI:15377"], iter(["CHEBI:15377", "CHEBI:15377"])):
                    vectors = ref.load_vectors(folder, requested)
                    self.assertEqual(list(vectors), ["CHEBI:15377"])
                    self.assertEqual(vectors["CHEBI:15377"].shape, (DIM,))
                with self.assertRaisesRegex(ValueError, "Missing"):
                    ref.load_vectors(folder, ["CHEBI:15377", "missing"])
                (folder / "rows.tsv").write_bytes(row + b"changed")
                with self.assertRaisesRegex(ValueError, "Unverified"):
                    ref.load_vectors(folder, ["CHEBI:15377"])

    def test_only_declared_paths_and_exact_terms(self):
        kg = {"METPO:1", "GO:0000123", "NCBITaxon:22", "CHEBI:123"}
        self.assertEqual(
            classify(
                "AssayMech",
                list(
                    terms(
                        {
                            "description": "METPO:1",
                            "evidence": [{"reference": "METPO:1"}],
                            "ontology_groundings": [{"term_id": "METPO:11"}],
                        }
                    )
                ),
                kg,
            ),
            ("missing", []),
        )
        self.assertEqual(
            classify(
                "RNATraitsMech",
                list(
                    terms(
                        {
                            "molecular_functions": [
                                {"term": {"id": "http://purl.obolibrary.org/obo/GO_0000123"}}
                            ]
                        }
                    )
                ),
                kg,
            ),
            ("linked", ["GO:0000123"]),
        )
        self.assertEqual(classify("TaxonMech", [("parent_taxon", "NCBITaxon:22")], kg), ("missing", []))
        self.assertEqual(
            classify("CultureMech", [("ingredients.term.id", "CHEBI:123")] * 2, kg),
            ("linked", ["CHEBI:123"]),
        )
        self.assertEqual(
            classify(
                "MediaIngredientMech",
                [("kg_microbe_node_id", "GO:0000123"), ("ontology_mapping.ontology_id", "CHEBI:123")],
                kg,
            ),
            ("mapping", ["GO:0000123"]),
        )
        self.assertEqual(
            classify("TraitMech", [("identifier", "METPO:1"), ("parent_traits", "GO:0000123")], kg),
            ("self", ["METPO:1"]),
        )
        self.assertEqual(classify(EDGE, [("predicate", "METPO:1")], kg), ("missing", []))

    def test_threshold(self):
        for population in ([], [EDGE]):
            with self.assertRaisesRegex(ValueError, "20%"):
                positions(None, population)
        self.assertTrue(qualifies(1, 5))
        self.assertFalse(qualifies(1, 6))
        self.assertFalse(qualifies(19999, 100000))
        self.assertFalse(qualifies(0, 0))

    def test_stale_private_inputs(self):
        name = "AssayMech"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inputs").mkdir()
            source = root / "inputs/AssayMech.jsonl"
            raw = "".join(
                json.dumps([str(i), [["ontology_groundings.term_id", "METPO:1"]]]) + "\n"
                for i in range(CENSUS[name]["files"])
            )
            source.write_text(raw)
            source.with_suffix(".receipt").write_text(json.dumps(receipt(name, source)))
            report(root, name, {"METPO:1"})
            self.assertTrue(verified_report(root, name)["included"])
            with patch.dict(CENSUS, {name: {"files": CENSUS[name]["files"] + 1}}):
                with self.assertRaisesRegex(ValueError, "Bad input count"):
                    report(root, name, set())
            self.assertTrue(verified_report(root, name)["included"])
            self.assertEqual(len(list((root / "matched").iterdir())), 3)
            with patch.dict(PINS, {name: "0" * 40}), self.assertRaises(ValueError):
                verified_report(root, name)
            source.write_text(raw.replace("METPO:1", "METPO:2"))
            with self.assertRaises(ValueError):
                report(root, name, {"METPO:2"})
            source.write_text(raw)
            for ext in (".jsonl", ".json"):
                path = root / "matched" / (name + ext)
                old = path.read_text()
                path.write_text(old + " ")
                with self.assertRaises(ValueError):
                    verified_report(root, name)
                path.write_text(old)

    def test_release(self):
        text = json.loads((OUT / "index.json").read_text())
        release = json.loads((DEST / "index.json").read_text())
        coverage = release["coverage"]
        self.assertEqual(set(coverage), set(eligible("directory")))
        self.assertEqual(set(FIELDS), set(eligible("map_records")) | {EDGE})
        self.assertEqual(
            set(release["sources"]),
            {name for name, row in coverage.items() if row["included"]} - {EDGE},
        )
        cards = (ROOT / "mechs.md").read_text()
        routes = re.findall(r'href="/mechs/kgm/\?mech=(\w+)"', cards)
        self.assertCountEqual(routes, [name for name, row in coverage.items() if row["included"]])
        for name, row in coverage.items():
            self.assertEqual(row["included"], qualifies(row["matched"], row["total"]))
            if name == EDGE:
                self.assertEqual((row["source"], row["total"]), (EDGE_PIN, 10000))
            elif name in PINS:
                self.assertEqual((row["source"], row["total"]), (PINS[name], CENSUS[name]["files"]))
                self.assertEqual(row["hidden"], text["sources"][name]["excluded"])
            else:
                self.assertEqual(
                    (row["source"], row["total"]), (registry_state()[name]["source_revision"], 0)
                )
            if row["total"]:
                self.assertEqual(row["matched"], row["own"] + row["mapped"] + row["linked"])
                self.assertLessEqual(row["matched"] + row["hidden"], row["total"])
        self.assertTrue(coverage[EDGE]["included"])
        for directory in [DEST, DEST / "edges"]:
            meta = json.loads((directory / "index.json").read_text())
            self.assertEqual(meta["coverage"], coverage)
            self.assertEqual(meta["fields"], FIELDS)
            self.assertEqual(meta["mappings"], MAPPINGS)
            self.assertEqual(meta["edgeDigest"], EDGE_SHA)
            self.assertEqual(
                (meta["version"], meta["asOf"], meta["minimumPercent"]), (1, CENSUS["_as_of"], 20)
            )
            self.assertEqual(
                (meta["encoder"], meta["dimensions"], meta["weights"], meta["revision"]),
                (MODEL, DIM, SOURCE, RELEASE),
            )
            self.assertEqual(
                (meta["chunk"], meta["limit"], meta["seed"], meta["landmarks"]),
                (SHARD, LIMIT, SEED, release["landmarks"]),
            )
            if directory != DEST:
                self.assertEqual(set(meta["sources"]), {EDGE})
            raw = checked_bytes(directory, meta["positions"])
            self.assertEqual(len(raw), 4 * meta["count"])
            self.assertGreater(len(set(raw)), 1)
            found = {meta["positions"]["path"]}
            count = 0
            for name, g in meta["sources"].items():
                self.assertEqual(g["start"], count)
                self.assertEqual(g["count"], coverage[name]["matched"])
                self.assertEqual(len(g["shards"]), (g["count"] + SHARD - 1) // SHARD)
                kinds = Counter()
                if name != EDGE:
                    original = labels(name, text["sources"][name])
                for j, shard in enumerate(g["shards"]):
                    found.add(shard["path"])
                    batch = json.loads(gzip.decompress(checked_bytes(directory, shard)))
                    self.assertEqual(len(batch), min(SHARD, g["count"] - SHARD * j))
                    for key, label, url, kind, nodes in batch:
                        kinds[kind] += 1
                        if not nodes or sorted(set(nodes)) != nodes or UNSAFE.search(" ".join(nodes)):
                            self.fail(f"Invalid node list in {name}")
                        if kind == "self" and nodes != [key]:
                            self.fail("Mismatched focal ID")
                        if name == EDGE:
                            if not re.fullmatch(r"urn:kg-microbe:occurrence:v1:[0-9a-f]{64}", key):
                                self.fail("Bad occurrence ID")
                            self.assertEqual(
                                url,
                                "https://culturebotai.github.io/EdgeMech/?id="
                                + quote(key, safe="")
                                + "#detail",
                            )
                        elif [key, label, url] not in original:
                            self.fail(f"Unrecognized or reordered {name} record")
                        count += 1
                for kind, field in (("self", "own"), ("mapping", "mapped"), ("linked", "linked")):
                    self.assertEqual(kinds[kind], coverage[name][field])
            self.assertEqual(count, meta["count"])
            self.assertEqual(found, {p.name for p in directory.glob("*.bin")})
