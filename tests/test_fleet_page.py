"""Regression coverage for fleet admission, capability drift and generated output."""
from copy import deepcopy
import contextlib
import datetime
import io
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
from assemble_page import DIRECTORY_LINKS, assemble, capability_rows, number_word, pr_activity, script_json
from card_markup import card_figures, card_names
from refresh_manifest import ARTIFACT_PATH, MANIFEST_PATH, read_canonical, semantic, validate
import roots


class FleetPageTests(unittest.TestCase):
    def setUp(self):
        public = roots.public_names() | {'newmech', 'ghostmech', 'culturebotai/newmech'}
        patcher = mock.patch.object(roots, 'public_names', return_value=public)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.snapshot = json.loads((ROOT / "_fleet/data/manifest.json").read_text())
        self.template = (ROOT / "_fleet/mechs_template.md").read_text()
        self.fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        self.data = json.loads((ROOT / "_fleet/data/fleet_data.json").read_text())
        self.stats = json.loads((ROOT / "_fleet/data/mech_stats.json").read_text())
        self.census = json.loads((ROOT / "_fleet/data/prefix_census.json").read_text())
        self.features = json.loads((ROOT / "_fleet/data/site_features.json").read_text())

    def render(self):
        return assemble(self.template, self.fragment, self.data, self.snapshot, self.stats, self.census, self.features)

    def test_the_capability_table_shows_every_capability_claw_declares(self):
        # #305, #310: one column per catalogue capability, header and rows alike.
        page = self.render()
        table = page[page.index('<table class="fleet-caps">'):page.index("</table>", page.index('<table class="fleet-caps">'))]
        head = table[table.index("<thead>"):table.index("</thead>")]
        catalogue = list(self.snapshot["capability_catalogue"])
        self.assertEqual(len(re.findall(r"<th[ >]", head)), len(catalogue) + 1)
        rows = re.findall(r"<tr>(.*?)</tr>", table[table.index("<tbody>"):], re.S)
        expected = set(roots.ORDER) | set(self.snapshot["mechs"]) | {p.name for p in DIRECTORY_LINKS.values()}
        self.assertEqual(len(rows), len(expected))
        for row in rows:
            self.assertEqual(len(re.findall(r"<td[ >]", row)), len(catalogue))
            self.assertTrue(row.startswith('<th scope="row">'))  # #314
        from assemble_page import capability_label
        self.assertEqual(capability_label("kgx_export"), "KGX export")
        self.assertEqual(capability_label("id_label_validation"), "ID label validation")

    def test_rendering_twice_does_not_consume_the_census(self):
        self.assertEqual(self.render(), self.render())

    def test_records_tile_equals_the_sum_of_the_cards(self):
        page = self.render()
        total = sum(card_figures(self.template).values())
        self.assertIn(f"<div><b>{total:,}</b><span>records, seed families and concepts</span></div>", page)

    def test_a_card_without_a_record_count_cannot_be_left_out_of_the_total(self):
        self.template = self.template.replace('<div class="num"><b>626,048</b>', '<div class="num"><b>', 1)
        with self.assertRaisesRegex(ValueError, "record count"):
            self.render()

    def test_a_figure_outside_every_card_cannot_join_the_total(self):
        # #218, #234: a stray figure used to be ignored, and a second one in a
        # card used to replace its headline in the total.
        stray = self.template.replace("<!--FLEET_FRAGMENT-->", '<div class="num"><b>7</b></div><!--FLEET_FRAGMENT-->', 1)
        self.template = stray
        with self.assertRaisesRegex(ValueError, "outside any card"):
            self.render()

    def test_card_stats_must_cover_every_fleet_member(self):
        self.stats["mechs"] = [m for m in self.stats["mechs"] if m["mech"] != "TaxonMech"]
        with self.assertRaisesRegex(ValueError, "Mech stats"):
            self.render()

    def test_a_mech_that_cannot_record_review_shows_only_its_pull_requests(self):
        by_name = {m["mech"]: m for m in self.stats["mechs"]}
        untracked = next(m for m in by_name.values() if m["reviewed"] is None)
        tracked = next(m for m in by_name.values() if m["reviewed"] is not None)
        # PR counts can coincide across repositories. A page-wide substring
        # search also mistakes "80 reviewed" for "0 reviewed" on another card.
        tracked["merged_prs"] = untracked["merged_prs"]
        self.stats["merged_prs_total"] = sum(m["merged_prs"] for m in by_name.values()) + sum(
            r["merged_prs"] for r in self.stats["additional_repositories"])
        for reviewed in (0, 80):
            with self.subTest(reviewed=reviewed):
                tracked["reviewed"] = reviewed
                cards = dict(re.findall(r'<article\b[^>]*\bdata-mech="([^"]+)"[^>]*>(.*?)</article>',
                                        self.render(), re.S))
                for mech in (untracked, tracked):
                    expected = f'{mech["merged_prs"]:,} merged PRs'
                    if mech["reviewed"] is not None:
                        expected = f'{mech["reviewed"]:,} reviewed \u00b7 ' + expected
                    lines = re.findall(r'<p class="prov">(.*?)</p>', cards[mech["mech"]], re.S)
                    self.assertEqual(lines, [expected])

    def test_pr_total_includes_claw_and_site_without_changing_mech_cards(self):
        self.stats["additional_repositories"] = [
            {"repo": "culturebotai-claw", "merged_prs": 101},
            {"repo": "CultureBotAI.github.io", "merged_prs": 202},
        ]
        mech_total = sum(m["merged_prs"] for m in self.stats["mechs"])
        self.stats["merged_prs_total"] = mech_total + 303
        page = self.render()
        self.assertIn(f'<b>{mech_total + 303:,}</b><span>Merged PRs</span>', page)
        self.assertIn('Across 18 repositories: the sixteen corpus projects, CLAW and this website', page)
        self.assertIn(f'<b>{len(self.snapshot["mechs"])}</b><span>public CLAW members</span>', page)
        self.assertIn('<b>16</b><span>corpus catalogues</span>', page)
        self.assertEqual(len(card_names(page)), 16)
        self.assertNotIn('data-mech="culturebotai-claw"', page)
        self.assertNotIn('data-mech="CultureBotAI.github.io"', page)

    def test_pr_activity_rejects_missing_duplicate_and_inconsistent_counts(self):
        valid = {"mechs": [{"mech": "TraitMech", "repo": "TraitMech", "merged_prs": 10}],
                 "additional_repositories": [
                     {"repo": "culturebotai-claw", "merged_prs": 20},
                     {"repo": "CultureBotAI.github.io", "merged_prs": 30}],
                 "merged_prs_total": 60}
        self.assertEqual(pr_activity(valid), (60, 3))
        for mutation in ("missing", "duplicate", "wrong_repo", "wrong_total", "negative", "boolean"):
            with self.subTest(mutation=mutation):
                stats = deepcopy(valid)
                if mutation == "missing": stats["additional_repositories"].pop()
                elif mutation == "duplicate": stats["additional_repositories"].append(stats["additional_repositories"][0])
                elif mutation == "wrong_repo": stats["mechs"][0]["repo"] = "culturebotai-claw"
                elif mutation == "wrong_total": stats["merged_prs_total"] = 10
                elif mutation == "negative": stats["additional_repositories"][0]["merged_prs"] = -1
                elif mutation == "boolean": stats["additional_repositories"][0]["merged_prs"] = True
                with self.assertRaisesRegex(ValueError, "PR activity"):
                    pr_activity(stats)

        swapped = deepcopy(valid)
        swapped["mechs"] = [
            {"mech": "TraitMech", "repo": "AntibioticMech", "merged_prs": 10},
            {"mech": "AntibioticMech", "repo": "TraitMech", "merged_prs": 40},
        ]
        swapped["merged_prs_total"] = 100
        with self.assertRaisesRegex(ValueError, "repository must match"):
            pr_activity(swapped)

    def test_published_page_contains_both_new_members_with_distinct_capabilities(self):
        page = self.render()
        self.assertEqual(page, (ROOT / "mechs.md").read_text())
        members = set(self.snapshot["mechs"])
        self.assertEqual(page.count('<span class="badge">in fleet manifest</span>'), len(members))
        self.assertIn('Relationship graph of the sixteen autonomous knowledge factories', page)
        self.assertEqual(page.count('<span class="badge">not yet in fleet manifest</span>'),
                         len(set(card_figures(self.template)) - members))
        self.assertNotIn('one revision behind', page)
        caps = self.snapshot['mechs']
        self.assertEqual(caps['NaturalProductMech']['capabilities']['source_queue']['status'], 'enabled')
        self.assertEqual(caps['NaturalProductMech']['capabilities']['curation_history']['status'], 'disabled')
        self.assertEqual(caps['TaxonMech']['capabilities']['source_queue']['status'], 'disabled')
        self.assertEqual(caps['TaxonMech']['capabilities']['curation_history']['status'], 'enabled')
        self.assertIn('<tr><th scope="row">NaturalProductMech</th>', capability_rows(self.snapshot))
        self.assertIn('<tr><th scope="row">TaxonMech</th>', capability_rows(self.snapshot))

    def test_directory_distinguishes_public_projects_claw_members_and_corpus_catalogues(self):
        page = self.render()
        self.assertIn('# X-Mech directory of 20 public projects', page)
        self.assertIn('<b>20</b><span>public Mech projects</span>', page)
        self.assertIn(f'{len(self.snapshot["mechs"])} public CLAW members', page)
        self.assertRegex(page, r'(?:id="project-cards"|\{:[^}\n]*#project-cards\b)')
        self.assertIn('[16 corpus catalogues](#the-sixteen-mechs)', page)
        self.assertRegex(page, r'(?:id="the-sixteen-mechs"|\{:[^}\n]*#the-sixteen-mechs\b)')
        self.assertIn('census covers all sixteen corpus catalogues', page)

    def test_the_meta_description_opens_like_a_sentence(self):
        # It is the snippet search engines show, and every other page's
        # description starts with a capital. Substituting a spelled-out count
        # at the front of it would open the snippet in lower case (#93).
        page = self.render()
        description = re.search(r'^description: "(.)', page, re.M)
        self.assertIsNotNone(description, "front matter carries no description")
        self.assertTrue(description.group(1).isupper(),
                        f"description opens with {description.group(1)!r}, not a capital")

    def test_census_coverage_reads_as_a_fraction_while_a_member_is_unmeasured(self):
        # The page said "nine of the ten Mechs" until TaxonMech was measured (#87);
        # the same wording has to come back if a member ever drops out (#171).
        self.census.pop("TaxonMech")
        self.data["order"].remove("TaxonMech")
        self.data["heat"].pop("TaxonMech")
        self.data["vocab_edges"] = [e for e in self.data["vocab_edges"] if "TaxonMech" not in (e["a"], e["b"])]
        self.data["cells"] = {k: v for k, v in self.data["cells"].items() if not k.startswith("TaxonMech--")}
        page = self.render()
        self.assertIn("census covers fifteen of the sixteen corpus catalogues", page)
        self.assertNotIn("All sixteen corpus catalogues participate in the vocabulary census", page)
        self.assertNotIn("census covers all sixteen corpus catalogues", page)

    def test_number_word_falls_back_to_a_numeral_past_the_short_words(self):
        self.assertEqual(number_word(9), 'nine')
        self.assertEqual(number_word(10), 'ten')
        self.assertEqual(number_word(12), 'twelve')
        # A fleet that outgrows the table should read as digits, not break.
        self.assertEqual(number_word(13), 'thirteen')
        self.assertEqual(number_word(14), 'fourteen')
        self.assertEqual(number_word(15), 'fifteen')
        self.assertEqual(number_word(16), 'sixteen')
        self.assertEqual(number_word(20), 'twenty')
        self.assertEqual(number_word(21), '21')
        self.assertEqual(number_word(1000), '1,000')

    def test_new_admission_cannot_silently_omit_card_or_graph_node(self):
        self.snapshot['mechs']['NewMech'] = deepcopy(self.snapshot['mechs']['TaxonMech'])
        self.snapshot['mechs']['NewMech'].update(key='newmech', github='CultureBotAI/NewMech')
        with self.assertRaisesRegex(ValueError, 'cards'):
            self.render()
        self.template += '\n<!--FLEET_BADGE:NewMech-->'
        self.template += '\n<article class="mech-card" data-mech="NewMech"></article>'
        with self.assertRaisesRegex(ValueError, 'Graph metadata'):
            self.render()

    def test_duplicate_actual_card_cannot_hide_behind_valid_badges(self):
        self.template = self.template.replace('data-mech="TaxonMech"', 'data-mech="TraitMech"')
        with self.assertRaisesRegex(ValueError, 'Actual Mech cards'):
            self.render()

    def test_census_cannot_reference_unknown_or_unmeasured_members(self):
        self.data['order'].append('GhostMech')
        with self.assertRaisesRegex(ValueError, 'Census order'):
            self.render()
        self.data['order'].pop()
        self.data['vocab_edges'][0]['a'] = 'GhostMech'
        with self.assertRaisesRegex(ValueError, 'Census edges'):
            self.render()

    def test_missing_heat_row_cannot_publish_as_zero(self):
        self.data['heat'].pop('NaturalProductMech')
        with self.assertRaisesRegex(ValueError, 'Census heat rows'):
            self.render()

    def test_invalid_provenance_is_rejected(self):
        self.snapshot['source']['url'] = 'https://example.org/wrong'
        with self.assertRaisesRegex(ValueError, 'provenance'):
            self.render()

    def test_incomplete_or_unknown_capability_fails_closed(self):
        caps = self.snapshot['mechs']['NaturalProductMech']['capabilities']
        original = caps.pop('curation_history')
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            validate(self.snapshot)
        caps['curation_history'] = {'status': 'unknown'}
        with self.assertRaisesRegex(ValueError, 'unknown status'):
            validate(self.snapshot)
        caps['curation_history'] = {'status': 'disabled'}
        with self.assertRaisesRegex(ValueError, 'missing reason'):
            validate(self.snapshot)
        caps['curation_history'] = original
        validate(self.snapshot)

    def test_semantic_drift_includes_capability_reason_and_membership(self):
        original = semantic(self.snapshot)
        self.snapshot['source']['revision'] = 'unrelated-commit'
        self.assertEqual(original, semantic(self.snapshot))
        changed = deepcopy(self.snapshot)
        changed['mechs']['NaturalProductMech']['capabilities']['source_queue']['status'] = 'disabled'
        self.assertNotEqual(original, semantic(changed))
        changed = deepcopy(self.snapshot)
        changed['mechs'].pop('NaturalProductMech')
        self.assertNotEqual(original, semantic(changed))
        changed = deepcopy(self.snapshot)
        changed['mechs']['NaturalProductMech']['capabilities']['curation_history']['reason'] = 'Changed evidence'
        self.assertNotEqual(original, semantic(changed))

    def test_script_data_and_tooltips_escape_markup(self):
        reason = '</script><script>alert("x")</script> & evidence'
        self.snapshot['mechs']['NaturalProductMech']['capabilities']['curation_history']['reason'] = reason
        self.assertNotIn('</script>', script_json(self.snapshot))
        self.assertIn('&lt;/script&gt;', capability_rows(self.snapshot))
        self.assertEqual(json.loads(script_json(self.snapshot)), self.snapshot)

    def test_unresolved_template_token_fails(self):
        self.template += '\n<!--FLEET_UNKNOWN-->'
        with self.assertRaisesRegex(ValueError, 'Unresolved'):
            self.render()

    def test_snapshot_reads_committed_sources_despite_dirty_checkout(self):
        # Model a CLAW checkout with a valid committed fleet and a dirty removal.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(root), *args], text=True, stderr=subprocess.DEVNULL)
            git('init', '-q')
            git('remote', 'add', 'origin', 'https://github.com/CultureBotAI/culturebotai-claw.git')
            manifest = {'capability_catalogue': self.snapshot['capability_catalogue'], 'mechs': {}}
            for name, entry in self.snapshot['mechs'].items():
                manifest['mechs'][entry['key']] = dict(entry, display_name=name)
            registry = {'canonical_repository': 'CultureBotAI/culturebotai-claw',
                        'artifacts': [{'consumers': 'all'}] * self.snapshot['artifact_count']}
            for path, data in [(MANIFEST_PATH, manifest), (ARTIFACT_PATH, registry)]:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(data))
            shutil.copyfile(ROOT / 'tests/fixtures/pinned_fleet_api.py', root / 'src/kg_microbe_fleet/__init__.py')
            git('add', '.')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.org',
                '-c', 'commit.gpgsign=false', 'commit', '-qm', 'fixture')
            (root / MANIFEST_PATH).write_text('mechs: {}')
            result = read_canonical(root)
            self.assertEqual(semantic(result), semantic(self.snapshot))
            self.assertEqual(result['source']['revision'], git('rev-parse', 'HEAD').strip())


