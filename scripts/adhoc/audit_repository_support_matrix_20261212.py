"""Verify the 2026-12-12 support matrix for the hub's repository issue audit.

Inputs: downloaded Pages HTML and the pinned hub manifest JSON. Output: counts
by repository, followed by totals. Reads local inputs without contacting GitHub.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from xml.etree import ElementTree


def inspect(page, snapshot):
    tables = re.findall(r'<table class="fleet-caps">.*?</table>', page, re.DOTALL)
    if len(tables) != 1:
        raise ValueError(f"Expected one support matrix, found {len(tables)}")
    table = ElementTree.fromstring(tables[0])
    statuses = {"e": "enabled", "d": "disabled", "n": "not_applicable", "u": "undeclared"}
    columns = list(snapshot["capability_catalogue"])
    headings = ["".join(th.itertext()).strip() for th in table.findall("thead/tr/th")]
    expected = ["Mech"] + [key.replace("_", " ") for key in columns]
    if [h.lower().replace("-", " ") for h in headings] != [h.lower() for h in expected]:
        raise ValueError("Published column headings differ from the pinned catalogue")
    counts = {}
    for tr in table.findall("tbody/tr"):
        name = tr.findtext("th")
        if name in counts or name not in snapshot["mechs"]:
            raise ValueError(f"Unexpected or repeated repository row: {name}")
        cells = tr.findall("td")
        if len(cells) != len(columns):
            raise ValueError(f"Unexpected cell count for {name}: {len(cells)}")
        counts[name] = Counter()
        for column, heading, cell in zip(columns, headings[1:], cells):
            markers = cell.findall("i")
            if len(markers) != 1:
                raise ValueError(f"Expected one status marker in {name}/{column}")
            marker = markers[0]
            declaration = snapshot["mechs"][name]["capabilities"][column]
            status = statuses[marker.attrib["class"]]
            label = f"{heading}: {status.replace('_', ' ')}"
            reason = declaration.get("reason") or ""
            if not isinstance(reason, str):
                raise ValueError(f"Invalid reason for {name}/{column}")
            reason = reason.strip()
            if declaration["status"] in {"disabled", "not_applicable"} and not reason:
                raise ValueError(f"Missing reason for {name}/{column}")
            if reason:
                label += ". " + reason
            if status != declaration["status"] or any(
                marker.get(attr) != label for attr in ("title", "aria-label")
            ):
                raise ValueError(f"Published status or explanation differs for {name}/{column}")
            counts[name][status] += 1
    if counts.keys() != snapshot["mechs"].keys():
        raise ValueError("Published rows differ from the pinned manifest")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", type=Path)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    counts = inspect(args.page.read_text(), json.loads(args.snapshot.read_text()))
    print("Repository\tEnabled\tDisabled\tNot applicable\tUndeclared")
    total = Counter()
    for name, row in counts.items():
        total.update(row)
        print(name, row["enabled"], row["disabled"], row["not_applicable"], row["undeclared"], sep="\t")
    print("All", total["enabled"], total["disabled"], total["not_applicable"], total["undeclared"], sep="\t")


if __name__ == "__main__":
    main()
