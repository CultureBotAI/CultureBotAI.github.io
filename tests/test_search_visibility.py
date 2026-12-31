"""Check reader-visible destinations, the search audit and production discovery files."""

from email.message import Message
import importlib.util
from unittest.mock import MagicMock, patch
import json
import os
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "xmech_audit", ROOT / ".claude/skills/xmech-search-visibility/scripts/audit.py"
)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
PROJECTS = json.loads((ROOT / "_data/mech_discovery.json").read_text())


class SearchTests(unittest.TestCase):
    def test_reviewed_project_urls(self):
        routes = audit.urls()
        expected = {n: r["home"] for n, r in routes.items() if n != "X-Mech"}
        self.assertEqual(len(PROJECTS), len(expected))
        self.assertEqual({r["name"]: r["url"] for r in PROJECTS}, expected)
        self.assertEqual(len({r["description"] for r in PROJECTS}), len(expected))
        for project in PROJECTS:
            self.assertRegex(project["name"], r"^[A-Za-z0-9]+Mech$")
            self.assertRegex(
                project["url"], r"^https://culturebotai\.github\.io/[a-zA-Z0-9./-]+$"
            )
            self.assertTrue(40 < len(project["description"]) < 200)
            self.assertNotRegex(project["description"], r"[\n<>]")

    def test_audit_distinguishes_html_and_inline_graphs(self):
        sample = b"""<head><title>A &amp; B</title><link rel="CANONICAL" href="/one">
        <script type="application/ld+json">{"@graph":[{"@type":"CollectionPage"}]}</script>
        </head><body><svg><title>Chart</title></svg><h1>Overview</h1>
        <a href="#x">Section</a><a href="/details">Read</a></body>"""
        m = audit.examine(sample, "https://example.org/", "noindex")
        self.assertEqual(m["title"], "A & B")
        self.assertEqual(m["links"], 1)
        self.assertEqual(m["canonical"], ["/one"])
        self.assertEqual(m["types"], ["CollectionPage"])
        self.assertTrue(m["blocked"])
        self.assertTrue(
            audit.examine(sample.replace(b'"@graph"', b"bad"), "")["invalid"]
        )

    def test_native_metadata_matches_and_does_not_leak(self):
        home = audit.HOST + "/DemoMech/"
        tags = f"""<title>A &amp; B</title><link rel="canonical" href="{home}">
        <meta name="description" content="Summary">
        <meta property="og:type" content="website">
        <meta property="og:url" content="{home}">
        <meta property="og:title" content="A &amp; B">
        <meta property="og:description" content="Summary">"""
        data = {
            "@type": "CollectionPage",
            "name": "A & B",
            "description": "Summary",
            "url": home,
        }

        def check(head, items, landing=True):
            raw = f'<head>{head}<script type="application/ld+json">{json.dumps(items)}</script></head><body><h1>Index</h1></body>'
            return audit.examine(raw.encode(), home, home=home, landing=landing)[
                "identity_findings"
            ]

        self.assertEqual(
            check(tags, {"@graph": [data, {"@type": "WebSite", "url": home}]}), []
        )
        self.assertTrue(check(tags, [data, data]))
        self.assertTrue(check(tags, {**data, "description": "Stale"}))
        self.assertTrue(check(tags.replace("Summary", "Wrong", 1), data))
        self.assertTrue(check(tags.replace("og:title", "other"), data))
        self.assertTrue(
            check(tags + f'<meta property="og:url" content="{home}">', data)
        )
        self.assertTrue(check(tags, data, False))
        self.assertTrue(check("", data, False))
        self.assertEqual(
            check(
                "", {**data, "url": home + "tree/", "isPartOf": {"url": home}}, False
            ),
            [],
        )

    def test_strict_response_checks_and_hub_exemption(self):
        url = audit.HOST + "/ExampleMech/"
        group = {"home": url, "sitemap": url + "sitemap.xml"}
        body = f"""<head><title>Example</title><link rel="canonical" href="{url}">
        <meta name="description" content="Demo"><meta property="og:description" content="Demo">
        <meta property="og:title" content="Example"><meta property="og:url" content="{url}">
        <meta property="og:type" content="website">
        <script type="application/ld+json">{{"@type":"WebPage","name":"Example","description":"Demo","url":"{url}"}}</script>
        </head><body><h1>Example</h1></body>""".encode()
        cases = [
            ("ExampleMech", url, "", True, False),
            ("ExampleMech", url + "other/", "", True, True),
            ("ExampleMech", url, "noindex", True, True),
            ("ExampleMech", url, "noindex", False, False),
            ("X-Mech", url, "", True, False),
        ]
        policy = MagicMock()
        policy.can_fetch.return_value = True
        with (
            patch.object(audit.time, "sleep"),
            patch("builtins.print"),
        ):
            for name, final, header, strict, failure in cases:
                raw = body if name != "X-Mech" else b"<h1>Hub</h1>"
                responses = [(raw, final, header), (b"<urlset/>", group["sitemap"], "")]
                with (
                    self.subTest(name=name, final=final, header=header, strict=strict),
                    TemporaryDirectory() as folder,
                    patch.object(audit, "fetch", side_effect=responses),
                ):
                    self.assertEqual(
                        audit.scan(
                            name,
                            group,
                            Path(folder),
                            policy,
                            False,
                            verify_native=strict,
                        ),
                        failure,
                    )
                    saved = json.loads((Path(folder) / name / "audit.json").read_text())
                    self.assertEqual(saved["home"]["status"], 200)
                    self.assertEqual(
                        bool(saved["home"]["identity_findings"]),
                        bool(header or final != url),
                    )

    def test_unpublished_trees(self):
        self.assertEqual(audit.browsing_url({"published": False, "tree": "draft"}), "")
        self.assertEqual(audit.browsing_url({"published": True, "tree": "  "}), "")
        self.assertEqual(
            audit.browsing_url(
                {"published": True, "tree": "", "catalogue": "fallback"}
            ),
            "fallback",
        )
        self.assertEqual(
            audit.browsing_url(
                {"published": True, "tree": "ok", "catalogue": "fallback"}
            ),
            "ok",
        )

    def test_repeated_index_controls(self):
        url = audit.HOST + "/mechs/"
        response = MagicMock()
        response.headers = Message()
        response.headers.add_header("X-Robots-Tag", "index")
        response.headers.add_header("X-Robots-Tag", "noindex")
        response.url = url
        response.read.return_value = b"<head></head>"
        with patch.object(audit, "build_opener") as build:
            build.return_value.open.return_value.__enter__.return_value = response
            self.assertTrue(audit.examine(*audit.fetch(url))["blocked"])
        for agent in ("robots", "googlebot", "bingbot", "oai-searchbot"):
            html = f'<meta name="{agent}" content="noindex"><meta name="{agent}" content="follow">'
            self.assertTrue(audit.examine(html.encode(), url)["blocked"])

    def test_metadata_guard(self):
        for response in ("https://example.org/", "http://culturebotai.github.io/"):
            with self.assertRaises(ValueError):
                audit.fetch(response)


