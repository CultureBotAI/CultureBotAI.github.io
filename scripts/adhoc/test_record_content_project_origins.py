"""Check live release origin verification for hub #664/#686, 2026-12-12.

Serves synthetic release assets and an identical document on two loopback ports.
Run with Playwright and installed Chrome; unittest prints the pass/fail result.
"""

import tempfile
import threading
import unittest
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

from check_record_content_project_paths import check_assets, follow_document, require_document


ASSETS = {"record-facets.js": b"/* release */", "record-facets.css": b"/* style */"}
DETAIL = "/ExampleMech/records/entry.html"


class ReleaseHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == DETAIL:
            if self.server.redirect_detail:
                self.redirect(self.server.mirror + DETAIL)
                return
            body = b"<h1>Example entry</h1>"
        elif self.path == "/ExampleMech/index.html":
            body = (
                f'<a id="local" href="{DETAIL}">Local entry</a>'
                f'<a id="mirror" href="{self.server.mirror}{DETAIL}">Mirrored entry</a>'
            ).encode()
        elif self.path.startswith("/ExampleMech/assets/") and self.path.split("/")[-1] in ASSETS:
            if self.server.redirect_assets:
                self.redirect(self.server.mirror + self.path)
                return
            body = ASSETS[self.path.split("/")[-1]]
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if self.path.endswith(".html") else "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def redirect(self, destination):
        self.send_response(302)
        self.send_header("Location", destination)
        self.end_headers()

    def log_message(self, *args):
        pass


class ProjectOrigins(unittest.TestCase):
    def setUp(self):
        resources = self.enterContext(ExitStack())
        self.primary, mirror = [
            resources.enter_context(ThreadingHTTPServer(("127.0.0.1", 0), ReleaseHandler))
            for _ in range(2)
        ]
        self.origin = f"http://127.0.0.1:{self.primary.server_port}"
        self.mirror = f"http://127.0.0.1:{mirror.server_port}"
        for server in (self.primary, mirror):
            server.mirror = self.mirror
            server.redirect_assets = False
            server.redirect_detail = False
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            resources.callback(thread.join)
            resources.callback(server.shutdown)

    def test_browser_documents_stay_on_release_origin(self):
        with sync_playwright() as runner:
            browser = runner.chromium.launch(channel="chrome")
            try:
                page = browser.new_page()
                listing = self.origin + "/ExampleMech/index.html"
                page.goto(listing)
                follow_document(page, page.locator("#local"), self.origin, DETAIL)
                self.assertEqual(page.locator("h1").text_content(), "Example entry")
                for target in ("#mirror", "#local"):
                    with self.subTest(target=target):
                        self.primary.redirect_detail = target == "#local"
                        page.goto(listing)
                        with self.assertRaises(AssertionError):
                            follow_document(page, page.locator(target), self.origin, DETAIL)
                mirrored = page.goto(self.mirror + DETAIL)
                self.assertEqual(mirrored.status, 200)
                with self.assertRaises(AssertionError):
                    require_document(mirrored, self.origin, DETAIL)
            finally:
                browser.close()

    def test_redirected_assets_fail_even_when_bytes_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            reference = Path(tmp)
            for name, data in ASSETS.items():
                (reference / name).write_bytes(data)
            check_assets(self.origin, "ExampleMech", reference, "assets/")
            self.primary.redirect_assets = True
            with self.assertRaises(AssertionError):
                check_assets(self.origin, "ExampleMech", reference, "assets/")


if __name__ == "__main__":
    unittest.main()