class RecordPathTests(unittest.TestCase):
    """record_paths() decides what counts as a record, so the page's numbers start here."""

    def resolve(self, name, layout, excluded=None):
        """Run record_paths() against a throwaway checkout with the given files."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in layout:
                target = root / name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text('id: x\n')
            patched = {
                'MECHS_ROOT': str(root),
                'EXCLUDE_DIRS': dict(roots.EXCLUDE_DIRS if excluded is None else excluded),
            }
            original = {key: getattr(roots, key) for key in patched}
            for key, value in patched.items():
                setattr(roots, key, value)
            try:
                return [str(Path(p).relative_to(root / name)) for p in roots.record_paths(name)]
            finally:
                for key, value in original.items():
                    setattr(roots, key, value)

    def test_backups_are_not_ingredient_records(self):
        # Six timestamped copies under mapped/backups/ were being counted as
        # records, and their prefixes double-counted in the heatmap (#88).
        found = self.resolve('MediaIngredientMech', [
            'data/ingredients/mapped/glucose.yaml',
            'data/ingredients/unmapped/peptone.yaml',
            'data/ingredients/mapped/backups/glucose_20260807_213601.yaml',
        ])
        self.assertEqual(found, ['data/ingredients/mapped/glucose.yaml',
                                 'data/ingredients/unmapped/peptone.yaml'])

    def test_exclusion_matches_a_directory_not_a_name_prefix(self):
        # "backups/" must not also swallow a sibling called "backups_archive".
        found = self.resolve('MediaIngredientMech', [
            'data/ingredients/mapped/glucose.yaml',
            'data/ingredients/mapped/backups_archive/kept.yaml',
        ])
        self.assertIn('data/ingredients/mapped/backups_archive/kept.yaml', found)

    def test_a_corpus_emptied_by_exclusion_is_an_error_not_a_zero(self):
        # An empty result is indistinguishable from a corpus that vanished, so
        # record_paths() refuses to return one however it was emptied.
        with self.assertRaises(SystemExit):
            self.resolve('MediaIngredientMech',
                         ['data/ingredients/mapped/backups/only_a_backup.yaml'])

    def test_every_excluded_mech_is_one_the_census_actually_reads(self):
        # A renamed Mech would leave a dead entry here that silently does nothing.
        self.assertLessEqual(set(roots.EXCLUDE_DIRS), set(roots.RECORD_GLOBS))



@contextlib.contextmanager
def census_sandbox():
    """A throwaway repo root for importing prefix_census in a child.

    The child derives its own REPO from `__file__`, so pointing it at the real
    scripts/ would make its DATA the tracked _fleet/data. Nothing is written
    there today only because `json.dump(census(), open(PATH, "w"))` evaluates
    census() — which exits — before open() truncates. Rewrite that as the
    idiomatic `with open(PATH, "w") as fh:` and the order reverses, leaving the
    tracked census at zero bytes every time the suite runs. Copying the scripts
    into a temp tree means the guard cannot depend on that accident (#102).
    """
    with tempfile.TemporaryDirectory() as box:
        root = Path(box)
        shutil.copytree(ROOT / "scripts/fleet", root / "scripts/fleet")
        data = root / "_fleet/data"
        data.mkdir(parents=True)
        shutil.copyfile(ROOT / '_fleet/data/manifest.json', data / 'manifest.json')
        (root / "empty").mkdir()
        yield root, data, dict(os.environ,
                               PYTHONPATH=str(root / "scripts/fleet"),
                               MECHS_ROOT=str(root / "empty"))

class PrefixListTests(unittest.TestCase):
    """Counted prefixes, displayed columns and indexed subsets must agree.

    `P` in prefix_census.py decides what is counted at all. Every namespace in
    the saved census gets a heatmap column and record lists; `PREF` in
    build_subsets.py is the smaller set with indexed shared-term edges.
    """

    def setUp(self):
        # Read P and norm out of a SEPARATE interpreter, never this one. An
        # in-process import here is what made the old guard test toothless, and
        # splitting that test out fixed its detection without closing this hole:
        # against a regressed module, setUp itself still ran the scan and
        # overwrote the tracked census every time the suite ran (#98). The empty
        # MECHS_ROOT means a regressed module dies here in milliseconds instead.
        constants = self.module_constants()
        # What the census can actually EMIT: every alternative in P after norm
        # is applied. Taking P plus norm's values instead would also accept the
        # raw spellings norm exists to fold away — UniProtKB, IPR, mesh,
        # pubchem.compound and the rest — none of which ever appear as a key,
        # so a column named one of them would pass while rendering as zeros.
        def literal_prefix(p):
            # The regex escapes dots and hyphens; a leftover backslash would
            # name a prefix the census can never emit and skip norm (#280).
            return re.sub(r"\\(.)", r"\1", p)
        norm = constants["norm"]
        self.alternatives = [literal_prefix(p) for p in constants["P"].split("|")]
        self.norm = norm
        self.census = {norm.get(p, p) for p in self.alternatives}
        # Imported, not parsed out of the source. Until #97 both modules did
        # their work at import — build_subsets resolved every checkout and
        # build_data read and rewrote fleet_data.json — so the lists had to be
        # recovered from the source text with ast. That could not see a list
        # rebuilt after its literal, which is what #99 and #101 were about.
        # Reading the objects the pipeline actually uses retires the whole class.
        import build_data, build_subsets
        self.voc = build_data.vocabularies(json.loads((ROOT / "_fleet/data/prefix_census.json").read_text()))
        self.pref = build_subsets.PREF

    @staticmethod
    def module_constants():
        """prefix_census's P and norm, fetched without importing it here."""
        with census_sandbox() as (root, data, environment):
            done = subprocess.run(
                [sys.executable, "-c",
                 "import json, prefix_census as p; print(json.dumps({'P': p.P, 'norm': p.norm}))"],
                env=environment, timeout=60, capture_output=True, text=True)
        if done.returncode != 0:
            raise AssertionError(
                "could not read prefix_census's constants; it does work at import "
                f"(#95):\n{done.stderr}")
        return json.loads(done.stdout)

    def test_the_page_filter_knows_every_term_space_the_subsets_write(self):
        # #284: a column filter such as "PDB:" must find PDB-CCD terms, so the
        # page's TERM_COLUMN has to match build_subsets.COLUMN_OF.
        import build_subsets
        fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        page = dict(re.findall(r'"([A-Z-]+)":\s*"([A-Za-z]+)"', fragment.split("var TERM_COLUMN = {", 1)[1].split("}", 1)[0]))
        self.assertEqual(page, build_subsets.COLUMN_OF)
        self.assertEqual(set(build_subsets.TERM_SPACE.values()), set(build_subsets.COLUMN_OF))

    def test_every_prefix_alternative_is_literal_and_every_fold_is_reachable(self):
        # #280: no alternative keeps a regex escape, and every norm key is a
        # spelling the census actually matches, so no fold is dead.
        self.assertEqual([p for p in self.alternatives if "\\" in p], [])
        self.assertEqual(sorted(set(self.norm) - set(self.alternatives)), [])

    def test_every_heatmap_column_is_a_vocabulary_the_census_counts(self):
        # A column the census never counts renders as a stripe of zeros.
        self.assertEqual([v for v in self.voc if v not in self.census], [])

    def test_every_overlap_prefix_is_a_vocabulary_the_census_counts(self):
        self.assertEqual([p for p in self.pref if p not in self.census], [])

    def test_every_overlap_prefix_has_a_column(self):
        # All census namespaces get lists; graph filters remain a smaller set.
        import roots
        columns = {v for v in self.voc if v not in roots.CITATION}
        cells = {p for p in self.pref if p not in roots.CITATION}
        self.assertEqual(sorted(cells - columns), [], "record lists built for a vocabulary no column shows")

    def test_every_census_spelling_of_an_overlap_column_is_folded_by_the_subsets(self):
        # build_subsets folds a column's spellings as prefix_census.norm does. A
        # spelling only the census folds into an overlap column is counted in the
        # heatmap but never shared, with nothing to say so (#337).
        import build_subsets
        subsets = set(build_subsets.rx.pattern.split("(", 1)[1].split(")", 1)[0].replace("\\", "").split("|"))
        missing = [a for a in self.alternatives if self.norm.get(a, a) in self.pref and a not in subsets]
        self.assertEqual(missing, [])
        # ...and to the same column.
        def column(a):
            p = build_subsets.NORM.get(a, a)
            if p not in build_subsets.PREF: return None  # terms_in drops it
            return build_subsets.COLUMN_OF.get(build_subsets.TERM_SPACE.get(a, p), p)
        differ = [a for a in self.alternatives if self.norm.get(a, a) in self.pref and column(a) != self.norm.get(a, a)]
        self.assertEqual(differ, [])

    def test_no_alternative_is_longer_than_the_census_lookahead(self):
        # prefix_census.rx skips positions with no colon within LOOKAHEAD
        # characters; a longer alternative would silently never match.
        import prefix_census
        self.assertEqual([p for p in self.alternatives if len(p) >= prefix_census.LOOKAHEAD], [])

    def test_every_citation_prefix_is_a_name_the_census_emits(self):
        # roots.CITATION names what the census counts as literature (#84); a
        # name it can never emit would exempt nothing.
        import roots
        self.assertEqual([c for c in roots.CITATION if c not in self.census], [])

    def test_every_culture_collection_counts_as_one_entry(self):
        # #84: the forty-odd collections, ATCC and DSMZ included, are one entry.
        for spelling in ("ATCC", "DSMZ", "DSM", "JCM", "NBRC", "CCUG", "jcm.grmd", "CCAP"):
            self.assertIn(spelling, self.alternatives)
            self.assertEqual(self.norm.get(spelling), "CultureCollection", spelling)
        self.assertFalse({"ATCC", "DSMZ", "DSM", "JCM"} & self.census)

    def test_the_classes_the_rule_excludes_are_never_counted(self):
        # #84: own and cross-Mech ids, kg-microbe ids, metamodel prefixes,
        # curator attribution and provenance are not vocabularies.
        excluded = {"proteintraitsmech", "CultureMech", "MediaIngredientMech", "habitatmech",
                    "kgmicrobe.strain", "kgmicrobe.compound", "skos", "biolink", "rdf",
                    "rdfs", "xref", "GOC", "POC", "sqlite", "sha256", "url", "NCBI"}
        self.assertEqual(sorted(excluded & set(self.alternatives)), [])




class CensusImportGuardTests(unittest.TestCase):
    """That importing prefix_census does no work (#95).

    Deliberately its own class with no setUp: PrefixListTests imports the
    module in setUp, and that import is the thing under test here. Sharing it
    meant the scan ran before the snapshot was taken, so the assertion compared
    a clobbered file against itself and passed (#98).
    """

    def test_importing_the_census_module_does_not_scan_or_write(self):
        tracked = ROOT / "_fleet/data/prefix_census.json"
        before = tracked.read_bytes()
        # The empty MECHS_ROOT gives this teeth: an unguarded import reaches
        # roots.mech_root, which exits rather than counting an empty corpus, so
        # the child dies in milliseconds and the returncode assertion reports
        # its stderr. No dependence on the real corpus being slow enough to trip
        # a timeout. The sandbox means the child cannot touch the real tree
        # whatever it does.
        with census_sandbox() as (root, data, environment):
            membership_before = (data / "manifest.json").read_bytes()
            done = subprocess.run([sys.executable, "-c", "import prefix_census"],
                                  env=environment, timeout=60,
                                  capture_output=True, text=True)
            # Positive evidence, and independent of the exit code: a scan that
            # ran would have left its census here.
            written = sorted(path.name for path in data.iterdir() if path.name != "manifest.json")
            self.assertEqual((data / "manifest.json").read_bytes(), membership_before)
        self.assertEqual(done.returncode, 0,
                         f"importing prefix_census did work:\n{done.stderr}")
        self.assertEqual(written, [], f"importing prefix_census wrote {written}")
        self.assertEqual(tracked.read_bytes(), before)


class CardSourceTests(unittest.TestCase):
    """Every card must have somewhere to be checked against (#104)."""

    def test_every_card_has_a_published_source(self):
        # The drift check is only as complete as this table. An eleventh Mech
        # would otherwise get a card and be silently exempt from checking,
        # which is the failure this whole issue is about.
        import check_cards
        sources = set(check_cards.SOURCES)
        stated = card_figures((ROOT / "_fleet/mechs_template.md").read_text())
        self.assertEqual(sorted(set(stated) - sources), [],
                         "card with no entry in check_cards.SOURCES")
        self.assertEqual(sorted(sources - set(stated)), [],
                         "SOURCES entry with no card")

    def test_culturemech_is_read_from_its_committed_readme(self):
        # CultureMech's figure comes from its README, not a Pages URL (#175). The
        # test reads the SOURCES entry itself, so a mistyped URL or selector fails
        # here rather than turning into a silent "unread" at night (#177, #183).
        import check_cards
        kind, path, selector = check_cards.SOURCES["CultureMech"]
        # The whole URL, not a prefix: a typo in the branch or file name also 404s (#189).
        self.assertEqual(path, "https://raw.githubusercontent.com/CultureBotAI/CultureMech/main/README.md")
        self.assertEqual(check_cards.source_url(path), path)
        line = "The tracked corpus currently contains **15,878 normalized records** and **6,288 merged records**."
        self.assertEqual(check_cards.published(kind, line, selector), 6288)
        # The number alone in bold, or the line wrapped, must still read.
        self.assertEqual(check_cards.published(kind, "and **6,288** merged records.", selector), 6288)
        self.assertEqual(check_cards.published(kind, "and 6,288\nmerged records.", selector), 6288)
        # A wrap inside the label too (#207).
        self.assertEqual(check_cards.published(kind, "and 6,288 merged\n  records.", selector), 6288)

    def test_a_relative_source_is_read_from_the_pages_host(self):
        import check_cards
        self.assertEqual(check_cards.source_url("TraitMech/pages/index.html"),
                         "https://culturebotai.github.io/TraitMech/pages/index.html")

    def test_the_card_parser_reads_every_member(self):
        template = (ROOT / "_fleet/mechs_template.md").read_text()
        self.assertEqual(sorted(card_figures(template)), sorted(roots.ORDER))
        self.assertEqual(sorted(card_names(template)), sorted(roots.ORDER))

    def test_a_card_without_a_figure_does_not_borrow_its_neighbours(self):
        # The old check_cards regex paired a name with the next figure in the
        # file, so the first card here would have been read as 20 (#114).
        template = ('<article class="card" data-mech="AMech"><h3>A</h3></article>\n'
                    '<article class="card" data-mech="BMech"><div class="num"><b>20</b></div></article>')
        self.assertEqual(card_figures(template), {"BMech": 20})
        self.assertEqual(card_names(template), ["AMech", "BMech"])


class CardCheckTests(unittest.TestCase):
    """What the nightly card check fails on and what it only warns about."""

    NAMES = ("AMech", "BMech", "CMech")

    def setUp(self):
        import check_cards
        from unittest import mock
        public = roots.public_names() | {m.lower() for m in self.NAMES} | {'dmech'} | {f'm{i}mech' for i in range(20)}
        patcher = mock.patch.object(roots, 'public_names', return_value=public)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.check_cards = check_cards
        self.real_sources = dict(check_cards.SOURCES)
        self.sources = mock.patch.dict(check_cards.SOURCES, {
            m: ("html", f"{m}/pages/index.html", f"{m[0].lower()} records") for m in self.NAMES
        }, clear=True)
        self.sources.start()
        self.addCleanup(self.sources.stop)
        self.cards = {m: 1000 for m in self.NAMES}
        self.site = {m: 1000 for m in self.NAMES}
        self.pinned_at = datetime.datetime(2026, 9, 25, 2, 0, tzinfo=datetime.timezone.utc)
        self.now = self.pinned_at + datetime.timedelta(hours=18)
        # The figure each source stated at the pin, as the audit records it.
        self.at_pin = {m: 1000 for m in self.NAMES}

    def body(self, mech, value):
        return f"<div><b>{value:,}</b><span>{mech[0].lower()} records</span></div>"

    def fetch(self, url):
        mech = url.split("/")[3]
        value = self.site[mech]
        if isinstance(value, Exception):
            raise value
        return self.body(mech, value) if isinstance(value, int) else value

    def template(self):
        return "".join(f'<article data-mech="{m}"><div class="num"><b>{n:,}</b></div></article>'
                       for m, n in self.cards.items())

    def audit(self):
        entries = []
        for m in self.check_cards.SOURCES:
            if m in self.at_pin:
                entry = {"repo": m}
                if self.at_pin[m] is not None:
                    entry["figure_at_pin"] = self.at_pin[m]
                entries.append(entry)
        return {"pinned_at_utc": self.pinned_at.isoformat(), "repositories": entries}

    def rows(self, template=None):
        return self.check_cards.check(template or self.template(), self.fetch, self.audit(), self.now)

    def statuses(self):
        return {mech: status for status, mech, _ in self.rows()}

    def failed(self, template=None):
        return sorted(status for status, _, _ in self.rows(template) if status in self.check_cards.FAILURES)

    def test_matching_figures_pass(self):
        self.assertEqual(set(self.statuses().values()), {"ok"})
        self.assertEqual(self.failed(), [])

    def test_a_site_ahead_of_a_recent_pin_only_warns(self):
        # #148, #217: CellStructureMech adds about 5% a day; within the grace
        # period that is growth, not a wrong card.
        self.site["AMech"] = 1400
        self.assertEqual(self.statuses()["AMech"], "grew")
        self.assertEqual(self.failed(), [])

    def test_growth_past_the_grace_period_fails(self):
        self.assertEqual(self.check_cards.GRACE_DAYS, 14)  # #243: the documented figure
        self.site["AMech"] = 1001
        self.now = self.pinned_at + datetime.timedelta(days=self.check_cards.GRACE_DAYS, hours=1)
        self.assertEqual(self.failed(), ["STALE"])
        self.now = self.pinned_at + datetime.timedelta(days=self.check_cards.GRACE_DAYS)
        self.assertEqual(self.failed(), [])

    def test_a_card_that_understates_its_site_by_more_than_the_lead_fails_early(self):
        self.site["AMech"] = 1500
        self.assertEqual(self.failed(), [])
        self.site["AMech"] = 1501
        self.assertEqual(self.failed(), ["STALE"])

    def test_growth_without_an_audit_fails(self):
        self.site["AMech"] = 1001
        rows = self.check_cards.check(self.template(), self.fetch, None, self.now)
        self.assertIn(("STALE", "AMech"), [(s, m) for s, m, _ in rows])

    def test_a_mistyped_card_fails_however_the_site_has_moved(self):
        # #217, #231: 3,026 typed for 3,206 used to pass as "grew", and a hash
        # comparison caught it only while the source was unchanged since the pin.
        self.cards["AMech"] = 3026
        self.at_pin["AMech"] = 3206
        for live in (3206, 3300):
            self.site["AMech"] = live
            self.assertEqual(self.statuses()["AMech"], "WRONG", live)
            self.assertEqual(self.failed(), ["WRONG"])
        # #249: overstated too, with the site ahead of both.
        self.cards["AMech"] = 3260
        self.site["AMech"] = 3300
        self.assertEqual(self.statuses()["AMech"], "WRONG")

    def test_a_source_with_no_figure_at_the_pin_is_checked_against_the_site_only(self):
        # ProteinTraitsMech's data file is built in CI, so the audit has no copy.
        from unittest import mock
        self.at_pin["AMech"] = None
        self.site["AMech"] = 1100
        with mock.patch.object(self.check_cards, "NO_PIN_COPY", ("AMech",)):
            self.assertEqual(self.statuses()["AMech"], "grew")
            self.assertEqual(self.failed(), [])

    def test_a_missing_or_mistyped_figure_at_the_pin_is_an_audit_failure(self):
        # #260: each of these used to switch WRONG off without a word, so a
        # mistyped card passed as "grew".
        self.cards["AMech"] = 3026
        self.site["AMech"] = 3206
        for at_pin in ("3206", 3206.0, True, None):
            self.at_pin["AMech"] = at_pin
            rows = self.rows()
            self.assertIn(("AUDIT", "AMech"), [(s, m) for s, m, _ in rows], at_pin)
            self.assertIn("AUDIT", self.failed(), at_pin)

    def test_a_pin_time_without_an_offset_is_utc_and_an_unreadable_one_fails(self):
        # #232: both used to end the run with a traceback before any row printed.
        audit = self.audit()
        audit["pinned_at_utc"] = self.pinned_at.replace(tzinfo=None).isoformat()
        self.site["AMech"] = 1100
        rows = self.check_cards.check(self.template(), self.fetch, audit, self.now)
        self.assertIn(("grew", "AMech"), [(s, m) for s, m, _ in rows])
        audit["pinned_at_utc"] = "25 September 2026"
        rows = self.check_cards.check(self.template(), self.fetch, audit, self.now)
        statuses = [s for s, _, _ in rows]
        self.assertIn("AUDIT", statuses)
        self.assertIn(("STALE", "AMech"), [(s, m) for s, m, _ in rows])

    def audit_failures(self, audit):
        return sorted(s for s, _, _ in self.check_cards.check(self.template(), self.fetch, audit, self.now)
                      if s in self.check_cards.FAILURES)

    def test_a_missing_future_or_unreadable_pin_time_fails_on_its_own(self):
        # #242, #243: with every card equal to its site, the audit alone fails.
        audit = self.audit()
        del audit["pinned_at_utc"]
        self.assertEqual(self.audit_failures(audit), ["AUDIT"])
        audit["pinned_at_utc"] = "not a time"
        self.assertEqual(self.audit_failures(audit), ["AUDIT"])
        for ahead in (datetime.timedelta(minutes=1), datetime.timedelta(days=365)):  # #249
            audit["pinned_at_utc"] = (self.now + ahead).isoformat()
            self.assertEqual(self.audit_failures(audit), ["AUDIT"], ahead)
        # And a future pin must not hold off the grace limit for a grown card.
        self.site["AMech"] = 1001
        self.assertIn("STALE", self.audit_failures(audit))

    def test_a_malformed_audit_is_an_audit_row_not_a_traceback(self):
        # #250: the other rows must still print.
        pinned = self.pinned_at.isoformat()
        for audit in ([], [1], {}, {"pinned_at_utc": pinned},  # #257, #259
                      {"pinned_at_utc": pinned, "repositories": [{"figure_at_pin": 1}]},
                      {"pinned_at_utc": pinned, "repositories": "x"},
                      {"pinned_at_utc": pinned, "repositories": 5}):
            rows = self.check_cards.check(self.template(), self.fetch, audit, self.now)
            self.assertIn("AUDIT", [s for s, _, _ in rows], audit)
            self.assertEqual(sorted(m for s, m, _ in rows if s == "ok"), list(self.NAMES), audit)
        rows = self.check_cards.check(self.template(), self.fetch, None, self.now,
                                      audit_error="site_audit.json is missing")
        self.assertEqual(sorted(s for s, _, _ in rows if s in self.check_cards.FAILURES), ["AUDIT"])

    def test_a_pin_time_without_an_offset_is_read_as_utc_not_local_time(self):
        # #243: in a UTC runner, local time and UTC agree, so pin a zone that differs.
        import time
        saved = os.environ.get("TZ")
        os.environ["TZ"] = "America/Los_Angeles"
        time.tzset()
        try:
            moment = self.check_cards.pin_time({"pinned_at_utc": "2026-09-25T02:06:03"})
        finally:
            if saved is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = saved
            time.tzset()
        self.assertEqual(moment, datetime.datetime(2026, 9, 25, 2, 6, 3, tzinfo=datetime.timezone.utc))
        self.assertEqual(moment.utcoffset(), datetime.timedelta(0))

    def test_a_site_behind_its_card_fails(self):
        self.site["AMech"] = 999
        self.assertEqual(self.failed(), ["SHRANK"])

    def test_a_missing_page_fails_but_an_outage_or_throttle_only_warns(self):
        # #176: a 404 is the cited page gone, which is how #175 began. #219: a
        # 429 is the host asking us to come back later.
        import urllib.error
        self.site["AMech"] = urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        self.site["BMech"] = urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None)
        statuses = self.statuses()
        self.assertEqual((statuses["AMech"], statuses["BMech"]), ("GONE", "unread"))
        self.assertEqual(self.failed(), ["GONE"])
        for code in (408, 425, 500, 503):
            self.site["BMech"] = urllib.error.HTTPError("u", code, "x", {}, None)
            self.assertEqual(self.statuses()["BMech"], "unread", code)
        for code in (400, 403, 410, 499):  # #234, #243: any other 4xx
            self.site["AMech"] = urllib.error.HTTPError("u", code, "x", {}, None)
            self.assertEqual(self.statuses()["AMech"], "GONE", code)

    def test_github_quota_403_is_unread_and_permission_403_is_gone(self):
        import io
        import urllib.error
        api = "https://api.github.com/repos/CultureBotAI/CofactorMech/git/trees/main"
        for reason, headers, message, expected in [
            ("rate limit exceeded", {}, "", "unread"),
            ("Forbidden", {"x-ratelimit-remaining": "0"}, "", "unread"),
            ("Forbidden", {"retry-after": "60"}, "", "unread"),
            ("Forbidden", {}, "You have exceeded a secondary rate limit.", "unread"),
            ("Forbidden", {"x-ratelimit-remaining": "59"}, "Resource not accessible", "GONE"),
        ]:
            with self.subTest(reason=reason, headers=headers, message=message):
                body = io.BytesIO(json.dumps({"message": message}).encode())
                self.site["AMech"] = urllib.error.HTTPError(api, 403, reason, headers, body)
                self.assertEqual(self.statuses()["AMech"], expected)

    def test_a_body_cut_short_is_unread_not_a_traceback(self):
        # #220
        import http.client
        self.site["AMech"] = http.client.IncompleteRead(b"<div>", 500)
        self.assertEqual(self.statuses()["AMech"], "unread")
        self.assertEqual(self.failed(), [])

    def test_a_page_with_no_figure_fails(self):
        self.site["AMech"] = "<div><b>1,000</b><span>entries</span></div>"
        self.assertEqual(self.failed(), ["CHANGED"])

    def test_a_json_source_that_is_not_json_fails(self):
        # #222: an HTML shell served with 200 where the data file used to be.
        self.check_cards.SOURCES["AMech"] = ("json", "AMech/data/ingredients.json", "ingredients")
        self.site["AMech"] = "<html><meta http-equiv='refresh' content='0; url=app/'></html>"
        self.assertEqual(self.statuses()["AMech"], "CHANGED")

    def test_more_than_half_unread_fails_and_half_does_not(self):
        # #115: a run that read nothing used to exit 0. #222: ten sources, so
        # "more than half" can be told from "at least half".
        import urllib.error
        names = [f"M{i}Mech" for i in range(10)]
        self.check_cards.SOURCES.clear()
        self.check_cards.SOURCES.update({m: ("html", f"{m}/pages/index.html", "m records") for m in names})
        self.cards = {m: 1000 for m in names}
        self.site = {m: 1000 for m in names}
        self.at_pin = {m: 1000 for m in names}
        for m in names[:5]:
            self.site[m] = urllib.error.URLError("no route")
        self.assertEqual(self.failed(), [])
        self.site[names[5]] = TimeoutError("timed out")
        self.assertEqual(self.failed(), ["UNCHECKED"])

    def test_a_card_and_its_source_must_both_exist(self):
        del self.cards["CMech"]
        self.cards["DMech"] = 5
        self.assertEqual(self.failed(), ["UNCARDED", "UNCARDED"])

    def test_a_card_without_exactly_one_figure_is_reported_as_markup(self):
        # #218: not as a missing card, and a second figure is not silently dropped.
        template = self.template()
        unreadable = template.replace('<div class="num"><b>1,000</b></div></article><article data-mech="BMech">',
                                      '<div class="num"><b>1,000 </b></div></article><article data-mech="BMech">', 1)
        rows = self.rows(unreadable)
        self.assertIn(("MARKUP", "AMech"), [(s, m) for s, m, _ in rows])
        self.assertNotIn("UNCARDED", [s for s, _, _ in rows])
        doubled = template.replace('<article data-mech="BMech">',
                                   '<article data-mech="BMech"><div class="num"><b>7</b></div>', 1)
        self.assertEqual(self.failed(doubled), ["MARKUP"])
        stray = template + '<div class="num"><b>7</b></div>'
        self.assertEqual(self.failed(stray), ["MARKUP"])
        # #261: an unreadable figure is MARKUP, not int("") ending the run, and
        # a malformed second tile, in a card or outside one, still counts.
        for bad in ("<b>,</b>", "<b>10,00</b>", "<b>1000,</b>", "<b>1,0000</b>"):  # #261, #264
            self.assertEqual(self.failed(template.replace("<b>1,000</b>", bad, 1)), ["MARKUP"], bad)
        from card_markup import card_figures as figures
        for good, value in (("<b>1000</b>", 1000), ("<b>625,960</b>", 625960), ("<b>7</b>", 7)):
            self.assertEqual(figures(template.replace("<b>1,000</b>", good, 1))["AMech"], value, good)
        spaced = template.replace('<article data-mech="BMech">',
                                  '<article data-mech="BMech"><div class="num"><b>7 </b></div>', 1)
        self.assertEqual(self.failed(spaced), ["MARKUP"])
        self.assertEqual(self.failed(template + '<div class="num"><b>7 </b></div>'), ["MARKUP"])
        # #262: a second card for one Mech would have been checked instead of the first.
        twice = '<article data-mech="AMech"><div class="num"><b>3,026</b></div></article>' + template
        self.assertEqual(self.failed(twice), ["MARKUP"])

    def test_the_culturemech_figure_is_read_only_from_its_generated_block(self):
        # #176: the regex takes the first match, and the README's prose could
        # state an older "N merged records" above the generated block.
        kind, path, selector = self.real_sources["CultureMech"]
        begin, end = self.check_cards.REGIONS["CultureMech"]
        line = ("The tracked corpus currently contains **15,878 normalized records** and "
                "**6,288 merged records**.")
        readme = "Release 2 added 1,024 merged records.\n" + begin + "\n" + line + "\n" + end + "\n"
        read = self.check_cards.read_source
        self.assertEqual(read("CultureMech", kind, path, selector, lambda url: readme)[:2], ("value", 6288))
        for broken in ("The corpus has 6,288 merged records.", begin + "\n" + line + "\n",
                       begin + "\nno figure here\n" + end):
            status, detail = read("CultureMech", kind, path, selector, lambda url: broken)
            self.assertEqual(status, "CHANGED")
            # #247: it used to say the missing block was "found".
            self.assertIn("missing or states no figure", detail)

    def test_main_exits_by_the_same_rule(self):
        from unittest import mock
        import urllib.error
        with tempfile.TemporaryDirectory() as tmp:
            template, audit = Path(tmp) / "mechs_template.md", Path(tmp) / "site_audit.json"
            template.write_text(self.template())
            self.pinned_at = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=1)
            audit.write_text(json.dumps(self.audit()))
            with mock.patch.object(self.check_cards, "TEMPLATE", template), \
                 mock.patch.object(self.check_cards, "AUDIT", audit), \
                 mock.patch.object(self.check_cards, "fetch", self.fetch), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.site["AMech"] = 1050
                self.site["BMech"] = urllib.error.URLError("no route")
                self.assertEqual(self.check_cards.main(), 0)
                self.site["AMech"] = 900
                self.assertEqual(self.check_cards.main(), 1)
                # #234: every failing verdict fails the run, not just SHRANK.
                self.site["AMech"] = 1600                                   # STALE
                self.assertEqual(self.check_cards.main(), 1)
                self.site["AMech"] = 1000
                self.at_pin["AMech"] = 1001                                 # WRONG
                audit.write_text(json.dumps(self.audit()))
                self.assertEqual(self.check_cards.main(), 1)
                self.at_pin["AMech"] = 1000
                audit.write_text(json.dumps(self.audit()))
                self.site["AMech"] = self.site["CMech"] = TimeoutError("t")  # UNCHECKED
                self.assertEqual(self.check_cards.main(), 1)
                self.site = {m: 1000 for m in self.NAMES}
                # #249: the remedy WRONG prints is a correction, not a refresh.
                self.at_pin["AMech"] = 1001
                audit.write_text(json.dumps(self.audit()))
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(self.check_cards.main(), 1)
                remedy = out.getvalue().split("WRONG:", 1)[1].split(" GONE or CHANGED:", 1)[0]
                for named in ("every other occurrence", "grepping the tree", "fleet_fragment.html",
                              "extra:", "card_records", "no re-pin"):  # #248, #258, #259
                    self.assertIn(named, remedy)
                self.assertNotIn("update-xmech-page)", remedy)
                self.at_pin["AMech"] = 1000
                # AUDIT alone fails the run, and an unreadable file is AUDIT, not a traceback (#250).
                audit.write_text("{not json")
                self.assertEqual(self.check_cards.main(), 1)
                for body in ("null", "{}", "[1]"):  # #257: none may pass as "no audit"
                    audit.write_text(body)
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out):
                        self.assertEqual(self.check_cards.main(), 1, body)
                    self.assertIn("AUDIT", out.getvalue(), body)
                audit.unlink()
                self.assertEqual(self.check_cards.main(), 1)


