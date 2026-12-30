"""Infrastructure admission must not invent corpus counts or website evidence (#540)."""

import datetime
import json
import re
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
import build_site_audit
import check_cards
import check_updates
import mech_stats
import roots
from project_sites import project_sites, reviewed_site
from assemble_page import (
    DIRECTORY_LINKS, assemble, infrastructure_markup, pr_activity, validate_recent_terms, validate_site_features,
)
from card_markup import card_figures, card_names
from refresh_manifest import project, semantic, validate


REGISTRY_SITES = {
    "GapMech": "https://culturebotai.github.io/GapMech/",
    "ScaleupMech": "https://culturebotai.github.io/ScaleupMech/",
}


def project_directory(page):
    nav = re.search(r'<nav\b[^>]*\bid="projects"[^>]*>.*?</nav>', page, re.S)
    if nav is None:
        raise AssertionError("The page must render the public project directory")
    return ElementTree.fromstring(nav.group())


def detailed_project_grid(page):
    grids = re.findall(r'<div\b[^>]*\bclass="mech-cards"[^>]*>.*?</article>\s*</div>', page, re.S)
    if len(grids) != 1:
        raise AssertionError("The page must have one detailed project-card grid")
    # HTML permits data-show as a boolean attribute. ElementTree needs its XML form.
    return ElementTree.fromstring(grids[0].replace(" data-show>", ' data-show="">'))


