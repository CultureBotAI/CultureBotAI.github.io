"""Exercise built record-content browsers under their GitHub Pages project paths, 2026-12-12.

For fleet issue #663. Pass candidate worktrees with built output, or the staged EdgeMech
site with --edge. Requires Python, PyYAML, Playwright and an installed Chrome. Serves
public artifacts on loopback by default. Use --origin to check an existing deployment
against the same local source fixtures. Prints verified routes and corpus counts.
"""

import argparse
import hashlib
import json
import runpy
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def require_location(url, origin, path):
    current, expected = urlsplit(url), urlsplit(origin)

    def authority(parts):
        port = parts.port
        if port is None:
            port = {"http": 80, "https": 443}.get(parts.scheme)
        return parts.scheme, parts.hostname, port

    assert authority(current) == authority(expected), f"Unexpected origin for {url}, expected {origin}"
    assert current.path == path, f"Unexpected path for {url}, expected {path}"


def require_document(response, origin, path):
    assert response, f"No document response for {path}"
    require_location(response.url, origin, path)
    assert response.status == 200, f"{path} returned HTTP {response.status}"
    assert "text/html" in response.headers.get(
        "content-type", ""
    ), f"Expected HTML for {path}"


def follow_document(page, link, origin, path):
    require_location(link.evaluate("a => a.href"), origin, path)
    with page.expect_response(
        lambda r: r.request.is_navigation_request() and urlsplit(r.url).path == path
    ) as document:
        link.click(timeout=120000)
    require_document(document.value, origin, path)
    page.wait_for_load_state("domcontentloaded", timeout=120000)
    require_location(page.url, origin, path)


def prove_missing_document(page, origin, name):
    path = f"/{name}/records/absent-project-smoke-fixture/index.html"
    response = page.goto(origin + path)
    assert response and response.status == 404
    require_location(response.url, origin, path)
    require_location(page.url, origin, path)
    try:
        require_document(response, origin, path)
    except AssertionError as error:
        assert f"{path} returned HTTP 404" in str(error)
    else:
        raise AssertionError("The HTTP 404 passed the destination check")


def check_table(origin, name, repo, source, keys):
    native = runpy.run_path(str(repo / "scripts/adhoc/profile_record_content.py"))
    rows = native["source_features"](repo / "data" / source)
    url = f"{origin}/{name}/index.html"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for width in (1280, 320):
            page = browser.new_page(viewport={"width": width, "height": 850})
            native["exercise"](page, url, rows, keys)
            require_location(page.url, origin, f"/{name}/index.html")
            page.close()
        static = browser.new_page(java_script_enabled=False)
        require_document(static.goto(url), origin, urlsplit(url).path)
        links = static.locator("[data-record] th a[href]")
        expect(links).to_have_count(len(rows))
        first_id = static.locator("[data-record] th small").first.inner_text()
        title = links.first.inner_text()
        detail = links.first.evaluate("a => a.pathname")
        assert detail.startswith(f"/{name}/records/") and first_id in rows
        follow_document(static, links.first, origin, detail)
        expect(static.locator("h1")).to_have_text(title)
        expect(static.locator(".identifiers code").first).to_have_text(first_id)
        prove_missing_document(static, origin, name)
        browser.close()
    print(
        f"{name}: {len(rows)} rows, desktop/mobile native acceptance, static detail HTTP 200 with record ID and heading, expected-path HTTP 404 rejected"
    )


def check_community(origin, repo):
    native = runpy.run_path(str(repo / "scripts/adhoc/check_browser_content.py"))
    vectors = native["check"](repo / "docs")
    native["browser_check"](origin + "/CommunityMech/browser.html", vectors)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(java_script_enabled=False)
        url = origin + "/CommunityMech/browser.html"
        require_document(page.goto(url), origin, urlsplit(url).path)
        card = page.locator(".community-card").first
        record = card.get_attribute("data-id")
        assert record in vectors
        name = card.locator("h2").inner_text()
        follow_document(page, card, origin, "/CommunityMech/communities/" + record + ".html")
        expect(page.locator("h1")).to_have_text(name)
        expect(page.get_by_text("Community ID", exact=True)).to_be_visible()
        browser.close()
    print(
        f"CommunityMech: {len(vectors)} rows, desktop/mobile native acceptance, static detail HTTP 200 with the matching heading and Community ID field"
    )


