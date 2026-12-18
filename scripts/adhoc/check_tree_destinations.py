"""Verify local PTM-style tree exports for the X-Mech directory (2026-12-15).

Input is a native generated tree HTML file. Print checked record and category counts.
"""

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit


class SnapshotParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.collect = False
        self.saw_payload = False
        self.in_script = False
        self.parts = []
        self.in_paragraph = False
        self.explicit_empty = False

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.in_paragraph = True
        if tag == "script":
            self.in_script = True
            self.collect = dict(attrs).get("id") in {"tree-records", "mech-tree-data", "gap-records"}
            self.saw_payload |= self.collect

    def handle_data(self, text):
        if self.collect:
            self.parts.append(text)
        elif self.in_paragraph and not self.in_script and text.strip().startswith("GapMech has 0 curated records."):
            self.explicit_empty = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False
            self.collect = False
        elif tag == "p":
            self.in_paragraph = False


def origin(url):
    if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None:
        raise ValueError("Expected an absolute HTTP(S) URL without credentials")
    port = url.port if url.port is not None else {"http": 80, "https": 443}[url.scheme]
    return url.scheme, url.hostname, port


def verify(html, root, site, allow_empty=False):
    base = urlsplit(site)
    site_origin = origin(base)
    if "?" in site or "#" in site:
        raise ValueError("The site URL must be a project directory without a query or fragment")
    base = base._replace(path=base.path.rstrip("/") + "/")
    root, html = root.resolve(), html.resolve()
    homepage = (root / "index.html").resolve()
    page = urljoin(base.geturl(), quote(html.relative_to(root).as_posix()))
    document = SnapshotParser()
    document.feed(html.read_text(encoding="utf-8"))
    document.close()
    if not document.saw_payload:
        if allow_empty and document.explicit_empty:
            return 0, 0
        raise ValueError("Expected embedded tree records or a recognized, explicitly allowed empty registry")
    payload = json.loads("".join(document.parts))
    rows = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(rows, list) or (not rows and not allow_empty):
        raise ValueError("Expected a record list; pass --allow-empty to verify an empty registry")
    ids = set()
    categories = set()
    for row in rows:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) or not row[key].strip() for key in ("id", "label", "group", "url")
        ):
            raise ValueError("Each record needs a nonblank ID, label, group and URL")
        identifier = row["id"].strip()
        labels = row.get("categories")
        if not isinstance(labels, list) or not labels or any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError(f"Expected nonblank category names for {identifier}")
        if identifier in ids:
            raise ValueError(f"Duplicate record {identifier!r}")
        ids.add(identifier)
        categories.update((row["group"].strip(), label.strip()) for label in labels)
        destination = urlsplit(urljoin(page, row["url"].strip()))
        if destination.path == base.path.rstrip("/"):
            destination = destination._replace(path=base.path)
        if origin(destination) != site_origin or not destination.path.startswith(base.path):
            raise ValueError(f"Destination outside the project for {identifier}")
        target = (root / unquote(destination.path[len(base.path):])).resolve()
        if target.is_dir():
            target = (target / "index.html").resolve()
        if target == html:
            raise ValueError(f"{identifier} links to the tree itself")
        if target == homepage and not any(unquote(part).strip() for part in (destination.query, destination.fragment)):
            raise ValueError(f"{identifier} links to the project homepage without a record selector")
        if not target.is_relative_to(root) or not target.is_file():
            raise ValueError(f"Missing native record {target} for {identifier}")
    return len(ids), len(categories)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument("--project-root", type=Path, help="Local directory published at --site-url")
    parser.add_argument("--site-url", help="Public project root, needed for absolute project links")
    parser.add_argument("--allow-empty", action="store_true", help="Permit a declared zero-record export")
    args = parser.parse_args()
    if bool(args.project_root) != bool(args.site_url):
        parser.error("Pass --project-root and --site-url together")
    try:
        records, categories = verify(args.html, args.project_root or args.html.parent,
                                     args.site_url or "https://local.invalid/", args.allow_empty)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"{args.html}: {records} distinct records, {categories} distinct group/category pairs")


if __name__ == "__main__":
    main()
