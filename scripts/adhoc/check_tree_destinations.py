"""Verify local PTM-style tree exports for the X-Mech directory (2026-12-15).

Input is a native generated tree HTML file. Print checked record and category counts.
"""

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class SnapshotParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.collect = False
        self.parts = []

    def handle_starttag(self, tag, attrs):
        self.collect = tag == "script" and dict(attrs).get("id") == "tree-records"

    def handle_data(self, text):
        if self.collect:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag == "script":
            self.collect = False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    args = parser.parse_args()
    document = SnapshotParser()
    document.feed(args.html.read_text(encoding="utf-8"))
    rows = json.loads("".join(document.parts))
    ids = set()
    categories = set()
    for row in rows:
        identifier = row["id"]
        if not identifier or identifier in ids or not row["label"] or not row["categories"]:
            raise ValueError(f"Incomplete or duplicate record {identifier!r}")
        ids.add(identifier)
        categories.update((row["group"], category) for category in row["categories"] if category)
        relative = urlsplit(row["url"])
        if relative.scheme or relative.netloc or relative.path.startswith("/"):
            raise ValueError(f"Expected native relative destination for {identifier}")
        target = (args.html.parent / unquote(relative.path)).resolve()
        if not target.is_relative_to(args.html.parent.resolve()) or not target.is_file():
            raise ValueError(f"Missing native record {target} for {identifier}")
    print(f"{args.html}: {len(ids)} distinct records, {len(categories)} distinct group/category pairs")


if __name__ == "__main__":
    main()
