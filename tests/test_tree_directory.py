import json
import os
import unittest
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]


class TreeDirectoryTests(unittest.TestCase):
    def test_directory_covers_every_public_project(self):
        projects = json.loads((ROOT / "_data/mech_trees.json").read_text())
        members = json.loads((ROOT / "_fleet/data/manifest.json").read_text())["mechs"]
        names = [project["name"] for project in projects]
        self.assertEqual(names, sorted(set(members) | {"GapMech", "ScaleupMech"}, key=str.casefold))
        for project in projects:
            with self.subTest(project=project["name"]):
                self.assertTrue(project["grouping"].strip())
                self.assertIsInstance(project["published"], bool)
                self.assertGreater(project["pr"], 0)
                links = [project["tree"]]
                if "subset" in project:
                    self.assertTrue(project["subset"]["label"].strip())
                    links.append(project["subset"]["url"])
                for url in links:
                    parsed = urlsplit(url)
                    self.assertEqual((parsed.scheme, parsed.netloc), ("https", "culturebotai.github.io"))
                    self.assertEqual(parsed.path.split("/")[1].casefold(), project["name"].casefold())
                    self.assertGreater(len(parsed.path.split("/")), 2)

    def test_directory_is_linked_from_the_generated_hub(self):
        self.assertIn("](/mechs/trees/)", (ROOT / "mechs.md").read_text())
        self.assertIn("permalink: /mechs/trees/", (ROOT / "mech-trees.md").read_text())

    @unittest.skipUnless(os.environ.get("BUILT_SITE"), "requires the Jekyll build")
    def test_published_actions_in_rendered_html(self):
        site = Path(os.environ["BUILT_SITE"])
        hub = (site / "mechs/index.html").read_text()
        self.assertIn('href="/mechs/trees/"', hub)
        html = (site / "mechs/trees/index.html").read_text()
        start = html.index('<ul class="mech-tree-directory">')
        directory = ElementTree.fromstring(html[start:html.index("</ul>", start) + len("</ul>")])
        projects = json.loads((ROOT / "_data/mech_trees.json").read_text())
        self.assertEqual([row.findtext("h2") for row in directory], [p["name"] for p in projects])
        for row, project in zip(directory, projects):
            with self.subTest(project=project["name"]):
                links = {a.get("href") for a in row.iter("a")}
                expected = {project["tree"]} if project["published"] else {
                    f'https://github.com/CultureBotAI/{project["name"]}/pull/{project["pr"]}',
                    "/".join(project["tree"].split("/")[:4]) + "/",
                }
                if "subset" in project:
                    expected.add(project["subset"]["url"])
                self.assertEqual(links, expected)
