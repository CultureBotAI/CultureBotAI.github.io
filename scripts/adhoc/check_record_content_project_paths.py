"""Exercise built record-content browsers under their GitHub Pages project paths, 2026-12-12.

For fleet issue #663. Pass candidate worktrees with built output, or the staged EdgeMech
site with --edge. Requires Python, PyYAML, Playwright and an installed Chrome. Serves
public artifacts on loopback and prints the verified route and corpus count for each.
"""

import argparse
import json
import runpy
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check_table(origin, name, repo, source, keys):
    native = runpy.run_path(str(repo / "scripts/adhoc/profile_record_content.py"))
    rows = native["source_features"](repo / "data" / source)
    url = f"{origin}/{name}/index.html"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for width in (1280, 320):
            page = browser.new_page(viewport={"width": width, "height": 850})
            native["exercise"](page, url, rows, keys)
            assert urlsplit(page.url).path == f"/{name}/index.html"
            page.close()
        static = browser.new_page(java_script_enabled=False)
        static.goto(url)
        links = static.locator("[data-record] th a[href]")
        expect(links).to_have_count(len(rows))
        links.first.click()
        assert urlsplit(static.url).path.startswith(f"/{name}/records/")
        browser.close()
    print(
        f"{name}: {len(rows)} rows, desktop/mobile native acceptance and static detail navigation"
    )


def check_community(origin, repo):
    native = runpy.run_path(str(repo / "scripts/adhoc/check_browser_content.py"))
    vectors = native["check"](repo / "docs")
    native["browser_check"](origin + "/CommunityMech/browser.html", vectors)
    print(
        f"CommunityMech: {len(vectors)} rows, desktop/mobile native acceptance and static detail navigation"
    )


def check_culture(origin, repo):
    url = origin + "/CultureMech/app/browser.html?content-citations=present"
    rows = json.loads((repo / "app/recipes.json").read_text())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 390, "height": 840})
        page.goto(url)
        keys = page.evaluate(
            "window.culturemechContentProfile.features.map(feature => feature.key)"
        )
        index = keys.index("citations")
        expected = {
            row["html_page"] for row in rows if row["content_vector"][index] == "+"
        }
        assert expected, "expected a nonempty publication-tag cohort"
        links = page.locator(".result-item .result-title")
        expect(links).to_have_count(len(expected))
        assert set(links.evaluate_all("links => links.map(a => a.pathname)")) == {
            "/CultureMech/pages/" + path for path in expected
        }
        expect(
            page.locator(
                '.result-item [data-feature="citations"][data-state="present"]'
            )
        ).to_have_count(len(expected))
        links.first.click()
        assert urlsplit(page.url).path.startswith("/CultureMech/pages/normalized/")
        page.go_back()
        expect(links).to_have_count(len(expected))
        static = browser.new_page(java_script_enabled=False)
        static.goto(url)
        assert (
            static.locator("noscript a").get_attribute("href")
            == "../pages/normalized/index.html"
        )
        assert (
            static.locator("noscript a").evaluate("a => a.pathname")
            == "/CultureMech/pages/normalized/index.html"
        )
        browser.close()
    print(
        f"CultureMech: all {len(expected)} publication-tag matches, detail and back, static-index route"
    )


def check_edge(origin, site):
    data = json.loads((site / "sample.json").read_text())
    rows = data["records"]
    keys = [feature["key"] for feature in data["content_profile"]["features"]]
    index = keys.index("review")
    expected = sum(row["content"][index] == "?" for row in rows)
    url = origin + "/EdgeMech/"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 390, "height": 840})
        page.goto(url)
        control = page.locator('[data-content-filter="review"]')
        control.select_option("unassessed")
        expect(page.locator("#result-count")).to_contain_text(f"{expected:,} matching")
        expect(page.locator("#results tbody .mech-content-strip")).to_have_count(
            min(50, expected)
        )
        page.reload()
        expect(control).to_have_value("unassessed")
        static = browser.new_page(java_script_enabled=False)
        static.goto(url)
        static.get_by_role("link", name="Browse without JavaScript").click()
        static.wait_for_url("**/EdgeMech/catalogue/1.html")
        expect(static.locator("tbody .mech-content-strip")).to_have_count(
            min(100, len(rows))
        )
        browser.close()
    print(
        f"EdgeMech: {expected:,} unassessed matches, reload, and static catalogue navigation"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assay", "cofactor", "community", "culture", "edge"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if not any(vars(args).values()):
        parser.error("provide at least one candidate")
    with tempfile.TemporaryDirectory() as tmp:
        mounts = Path(tmp)
        for name, repo, output in (
            ("AssayMech", args.assay, "build/site"),
            ("CofactorMech", args.cofactor, "build/site"),
            ("CommunityMech", args.community, "docs"),
            ("EdgeMech", args.edge, "."),
        ):
            if repo:
                (mounts / name).symlink_to(
                    (repo / output).resolve(strict=True), target_is_directory=True
                )
        if args.culture:
            target = mounts / "CultureMech"
            target.mkdir()
            for name in ("app", "pages"):
                (target / name).symlink_to(
                    (args.culture / name).resolve(strict=True), target_is_directory=True
                )
        with ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(QuietHandler, directory=str(mounts))
        ) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            origin = f"http://127.0.0.1:{server.server_port}"
            try:
                if args.assay:
                    check_table(
                        origin,
                        "AssayMech",
                        args.assay,
                        "assays",
                        ("linked-records", "ontology", "publications", "licences"),
                    )
                if args.cofactor:
                    check_table(
                        origin,
                        "CofactorMech",
                        args.cofactor,
                        "cofactors",
                        ("linked-records", "publications", "gaps"),
                    )
                if args.community:
                    check_community(origin, args.community)
                if args.culture:
                    check_culture(origin, args.culture)
                if args.edge:
                    check_edge(origin, args.edge)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