class SiteAuditBuilderTests(unittest.TestCase):
    """The committed audit builder derives every mechanical field (#238)."""

    PAGE = b'<div><b>3,206</b><span>habitat records</span></div>\n'

    def setUp(self):
        import build_site_audit
        self.b = build_site_audit
        self.stats = {"repo": "HabitatMech", "source_revision": "a" * 40, "merged_prs": 7}
        self.pin = {"sha": "a" * 40, "commit_date": "2026-09-25T01:40:32Z"}
        self.source = ("html", "HabitatMech/pages/index.html", "habitat records")

    def entry(self, live=PAGE, pinned=PAGE, card=3206, mech="HabitatMech", source=None):
        return self.b.build_entry(mech, source or self.source, self.pin, self.stats, card, "Audited.",
                                  lambda url: live, lambda path: pinned if path == "pages/index.html" else None)

    def test_committed_copies_are_looked_for_where_pages_sites_publish(self):
        candidates = self.b.committed_candidates
        self.assertEqual(candidates("HabitatMech/pages/index.html"), ["pages/index.html", "docs/pages/index.html"])
        self.assertEqual(candidates("CommunityMech/"), ["index.html", "docs/index.html"])
        self.assertEqual(candidates("MediaIngredientMech/data/ingredients.json"),
                         ["data/ingredients.json", "docs/data/ingredients.json"])
        self.assertEqual(candidates("https://raw.githubusercontent.com/CultureBotAI/CultureMech/main/README.md"),
                         ["README.md"])

    def test_an_unchanged_source_records_its_figure_at_the_pin(self):
        entry = self.entry()
        self.assertEqual(entry["figure_at_pin"], 3206)
        self.assertEqual(entry["site_html_sha256"], entry["site_html_sha256_at_pin"])
        self.assertTrue(entry["notes"].endswith("The live index.html is byte-identical to pages/index.html at the pin."))
        self.assertNotIn("site_figure_at_check", entry)

    def test_a_site_that_grew_keeps_the_pinned_card_and_says_so(self):
        import hashlib
        live = self.PAGE.replace(b"3,206", b"3,300")
        entry = self.entry(live=live)
        self.assertEqual((entry["figure_at_pin"], entry["site_figure_at_check"]), (3206, 3300))
        # #275: each hash is of its own copy, and the other fields come from the pin.
        self.assertEqual(entry["site_html_sha256"], hashlib.sha256(live).hexdigest())
        self.assertEqual(entry["site_html_sha256_at_pin"], hashlib.sha256(self.PAGE).hexdigest())
        self.assertEqual(entry["readme_url"], f"https://github.com/CultureBotAI/HabitatMech/blob/{'a' * 40}/README.md")
        self.assertEqual(entry["merged_prs"], 7)
        self.assertIn("had moved past the pin", entry["notes"])
        self.assertIn("showed 3,300", entry["notes"])

    def test_a_card_that_differs_from_its_pin_or_exceeds_its_site_is_refused(self):
        # #231: the old builder read the card from the template and passed a typo.
        with self.assertRaisesRegex(SystemExit, "stated 3,206 at the pin"):
            self.entry(card=3026, live=self.PAGE.replace(b"3,206", b"3,300"))
        with self.assertRaisesRegex(SystemExit, "not growth"):
            self.entry(live=self.PAGE.replace(b"3,206", b"3,100"))
        with self.assertRaisesRegex(SystemExit, "no figure"):
            self.entry(live=b"<div>nothing</div>")

    def test_a_source_with_no_committed_copy_must_be_declared(self):
        with self.assertRaisesRegex(SystemExit, "NO_PIN_COPY"):
            self.entry(pinned=None)
        from unittest import mock
        with mock.patch.object(self.b.check_cards, "NO_PIN_COPY", ("HabitatMech",)):
            entry = self.entry(pinned=None)
        self.assertNotIn("figure_at_pin", entry)
        self.assertIn("built in CI", entry["notes"])

    def test_a_count_from_another_revision_is_refused(self):
        self.stats["source_revision"] = "b" * 40
        with self.assertRaisesRegex(SystemExit, "not counted at the pin"):
            self.entry()

    def test_a_data_source_hashes_both_the_page_and_the_data(self):
        body = b'{"ingredients": [1, 2, 3]}'
        source = ("json", "MediaIngredientMech/data/ingredients.json", "ingredients")
        entry = self.b.build_entry("MediaIngredientMech", source, self.pin, self.stats, 3, "Audited.",
                                   lambda url: body if url.endswith(".json") else b"<html></html>",
                                   lambda path: body if path == "docs/data/ingredients.json" else None)
        self.assertEqual(entry["site"], "https://culturebotai.github.io/MediaIngredientMech/")
        import hashlib  # #275: the page is hashed as the page, the data as the data
        self.assertEqual(entry["site_html_sha256"], hashlib.sha256(b"<html></html>").hexdigest())
        self.assertEqual(entry["data_sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(entry["data_url"], "https://culturebotai.github.io/MediaIngredientMech/data/ingredients.json")
        self.assertEqual(entry["data_sha256"], entry["data_sha256_at_pin"])
        self.assertEqual(entry["figure_at_pin"], 3)

    def test_a_repository_json_source_hashes_data_without_inventing_a_browser(self):
        import hashlib
        body = b'[{"pfam_id": "PF00001"}, {"pfam_id": "PF00002"}]'
        path = "data/worklists/interpro-pfam-duf-2026-10-01.json"
        url = "https://raw.githubusercontent.com/CultureBotAI/DUFMech/main/" + path
        calls = []
        def fetch(source):
            calls.append(source)
            self.assertEqual(source, url)
            return body
        stats = dict(self.stats, repo="DUFMech")
        entry = self.b.build_entry("DUFMech", ("json", url, "families"), self.pin, stats, 2, "Seed families.",
                                   fetch, lambda source: body if source == path else None)
        self.assertEqual(calls, [url])
        self.assertEqual(entry["data_url"], url)
        self.assertEqual(entry["data_sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(entry["data_sha256"], entry["data_sha256_at_pin"])
        self.assertEqual(entry["figure_at_pin"], 2)
        self.assertEqual(entry["site"], "https://github.com/CultureBotAI/DUFMech/blob/main/" + path)
        self.assertNotIn("site_html_sha256", entry)

    def whole_build(self, notes=None, pinned_at="2026-09-25T02:06:03+00:00", now=None):
        """build() over two fake Mechs, one of them with no committed copy."""
        from unittest import mock
        sources = {"HabitatMech": ("html", "HabitatMech/pages/index.html", "habitat records"),
                   "ProteinTraitsMech": ("json", "proteintraitsmech/data/facets.json", "total")}
        pins = {"pinned_at_utc": pinned_at, "claw": "c" * 40, "mechs": {
            "HabitatMech": {"repo": "HabitatMech", "sha": "a" * 40, "commit_date": "2026-09-25T03:40:32+02:00"},
            "ProteinTraitsMech": {"repo": "proteintraitsmech", "sha": "b" * 40, "commit_date": "2026-09-25T01:36:06Z"}}}
        stats = {"mechs": [
            {"mech": "HabitatMech", "repo": "HabitatMech", "source_revision": "a" * 40, "merged_prs": 7},
            {"mech": "ProteinTraitsMech", "repo": "proteintraitsmech", "source_revision": "b" * 40, "merged_prs": 9}]}
        template = ('<article data-mech="HabitatMech"><div class="num"><b>3,206</b></div></article>'
                    '<article data-mech="ProteinTraitsMech"><div class="num"><b>5</b></div></article>')
        notes = notes or {"scope": "Scope.", "notes": {"HabitatMech": "H.", "ProteinTraitsMech": "P.",
                                                         "culturebotai-claw": "C."}}
        def fetch(url):
            return b'{"total": 5}' if url.endswith(".json") else self.PAGE
        def shower(mech, sha):
            return lambda path: self.PAGE if (mech, path) == ("HabitatMech", "pages/index.html") else None
        now = now or datetime.datetime(2026, 9, 25, 19, 0, tzinfo=datetime.timezone.utc)
        with mock.patch.dict(self.b.check_cards.SOURCES, sources, clear=True):
            return self.b.build(pins, notes, template, stats, fetch, shower, "2026-09-22T07:18:11Z", now,
                                "notes.json")

    def test_the_whole_audit_is_derived_in_order(self):
        # #266: build() itself, not just build_entry().
        audit = self.whole_build()
        self.assertEqual(list(audit), ["checked_at_utc", "membership_checked_at_utc", "local_date",
                                       "pinned_at_utc", "scope", "repositories"])
        self.assertEqual(audit["membership_checked_at_utc"], audit["checked_at_utc"])
        self.assertEqual(audit["checked_at_utc"], "2026-09-25T19:00:00+00:00")
        self.assertEqual((audit["pinned_at_utc"], audit["scope"]), ("2026-09-25T02:06:03+00:00", "Scope."))
        repos = audit["repositories"]
        self.assertEqual([r["repo"] for r in repos], ["culturebotai-claw", "HabitatMech", "proteintraitsmech"])
        claw, habitat, proteins = repos
        self.assertEqual(claw, {"repo": "culturebotai-claw", "sha": "c" * 40, "commit_date": "2026-09-22T07:18:11Z",
                                "readme_url": f"https://github.com/CultureBotAI/culturebotai-claw/blob/{'c' * 40}/README.md",
                                "notes": "C."})
        self.assertEqual(habitat["commit_date"], "2026-09-25T01:40:32Z")  # +02:00 read as UTC
        self.assertEqual(habitat["figure_at_pin"], 3206)
        self.assertNotIn("figure_at_pin", proteins)
        self.assertIn("built in CI", proteins["notes"])

    def test_local_date_is_the_machine_date_of_the_check(self):
        # #275, #178: 03:00 UTC on the 26th is still the 25th in Los Angeles.
        import time
        saved = os.environ.get("TZ")
        os.environ["TZ"] = "America/Los_Angeles"
        time.tzset()
        try:
            audit = self.whole_build(now=datetime.datetime(2026, 9, 26, 3, 0, 5, 123456,
                                                           tzinfo=datetime.timezone.utc))
        finally:
            if saved is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = saved
            time.tzset()
        self.assertEqual(audit["local_date"], "2026-09-25")
        self.assertEqual(audit["checked_at_utc"], "2026-09-26T03:00:05+00:00")

    def test_a_commit_date_without_an_offset_is_refused(self):
        # #274: read as local time it would shift by the machine's zone.
        self.assertEqual(self.b.utc("2026-09-25T03:40:32+02:00"), "2026-09-25T01:40:32Z")
        with self.assertRaisesRegex(SystemExit, "no offset"):
            self.b.utc("2026-09-25T03:40:32")

    def test_missing_notes_or_a_bad_pin_time_are_refused(self):
        # #267: name only what is missing, and the file that was read.
        notes = {"scope": "S.", "notes": {"ProteinTraitsMech": "P.", "culturebotai-claw": "C."}}
        with self.assertRaises(SystemExit) as caught:
            self.whole_build(notes=notes)
        self.assertEqual(str(caught.exception), "notes.json has no notes for: HabitatMech")
        notes = {"scope": "S.", "notes": {"HabitatMech": "H.", "ProteinTraitsMech": "P."}}
        with self.assertRaisesRegex(SystemExit, "no notes for: culturebotai-claw$"):
            self.whole_build(notes=notes)
        # #269: a pin time the nightly would report as AUDIT is refused here.
        with self.assertRaisesRegex(SystemExit, "revisions.json"):
            self.whole_build(pinned_at="25 September 2026")
        with self.assertRaisesRegex(SystemExit, "in the future"):
            self.whole_build(pinned_at="2026-09-26T02:06:03+00:00")

    def test_the_committed_audit_notes_come_from_the_notes_file(self):
        # The builder appends one sentence per source; everything before it is
        # the audited text in _fleet/audit_notes.json, which must stay in step.
        notes = json.loads((ROOT / "_fleet/audit_notes.json").read_text())
        audit = json.loads((ROOT / "_fleet/data/site_audit.json").read_text())
        self.assertEqual(audit["scope"], notes["scope"])
        by_repo = {r["repo"].lower(): r for r in audit["repositories"]}
        self.assertEqual(set(by_repo), {k.lower() for k in notes["notes"]})
        for name, text in notes["notes"].items():
            with self.subTest(name=name):
                self.assertTrue(by_repo[name.lower()]["notes"].startswith(text))


class UpdateCheckTests(unittest.TestCase):
    """check_updates.py sorts changes since the pins by what they would move."""

    def setUp(self):
        import check_updates
        self.c = check_updates

    def test_changed_files_are_sorted_into_records_claims_and_other(self):
        files = [{"filename": "data/traits/a/new.yaml", "status": "added"},
                 {"filename": "data/traits/b/old.yaml", "status": "removed"},
                 {"filename": "data/traits/c.yaml", "status": "modified"},
                 {"filename": "README.md", "status": "modified"},
                 {"filename": "src/traitmech/schema/traitmech.yaml", "status": "modified"},
                 {"filename": "scripts/cited.py", "status": "modified"},
                 {"filename": "reports/review/x.md", "status": "added"}]
        out = self.c.classify("TraitMech", files, {"scripts/cited.py"})
        self.assertEqual((out["added"], out["removed"], len(out["records"])), (2 - 1, 1, 3))
        self.assertEqual(sorted(out["claims"]), ["README.md", "scripts/cited.py", "src/traitmech/schema/traitmech.yaml"])
        self.assertEqual(out["other"], ["reports/review/x.md"])

    def test_a_repository_that_moved_only_in_unused_files_needs_nothing(self):
        compare = {"ahead_by": 98, "commits": [{"sha": "b" * 40}],
                   "files": [{"filename": "reports/review/x.md", "status": "added"}]}
        row = self.c.drift({"repo": "HabitatMech", "sha": "a" * 40}, "HabitatMech", set(), api=lambda path: compare)
        self.assertEqual(self.c.verdict(row), "moved, nothing the page uses")
        self.assertEqual((row["pin"], row["main"]), ("a" * 7, "b" * 7))

    def test_a_capped_file_list_is_reported_as_a_floor(self):
        files = [{"filename": f"data/traits/x{i}.yaml", "status": "added"} for i in range(self.c.FILE_CAP)]
        row = self.c.drift({"repo": "TraitMech", "sha": "a" * 40}, "TraitMech", set(),
                           api=lambda path: {"ahead_by": 400, "commits": [{"sha": "b" * 40}], "files": files})
        self.assertTrue(row["truncated"])
        self.assertIn("floors", self.c.verdict(row))
        at_pin = self.c.drift({"repo": "TaxonMech", "sha": "a" * 40}, "TaxonMech", set(),
                              api=lambda path: {"ahead_by": 0, "files": []})
        self.assertEqual(self.c.verdict(at_pin), "at pin")

    def test_every_file_the_site_links_is_watched(self):
        # #287: XREFS evidence, and the files the content pages cite at a pin.
        cited = self.c.cited_paths(*self.c.site_sources())
        self.assertIn("src/taxonmech/schema/taxonmech.yaml", cited["taxonmech"])
        self.assertIn("MAPPING_SEMANTICS.md", cited["mediaingredientmech"])
        for url in self.c.evidence_urls((ROOT / "_fleet/fleet_fragment.html").read_text()):
            repo, path = re.match(r"https://github.com/CultureBotAI/([^/]+)/blob/[^/]+/([^#?]+)", url).groups()
            self.assertIn(path, cited[repo.lower()], url)
        out = self.c.classify("MediaIngredientMech", [{"filename": "MAPPING_SEMANTICS.md", "status": "modified"}],
                              cited["mediaingredientmech"])
        self.assertEqual(out["claims"], ["MAPPING_SEMANTICS.md"])

    def test_record_globs_read_as_the_census_reads_them(self):
        # #292: * stays in one segment, **/ spans directories, EXCLUDE_DIRS applies.
        self.assertTrue(self.c.is_record("CommunityMech", "kb/communities/x.yaml"))
        self.assertFalse(self.c.is_record("CommunityMech", "kb/communities/sub/x.yaml"))
        self.assertTrue(self.c.is_record("TraitMech", "data/traits/x.yaml"))
        self.assertTrue(self.c.is_record("TraitMech", "data/traits/a/b/x.yaml"))
        self.assertFalse(self.c.is_record("TraitMech", "data/traitsX/x.yaml"))
        self.assertFalse(self.c.is_record("MediaIngredientMech", "data/ingredients/mapped/backups/x.yaml"))
        self.assertFalse(self.c.is_record(None, "data/traits/x.yaml"))

    def test_main_is_the_last_commit_and_a_failed_call_is_unchecked(self):
        # #293, #289
        row = self.c.drift({"repo": "TraitMech", "sha": "a" * 40}, "TraitMech", set(),
                           api=lambda path: {"ahead_by": 2, "commits": [{"sha": "b" * 40}, {"sha": "c" * 40}],
                                             "files": []})
        self.assertEqual(row["main"], "c" * 7)
        def fail(path):
            raise self.c.Unchecked("Not Found (HTTP 404)")
        row = self.c.drift({"repo": "TraitMech", "sha": "0" * 40}, "TraitMech", set(), api=fail)
        self.assertTrue(self.c.verdict(row).startswith("UNCHECKED"))

    def test_links_that_were_not_checked_are_not_counted_as_resolving(self):
        # #290, #293
        import urllib.error
        codes = {"https://x/404": 404, "https://x/429": 429, "https://x/408": 408}
        def opener(request, timeout):
            url = request.full_url
            if url in codes:
                raise urllib.error.HTTPError(url, codes[url], "x", {}, None)
            if url == "https://x/down":
                raise urllib.error.URLError("no route")
            return io.BytesIO()
        dead, unchecked = self.c.dead_links(sorted(codes) + ["https://x/down", "https://x/ok"], opener)
        self.assertEqual(dead, ["https://x/404 (404)"])
        self.assertEqual(len(unchecked), 3)

    def test_api_link_check_can_read_a_body_only_quota_response(self):
        import urllib.error
        api = "https://api.github.com/repos/CultureBotAI/CofactorMech"
        site = "https://culturebotai.github.io/CofactorMech/"
        calls = []
        success = io.BytesIO()
        def opener(request, timeout):
            calls.append((request.full_url, request.get_method()))
            if request.full_url == site:
                return success
            message = b'{"message":"You have exceeded a secondary rate limit."}'
            body = io.BytesIO(message if request.get_method() == "GET" else b"")
            raise urllib.error.HTTPError(api, 403, "Forbidden", {}, body)
        self.assertEqual(self.c.dead_links([api, site], opener), ([], [f"{api} (403)"]))
        self.assertEqual(calls, [(api, "GET"), (site, "HEAD")])
        self.assertTrue(success.closed)

    def test_pages_check_compares_the_deployed_commit_with_main(self):
        head = "a" * 40
        def api_for(build):
            def api(path):
                if path.endswith("/commits/main"): return {"sha": head}
                if build is None: raise self.c.Unchecked(["HTTP 404"])
                return build
            return api
        cases = {
            "current": {"status": "built", "commit": head, "updated_at": "t"},
            "behind": {"status": "built", "commit": "b" * 40, "updated_at": "t"},
            "building": {"status": "building", "commit": head},
            "errored": {"status": "errored", "commit": head, "error": {"message": "Page build failed."}},
        }
        for state, build in cases.items():
            self.assertEqual(self.c.pages_check(api_for(build))[0], state, state)
        self.assertIn("main is aaaaaaa", self.c.pages_check(api_for(cases["behind"]))[1])
        self.assertIn("Page build failed.", self.c.pages_check(api_for(cases["errored"]))[1])
        # #449: the build request, unlike commits/main, needs gh's repo scope.
        self.assertEqual(self.c.pages_check(api_for(None)), (
            "NOT CHECKED", "NOT CHECKED: GitHub Pages (repos/CultureBotAI/CultureBotAI.github.io/pages/builds/latest "
                           "failed: HTTP 404; it needs gh's repo scope)"))
        def no_main(path): raise self.c.Unchecked(["HTTP 502"])
        self.assertEqual(self.c.pages_check(no_main), ("NOT CHECKED", "NOT CHECKED: GitHub Pages (HTTP 502)"))
        def no_gh(path): raise FileNotFoundError(2, "No such file or directory", "gh")
        self.assertEqual(self.c.pages_check(no_gh)[0], "NOT CHECKED")  # #343

    def test_the_summary_leads_with_the_pages_state(self):
        quiet = [{"repo": "HabitatMech", "records": [], "claims": [], "unchecked": None}]
        ok = [("ok", "HabitatMech", "x")]
        line = self.c.summary(quiet, ok, "matches", [], [], ("behind", "behind: Pages serves bbbbbbb; main is aaaaaaa"))
        self.assertTrue(line.startswith("**GitHub Pages:** behind"), line)
        line = self.c.summary(quiet, ok, "matches", [], [], ("NOT CHECKED", "NOT CHECKED: GitHub Pages (x)"))
        self.assertIn("Not checked:** GitHub Pages deployment", line)
        self.assertFalse(line.startswith("**GitHub Pages"))
        line = self.c.summary(quiet, ok, "matches", [], [], ("errored", "errored: failed: Page build failed."))
        self.assertIn("Page build failed. **Refresh", line)  # one full stop (#344)

    def test_the_summary_names_every_section(self):
        # #288: a stale manifest or grown card is a change even when no repository moved.
        quiet = [{"repo": "HabitatMech", "records": [], "claims": [], "unchecked": None}]
        line = self.c.summary(quiet, [("grew", "TraitMech", "x"), ("ok", "HabitatMech", "x")],
                              "Fleet snapshot is stale; refresh", [], ["https://x (timed out)"])
        self.assertIn("TraitMech (grew)", line)
        self.assertIn("CLAW manifest", line)
        self.assertIn("Not checked", line)
        self.assertIn("nothing found", self.c.summary(quiet, [("ok", "HabitatMech", "x")], "matches", [], []))

    def test_the_watched_set_covers_claw_pages_urls_and_audited_data(self):
        # #288, #298, #301
        audit = json.loads((ROOT / "_fleet/data/site_audit.json").read_text())
        cited = self.c.watched(audit, self.c.site_sources())
        self.assertTrue(set(self.c.CLAW_CLAIMS) <= cited["culturebotai-claw"])
        self.assertIn("docs/data/ingredients.json", cited["mediaingredientmech"])
        self.assertEqual(self.c.cited_paths("<https://github.com/CultureBotAI/X/blob/main/a%20b.md>|")["x"], {"a b.md"})

    def test_the_summary_sorts_every_status_it_is_given(self):
        # #296, #297, #301: changes, and everything that was not checked.
        rows = [{"repo": "A", "records": [], "claims": [], "unchecked": "HTTP 404"},
                {"repo": "CultureMech", "records": [], "claims": [], "unchecked": None, "truncated": True},
                {"repo": "B", "records": [], "claims": [], "unchecked": None, "status": "diverged"}]
        cards = [("grew", "T", "x"), ("unread", "H", "timed out"), ("CHANGED", "M", "x"),
                 ("UNCHECKED", "-", "6 of 10")]
        line = self.c.summary(rows, cards, "NOT CHECKED: failed", [], [])
        change, missed = line.split("**Not checked:**")
        self.assertIn("T (grew)", change)
        self.assertNotIn("H", change)
        self.assertNotIn("(UNCHECKED)", change)
        for name in ("A", "CultureMech (past the 300-file cap)", "B (main diverged)", "card H (unread)",
                     "card M (CHANGED)", "cards (6 of 10)", "CLAW manifest"):
            self.assertIn(name, missed)

    def test_a_main_behind_or_diverged_from_its_pin_is_not_at_pin(self):
        # #300
        row = self.c.drift({"repo": "TraitMech", "sha": "a" * 40}, "TraitMech", set(),
                           api=lambda path: {"ahead_by": 0, "behind_by": 3, "status": "behind", "files": []})
        self.assertIn("behind", self.c.verdict(row))

    def test_a_failed_manifest_check_or_clone_is_not_checked(self):
        # #295, #301
        from unittest import mock
        def runner(clone_rc, check_rc, check_out):
            def run(cmd, **kw):
                if cmd[0] == "git":
                    return mock.Mock(returncode=clone_rc, stdout="", stderr="fatal: no route")
                return mock.Mock(returncode=check_rc, stdout=check_out, stderr="")
            return run
        for clone_rc, check_rc, out, expect in ((128, 0, "", "NOT CHECKED: could not clone"),
                                                (0, 1, "CalledProcessError: exit 128", "NOT CHECKED: refresh_manifest"),
                                                (0, 1, "Fleet snapshot is stale; refresh", "Fleet snapshot is stale")):
            with mock.patch.object(self.c.subprocess, "run", runner(clone_rc, check_rc, out)):
                self.assertTrue(self.c.manifest_check().startswith(expect), expect)

    def test_the_claw_clone_goes_to_a_temporary_directory(self):
        # #293: read-only means the clone never lands in the repository, and a
        # missing requirement is reported, not raised.
        from unittest import mock
        calls = []
        def run(cmd, **kw):
            calls.append(cmd)
            if cmd[0] == "git":
                return mock.Mock(returncode=0, stdout="", stderr="")
            return mock.Mock(returncode=1, stdout="", stderr="ModuleNotFoundError: No module named 'yaml'")
        with mock.patch.object(self.c.subprocess, "run", run):
            out = self.c.manifest_check()
        target = Path(calls[0][-1])
        self.assertFalse(str(target).startswith(str(ROOT)))
        self.assertTrue(out.startswith("NOT CHECKED"))

    def test_the_check_writes_nothing(self):
        # Read-only by design: no open() for writing and no pipeline stage import.
        source = (ROOT / "scripts/fleet/check_updates.py").read_text()
        self.assertNotRegex(source, r"open\([^)]*[\"'][wa]")
        self.assertNotRegex(source, r"write_text|write_bytes|json\.dump\(")
        for stage in ("prefix_census", "build_subsets", "build_data", "mech_stats", "assemble_page"):
            self.assertNotIn(f"import {stage}", source)


class RefreshProvenanceTests(unittest.TestCase):
    """The derived numbers must all come from one set of checkouts (#85).

    The census, the card stats and the site audit are written by different
    scripts on what should be the same run. Before any of them recorded a
    revision, a partial refresh left the census at 364 CommunityMech records
    and the stats at 396, and nothing noticed. Each now names the commit it
    read, so a partial rerun shows up here as a disagreement.
    """

    def setUp(self):
        self.census = json.loads((ROOT / "_fleet/data/prefix_census.json").read_text())
        stats = json.loads((ROOT / "_fleet/data/mech_stats.json").read_text())
        self.stats = {m["mech"]: m for m in stats["mechs"]}
        audit = json.loads((ROOT / "_fleet/data/site_audit.json").read_text())
        self.audit = {r["repo"]: r for r in audit["repositories"]}

    def test_every_count_names_a_clean_revision(self):
        for mech, entry in self.stats.items():
            with self.subTest(mech=mech):
                revision = entry.get("source_revision")
                self.assertRegex(revision or "", r"^[0-9a-f]{40}$",
                                 "missing, or read from a checkout with uncommitted changes")

    def test_census_and_stats_read_the_same_revisions(self):
        revisions = self.census.get("_revisions", {})
        for mech in roots.ORDER:
            with self.subTest(mech=mech):
                self.assertEqual(revisions.get(mech), self.stats[mech]["source_revision"])

    def test_census_and_stats_count_the_same_records(self):
        # Same globs, same revision, so the same files. A difference means one
        # of the two was rerun without the other.
        for mech in roots.ORDER:
            with self.subTest(mech=mech):
                self.assertEqual(self.census[mech]["files"], self.stats[mech]["records"])

    def test_the_audit_pins_the_revisions_the_stats_counted(self):
        for mech, entry in self.stats.items():
            with self.subTest(mech=mech):
                self.assertIn(entry["repo"], self.audit, "Mech missing from site_audit.json")
                self.assertEqual(self.audit[entry["repo"]]["sha"], entry["source_revision"])

    def test_every_graph_panel_states_its_card_figure(self):
        # #248: the MECHS block repeats each card's figure as records:, and a
        # correction to one used to leave the other behind unnoticed.
        fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        metadata = fragment.split("var MECHS = {", 1)[1].split("\n  };", 1)[0]
        panels = {m: int(n) for m, n in re.findall(r"^\s+([A-Za-z]+Mech):\s*\{.*?\brecords:\s*(\d+)", metadata, re.M)}
        self.assertEqual(panels, card_figures((ROOT / "_fleet/mechs_template.md").read_text()))

    def test_every_card_equals_the_figure_its_source_stated_at_the_pin(self):
        # #231: the old scratchpad audit builder read card_records from the
        # template, so the audit could only repeat a mistyped card. figure_at_pin is read from the
        # source's committed copy at the pin with check_cards.figure(), and the
        # nightly's WRONG verdict depends on it being there.
        import check_cards
        audit = json.loads((ROOT / "_fleet/data/site_audit.json").read_text())
        pinned = check_cards.pin_time(audit)  # #232: must parse
        # #242: and must fall between the newest pinned commit and the check.
        # The Mech pins only: CLAW's manifest is refreshed on its own, so its
        # pin can be newer than the Mechs' (#303).
        checked = datetime.datetime.fromisoformat(audit["checked_at_utc"])
        newest = max(datetime.datetime.fromisoformat(r["commit_date"].replace("Z", "+00:00"))
                     for r in audit["repositories"] if r["repo"] != "culturebotai-claw")
        for row in audit["repositories"]:
            if row["repo"] == "culturebotai-claw":
                continue
            own_pin = check_cards.pin_time(row) if "pinned_at_utc" in row else pinned
            commit = datetime.datetime.fromisoformat(row["commit_date"].replace("Z", "+00:00"))
            self.assertLessEqual(commit, own_pin)
            self.assertLessEqual(own_pin, checked)
        self.assertLessEqual(pinned, checked)
        # CLAW's pin is refreshed on its own, but it still cannot postdate now (#306).
        claw = next(r for r in audit["repositories"] if r["repo"] == "culturebotai-claw")
        claw_date = datetime.datetime.fromisoformat(claw["commit_date"].replace("Z", "+00:00"))
        self.assertLessEqual(claw_date, datetime.datetime.now(datetime.timezone.utc))
        self.assertGreaterEqual(claw_date, newest - datetime.timedelta(days=365))
        entries = {r["repo"].lower(): r for r in audit["repositories"]}
        cards = card_figures((ROOT / "_fleet/mechs_template.md").read_text())
        for mech in check_cards.SOURCES:
            with self.subTest(mech=mech):
                entry = entries[mech.lower()]
                if mech in check_cards.NO_PIN_COPY:
                    # Built in CI, so there is no committed copy at the pin.
                    self.assertNotIn("figure_at_pin", entry)
                    continue
                self.assertIs(type(entry.get("figure_at_pin")), int)  # #260: not 3206.0
                self.assertEqual(entry["figure_at_pin"], cards[mech])

    def test_the_audit_records_this_refresh_and_nothing_else(self):
        # The audit's other fields had no gate at all (#128): its merged PRs,
        # the card figure it read, the CLAW pin, and which repositories it lists.
        cards = card_figures((ROOT / "_fleet/mechs_template.md").read_text())
        manifest = json.loads((ROOT / "_fleet/data/manifest.json").read_text())
        self.assertEqual(set(self.audit), {m["repo"] for m in self.stats.values()} | {"culturebotai-claw"})
        self.assertEqual(self.audit["culturebotai-claw"]["sha"], manifest["source"]["revision"])
        for mech, entry in self.stats.items():
            with self.subTest(mech=mech):
                row = self.audit[entry["repo"]]
                self.assertEqual(row["merged_prs"], entry["merged_prs"])
                self.assertEqual(row["card_records"], cards[mech])

    def test_the_subsets_read_the_same_revisions_as_the_census(self):
        # build_subsets.py is the other scanning pass; a rerun of it alone, or of
        # the census alone, would otherwise go unnoticed (#126).
        subsets = json.loads((ROOT / "_fleet/data/subsets_summary.json").read_text())
        self.assertEqual(subsets.get("_revisions"), self.census.get("_revisions"))

    def test_fleet_data_is_built_from_the_committed_inputs(self):
        # fleet_data.json is what the page embeds. A skipped build_data.py leaves
        # it describing older subsets and census files (#126).
        import build_data
        subsets = json.loads((ROOT / "_fleet/data/subsets_summary.json").read_text())
        with contextlib.redirect_stdout(open(os.devnull, "w")):
            cells = json.loads((ROOT / "_fleet/data/cells_summary.json").read_text())
            comparison = json.loads((ROOT / "_fleet/data/kg_microbe_census.json").read_text())
            expected = build_data.build(subsets, self.census, cells, comparison)
        committed = json.loads((ROOT / "_fleet/data/fleet_data.json").read_text())
        self.assertEqual(committed, json.loads(json.dumps(expected)))


class RevisionTests(unittest.TestCase):
    """roots.revision() must say whether the counted records are the commit's (#121)."""

    MECH = "TraitMech"   # any name in RECORD_GLOBS; its glob is data/traits/**/*.yaml

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.saved = roots.MECHS_ROOT
        self.addCleanup(setattr, roots, "MECHS_ROOT", self.saved)
        roots.MECHS_ROOT = str(self.tmp)
        self.repo = self.tmp / self.MECH
        (self.repo / "data/traits/a").mkdir(parents=True)
        (self.repo / "data/traits/b").mkdir()
        (self.repo / "src").mkdir()
        (self.repo / "data/traits/a/one.yaml").write_text("id: METPO:1\n")
        (self.repo / "data/traits/b/two.yaml").write_text("id: METPO:2\n")
        (self.repo / "src/schema.yaml").write_text("id: s\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "records")
        self.sha = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test",
                               "-c", "commit.gpgsign=false", "-C", str(self.repo), *args],
                              capture_output=True, text=True, check=True).stdout

    def test_a_clean_checkout_names_its_commit(self):
        self.assertEqual(roots.revision(self.MECH), self.sha)

    def test_a_modified_record_is_dirty(self):
        (self.repo / "data/traits/b/two.yaml").write_text("id: METPO:3\n")
        self.assertEqual(roots.revision(self.MECH), self.sha + "+dirty")

    def test_an_untracked_record_is_dirty_even_when_status_hides_it(self):
        self.git("config", "status.showUntrackedFiles", "no")
        (self.repo / "data/traits/three.yaml").write_text("id: METPO:4\n")
        self.assertEqual(roots.revision(self.MECH), self.sha + "+dirty")

    def test_an_ignored_record_is_dirty(self):
        # record_paths() counts it and git status never lists it: the #88 shape.
        (self.repo / ".gitignore").write_text("backups/\n")
        self.git("add", ".gitignore"); self.git("commit", "-q", "-m", "ignore")
        sha = self.git("rev-parse", "HEAD").strip()
        (self.repo / "data/traits/backups").mkdir()
        (self.repo / "data/traits/backups/copy.yaml").write_text("id: METPO:1\n")
        self.assertEqual(roots.revision(self.MECH), sha + "+dirty")

    def test_records_a_sparse_checkout_leaves_out_are_dirty(self):
        # Cone mode keeps files directly in ancestor directories, so the left-out
        # record sits in a sibling subdirectory.
        self.git("sparse-checkout", "set", "--cone", "data/traits/a", "src")
        self.assertFalse((self.repo / "data/traits/b/two.yaml").exists())
        self.assertEqual(roots.revision(self.MECH), self.sha + "+dirty")

    def test_an_unrelated_scratch_file_does_not_make_it_dirty(self):
        (self.repo / "notes.txt").write_text("scratch\n")
        self.assertEqual(roots.revision(self.MECH), self.sha)

    def test_a_directory_inside_another_repository_is_not_that_repository(self):
        # rev-parse walks up; the enclosing repository's HEAD is not this Mech's (#124).
        outer = self.tmp / "outer"
        inner = outer / self.MECH
        (inner / "data/traits").mkdir(parents=True)
        (inner / "data/traits/x.yaml").write_text("id: METPO:9\n")
        subprocess.run(["git", "-C", str(outer), "init", "-q"], check=True)
        roots.MECHS_ROOT = str(outer)
        self.assertIsNone(roots.revision(self.MECH))


class ProseFieldTests(unittest.TestCase):
    """build_subsets.structured_text drops the values of prose fields (#254)."""

    def test_prose_values_go_and_structured_ids_stay(self):
        import build_subsets
        text = (
            "id: X:1\n"
            "notes: \"belonged to ChEBI:15982, cleared\"\n"
            "ontology_id: CHEBI:30411\n"
            "description: >-\n  folded CHEBI:4\n  more CHEBI:5\n"
            "changes:\n- field: ontology_id\n  old: CHEBI:15982\n- field: x\n"
            "components:\n  - id: CHEBI:6\n    grounding_notes: |\n      CHEBI:7\n    label: water\n"
            "  - notes: CHEBI:9\n    id: CHEBI:8\n"
            "curation_history:\n  - changes: CHEBI:2\n    previous: CHEBI:3\n"
            "definition_source: DOI:10.1/x\n"
        )
        self.assertEqual(build_subsets.terms_in(build_subsets.structured_text(text)),
                         {"CHEBI:30411", "CHEBI:6", "CHEBI:8", "DOI:10.1/x"})
        # Every mention still counts for the cells, as the census counts it.
        self.assertIn("CHEBI:15982", build_subsets.terms_in(text))

    def test_an_evidence_list_keeps_its_references(self):
        # evidence is a list of structured references in most Mechs; only the
        # notes and snippets inside it are prose.
        import build_subsets
        text = ("evidence:\n- reference: InterPro:IPR045187\n  notes: see InterPro:IPR000001\n"
                "  snippet: quoting GO:0000002\n- reference: DOI:10.1/x\n")
        found, cited = build_subsets.mentions_and_citations(text)
        self.assertEqual(cited, {"InterPro:IPR045187", "DOI:10.1/x"})
        self.assertEqual(found, cited | {"InterPro:IPR000001", "GO:0000002"})

    def test_a_discussion_prompt_is_prose(self):
        # NaturalProductMech's prompts say which taxon it declines (#327).
        import build_subsets
        text = ("discussions:\n- discussion_id: unnamed-producer\n"
                "  prompt: 'No producer claim is written from BGC0001335, which gives\n"
                "    NCBITaxon:77133 (uncultured bacterium).'\n  status: OPEN\n")
        self.assertEqual(build_subsets.mentions_and_citations(text)[1], set())

    def test_a_structured_cas_rn_is_a_cas_citation(self):
        # MIM's cas_rn field is unprefixed; outside prose it cites CAS (#328).
        import build_subsets
        text = ("chemical_properties:\n  cas_rn: 64-19-7\n"
                "curation_history:\n- changes: Added CAS-RN:50-00-0 from PubChem\n"
                "  cas_rn: 7732-18-5\n")
        found, cited = build_subsets.mentions_and_citations(text)
        self.assertEqual(cited, {"CAS:64-19-7"})
        self.assertEqual(found, {"CAS:50-00-0"})

    def test_a_key_that_only_starts_like_a_prose_key_is_kept(self):
        import build_subsets
        text = "notes_url: CHEBI:1\ntextual_id: CHEBI:2\ndescription_id: CHEBI:3\n"
        self.assertEqual(build_subsets.terms_in(build_subsets.structured_text(text)),
                         {"CHEBI:1", "CHEBI:2", "CHEBI:3"})

    def test_json_serialized_yaml_prose_and_identity_extraction(self):
        import collections
        import build_subsets
        record = json.dumps({
            "id": "CofactorMech:biotin",
            "name": "biotin",
            "chemical_id": "CHEBI:15956",
            "description": "biotin is represented by CHEBI:15956 and mentions CHEBI:99999 in prose",
            "evidence": [
                {
                    "reference": "DOI:10.1099/ijsem.0.001234",
                    "claim": "Claims CHEBI:88888 in prose",
                }
            ],
            "related_records": [
                {
                    "corpus": "pathwaymech",
                    "identifier": "MetaCyc:BIOTIN-BIOSYNTHESIS-PWY",
                    "basis": "Pathway chemical is CHEBI:57586 in pathway",
                    "target_chemical_id": "CHEBI:57586",
                }
            ],
            "research_gaps": [
                {
                    "corpus": "proteintraitsmech",
                    "reason": "Missing exemplar for CHEBI:77777 in corpus",
                }
            ],
            "curation_history": [
                {
                    "summary": "Replaced CHEBI:66666 earlier",
                }
            ],
        }, indent=2)
        found, cited = build_subsets.mentions_and_citations(record)
        self.assertEqual(cited, {"CHEBI:15956", "CHEBI:57586", "DOI:10.1099/ijsem.0.001234"})
        self.assertEqual(found, cited | {"CHEBI:99999", "CHEBI:88888", "CHEBI:77777", "CHEBI:66666"})
        self.assertEqual(build_subsets.record_identity("data/cofactors/biotin.yaml", record, "CofactorMech"),
                         ("CofactorMech:biotin", "biotin", True))
        votes = collections.defaultdict(collections.Counter)
        with unittest.mock.patch.dict(build_subsets.strict, {}, clear=True):
            build_subsets._json_strict_votes(json.loads(record), "CofactorMech", votes)
            self.assertEqual(build_subsets.strict["CHEBI:15956"]["biotin"], 1)
            self.assertEqual(votes["CHEBI:15956"]["biotin"], 1)


class SubsetDeterminismTests(unittest.TestCase):
    """Two build_subsets.py runs over the same records write the same bytes (#107, #129)."""

    # Every Mech gets one record citing the same five shared terms, so every
    # edge has five prefixes tied at one: the case Counter.most_common() orders
    # by set iteration, which follows the per-process hash seed.
    SHARED = "CHEBI:1 GO:2 ENVO:3 NCBITaxon:4 METPO:5 UniProt:P6 PATO:7 UBERON:8"

    def build_fixture(self, root):
        for mech, patterns in roots.RECORD_GLOBS.items():
            base = roots._record_dirs(mech)[0]
            folder = root / mech / base
            folder.mkdir(parents=True, exist_ok=True)
            if mech == "DUFMech":
                import hashlib
                snapshot_id = "interpro-pfam-duf-2026-10-01"
                rows = [{"pfam_id": "PF00001", "interpro_id": "IPR000001", "name": "Seed family",
                         "description": "", "unknown_status": "UNKNOWN_CANDIDATE"}]
                payload = json.dumps(rows).encode()
                (folder / (snapshot_id + ".json")).write_bytes(payload)
                manifest = {"snapshot": {"date": "2026-10-01", "id": snapshot_id},
                            "files": {"json": {"path": snapshot_id + ".json", "bytes": len(payload),
                                                "sha256": hashlib.sha256(payload).hexdigest()}},
                            "rows": {"total": 1, "by_unknown_status": {"UNKNOWN_CANDIDATE": 1}}}
                (folder / (snapshot_id + ".manifest.json")).write_text(json.dumps(manifest))
                continue
            ident = {"HabitatMech": "habitatmech:0001", "ProteinTraitsMech": "PTM:1"}.get(mech, f"{mech}:1")
            (folder / "rec.yaml").write_text(f"id: {ident}\nlabel: record\nterms: {self.SHARED}\n")
        pages = root / "HabitatMech/pages/habitats"
        pages.mkdir(parents=True)
        (pages / "record-habitatmech-0001.html").write_text("<html></html>")
        # TraitMech needs pre-cohort history for its aggregate-only policy.
        # GitHub record destinations also need a real, clean source commit.
        from build_subsets import BLOB_MECHS
        for name in sorted(BLOB_MECHS | {"TraitMech"}):
            repo = root / name
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "add", "data"], cwd=repo, check=True)
            subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test",
                            "commit", "-qm", "Synthetic record snapshot"], cwd=repo, check=True)

    def run_once(self, fixture, out, seed):
        driver = ("import build_subsets as b, os; b.OUT=os.environ['OUT']; b.DATA=os.environ['DATA']; "
                  "os.makedirs(b.DATA, exist_ok=True); b.main(); "
                  "import build_cells as c, hashlib; c.OUT=b.OUT; c.DATA=b.DATA; "
                  "docs={m+'|'+p:d for m in b.ORDER for p,d in c.scan(m,source_revision='a'*40).items()}; "
                  "summary={'_revisions':{m:'a'*40 for m in b.ORDER},'cells':{k:{'records':d['total'],'occurrences':d['occurrences'],'sha256':hashlib.sha256(c.encoded(d)).hexdigest()} for k,d in docs.items()}}; "
                  "c.write_outputs(summary,docs)")
        env = dict(os.environ, MECHS_ROOT=str(fixture), PYTHONPATH=str(ROOT / "scripts/fleet"),
                   GIT_CEILING_DIRECTORIES=str(fixture.parent),
                   PYTHONHASHSEED=str(seed), OUT=str(out / "fleet"), DATA=str(out / "data"))
        done = subprocess.run([sys.executable, "-c", driver], env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-2000:])
        return {str(p.relative_to(out)): p.read_bytes() for p in sorted(out.rglob("*.json"))}

    def test_a_folded_label_is_read_whole(self):
        # YAML folds a long label onto indented continuation lines; the record
        # link used to carry only the first line (#165).
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.build_fixture(tmp / "mechs")
        folder = tmp / "mechs" / "TaxonMech" / roots._record_dirs("TaxonMech")[0]
        (folder / "folded.yaml").write_text("identifier: NCBITaxon:4\nlabel: Bacterium with a name long enough\n  to fold onto a second line\nterms: " + self.SHARED + "\n")
        run = self.run_once(tmp / "mechs", tmp / "run", 1)
        cells = run["fleet/cells/TaxonMech--NCBITaxon.json"].decode()
        self.assertIn("Bacterium with a name long enough to fold onto a second line", cells)

    def test_a_term_named_only_in_prose_is_not_shared(self):
        # A note rejecting CHEBI:15982 made it an overlap term (#254). Two Mechs
        # that both name a term only in prose fields share nothing through it;
        # a term both cite in a structured field is still shared.
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.build_fixture(tmp / "mechs")
        for mech in ("TraitMech", "CellStructureMech"):
            folder = tmp / "mechs" / mech / roots._record_dirs(mech)[0]
            (folder / "prose.yaml").write_text(
                f"id: {mech}:2\nlabel: prose\ngrounding: CHEBI:900\n"
                "notes: the old CAS number was CHEBI:901, cleared\n"
                "changes:\n- field: grounding\n  previous: CHEBI:902\n"
                "evidence_notes: |\n  see CHEBI:903\n"
                "description: a KEGG:C00031 mention, the record's only KEGG id\n")
        run = self.run_once(tmp / "mechs", tmp / "run", 1)
        edge = json.loads(run["fleet/edges/TraitMech--CellStructureMech.json"])
        ids = {row["id"] for row in edge["terms"]}
        self.assertIn("CHEBI:900", ids)
        self.assertFalse(ids & {"CHEBI:901", "CHEBI:902", "CHEBI:903", "KEGG:C00031"}, ids)
        # Cells still count every mention, as the census does (#329).
        cell = json.loads(run["fleet/cells/TraitMech--KEGG.json"])
        self.assertEqual(cell["total"], 1)

    def test_output_does_not_depend_on_the_hash_seed(self):
        tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.build_fixture(tmp / "mechs")
        runs = [self.run_once(tmp / "mechs", tmp / f"run{seed}", seed) for seed in (1, 2, 3, 4)]
        self.assertTrue(runs[0], "the fixture produced no output")
        self.assertTrue(any('"edges"' in k or k.startswith("fleet/edges") for k in runs[0]))
        for seed, run in zip((2, 3, 4), runs[1:]):
            self.assertEqual(run, runs[0], f"output under PYTHONHASHSEED={seed} differs from seed 1")


