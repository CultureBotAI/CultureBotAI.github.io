import json
import os
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]


class TreeDirectoryTests(unittest.TestCase):
    def test_directory_covers_every_public_project(self):
        projects = json.loads((ROOT / "_data/mech_trees.json").read_text(encoding="utf-8"))
        members = json.loads((ROOT / "_fleet/data/manifest.json").read_text(encoding="utf-8"))["mechs"]
        names = [project["name"] for project in projects]
        self.assertEqual(names, sorted(set(members) | {"GapMech", "ScaleupMech"}, key=str.casefold))
        for project in projects:
            with self.subTest(project=project["name"]):
                self.assertTrue(project["grouping"].strip())
                self.assertIsInstance(project["published"], bool)
                self.assertIsInstance(project.get("empty", False), bool)
                if "catalogue" in project:
                    self.assertFalse(project["published"])
                    self.assertNotIn("tree", project)
                    self.assertNotIn("pr", project)
                    self.assertEqual(project["catalogue"], f"https://culturebotai.github.io/{project['name']}/records/")
                    continue
                self.assertIs(type(project["pr"]), int)
                self.assertGreater(project["pr"], 0)
                links = [project["tree"]]
                repo = urlsplit(project["tree"]).path.split("/")[1]
                self.assertEqual(repo.casefold(), project["name"].casefold())
                if "subset" in project:
                    self.assertTrue(project["subset"]["label"].strip())
                    self.assertNotEqual(project["subset"]["url"], project["tree"])
                    links.append(project["subset"]["url"])
                for url in links:
                    parsed = urlsplit(url)
                    self.assertEqual((parsed.scheme, parsed.netloc), ("https", "culturebotai.github.io"))
                    parts = parsed.path.strip("/").split("/")
                    self.assertEqual(parts[0], repo)
                    self.assertGreater(len(parts), 1)
                    self.assertTrue(all(part not in {"", ".", ".."} for part in parts))

    def test_directory_is_linked_from_the_generated_hub(self):
        self.assertIn("](/mechs/trees/){: .tree-directory-navigation}", (ROOT / "mechs.md").read_text(encoding="utf-8"))
        self.assertIn("permalink: /mechs/trees/", (ROOT / "mech-trees.md").read_text(encoding="utf-8"))

    @unittest.skipUnless(os.environ.get("BUILT_SITE"), "requires the Jekyll build")
    def test_footer_links_every_project_on_hub_and_map(self):
        names = json.loads((ROOT / "_fleet/data/manifest.json").read_text())["mechs"]
        local = {"CultureMech", "CommunityMech", "MediaIngredientMech"}
        expected = []
        for name in sorted(names, key=str.casefold):
            repo = name.lower() if name == "ProteinTraitsMech" else name
            url = f"/{name.lower()}/" if name in local else f"https://culturebotai.github.io/{repo}/"
            expected.append((url, name))
        for path in ("mechs/index.html", "mechs/map/index.html"):
            html = (Path(os.environ["BUILT_SITE"]) / path).read_text()
            footer = html.split('<p class="footer-family">', 1)[1].split('</p>', 1)[0]
            self.assertEqual(re.findall(r'<a href="([^"]+)">(\w+Mech)</a>', footer), expected, path)

    @unittest.skipUnless(os.environ.get("BUILT_SITE"), "requires the Jekyll build")
    def test_published_actions_in_rendered_html(self):
        site = Path(os.environ["BUILT_SITE"])
        hub = (site / "mechs/index.html").read_text(encoding="utf-8")
        html = (site / "mechs/trees/index.html").read_text(encoding="utf-8")
        parent_nav = re.findall(r'<nav\b[^>]*\saria-label="Parent directory"[^>]*>.*?</nav>', html, re.S)
        self.assertEqual(len(parent_nav), 1)
        for document, label, target in (
            (hub, "Browse the Mech tree directory", "/mechs/trees/"),
            (parent_nav[0], "Back to X-Mech directory", "/mechs/"),
        ):
            with self.subTest(label=label):
                anchors = re.findall(rf"<a\b[^>]*>{re.escape(label)}</a>", document)
                self.assertEqual(len(anchors), 1)
                link = ElementTree.fromstring(anchors[0])
                self.assertEqual(link.get("href"), target)
                self.assertIn("tree-directory-navigation", link.get("class", "").split())
        lists = re.findall(r'<ul\b[^>]*\sclass="mech-tree-directory"[^>]*>.*?</ul>', html, re.S)
        self.assertEqual(len(lists), 1)
        directory = ElementTree.fromstring(lists[0])
        self.assertEqual(directory.get("role"), "list")
        projects = json.loads((ROOT / "_data/mech_trees.json").read_text(encoding="utf-8"))
        self.assertEqual([row.findtext("h2") for row in directory], [p["name"] for p in projects])
        for row, project in zip(directory, projects):
            with self.subTest(project=project["name"]):
                name = project["name"]
                self.assertEqual("The registry currently has no entries." in row.findtext("p"),
                                 project.get("empty", False))
                repo = urlsplit(project.get("tree") or project["catalogue"]).path.split("/")[1]
                if "catalogue" in project:
                    expected = [(project["catalogue"], f"Browse {name} catalogue")]
                elif project["published"]:
                    expected = [(project["tree"], f"Open {name} tree")]
                else:
                    expected = [
                        (f"https://culturebotai.github.io/{repo}/", f"{name} site"),
                        (f'https://github.com/CultureBotAI/{repo}/pull/{project["pr"]}', f"{name} rollout PR"),
                    ]
                if "subset" in project:
                    subset = project["subset"]
                    expected.append((subset["url"], subset["label"]))
                links = [(a.get("href"), a.get("aria-label", " ".join("".join(a.itertext()).split())))
                         for a in row.iter("a")]
                self.assertCountEqual(links, expected)
                self.assertEqual(len({href for href, _ in links}), len(links))
                self.assertEqual(len({label for _, label in links}), len(links))