def check_culture(origin, repo):
    url = origin + "/CultureMech/app/browser.html?content-citations=present"
    rows = json.loads((repo / "app/recipes.json").read_text())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 390, "height": 840})
        require_document(page.goto(url), origin, urlsplit(url).path)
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
        assert set(links.evaluate_all("links => links.map(a => a.href)")) == {
            origin + "/CultureMech/pages/" + path for path in expected
        }
        expect(
            page.locator(
                '.result-item [data-feature="citations"][data-state="present"]'
            )
        ).to_have_count(len(expected))
        first_path = links.first.evaluate("a => a.pathname")
        identifier = next(
            row["id"]
            for row in rows
            if "/CultureMech/pages/" + row["html_page"] == first_path
        )
        follow_document(page, links.first, origin, first_path)
        expect(page.locator("header .curie")).to_have_text(identifier)
        page.go_back()
        expect(links).to_have_count(len(expected))
        static = browser.new_page(java_script_enabled=False)
        require_document(static.goto(url), origin, urlsplit(url).path)
        follow_document(
            static,
            static.locator("noscript a"),
            origin,
            "/CultureMech/pages/normalized/index.html",
        )
        expect(static.locator("h1")).to_have_text("CultureMech — Media index")
        expect(static.locator(".medium-index .mech-content-strip")).to_have_count(
            len(rows), timeout=120000
        )
        browser.close()
    print(
        f"CultureMech: {len(expected)} publication-tag matches, detail HTTP 200 with source ID and back, static index HTTP 200 with its heading and {len(rows)} strips"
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
        require_document(page.goto(url), origin, urlsplit(url).path)
        control = page.locator('[data-content-filter="review"]')
        control.select_option("unassessed")
        expect(page.locator("#result-count")).to_contain_text(f"{expected:,} matching")
        expect(page.locator("#results tbody .mech-content-strip")).to_have_count(
            min(50, expected)
        )
        page.reload()
        expect(control).to_have_value("unassessed")
        static = browser.new_page(java_script_enabled=False)
        require_document(static.goto(url), origin, urlsplit(url).path)
        follow_document(
            static,
            static.get_by_role("link", name="Browse without JavaScript"),
            origin,
            "/EdgeMech/catalogue/1.html",
        )
        expect(static.locator("tbody .mech-content-strip")).to_have_count(
            min(100, len(rows))
        )
        browser.close()
    print(
        f"EdgeMech: {expected:,} unassessed matches, reload, and static catalogue navigation"
    )


def check_assets(origin, project, reference, route):
    """Compare published standalone or inline assets with the exact local release."""
    inline = route.endswith(".html")
    document = None
    if inline:
        path = f"/{project}/{route}"
        with urlopen(origin + path, timeout=60) as response:
            require_location(response.geturl(), origin, path)
            document = response.read()
    for name in ("record-facets.js", "record-facets.css"):
        expected = (reference / name).read_bytes()
        assert expected, f"empty reference asset {project}/{name}"
        if inline:
            assert document.count(expected) == 1, f"{project} embedded {name} differs"
        else:
            path = f"/{project}/{route}{name}"
            with urlopen(origin + path, timeout=60) as response:
                require_location(response.geturl(), origin, path)
                assert response.read() == expected, f"{project} published {name} differs"
        print(f"{project} {name} SHA-256 {hashlib.sha256(expected).hexdigest()}")


def check_selected(args, origin):
    for project, source, route in (
        ("AssayMech", args.assay, "assets/"),
        ("CofactorMech", args.cofactor, "assets/"),
        ("CommunityMech", args.community, "browser.html"),
        ("CultureMech", args.culture, "app/"),
        ("EdgeMech", args.edge, ""),
    ):
        if source:
            reference = (
                source if project == "EdgeMech"
                else source / "src" / project.lower() / "claw_facets"
            )
            check_assets(origin, project, reference, route)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assay", "cofactor", "community", "culture", "edge"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--origin", help="HTTP(S) origin serving the five project paths")
    args = parser.parse_args()
    if not any((args.assay, args.cofactor, args.community, args.culture, args.edge)):
        parser.error("provide at least one candidate")
    if args.origin is not None:
        origin = urlsplit(args.origin)
        if (
            origin.scheme not in ("http", "https")
            or not origin.hostname
            or origin.username is not None
            or origin.password is not None
            or origin.path not in ("", "/")
            or origin.query
            or origin.fragment
        ):
            parser.error(
                "--origin requires an HTTP(S) origin such as https://culturebotai.github.io"
            )
        check_selected(args, f"{origin.scheme}://{origin.netloc}")
        return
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
                check_selected(args, origin)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