class RecentTermsAndCardLinksTests(unittest.TestCase):
    """Tests for DUFMech card cleanup, Mech card map/graph/embedding links, and Recent additions."""

    def test_recent_ingredient_prefers_native_id_anywhere_in_the_record(self):
        from recent_terms import _display_identity

        record = (
            "identifier: CHEBI:11449\npreferred_term: gluconate\n"
            "history:\n  mim_id: MIM:0000999\n  note: " + "x" * 4500
            + "\nmim_id: 'MIM:0000104'\n"
        )
        self.assertEqual(_display_identity("MediaIngredientMech", "example.yaml", record),
                         ("MIM:0000104", "gluconate"))

    def test_recent_ingredient_without_native_id_keeps_mapping_id(self):
        from recent_terms import _display_identity

        record = "identifier: UNMAPPED_0851\npreferred_term: example\nhistory:\n  mim_id: MIM:0000999\n"
        self.assertEqual(_display_identity("MediaIngredientMech", "example.yaml", record),
                         ("UNMAPPED_0851", "example"))

    def test_dufmech_card_omits_redundant_worklist_paragraph(self):
        html = (ROOT / "mechs.md").read_text(encoding="utf-8")
        card_match = re.search(
            r'<article class="mech-card" data-mech="DUFMech"[^>]*>(.*?)</article>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(card_match)
        card = card_match.group(1)
        self.assertNotIn("The worklist separates 6,127 unknown candidates", card)
        self.assertNotIn("Seed labels describe frozen metadata and naming history", card)

    def test_every_mech_card_links_its_map_graph_or_embedding_views(self):
        html = (ROOT / "mechs.md").read_text(encoding="utf-8")
        expected_links = {
            "HabitatMech": ["https://culturebotai.github.io/HabitatMech/pages/text-map/"],
            "CommunityMech": [
                "https://culturebotai.github.io/CommunityMech/text_map.html",
                "https://culturebotai.github.io/CommunityMech/community_umap.html",
                "https://culturebotai.github.io/CommunityMech/sequence_map.html",
                "https://culturebotai.github.io/CommunityMech/community_graph.html",
            ],
            "TaxonMech": ["https://culturebotai.github.io/TaxonMech/pages/map.html"],
            "TraitMech": [
                "https://culturebotai.github.io/TraitMech/pages/map.html",
                "https://culturebotai.github.io/TraitMech/pages/sequence-map.html",
                "https://culturebotai.github.io/TraitMech/pages/umap.html",
                "https://culturebotai.github.io/TraitMech/pages/graph.html",
            ],
            "PathwayMech": [
                "https://culturebotai.github.io/PathwayMech/pages/map.html",
                "https://culturebotai.github.io/PathwayMech/pages/sequence-map.html",
            ],
            "CellStructureMech": [
                "https://culturebotai.github.io/CellStructureMech/pages/embedding-map.html",
                "https://culturebotai.github.io/CellStructureMech/pages/sequence-map.html",
            ],
            "ProteinTraitsMech": [
                "https://culturebotai.github.io/proteintraitsmech/map.html",
                "https://culturebotai.github.io/proteintraitsmech/map.html#definitions",
                "https://culturebotai.github.io/proteintraitsmech/map.html#proteins",
                "https://culturebotai.github.io/proteintraitsmech/map.html#sequences",
            ],
            "DUFMech": [
                "https://culturebotai.github.io/DUFMech/map.html",
                "https://culturebotai.github.io/DUFMech/sequence-map.html",
            ],
            "NaturalProductMech": [
                "https://culturebotai.github.io/NaturalProductMech/pages/chemical-map.html",
                "https://culturebotai.github.io/NaturalProductMech/pages/map.html",
                "https://culturebotai.github.io/NaturalProductMech/pages/sequence-map.html",
            ],
            "AntibioticMech": [
                "https://culturebotai.github.io/AntibioticMech/pages/map.html",
                "https://culturebotai.github.io/AntibioticMech/pages/chemical-map.html",
                "https://culturebotai.github.io/AntibioticMech/pages/sequence-map.html",
            ],
            "CMMMech": [
                "https://culturebotai.github.io/CMMMech/pages/map.html",
                "https://culturebotai.github.io/CMMMech/pages/graph.html",
            ],
            "MediaIngredientMech": [
                "https://culturebotai.github.io/MediaIngredientMech/text_map.html",
                "https://culturebotai.github.io/MediaIngredientMech/ingredient_umap.html",
                "https://culturebotai.github.io/MediaIngredientMech/ingredient_graph.html",
            ],
            "CultureMech": [
                "https://culturebotai.github.io/CultureMech/app/text_map.html",
                "https://culturebotai.github.io/CultureMech/app/umap.html",
                "https://culturebotai.github.io/CultureMech/app/umap_graph.html",
                "https://culturebotai.github.io/CultureMech/app/ingredient_umap.html",
            ],
            "AIMech": [
                "https://culturebotai.github.io/AIMech/pages/map.html",
                "https://culturebotai.github.io/AIMech/pages/graph.html",
            ],
        }
        for mech, urls in expected_links.items():
            card_match = re.search(
                rf'<article class="mech-card" data-mech="{re.escape(mech)}"[^>]*>(.*?)</article>',
                html,
                re.DOTALL,
            )
            self.assertIsNotNone(card_match, f"Missing mech card for {mech}")
            card = card_match.group(1)
            for url in urls:
                self.assertIn(f'href="{url}"', card, f"{mech} card is missing link {url}")

    def test_recent_terms_section_and_nav_icon_are_present(self):
        from assemble_page import validate_recent_terms
        html = (ROOT / "mechs.md").read_text(encoding="utf-8")
        recent = json.loads((ROOT / "_fleet/data/recent_terms.json").read_text(encoding="utf-8"))
        stats = json.loads((ROOT / "_fleet/data/mech_stats.json").read_text(encoding="utf-8"))
        names = list(roots.ORDER)

        mechs = validate_recent_terms(recent, names, stats=stats)
        self.assertEqual(set(mechs), set(names))

        self.assertIn('<a href="#recent-additions" aria-label="Recent additions">', html)
        self.assertIn("## Recent additions\n{: .fleet-section-target}", html)
        self.assertIn('<div class="fleet-recent-suite"', html)
        for mech in names:
            card_match = re.search(
                rf'<article class="fleet-recent-card" data-recent-mech="{re.escape(mech)}"[^>]*>(.*?)</article>',
                html,
                re.DOTALL,
            )
            self.assertIsNotNone(card_match, f"Missing recent-additions card for {mech}")
            items = re.findall(r"<li><a href=\"https://[^\"]+\">", card_match.group(1))
            self.assertEqual(len(items), 5, f"{mech} recent card should list 5 terms")

    def test_individual_mech_pages_include_recent_additions(self):
        for page in ("culturemech.md", "communitymech.md", "mediaingredientmech.md"):
            text = (ROOT / page).read_text(encoding="utf-8")
            self.assertIn("## Recent Additions", text, f"{page} is missing ## Recent Additions")


if __name__ == '__main__':
    unittest.main()