@unittest.skipUnless(os.environ.get("BUILT_SITE"), "requires production Jekyll output")
class ProductionSearchTests(unittest.TestCase):
    def setUp(self):
        self.site = Path(os.environ["BUILT_SITE"])

    def test_sitemaps_and_guides(self):
        host = audit.HOST
        urls = [
            v[k]
            for name, v in audit.urls().items()
            if name != "X-Mech"
            for k in ("home", "tree")
            if k in v
        ]
        locs = [
            n.text
            for n in ElementTree.parse(self.site / "mech-sitemap.xml").findall(
                ".//{*}loc"
            )
        ]
        self.assertCountEqual(locs, urls)
        self.assertEqual(len(locs), len(set(locs)))
        robots = (self.site / "robots.txt").read_text()
        for name in ("sitemap.xml", "mech-sitemap.xml"):
            self.assertIn("Sitemap: " + host + "/" + name, robots)
        default = ElementTree.parse(self.site / "sitemap.xml")
        self.assertIn(host + "/mechs/", {n.text for n in default.findall(".//{*}loc")})
        self.assertEqual(
            json.loads((self.site / "mechs/projects.json").read_text()), PROJECTS
        )
        guide = (self.site / "llms.txt").read_text()
        for row in PROJECTS:
            self.assertIn(f"[{row['name']}]({row['url']}): {row['description']}", guide)

    def test_initial_html(self):
        for route in ("mechs", "mechs/map", "mechs/trees", "knowledge-gaps"):
            with self.subTest(route=route):
                url = f"{audit.HOST}/{route}/"
                html = (self.site / route / "index.html").read_bytes()
                doc = audit.Document()
                doc.feed(html.decode())
                fields = audit.examine(html, url)
                self.assertEqual(fields["canonical"], [url])
                self.assertEqual(fields["og"], url)
                self.assertTrue(fields["title"] and fields["description"])
                self.assertFalse(fields["invalid"] or fields["blocked"])
                self.assertFalse(
                    {"FAQPage", "ScholarlyArticle", "BreadcrumbList"}
                    & set(fields["types"])
                )
                self.assertNotIn("twitter:site", doc.meta)
                if route == "mechs":
                    for link in ("/llms.txt", "/mechs/projects.json"):
                        self.assertIn(link, doc.links)
                    collections = [
                        v for v in doc.ld if v.get("@type") == "CollectionPage"
                    ]
                    self.assertEqual(len(collections), 1)
                    data = collections[0]["mainEntity"]
                    self.assertEqual(data["numberOfItems"], len(PROJECTS))
                    self.assertEqual(
                        data["itemListElement"],
                        [
                            {
                                "@type": "ListItem",
                                "position": i,
                                "name": p["name"],
                                "url": p["url"],
                            }
                            for i, p in enumerate(PROJECTS, 1)
                        ],
                    )
                    for row in PROJECTS:
                        self.assertIn(row["url"], doc.links)