class InfrastructureMembershipTests(unittest.TestCase):
    def setUp(self):
        self.template = (ROOT / "_fleet/mechs_template.md").read_text()
        self.fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        self.inputs = [json.loads((ROOT / "_fleet/data" / name).read_text()) for name in
                       ("fleet_data.json", "manifest.json", "mech_stats.json", "prefix_census.json",
                        "site_features.json", "recent_terms.json")]
        self.infrastructure = json.loads((ROOT / "_fleet/infrastructure.json").read_text())

    def render(self):
        return assemble(self.template, self.fragment, *self.inputs, infrastructure=self.infrastructure)

    def test_near_top_directory_names_and_links_every_public_project_once(self):
        page = self.render()
        self.assertEqual(page, (ROOT / "mechs.md").read_text())
        nav = project_directory(page)
        self.assertEqual(nav.get("aria-label"), "Public Mech projects")
        directory_start = page.index('id="projects"')
        self.assertLess(page.index("# X-Mech directory of 20 public projects"), directory_start)
        self.assertLess(directory_start, page.index('<div class="fleet-stats"'))
        self.assertLess(directory_start, page.index('id="fleet-graph"'))

        expected = {
            "Registries": REGISTRY_SITES,
            "Shared infrastructure": {
                name: item.get("site") or "https://github.com/" + item["repository"]
                for name, item in self.infrastructure["members"].items()
            },
            "Corpus catalogues": {
                name: item.get("site") or item["repository"]
                for name, item in self.inputs[4]["mechs"].items()
            },
        }
        links = [("".join(a.itertext()), a.get("href")) for a in nav.iter("a")]
        projects = [pair for group in expected.values() for pair in group.items()]
        self.assertEqual(links, sorted(projects, key=lambda item: item[0].casefold()))
        self.assertEqual(len(links), 20)
        for row in nav.findall("./ul/li"):
            self.assertTrue(row.findtext("span", "").strip())
            self.assertTrue(row.get("style") or row.get("class"))
        self.assertIn(f'<b>{len(self.inputs[1]["mechs"])}</b><span>public CLAW members</span>', page)
        self.assertIn(f"<b>{len(roots.ORDER)}</b><span>corpus catalogues</span>", page)

    def test_both_comparisons_cover_the_directory_without_inventing_measurements(self):
        page = self.render()
        coverage = page.split('<p id="project-coverage"', 1)[1].split("</p>", 1)[0]
        self.assertIn("website comparison also includes the GapMech and ScaleupMech registries.",
                      re.sub("<[^>]*>", "", coverage))
        self.assertNotIn("joined CLAW after", coverage)
        self.assertNotIn("Outside CLAW", page)
        self.assertNotIn("outside the CLAW manifest", page)
        names = {"".join(a.itertext()) for a in project_directory(page).iter("a")}
        for table in ("fleet-site", "fleet-caps"):
            body = page.split(f'<table class="{table}">', 1)[1].split("</table>", 1)[0].split("<tfoot>", 1)[0]
            if table == "fleet-caps":
                self.assertNotIn('<i class="u"', body)
            rows = re.findall(r'<tr><th scope="row"[^>]*>(.*?)</th>(.*?)</tr>', body)
            rows = [(re.sub("<[^>]*>", "", name), cells) for name, cells in rows]
            self.assertCountEqual([name for name, _ in rows], names)
            for name, cells in rows:
                if table == "fleet-site":
                    self.assertEqual(cells.count('role="img"'), len(self.inputs[4]["catalogue"]))
                    self.assertNotIn('colspan=', cells)
                if table == "fleet-caps" and name not in self.inputs[1]["mechs"]:
                    self.assertEqual(re.findall(r'<i class="(.*?)"', cells),
                                     ["u"] * len(self.inputs[1]["capability_catalogue"]))
                elif table == "fleet-caps" and name in REGISTRY_SITES:
                    self.assertEqual(cells.count('<i class="e"'), 1)
                    self.assertNotIn('<i class="u"', cells)
                    self.assertIn("vendored sync: enabled", cells.lower())
        for name in {*REGISTRY_SITES, "EdgeMech"} - set(roots.ORDER):
            self.assertNotIn(f'data-recent-mech="{name}"', page)
            self.assertNotIn(f'data-mech="{name}"', page)
            self.assertNotIn(name, roots.ORDER)
            self.assertNotIn(name, roots.RECORD_GLOBS)
            self.assertNotIn(name, check_cards.SOURCES)
            self.assertNotIn(name, mech_stats.MEMBERS)

    def test_website_evidence_does_not_authorize_a_longer_name_or_backdate_a_recheck(self):
        self.assertIn("We checked three additional sites on December 29, 2026.", self.render())
        entries = project_sites()
        with mock.patch("assemble_page.project_sites", return_value=entries):
            entries["GapMech"]["checked_on"] = "2026-12-30"
            self.assertIn("Each additional site's check date", self.render())
            entries["GapMech"]["features"]["search"]["note"] = "OtherGapMech"
            with self.assertRaisesRegex(ValueError, "withheld Mech"):
                self.render()

    def test_colored_cards_after_explorers_represent_all_public_projects(self):
        page = (ROOT / "mechs.md").read_text()
        cards = detailed_project_grid(page).findall("article")
        catalogue_names = set(roots.ORDER)
        other_projects = {name: row["site"] for name, row in project_sites().items()
                          if name not in catalogue_names}
        names = [card.findtext("header/h3") for card in cards]
        self.assertCountEqual(names, [*catalogue_names, *other_projects])
        self.assertEqual(set(names[:len(other_projects)]), set(other_projects))
        self.assertEqual(set(card_names(page)), catalogue_names)
        self.assertEqual(set(card_figures(page)), catalogue_names)
        for name, card in zip(names, cards):
            with self.subTest(name=name):
                self.assertIn("mech-card", card.get("class", "").split())
                if name in other_projects:
                    role = {"EdgeMech": "Shared infrastructure",
                            "GapMech": "Open questions", "ScaleupMech": "Process scale-up"}[name]
                    if name in REGISTRY_SITES:
                        if name in self.inputs[1]["mechs"]:
                            self.assertIn("in fleet manifest", " ".join(card.itertext()))
                        else:
                            role = "Outside CLAW"
                    self.assertIn(role, " ".join(card.itertext()))
                    self.assertIn(other_projects[name], [link.get("href") for link in card.iter("a")])
                    self.assertNotIn("data-mech", card.attrib)
                    self.assertIsNone(card.find(".//*[@data-show]"))
                    self.assertIsNone(card.find(".//*[@class='num']"))
                else:
                    self.assertEqual(card.get("data-mech"), name)
                    self.assertIsNotNone(card.find(".//*[@data-show]"))

        grid = page.index('<div class="mech-cards"')
        self.assertLess(page.index('<div class="fleet-stats"'), page.index('id="shared-vocabulary"'))
        self.assertLess(page.index('id="shared-vocabulary"'), page.index('id="fleet-graph"'))
        self.assertLess(page.index('id="fleet-graph"'), grid)
        self.assertLess(grid, page.index("## Recent additions"))

    def test_member_gets_capabilities_without_a_numeric_card_or_scientific_corpus(self):
        before = deepcopy(self.inputs)
        page = self.render()
        self.assertIn('data-infrastructure="EdgeMech"', page)
        self.assertIn("(#shared-curation-infrastructure)", page)
        self.assertIn('<tr><th scope="row">EdgeMech</th>', page)
        self.assertIn("The manifest also declares one infrastructure member: EdgeMech.", page)
        site = self.infrastructure["members"]["EdgeMech"]["site"]
        self.assertEqual(site, "https://culturebotai.github.io/EdgeMech/")
        self.assertIn(f'<a href="{site}">Open the EdgeMech browser</a>', page)
        self.assertIn("10,000 occurrences", page)
        self.assertIn("None qualified for inherited approval.", page)
        self.assertEqual(len(card_names(page)), len(roots.ORDER))
        self.assertNotIn("EdgeMech", card_figures(page))
        self.assertNotIn("EdgeMech", self.inputs[0]["order"])
        self.assertNotIn("EdgeMech", self.inputs[4]["mechs"])
        self.assertEqual(self.inputs, before)
        self.assertIn("Across 22 repositories including all 20 Mechs, CLAW and this website", page)

    def test_admission_is_not_inferred_from_infrastructure_description(self):
        self.inputs[1]["mechs"].pop("EdgeMech")
        with self.assertRaisesRegex(ValueError, "Activity must cover"):
            self.render()
        # A missing declaration cannot silently inherit capabilities.
        from assemble_page import capability_rows
        row = capability_rows(self.inputs[1], ["EdgeMech"])
        self.assertEqual(row.count('<i class="u"'), len(self.inputs[1]["capability_catalogue"]))

    def test_removal_also_requires_refreshing_activity_and_admissions(self):
        self.inputs[1]["mechs"].pop("EdgeMech")
        self.infrastructure["members"].pop("EdgeMech")
        with self.assertRaisesRegex(ValueError, "Activity must cover"):
            self.render()

    def test_omitted_infrastructure_representation_still_fails_closed(self):
        self.infrastructure["members"] = {}
        with self.assertRaisesRegex(ValueError, "cards must match"):
            self.render()

    def test_corpus_cannot_be_hidden_as_infrastructure(self):
        self.infrastructure["members"]["TraitMech"] = self.infrastructure["members"].pop("EdgeMech")
        with self.assertRaisesRegex(ValueError, "separate from corpus"):
            self.render()

    def test_invented_corpus_requires_separate_review(self):
        self.infrastructure["members"]["EdgeMech"]["corpus"] = 0
        with self.assertRaisesRegex(ValueError, "separate reviewed admission"):
            infrastructure_markup(self.infrastructure, self.inputs[1])

    def test_legacy_null_site_and_fleet_declaration_still_render(self):
        member = self.infrastructure["members"]["EdgeMech"]
        member.update(site=None, evidence_url=self.inputs[1]["source"]["url"])
        page = self.render()
        self.assertNotIn("https://culturebotai.github.io/EdgeMech/", page)
        self.assertIn(f'<a href="{member["evidence_url"]}">Infrastructure scope evidence</a>', page)
        links = {a.text: a.get("href") for a in project_directory(page).iter("a")}
        self.assertEqual(links["EdgeMech"], "https://github.com/" + member["repository"])
        card = next(card for card in detailed_project_grid(page).findall("article")
                    if card.findtext("header/h3") == "EdgeMech")
        self.assertIn(links["EdgeMech"], [link.get("href") for link in card.iter("a")])

    def test_browser_link_uses_the_reviewed_repository_path(self):
        member = self.infrastructure["members"]["EdgeMech"]
        for site in ("https://culturebotai.github.io/EdgeMech",
                     "https://culturebotai.github.io/EdgeMech/browser/index.html"):
            with self.subTest(site=site):
                member["site"] = site
                self.assertIn(f'href="{site}"', infrastructure_markup(self.infrastructure, self.inputs[1]))

    def test_invalid_infrastructure_browser_url_is_rejected(self):
        member = self.infrastructure["members"]["EdgeMech"]
        for site in ("", False, "javascript:alert(1)", "https://example.org/EdgeMech/",
                     "http://culturebotai.github.io/EdgeMech/", "https://culturebotai.github.io/EdgeMechElse/",
                     "https://culturebotai.github.io/EdgeMech/../Other/", "https://culturebotai.github.io/EdgeMech/%2e%2e/Other/",
                     "https://culturebotai.github.io/EdgeMech/browser name"):
            with self.subTest(site=site):
                member["site"] = site
                with self.assertRaisesRegex(ValueError, "GitHub Pages URL for its repository"):
                    infrastructure_markup(self.infrastructure, self.inputs[1])

    def test_repository_and_scope_fields_fail_closed(self):
        for mutation in (lambda item: item.update(repository="CultureBotAI/WrongMech"),
                         lambda item: item.pop("scope_note"),
                         lambda item: item.update(description=""),
                         lambda item: item.update(checked_on="yesterday")):
            changed = deepcopy(self.infrastructure)
            mutation(changed["members"]["EdgeMech"])
            with self.assertRaises(ValueError):
                infrastructure_markup(changed, self.inputs[1])

    def test_infrastructure_scope_evidence_is_independent_of_membership_pin(self):
        member = self.infrastructure["members"]["EdgeMech"]
        self.assertRegex(member["evidence_url"],
                         r"^https://github\.com/CultureBotAI/EdgeMech/blob/[a-f0-9]{40}/docs/public-sample-browser\.md$")
        self.inputs[1]["source"]["revision"] = "f" * 40
        self.inputs[1]["source"]["url"] = (
            "https://github.com/CultureBotAI/culturebotai-claw/blob/"
            + "f" * 40 + "/src/kg_microbe_fleet/fleet.yaml"
        )
        markup = infrastructure_markup(self.infrastructure, self.inputs[1])
        self.assertIn(member["evidence_url"], markup)
        self.assertIn(member["checked_on"], markup)
        self.assertNotIn(self.inputs[1]["source"]["url"], markup)


