"""Verify local PTM-style tree exports for the X-Mech directory (2026-12-15).

Input is a native generated tree HTML file. Print checked record and category counts.
"""

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit


class SnapshotParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.collect = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        self.collect = tag == "script" and dict(attrs).get("id") in {"tree-records", "mech-tree-data"}

    def handle_data(self, text):
        if self.collect:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag == "script":
            self.collect = False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("--project-root", type=Path, help="Local directory published at --site-url")
    parser.add_argument("--site-url", help="Public project root, needed for absolute project links")
    args = parser.parse_args()
    if bool(args.project_root) != bool(args.site_url):
        parser.error("Pass --project-root and --site-url together")
    root = (args.project_root or args.html.parent).resolve()
    site = (args.site_url or "https://local.invalid/").rstrip("/") + "/"
    base = urlsplit(site)
    page = urljoin(site, args.html.resolve().relative_to(root).as_posix())
    document = SnapshotParser()
    document.feed(args.html.read_text(encoding="utf-8"))
    if not document.parts:
        parser.error("Expected an embedded tree-records or mech-tree-data payload")
    payload = json.loads("".join(document.parts))
    rows = payload["records"] if isinstance(payload, dict) else payload
    ids = set()
    categories = set()
    for row in rows:
        identifier = row["id"]
        if not identifier or identifier in ids or not row["label"] or not row["categories"]:
            raise ValueError(f"Incomplete or duplicate record {identifier!r}")
        ids.add(identifier)
        categories.update((row["group"], category) for category in row["categories"] if category)
        destination = urlsplit(urljoin(page, row["url"]))
        if (destination.scheme, destination.netloc) != (base.scheme, base.netloc) or not destination.path.startswith(base.path):
            raise ValueError(f"Destination outside the project for {identifier}")
        target = (root / unquote(destination.path[len(base.path):])).resolve()
        if target.is_dir():
            target = (target / "index.html").resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise ValueError(f"Missing native record {target} for {identifier}")
    print(f"{args.html}: {len(ids)} distinct records, {len(categories)} distinct group/category pairs")


if __name__ == "__main__":
    main()
