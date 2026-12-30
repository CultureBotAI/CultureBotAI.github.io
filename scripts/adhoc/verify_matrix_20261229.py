"""X-Mech refresh after #806, 2026-12-29. Check the two website inputs as one.

Read the previous Git snapshot and new rows. Print column totals and changes.
--live verifies deployed revisions and evidence URL responses, not UI behavior.
Save console output privately. Run --only GapMech before a complete live pass.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urldefrag
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from check_updates import site_feature_check
from project_sites import project_sites
from roots import public_members

BASE = "d1abbeefd8cf959d15094068502bf90687854a7c"
DAY = "2026-12-29"


def baseline(name):
    return json.loads(subprocess.check_output(
        ["git", "show", f"{BASE}:_fleet/data/{name}.json"], cwd=ROOT))


def checked_rows(doc, projects):
    catalogues = doc["mechs"]
    overlap = catalogues.keys() & projects.keys()
    if overlap:
        raise ValueError(f"Duplicate website evidence for {sorted(overlap)}")
    if doc.get("checked_on") != DAY:
        raise ValueError("Unexpected catalogue audit date")
    for name, row in projects.items():
        if row.get("checked_on") != DAY:
            raise ValueError(f"Missing or stale project date for {name}")
    return catalogues | projects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=public_members())
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    old = baseline("site_features")
    before = old["mechs"] | baseline("project_sites")
    doc = json.loads((ROOT / "_fleet/data/site_features.json").read_text())
    rows = checked_rows(doc, project_sites())
    if doc["catalogue"] != old["catalogue"] or rows.keys() != public_members().keys():
        raise ValueError("Expected the same rubric and all public projects")
    names = [args.only] if args.only else sorted(rows)
    columns = {key: Counter() for key in doc["catalogue"]}
    failures = []
    links = set()
    for name in names:
        row = rows[name]
        if row.get("checked_on", doc["checked_on"]) != DAY:
            raise ValueError(f"Unexpected review date for {name}")
        if row["features"].keys() != columns.keys() or row["repository"] != before[name]["repository"]:
            raise ValueError(f"Inconsistent row for {name}")
        for key, verdict in row["features"].items():
            previous = before[name]["features"][key]["status"]
            status = verdict["status"]
            columns[key][status] += 1
            if previous != status:
                print(name, key, previous, "->", status)
            url = urldefrag(verdict["url"]).url
            if not url.startswith("https://culturebotai.github.io/" + name.lower() + "/") and not (
                    url.startswith("https://culturebotai.github.io/" + name + "/")):
                raise ValueError(f"Check evidence host and project for {name} {url}")
            links.add(url)
        if args.live:
            (result,) = site_feature_check({"mechs": {name: row}})
            print(*result, flush=True)
            if result[0] != "same":
                failures.append(result)
    for key, counts in columns.items():
        print(key, sorted(counts.items()))
    print(len(names), "sites,", len(names) * len(columns), "verdicts,", len(links), "unique URLs", flush=True)
    if args.live:
        for url in sorted(links):
            try:
                with urlopen(Request(url, method="HEAD"), timeout=30) as response:
                    if response.status != 200 or response.geturl() != url:
                        failures.append((url, response.status, response.geturl()))
            except OSError as exc:
                failures.append((url, str(exc)))
        if failures:
            raise SystemExit(f"Recheck {failures}")
        print("All deployments and evidence URLs verified")


if __name__ == "__main__":
    main()