class RegistryLinkChecks:
    def check_registry_links(self, page, outside):
        """Remove only the reviewed regions before checking for leaked names."""
        proof = re.search(r'<details class="fleet-site-notes">.*?</details>', page, re.S).group()
        text = page.replace(proof, "", 1)
        for name, url in REGISTRY_SITES.items():
            self.assertEqual(proof.count(f'>{name}</a>'), 1)
            proof = proof.replace(name, "")
            link = f'<a href="{url}">{name}</a>'
            for pattern in (r'<nav id="projects".*?</nav>', r'<p id="project-coverage".*?</p>',
                            r'<tbody class="project-sites">.*?</tbody>'):
                self.assertEqual(re.search(pattern, text, re.S).group().count(link), 1)
            if name not in outside:
                continue
            self.assertEqual(text.count(link), 3)
            text = text.replace(link, "")
            heading = f"<h3>{name}</h3>"
            self.assertEqual(text.count(heading), 1)
            self.assertEqual(text.count(url), 1)
            text = text.replace(heading, "", 1).replace(f'href="{url}"', "", 1)
            header = f'<th scope="row">{name}</th>'
            self.assertIn(header, text.split('<table class="fleet-caps">')[1].split("</table>")[0])
            text = text.replace(header, "", 1)
            self.assertNotIn(name.casefold(), text.casefold())
        self.assertFalse(roots.contains_unlisted_mech(proof))
        self.assertFalse(roots.contains_unlisted_mech(text))
        return text


