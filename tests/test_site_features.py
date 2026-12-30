"""The website feature table: one row per suite Mech, one verdict per feature."""
from copy import deepcopy
import datetime
from html import escape
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from assemble_page import (GROUP_START, MECH_CELL, NO_SITE, SITE_KEY, SITE_STATUSES, assemble, number_word,
                           site_feature_columns, site_feature_key, site_feature_rows,
                           site_feature_totals, validate_site_features)
from card_markup import card_names
from project_sites import project_sites
import roots


def section(page, start, end):
    begin = page.index(start)
    return page[begin:page.index(end, begin)]


class SiteFeatureTests(unittest.TestCase):
    def setUp(self):
        self.template = (ROOT / "_fleet/mechs_template.md").read_text()
        self.fragment = (ROOT / "_fleet/fleet_fragment.html").read_text()
        self.inputs = [json.loads((ROOT / "_fleet/data" / name).read_text()) for name in
                       ("fleet_data.json", "manifest.json", "mech_stats.json", "prefix_census.json")]
        self.features = json.loads((ROOT / "_fleet/data/site_features.json").read_text())
        self.order = [m for m in card_names(self.template) if m not in project_sites()]
        self.names = set(roots.ORDER) - project_sites().keys()

    def render(self, features=None):
        return assemble(self.template, self.fragment, *self.inputs, features or self.features)

    def table(self, features=None):
        return section(self.render(features), '<table class="fleet-site">', "</table>")

    def body_rows(self, table):
        body = table.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
        return re.findall(r"<tr>(.*?)</tr>", body, re.S)

    def published(self, features=None):
        return [m for m in (features or self.features)["mechs"].values() if m.get("site") is not None]

    def test_explore_has_separate_evidence_for_records_and_viewers(self):
        expected = ["catalogue_tree", "content_profile", "causal_diagrams", "shared_map"]
        group = next(g for g in self.features["groups"] if g["title"] == "Explore")
        self.assertEqual(group["features"], expected)
        for site in self.published():
            for key in expected:
                with self.subTest(site=site["site"], feature=key):
                    verdict = site["features"][key]
                    self.assertTrue(verdict["note"].strip())
                    self.assertTrue(verdict["url"].startswith("https://"))
        for page in ["index.md", "resources.md"]:
            text = (ROOT / page).read_text()
            self.assertIn("](/mechs/#website-features)", text)
            self.assertIn("](/mechs/trees/)", text)

    def without_site(self, name="DUFMech"):
        changed = deepcopy(self.features)
        changed["mechs"][name] = {"site": None, "repository": self.features["mechs"][name]["repository"],
                                  "note": "No published website yet."}
        return changed

    def test_every_suite_mech_has_a_row_in_card_order(self):
        names = [re.sub(r"<[^>]+>", "", re.search(r'<th scope="row" class="mech">(.*?)</th>', row).group(1))
                 for row in self.body_rows(self.table())]
        self.assertEqual(names, self.order)
        self.assertEqual(set(names), self.names)

    def test_each_marker_sits_under_its_own_heading_and_group(self):
        # #385: count checks alone let a misaligned table through.
        table = self.table()
        columns = site_feature_columns(self.features)
        head = table.split("<thead>", 1)[1].split("</thead>", 1)[0]
        top, labels = re.findall(r"<tr>(.*?)</tr>", head, re.S)
        self.assertEqual([int(n) for n in re.findall(r'scope="colgroup" colspan="(\d+)"', top)],
                         [len(group["features"]) for group in self.features["groups"]])
        self.assertEqual(re.findall(r"<span>(.*?)</span>", labels),
                         [escape(self.features["catalogue"][key]["label"]) for _, key in columns])
        starts = [i for i, (title, _) in enumerate(columns) if i == 0 or columns[i - 1][0] != title]
        heads = re.findall(r"<th ([^>]*)>", labels)
        self.assertEqual([i for i, attrs in enumerate(heads) if f'class="{GROUP_START}"' in attrs], starts)
        for row in self.body_rows(table) + re.findall(r"<tr>(.*?)</tr>", table.split("<tfoot>")[1], re.S):
            cells = re.findall(r"<td([^>]*)>(.*?)</td>", row, re.S)
            if f'class="{NO_SITE} {GROUP_START}"' in row:
                self.assertEqual(len(cells), 1)
                self.assertIn(f'colspan="{len(columns)}"', cells[0][0])
                self.assertNotIn('role="img"', row)
                continue
            self.assertEqual(len(cells), len(columns))
            self.assertEqual([i for i, (attrs, _) in enumerate(cells) if f'class="{GROUP_START}"' in attrs], starts)
            for (attrs, inner), (_, key) in zip(cells, columns):
                label = escape(self.features["catalogue"][key]["label"], quote=True)
                self.assertRegex(attrs + inner, rf'aria-label="{re.escape(label)}: ')

    def test_column_groups_anchor_the_group_headings(self):
        # #382: scope="colgroup" needs a column group to be anchored in.
        table = self.table()
        spans = re.findall(r'<colgroup(?: span="(\d+)")?></colgroup>', table.split("<thead>")[0])
        self.assertEqual(spans, [""] + [str(len(group["features"])) for group in self.features["groups"]])

    def test_verdict_order_in_the_data_does_not_move_markers(self):
        shuffled = deepcopy(self.features)
        for mech in self.published(shuffled):
            mech["features"] = dict(reversed(list(mech["features"].items())))
        self.assertEqual(self.table(shuffled), self.table())

    def test_marker_classes_never_reuse_structural_classes(self):
        # #365: the missing marker shared the Mech column's sticky class.
        markers = {css for css, _ in SITE_STATUSES.values()}
        self.assertEqual(len(markers), len(SITE_STATUSES))
        self.assertFalse(markers & {MECH_CELL, GROUP_START, NO_SITE})
        css = self.fragment[self.fragment.index("---- Website features"):self.fragment.index(".fleet-site-notes {")]
        sticky = re.findall(r"([^{}\n]+)\{[^}]*position: sticky", css)
        self.assertEqual([s.strip() for s in sticky], [f"table.fleet-site .{MECH_CELL}"])

    def test_matrix_and_evidence_links_keep_readable_theme_colors(self):
        rule = ".page-content .fleet-caps-wrap a, .page-content .fleet-site-notes a"
        declarations = re.search(re.escape(rule) + r" \{([^}]+)\}", self.fragment).group(1)
        for declaration in ("color: var(--fleet-link)", "text-decoration: underline",
                            "text-underline-offset: .15em", "background-image: none"):
            self.assertIn(declaration, declarations)
        summary = re.search(r"\.fleet-site-notes summary \{([^}]+)\}", self.fragment).group(1)
        self.assertIn("color: var(--fleet-link)", summary)
        links = re.findall(r"--fleet-link:\s*(#[0-9A-Fa-f]{6});", self.fragment)
        theme = (ROOT / "assets/custom.css").read_text()
        blocks = re.findall(r":root[^{}]*\{([^{}]+)\}", theme)[:3]
        self.assertEqual(len(links), 3)
        self.assertEqual(len(blocks), 3)

        def luminance(color):
            channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
            return sum(c * weight for c, weight in zip(linear, (.2126, .7152, .0722)))

        for link, block in zip(links, blocks):
            colors = dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6});", block))
            for surface in ("card", "bg", "wash-a", "wash-b", "pastel-a", "pastel-b"):
                for foreground, minimum in ((link, 4.5), (colors["muted"], 3)):
                    lighter, darker = sorted((luminance(foreground), luminance(colors[surface])), reverse=True)
                    self.assertGreaterEqual((lighter + .05) / (darker + .05), minimum,
                                            (foreground, surface, colors[surface]))

    def test_capability_na_marker_and_legend_use_the_same_opaque_dash(self):
        selector = "table.fleet-caps td i.n, .fleet-caps-key i.n"
        rule = re.search(re.escape(selector) + r" \{([^}]+)\}", self.fragment).group(1)
        for declaration in ("border-top: 2px solid var(--muted)", "width: 10px",
                            "height: 0", "border-radius: 0"):
            self.assertIn(declaration, rule)
        self.assertNotIn("opacity", rule)
        self.assertNotIn("var(--line)", rule)

    def test_public_directory_links_do_not_present_the_corpus_count_as_the_fleet(self):
        count = len(self.names)
        count_pattern = rf"(?:{count}|{number_word(count)})"
        recent_pages = ("culturemech.md", "communitymech.md", "mediaingredientmech.md")
        for filename in ("index.md", "resources.md", "research.md", "_includes/footer.html",
                         "microgrowagents.md", *recent_pages):
            with self.subTest(filename=filename):
                source = (ROOT / filename).read_text()
                self.assertRegex(source, r'\[X-Mech directory\]\(/mechs/\)|/mechs/[^>\n]*>X-Mech directory')
                self.assertNotRegex(source, rf"(?i)\ball {count_pattern}\s*(?:Mechs?\b|members\b|&rarr;)")
                self.assertNotRegex(source, rf"(?i)\b(?:fleet|suite) of {count_pattern}\b(?! corpus projects)")
                if filename in recent_pages:
                    self.assertIn("[recent additions across the corpus catalogues](/mechs/#recent-additions)", source)

    def test_every_judged_site_is_linked_wherever_the_suite_is_listed(self):
        # #404, #425, #476: a Mech the table judges as a website has that site in
        # its graph entry, and no list of the suite links its repository instead.
        mechs = dict(re.findall(r'^\s+(\w+): \{ key: "\w+".*?\bsite: "([^"]*)"', self.fragment, re.M))
        self.assertEqual(set(mechs), self.names)
        def between(text, start, end):
            begin = text.index(start)
            stop = text.find(end, begin + len(start))
            return text[begin:stop if stop >= 0 else len(text)]
        surfaces = {
            "directory": section(self.render(), 'id="projects"', "</nav>"),
            "footer": between((ROOT / "_includes/footer.html").read_text(), '<p class="footer-family">', "</p>"),
            "index.md": between((ROOT / "index.md").read_text(), "Autonomous Knowledge Factories", "\n### "),
            "research.md": (ROOT / "research.md").read_text(),
        }
        for page in ("culturemech.md", "communitymech.md", "mediaingredientmech.md", "microgrowagents.md"):
            surfaces[page] = between((ROOT / page).read_text(), "## Related Tools", "\n## ")
        for name, entry in self.features["mechs"].items():
            repo = entry["repository"].rstrip("/").rsplit("/", 1)[1]
            with self.subTest(mech=name):
                if entry.get("site") is None:
                    self.assertEqual(mechs[name], "")
                    continue
                self.assertTrue(mechs[name] and entry["site"].lower().startswith(mechs[name].lower()),
                                f"{name}: MECHS site {mechs[name]!r} does not lead to {entry['site']}")
                for where, text in surfaces.items():
                    self.assertIsNone(re.search(rf'https://github\.com/CultureBotAI/{re.escape(repo)}/?[)"]', text, re.I),
                                      f"{where} links {name}'s repository instead of its site")

    def test_a_mech_without_a_site_renders_end_to_end(self):
        # #383: DUFMech had no website until October 5, 2026.
        changed = self.without_site()
        validate_site_features(changed, self.names)
        page = self.render(changed)
        directory = section(page, 'id="projects"', "</nav>")
        self.assertIn(f'<a href="{changed["mechs"]["DUFMech"]["repository"]}">DUFMech</a>', directory)
        table = section(page, '<table class="fleet-site">', "</table>")
        columns = site_feature_columns(changed)
        row = next(r for r in self.body_rows(table) if ">DUFMech</th>" in r)
        self.assertEqual(row.count("<td"), 1)
        self.assertIn(f'colspan="{len(columns)}" class="{NO_SITE} {GROUP_START}"', row)
        self.assertNotIn('role="img"', row)
        # One fewer than the table's published sites, whatever that count is (#404).
        published = sum(m.get("site") is not None for m in self.features["mechs"].values()) - 1
        self.assertIn(f"across all {number_word(published + len(project_sites()))} public sites", page)
        self.assertIn(f"of {published + len(project_sites())} sites", table.split("<tfoot>")[1])
        notes = section(page, '<details class="fleet-site-notes">', "</details>")
        self.assertIn("<h4>DUFMech</h4><p>No published website yet.</p>", notes)

    def test_a_mech_without_a_site_rejects_a_swapped_repository(self):
        changed = self.without_site("DUFMech")
        duf = changed["mechs"]["DUFMech"]
        trait = changed["mechs"]["TraitMech"]
        duf["repository"], trait["repository"] = trait["repository"], duf["repository"]
        with self.assertRaisesRegex(ValueError, "canonical public repository"):
            self.render(changed)

    def test_a_mech_without_a_site_can_record_a_deployment_judged_not_a_website(self):
        # #409: the update check then reports only a later deployment; the page
        # still shows the entry's note as its one cell.
        changed = self.without_site()
        changed["mechs"]["DUFMech"].update(deployed_revision="9d7a87f74786813fcdf65801bdf940d79cc7a56e",
                                           note="GitHub Pages serves only a placeholder page.")
        validate_site_features(changed, self.names)
        table = self.table(changed)
        row = next(r for r in self.body_rows(table) if ">DUFMech</th>" in r)
        self.assertEqual(row.count("<td"), 1)
        notes = section(self.render(changed), '<details class="fleet-site-notes">', "</details>")
        self.assertIn("<h4>DUFMech</h4><p>GitHub Pages serves only a placeholder page.</p>", notes)

    def test_missing_or_invented_entries_fail_closed(self):
        name = next(n for n, m in self.features["mechs"].items() if m.get("site"))
        other = next(n for n, m in self.features["mechs"].items() if m.get("site") and n != name)
        key = next(iter(self.features["catalogue"]))
        extra_mech = lambda f: f["mechs"].__setitem__("PhantomMech", deepcopy(f["mechs"][name]))
        for case, (change, message) in enumerate([
            (lambda f: f["mechs"][name]["features"].pop(key), "every site feature"),
            (lambda f: f["mechs"][name]["features"].__setitem__("invented", {"status": "present", "note": "x", "url": "https://x"}), "every site feature"),
            (lambda f: f["mechs"][name]["features"][key].update(status="maybe"), "unknown status"),
            (lambda f: f["mechs"][name]["features"][key].update(note=" "), "needs a note"),
            (lambda f: f["mechs"][name]["features"][key].update(note=None), "needs a note"),
            (lambda f: f["mechs"][name]["features"][key].update(note=0), "needs a note"),
            (lambda f: f["mechs"][name]["features"][key].update(url="http://example.org"), "https evidence"),
            (lambda f: f["mechs"][name].update(site="http://example.org/"), "https URL"),
            (lambda f: f["mechs"][name].update(site=["https://example.org/"]), "https URL"),
            # #439: the update check's rule, which reads the site.
            (lambda f: f["mechs"][name].update(site="https://"), "https URL"),
            (lambda f: f["mechs"][name].update(site="https://example.org/a b/"), "https URL"),
            (lambda f: f["mechs"][name].update(site="https://example.org/a/ "), "https URL"),
            (lambda f: f["mechs"][name].pop("repository"), "repository"),
            (lambda f: f["mechs"][name].update(repository=None), "repository"),
            (lambda f: f["mechs"][name].update(repository=["https://github.com/CultureBotAI/AMech"]), "repository"),
            (lambda f: f["mechs"][name].update(repository="https://github.com/CultureBotAI"), "repository"),
            (lambda f: f["mechs"][name].update(repository="https://example.org/CultureBotAI/AMech"), "repository"),
            (lambda f: f["mechs"][name].update(deployed_revision="f23f307"), "deployed_revision"),
            (lambda f: f["mechs"][name].pop("deployed_revision"), "deployed_revision"),
            (lambda f: f["mechs"][name].update(features=None), "every site feature"),
            (lambda f: f["mechs"].pop(name), "every suite Mech"),
            (extra_mech, "every suite Mech"),
            (lambda f: f["groups"][0]["features"].pop(), "exactly once"),
            (lambda f: f["groups"][1]["features"].append(f["groups"][0]["features"][0]), "exactly once"),
            (lambda f: f["catalogue"][key].update(definition=""), "label and a definition"),
            (lambda f: f["catalogue"][key].update(criteria=" "), "empty criteria"),
            (lambda f: f.update(scope=""), "scope"),
            # Each site-less case keeps the replaced Mech's repository, so it is
            # invalid in exactly one way whatever order the checks run in (#421).
            (lambda f: f["mechs"].__setitem__(other, {"site": None, "note": "x", "repository": f["mechs"][other]["repository"],
                                                      "features": deepcopy(f["mechs"][name]["features"])}), "no feature verdicts"),
            (lambda f: f["mechs"].__setitem__(other, {"site": None, "note": None, "repository": f["mechs"][other]["repository"]}),
             "needs a note"),
            # #410: the update check needs the repository of a Mech without a site.
            (lambda f: f["mechs"].__setitem__(other, {"site": None, "note": "x"}), "repository must be"),
            (lambda f: f["mechs"].__setitem__(other, {"site": None, "note": "x", "repository": "https://example.org/x"}),
             "repository must be"),
            # #409: a deployment judged not to be a website is recorded as a full SHA.
            (lambda f: f["mechs"].__setitem__(other, {"site": None, "note": "x", "repository": f["mechs"][other]["repository"],
                                                      "deployed_revision": "f23f307"}), "deployment judged"),
            (lambda f: f["mechs"].__setitem__(other, {"site": None, "note": "x", "repository": f["mechs"][other]["repository"],
                                                      "deployed_revision": None}), "deployment judged"),
        ]):
            with self.subTest(case=case, message=message):
                changed = deepcopy(self.features)
                change(changed)
                with self.assertRaisesRegex(ValueError, message):
                    validate_site_features(changed, self.names)

    def test_notes_are_escaped_into_the_tooltip_and_the_list(self):
        changed = deepcopy(self.features)
        name = next(n for n, m in changed["mechs"].items() if m.get("site"))
        key = next(iter(changed["catalogue"]))
        changed["mechs"][name]["features"][key]["note"] = 'A "quoted" <b>note</b>'
        row = site_feature_rows(changed, [name])
        self.assertIn("&quot;quoted&quot; &lt;b&gt;note&lt;/b&gt;", row)
        notes = section(self.render(changed), '<details class="fleet-site-notes">', "</details>")
        self.assertIn("&quot;quoted&quot; &lt;b&gt;note&lt;/b&gt;", notes)
        self.assertNotIn("<b>note</b>", row + notes)

    def test_totals_show_present_counts_and_account_for_every_site(self):
        # #387, #374: the visible number, and a tooltip naming every status.
        foot = self.table().split("<tfoot>", 1)[1]
        cells = re.findall(r'<td[^>]* title="([^"]*)" aria-label="[^"]*">(\d+)</td>', foot)
        sites = self.published() + list(project_sites().values())
        columns = site_feature_columns(self.features)
        self.assertEqual(len(cells), len(columns))
        for (title, shown), (_, key) in zip(cells, columns):
            count = {s: sum(m["features"][key]["status"] == s for m in sites) for s in SITE_STATUSES}
            self.assertEqual(int(shown), count["present"])
            expected = f'{self.features["catalogue"][key]["label"]}: present on {count["present"]} of {len(sites)} sites'
            expected += "".join(f", {SITE_STATUSES[s][1]} on {count[s]}"
                                for s in ("partial", "missing", "not_applicable", "unknown") if count[s])
            self.assertEqual(title, escape(expected, quote=True))
            self.assertEqual(sum(count.values()), len(sites))

    def test_the_key_lists_exactly_the_statuses_in_use(self):
        # #388: which statuses, in order, each with its own marker.
        def expected(features):
            used = {v["status"] for m in self.published(features) for v in m["features"].values()}
            return "".join(f'<span><i class="{SITE_STATUSES[s][0]}"></i>{escape(SITE_KEY[s])}</span>'
                           for s in SITE_STATUSES if s in used)
        self.assertEqual(site_feature_key(self.features), expected(self.features))
        changed = deepcopy(self.features)
        for mech in self.published(changed):
            for verdict in mech["features"].values():
                if verdict["status"] == "not_applicable":
                    verdict["status"] = "missing"
        first = self.published(changed)[0]
        next(iter(first["features"].values()))["status"] = "unknown"
        key = site_feature_key(changed)
        self.assertEqual(key, expected(changed))
        self.assertIn('<i class="u"></i>not verified', key)
        self.assertNotIn('class="na"', key)

    def test_every_verdict_is_readable_without_hovering(self):
        # #384: each list item is that verdict's own label, status, note and link.
        page = self.render()
        notes = section(page, '<details class="fleet-site-notes">', "</details>")
        columns = site_feature_columns(self.features)
        blocks = re.findall(r'<h4><a href="([^"]*)">([^<]*)</a></h4>(?:<p>.*?</p>)?<ul>(.*?)</ul>', notes, re.S)
        extra = project_sites()
        self.assertEqual([name for _, name, _ in blocks],
                         [name for name in self.order if self.features["mechs"][name].get("site")] + sorted(extra))
        for site, name, items in blocks:
            mech = (extra | self.features["mechs"])[name]
            self.assertEqual(site, escape(mech["site"], quote=True))
            expected = [f'<b>{escape(self.features["catalogue"][key]["label"])}</b> '
                        f'<span>{escape(SITE_STATUSES[mech["features"][key]["status"]][1])}</span>: '
                        f'{escape(mech["features"][key]["note"].strip())} '
                        f'<a href="{escape(mech["features"][key]["url"], quote=True)}">Evidence</a>'
                        for _, key in columns]
            self.assertEqual(re.findall(r"<li>(.*?)</li>", items, re.S), expected)

    def test_feature_definitions_and_criteria_are_visible(self):
        # #376, #368: definitions and criteria are text, not only tooltips.
        notes = section(self.render(), '<details class="fleet-site-notes">', "</details>")
        for _, key in site_feature_columns(self.features):
            entry = self.features["catalogue"][key]
            dd = escape(entry["definition"]) + (f' {escape(entry["criteria"])}' if entry.get("criteria") else "")
            self.assertIn(f'<dt>{escape(entry["label"])}</dt><dd>{dd}</dd>', notes)

    def test_the_table_states_its_own_check_date(self):
        # #366: the table's sentence, not the card paragraph's "checked on".
        def sentence(day):
            return f"The {day:%B} {day.day}, {day.year} baseline"
        day = datetime.date.fromisoformat(self.features["checked_on"])
        self.assertIn(sentence(day), self.render())
        moved = deepcopy(self.features)
        moved["checked_on"] = "2026-11-02"
        for mech in moved["mechs"].values():
            mech.pop("checked_on", None)
            mech.pop("scope", None)
        page = self.render(moved)
        self.assertIn(sentence(datetime.date(2026, 11, 2)), page)
        self.assertNotIn(sentence(day), page)

    def test_baseline_method_is_visible_without_inventing_a_recheck(self):
        baseline = deepcopy(self.features)
        for mech in baseline["mechs"].values():
            mech.pop("checked_on", None)
            mech.pop("scope", None)
        page = self.render(baseline)
        self.assertIn(escape(baseline["scope"].strip()), page)
        self.assertIn("<h4>Baseline audit</h4>", page)
        self.assertNotIn("Site-specific rechecks:", page)
        self.assertEqual(page.count("Site-specific check on"), len(project_sites()))

    def test_duf_recheck_is_dated_without_redating_other_sites_or_changing_verdicts(self):
        changed = deepcopy(self.features)
        for mech in changed["mechs"].values():
            mech.pop("checked_on", None)
            mech.pop("scope", None)
        unchanged = deepcopy(changed)
        later = datetime.date.fromisoformat(changed["checked_on"]) + datetime.timedelta(days=2)
        day = later.strftime("%B %-d, %Y")
        duf = changed["mechs"]["DUFMech"]
        duf.update(checked_on=later.isoformat(), scope='DUF-only <browser> checks; no other sites rechecked.',
                   deployed_revision="a" * 40)
        page = self.render(changed)
        self.assertIn(f"Site-specific rechecks: DUFMech ({day}).", page)
        self.assertIn("Other sites retain the baseline audit date and method.", page)
        notes = section(page, '<details class="fleet-site-notes">', "</details>")
        self.assertEqual(notes.count("Site-specific check on"), 1 + len(project_sites()))
        self.assertIn(f"Site-specific check on {day}", notes)
        self.assertIn("DUF-only &lt;browser&gt; checks; no other sites rechecked.", notes)
        self.assertIn(f'{duf["repository"]}/tree/{"a" * 40}', notes)
        self.assertEqual(self.table(changed), self.table(unchanged))
        self.assertEqual(changed["checked_on"], unchanged["checked_on"])
        for name, mech in unchanged["mechs"].items():
            if name != "DUFMech":
                self.assertEqual(changed["mechs"][name], mech)

    def test_per_site_check_requires_valid_date_scope_and_deployment(self):
        for value in (None, "", "2026-02-30", "20261007", 20261007, ["2026-10-07"]):
            with self.subTest(date=value):
                changed = deepcopy(self.features)
                changed["mechs"]["DUFMech"].update(checked_on=value, scope="Test scope")
                with self.assertRaisesRegex(ValueError, "checked_on"):
                    validate_site_features(changed, self.names)
        for scope in (None, "", " ", 17, ["Test scope"]):
            with self.subTest(scope=scope):
                changed = deepcopy(self.features)
                changed["mechs"]["DUFMech"].update(checked_on=changed["checked_on"], scope=scope)
                with self.assertRaisesRegex(ValueError, "own scope"):
                    validate_site_features(changed, self.names)
        changed = deepcopy(self.features)
        duf = changed["mechs"]["DUFMech"]
        duf.update(scope="Scope without a date")
        duf.pop("checked_on", None)
        with self.assertRaisesRegex(ValueError, "checked_on"):
            validate_site_features(changed, self.names)
        earlier = datetime.date.fromisoformat(changed["checked_on"]) - datetime.timedelta(days=1)
        duf["checked_on"] = earlier.isoformat()
        with self.assertRaisesRegex(ValueError, "predate"):
            validate_site_features(changed, self.names)
        duf["checked_on"] = changed["checked_on"]
        duf.pop("deployed_revision")
        with self.assertRaisesRegex(ValueError, "deployed_revision"):
            validate_site_features(changed, self.names)
        changed = self.without_site()
        changed["mechs"]["DUFMech"].update(checked_on=changed["checked_on"], scope="No website")
        with self.assertRaisesRegex(ValueError, "published site"):
            validate_site_features(changed, self.names)

    def test_baseline_dates_are_canonical_iso_strings(self):
        for value in (None, "", "2026-02-30", "20261005", 20261005):
            with self.subTest(date=value):
                changed = deepcopy(self.features)
                changed["checked_on"] = value
                with self.assertRaisesRegex(ValueError, "checked_on"):
                    validate_site_features(changed, self.names)

    def test_duf_schema_prose_uses_the_website_verdict_not_membership(self):
        for status, (_, label) in SITE_STATUSES.items():
            with self.subTest(status=status):
                changed = deepcopy(self.features)
                changed["mechs"]["DUFMech"]["features"]["schema_docs"].update(
                    status=status, url="https://example.org/duf/schema", note="Synthetic schema verdict.")
                page = self.render(changed)
                self.assertIn("The website audit records DUFMech's schema documentation as "
                              f'<a href="https://example.org/duf/schema">{label}</a>.', page)
                self.assertNotIn("DUFMech's worklist has no schema", page)
        self.assertIn("There is no website feature verdict for DUFMech's schema documentation.",
                      self.render(self.without_site()))


if __name__ == "__main__":
    unittest.main()