class WithheldMechExclusionTests(RegistryLinkChecks, unittest.TestCase):
    """Exercise a controlled pre-admission state even after the registry joins."""

    def setUp(self):
        self.template = (ROOT / "_fleet/mechs_template.md").read_text()
        self.fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        self.inputs = [json.loads((ROOT / "_fleet/data" / name).read_text()) for name in
                       ("fleet_data.json", "manifest.json", "mech_stats.json", "prefix_census.json",
                        "site_features.json", "recent_terms.json")]
        self.infrastructure = json.loads((ROOT / "_fleet/infrastructure.json").read_text())
        # Keep the pre-admission privacy fixture independent of any later
        # native records. An unadmitted registry has no measured artifacts.
        self.empty_registries()
        self.inputs[1]["mechs"].pop("ScaleupMech", None)
        self.enterContext(mock.patch.object(roots, "public_members", return_value=deepcopy(self.inputs[1]["mechs"])))

    def empty_registries(self):
        import participation
        from recent_terms import highlights
        graph, _, stats, census, _, recent = self.inputs
        active = REGISTRY_SITES.keys() & set(roots.ORDER)
        if not active:
            return
        order = [m for m in roots.ORDER if m not in active]
        state = participation.registry_state()
        for name in active:
            state[name]["records"] = 0
            census.pop(name)
            census["_revisions"].pop(name)
            graph["heat"].pop(name)
            row = next(r for r in stats["mechs"] if r["mech"] == name)
            stats["mechs"].remove(row)
            stats["additional_repositories"].append({"repo": name, "merged_prs": row["merged_prs"]})
        graph["order"] = order
        graph["cells"] = {k: n for k, n in graph["cells"].items() if k.split("--")[0] not in active}
        graph["vocab_edges"] = [e for e in graph["vocab_edges"] if not {e["a"], e["b"]} & active]
        recent["mechs"] = [m for m in recent["mechs"] if m["mech"] not in active]
        recent["latest_across_suite"] = highlights(recent["mechs"])
        recent["latest_updates"] = highlights(recent["mechs"], "updates")
        for target in ("assemble_page.registry_state", "card_markup.registry_state"):
            self.enterContext(mock.patch(target, return_value=state))
        for target in ("assemble_page.ORDER", "roots.ORDER", "mech_stats.MEMBERS"):
            self.enterContext(mock.patch(target, order))
        for target, original in (("check_cards.SOURCES", check_cards.SOURCES),
                                 ("roots.RECORD_GLOBS", roots.RECORD_GLOBS)):
            self.enterContext(mock.patch(target, {k: v for k, v in original.items() if k not in active}))

    def render(self):
        # Reconstruct the pre-admission activity roster and dates, too. Leaving
        # today's totals in this fixture would disclose a nonpublic Mech.
        members = self.inputs[1]["mechs"]
        stats = deepcopy(self.inputs[2])
        stats["additional_repositories"] = [
            r for r in stats["additional_repositories"] if not roots.is_withheld(r["repo"])]
        stats["merged_prs_total"] = sum(r["merged_prs"] for r in stats["mechs"] + stats["additional_repositories"])
        admissions = json.loads((ROOT / "_fleet/data/admissions.json").read_text())
        with (mock.patch("assemble_page.ADDITIONAL_REPOS", [r["repo"] for r in stats["additional_repositories"]]),
              mock.patch("assemble_page.eligible", side_effect=lambda f: members if f == "activity" else roots.ORDER),
              mock.patch("assemble_page.admission_rows", return_value={m: admissions[m] for m in members})):
            return assemble(self.template, self.fragment, *self.inputs[:2], stats, *self.inputs[3:],
                            infrastructure=self.infrastructure)

    def test_withheld_identifier_matching_and_root_rejection(self):
        for token in ("ScaleupMech", "scaleupmech", "CultureBotAI/ScaleupMech",
                      "https://github.com/CultureBotAI/ScaleupMech/",
                      "https://github.com/CultureBotAI/ScaleupMech/blob/main/README.md",
                      "https://culturebotai.github.io/ScaleupMech/pages/index.html",
                      "ScaleupMech/pages/index.html",
                      "scaleupmech_export",
                      "ScaleupMech--CHEBI",
                      "ScaleupMech|CHEBI"):
            self.assertTrue(roots.is_withheld(token), token)
        for allowed in ("CultureMech", "CofactorMech", "AssayMech", "EdgeMech", None, ""):
            self.assertFalse(roots.is_withheld(allowed), allowed)
        self.assertNotIn("ScaleupMech", roots.RECORD_GLOBS)
        self.assertNotIn("ScaleupMech", roots.ORDER)
        self.assertNotIn("ScaleupMech", check_cards.SOURCES)
        self.assertNotIn("ScaleupMech", mech_stats.MEMBERS)
        self.assertIn("ScaleupMech", mech_stats.ADDITIONAL_REPOS + tuple(
            m["mech"] for m in json.loads((ROOT / "_fleet/data/mech_stats.json").read_text())["mechs"]))
        with self.assertRaisesRegex(SystemExit, "withheld"):
            roots.mech_root("ScaleupMech")

    def test_manifest_projection_strips_scaleupmech_and_preserves_public_snapshot(self):
        from fixtures.pinned_fleet_api import Fleet
        snapshot = self.inputs[1]
        manifest = {
            "capability_catalogue": deepcopy(snapshot["capability_catalogue"]),
            "mechs": {
                mech["key"]: {
                    "display_name": name,
                    "github": mech["github"],
                    "capabilities": deepcopy(mech["capabilities"]),
                }
                for name, mech in snapshot["mechs"].items()
            },
        }
        manifest["mechs"]["scaleupmech"] = {
            "tags": ["exclude-from-public"],
            "display_name": "ScaleupMech",
            "github": "CultureBotAI/ScaleupMech",
            "capabilities": {
                key: {"status": "disabled", "reason": "Withheld private bootstrap."}
                for key in snapshot["capability_catalogue"]
            },
        }
        registry = {
            "canonical_repository": "CultureBotAI/culturebotai-claw",
            "artifacts": (
                [{"id": f"shared-{i}", "consumers": ["culturemech", "scaleupmech"]}
                 for i in range(snapshot["artifact_count"])]
                + [{"id": "scaleup-only", "consumers": ["scaleupmech"]}]
                + [{"id": "scaleupmech_schema", "source": "ScaleupMech/schema.yaml", "consumers": []}]
            ),
        }
        projected = project(Fleet(manifest), registry, snapshot["source"]["revision"])
        self.assertNotIn("ScaleupMech", projected["mechs"])
        self.assertEqual(projected["artifact_count"], snapshot["artifact_count"])
        self.assertEqual(semantic(projected), semantic(snapshot))

    def test_manifest_validation_rejects_withheld_mech(self):
        bad = deepcopy(self.inputs[1])
        bad["mechs"]["ScaleupMech"] = deepcopy(bad["mechs"]["EdgeMech"])
        bad["mechs"]["ScaleupMech"].update(key="scaleupmech", github="CultureBotAI/ScaleupMech")
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            validate(bad)

        bad_reason = deepcopy(self.inputs[1])
        first_mech = next(iter(bad_reason["mechs"].values()))
        first_cap = next(iter(first_mech["capabilities"]))
        first_mech["capabilities"][first_cap] = {
            "status": "disabled",
            "reason": "Deferred until ScaleupMech integration lands.",
        }
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            validate(bad_reason)

    def test_stats_and_pr_activity_reject_withheld_mech(self):
        with self.assertRaisesRegex(SystemExit, "withheld Mech"):
            mech_stats.review_slot("ScaleupMech")
        with self.assertRaisesRegex(SystemExit, "withheld Mech"):
            mech_stats.review_census("ScaleupMech")
        with self.assertRaisesRegex(SystemExit, "withheld Mech"):
            mech_stats.merged_prs("ScaleupMech")

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "stats.json"
            bad_cache = deepcopy(self.inputs[2])
            bad_cache["mechs"].append({"mech": "ScaleupMech", "repo": "ScaleupMech", "merged_prs": 5})
            out.write_text(json.dumps(bad_cache))
            with mock.patch.object(mech_stats, "OUT", str(out)):
                with self.assertRaisesRegex(SystemExit, "withheld Mech"):
                    mech_stats.cached_prs()

        bad_stats = deepcopy(self.inputs[2])
        bad_stats["mechs"].append({"mech": "ScaleupMech", "repo": "ScaleupMech", "merged_prs": 5})
        bad_stats["merged_prs_total"] += 5
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            pr_activity(bad_stats)

    def test_assemble_and_audit_helpers_reject_withheld_mech_everywhere(self):
        bad_infra = deepcopy(self.infrastructure)
        bad_infra["members"]["ScaleupMech"] = deepcopy(bad_infra["members"]["EdgeMech"])
        bad_infra["members"]["ScaleupMech"]["repository"] = "CultureBotAI/ScaleupMech"
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            infrastructure_markup(bad_infra, self.inputs[1])

        bad_features = deepcopy(self.inputs[4])
        bad_features["mechs"]["ScaleupMech"] = {
            "repository": "https://github.com/CultureBotAI/ScaleupMech",
            "site": None,
            "note": "Private repository.",
        }
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            validate_site_features(bad_features, list(bad_features["mechs"]))
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            check_updates.site_feature_check(bad_features)
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            check_updates.drift({"repo": "ScaleupMech", "sha": "a" * 40}, "ScaleupMech", set())

        bad_recent = deepcopy(self.inputs[5])
        bad_recent["mechs"].append({"mech": "ScaleupMech", "repo": "ScaleupMech", "source_revision": "a" * 40, "records": []})
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            validate_recent_terms(bad_recent, list(roots.ORDER) + ["ScaleupMech"])

        orig_template = self.template
        self.template = orig_template + "\n<!-- scaleupmech_export -->"
        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            self.render()
        self.template = orig_template

        with self.assertRaisesRegex(ValueError, "withheld Mech"):
            check_cards.check(
                orig_template,
                audit={"pinned_at_utc": "2026-11-09T12:00:00Z", "repositories": [{"repo": "ScaleupMech"}]},
            )

        pins = {"pinned_at_utc": "2026-11-09T12:00:00Z",
                "mechs": {"ScaleupMech": {"repo": "ScaleupMech", "sha": "a" * 40, "commit_date": "2026-11-09T12:00:00Z"}},
                "claw": "b" * 40}
        notes = json.loads((ROOT / "_fleet/audit_notes.json").read_text())
        with self.assertRaisesRegex(SystemExit, "withheld Mech"):
            build_site_audit.build(pins, notes, (ROOT / "_fleet/mechs_template.md").read_text(),
                                   self.inputs[2], lambda _: b"", lambda *_: lambda _: None,
                                   "2026-11-09T12:00:00Z", datetime.datetime.now(datetime.timezone.utc))

        pins_alias = {"pinned_at_utc": "2026-11-09T12:00:00Z",
                      "mechs": {"CultureMech": {"repo": "ScaleupMech", "sha": "a" * 40, "commit_date": "2026-11-09T12:00:00Z"}},
                      "claw": "b" * 40}
        with self.assertRaisesRegex(SystemExit, "withheld Mech"):
            build_site_audit.build(pins_alias, notes, (ROOT / "_fleet/mechs_template.md").read_text(),
                                   self.inputs[2], lambda _: b"", lambda *_: lambda _: None,
                                   "2026-11-09T12:00:00Z", datetime.datetime.now(datetime.timezone.utc))

    def test_directory_links_do_not_widen_the_canonical_allowlist(self):
        template = self.template
        for name, url in REGISTRY_SITES.items():
            if name in self.inputs[1]["mechs"]:
                continue
            link = f'<a href="{url}">{name}</a>'
            with self.subTest(project=name):
                self.assertTrue(roots.is_withheld(name))
                self.assertTrue(roots.contains_unlisted_mech(link))
                for extra in (name, link):
                    with self.subTest(extra=extra):
                        self.template = template + "\n" + extra
                        with self.assertRaises(ValueError):
                            self.render()
        self.template = template + "\nAdditionalMech"
        with self.assertRaises(ValueError):
            self.render()

    def test_directory_placeholders_cannot_be_duplicated_in_the_graph_fragment(self):
        for marker in ("<!--SCALE_TRANSFER_PROJECT-->", "<!--KNOWLEDGE_GAP_PROJECT-->"):
            with self.subTest(marker=marker):
                with mock.patch.object(self, "fragment", self.fragment + "\n" + marker):
                    with self.assertRaisesRegex(ValueError, "directory link marker"):
                        self.render()

    def test_outside_project_cards_require_one_marker_inside_the_grid(self):
        slot = "<!--PUBLIC_DIRECTORY_CARDS-->"
        original = self.template
        for invalid in (original.replace(slot, ""), original + "\n" + slot,
                        original.replace(slot, "") + "\n" + slot):
            with self.subTest(occurrences=invalid.count(slot)):
                with mock.patch.object(self, "template", invalid):
                    with self.assertRaisesRegex(ValueError, "directory card marker"):
                        self.render()

    def test_outside_project_card_copy_uses_the_page_publication_checks(self):
        marker = "<!--KNOWLEDGE_GAP_PROJECT-->"
        project = DIRECTORY_LINKS[marker]
        for text in ("UnlistedExampleMech", "ScaleupMech", "{{ page.title }}", "{% assign title = 1 %}",
                     "<!--FLEET_MISSING-->", "/*FLEET_MISSING*/"):
            with self.subTest(text=text):
                changed = replace(project, description=f"{project.description} {text}")
                with mock.patch.dict(DIRECTORY_LINKS, {marker: changed}):
                    with self.assertRaises(ValueError):
                        self.render()

        self.assertIn("19 public CLAW members", self.render())

    def test_coverage_with_one_or_no_directory_only_projects(self):
        marker = "<!--KNOWLEDGE_GAP_PROJECT-->"
        for remaining in (dict(DIRECTORY_LINKS), {marker: DIRECTORY_LINKS[marker]}):
            with mock.patch.dict(DIRECTORY_LINKS, remaining, clear=True):
                page = self.render()
                coverage = page.split('<p id="project-coverage"', 1)[1].split("</p>", 1)[0]
                self.assertNotIn("GapMech</a> is outside", coverage)
                self.assertIn("GapMech</a> registry", coverage)
                if len(remaining) == 2:
                    self.assertIn("ScaleupMech</a> is outside the CLAW manifest.", coverage)
                    self.assertIn("The pinned CLAW manifest lists 19 of the 20 public projects.", page)
                    self.assertIn("Dashed circles mark", page)
                    self.assertIn('<i class="u"></i>not declared in CLAW', page)
                    row = page.split('<th scope="row">ScaleupMech</th>', 1)[1].split("</tr>", 1)[0]
                    self.assertEqual(row.count('<i class="u"'), len(self.inputs[1]["capability_catalogue"]))
                else:
                    self.assertNotIn("outside the CLAW manifest", coverage)
                    self.assertNotIn("Dashed circles mark", page)
                    self.assertNotIn('not declared in CLAW', page)
                self.assertEqual(len(project_directory(page).findall(".//a")), 18 + len(remaining))

    def test_registry_without_admission_keeps_its_site_and_loses_the_badge(self):
        self.inputs[1]["mechs"].pop("GapMech")
        with mock.patch.object(roots, "public_members", return_value=self.inputs[1]["mechs"]):
            page = self.render()
        self.assertIn("18 public CLAW members", page)
        self.assertIn("The pinned CLAW manifest lists 18 of the 20 public projects.", page)
        self.assertIn("20 public projects", page)
        gap = page.split("<h3>GapMech</h3>", 1)[1].split("</article>", 1)[0]
        self.assertIn("Outside CLAW", gap)
        self.assertNotIn("in fleet manifest", gap)
        self.assertIn('href="https://culturebotai.github.io/GapMech/"', gap)
        self.assertNotIn('data-mech="GapMech"', page)

    def test_outside_sections_cannot_be_repeated_or_moved_out_of_their_regions(self):
        for marker, where in (("<!--PUBLIC_SUPPORT_ROWS-->", "template"), ("<!--PUBLIC_SITE_ROWS-->", "template"),
                              ("<!--PUBLIC_COVERAGE-->", "fragment")):
            with self.subTest(marker=marker):
                source = getattr(self, where)
                for invalid in (source + marker, source.replace(marker, "") + marker):
                    with mock.patch.object(self, where, invalid):
                        with self.assertRaisesRegex(ValueError, "public section marker"):
                            self.render()

    def test_pre_admission_links_stay_in_reviewed_sections(self):
        self.check_registry_links(self.render(), {"ScaleupMech"})


class PublishedMembershipTests(RegistryLinkChecks, unittest.TestCase):
    def test_public_files_limit_outside_names_to_reviewed_directory_regions(self):
        outside = REGISTRY_SITES.keys() - roots.public_members().keys()
        checked_paths = (
            list(ROOT.glob("*.md"))
            + list(ROOT.glob("*.html"))
            + list((ROOT / "_includes").glob("*.html"))
            + list((ROOT / "_layouts").glob("*.html"))
            + list((ROOT / "_fleet").glob("*.md"))
            + list((ROOT / "_fleet").glob("*.html"))
            + list((ROOT / "_fleet").glob("*.json"))
            + list((ROOT / "_fleet/data").glob("*.json"))
            + list((ROOT / "assets/fleet").rglob("*.json"))
        )
        self.assertGreater(len(checked_paths), 100)
        for path in checked_paths:
            with self.subTest(path=path.relative_to(ROOT)):
                text = path.read_text(encoding="utf-8")
                if path == ROOT / "_fleet/data/project_sites.json":
                    audited = project_sites()
                    self.assertEqual(json.loads(text), audited)
                    for name in REGISTRY_SITES:
                        self.assertTrue(reviewed_site(name, audited[name]))
                        for field in ("site", "repository"):
                            with self.assertRaises(ValueError):
                                reviewed_site(name, {**audited[name], field: "https://example.org/"})
                        text = text.replace(name, "")
                    self.assertFalse(roots.contains_unlisted_mech(text))
                if path == ROOT / "mechs.md":
                    text = self.check_registry_links(text, outside)
                if path in (ROOT / "CLAUDE.md", ROOT / "_fleet/README.md"):
                    # These are skill names, not repository identifiers.
                    text = re.sub(r"update-xmech-page|check-xmech-(?:activity|updates)", "", text)
                self.assertFalse(roots.contains_unlisted_mech(text))
                for name in outside:
                    self.assertNotIn(name.casefold(), text.casefold())


if __name__ == "__main__":
    unittest.main()
