"""2026-12-30 X-Mech participation PR. Exercise real sources in SNAP.

Read-only checks. Run --rna before the full build and --verify afterwards.
Print the verified counts. --activity independently compares the PR counts.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "_fleet/data"
sys.path.insert(0, str(ROOT / "scripts/fleet"))
if "SNAP" in os.environ:
    os.environ["MECHS_ROOT"] = str(Path(os.environ["SNAP"]) / "mechs")
import build_cells
import build_subsets as subsets
import mech_stats
import participation
import recent_terms
import roots


def rna():
    name = "RNATraitsMech"
    sha = roots.head(name)
    assert sha and sha == json.loads((Path(os.environ["SNAP"]) / "revisions.json").read_text())["mechs"][name]["sha"]
    subsets.MECHS[name] = dict(root=roots.mech_root(name), base=subsets.record_base(name, sha))
    assert mech_stats.review_census(name) == (4, 0, "status", sha)
    count, cells = build_cells._scan(name, source_revision=sha)
    assert count == 4
    assert {p: (row["occurrences"], row["total"]) for p, row in cells.items()} == {
        "PMID": (17, 4), "SO": (4, 3)}
    assert set(subsets.scan(name)["terms"]) == {"SO:0001008"}
    entry = recent_terms.recent_for_mech(name)
    assert len(entry["records"]) == 4 and entry["records"][0]["label"] == "UNCG tetraloop"
    assert entry["records"][0]["added_date"] == "2026-12-26"
    assert entry["updates"][0]["updated_date"] == "2026-12-25"
    print(name, sha, "4 records, 0 reviewed, 2 cells, 1 distinct SO term")
    for row in entry["records"]:
        print(row["id"], row["url"])


def read(stem):
    return json.loads((DATA / (stem + ".json")).read_text())


def verify():
    stats = read("mech_stats")
    fresh = read("recent_terms")
    state = participation.registry_state()
    manifest = read("manifest")["mechs"]
    decisions = participation.eligibility(manifest, state)
    active = {name for name, flags in decisions.items() if "census" in flags}
    assert set(read("fleet_data")["order"]) == active
    assert set(read("prefix_census")["_revisions"]) == active
    assert set(read("site_features")["mechs"]) | set(read("project_sites")) == set(manifest)
    assert {entry["mech"] for entry in fresh["mechs"]} == active
    assert {e["mech"] for e in stats["mechs"]} == active
    assert fresh["latest_across_suite"] == recent_terms.highlights(fresh["mechs"])
    assert fresh["latest_updates"] == recent_terms.highlights(fresh["mechs"], "updates")
    print(len(manifest), "projects,", len(active), "active inventories,",
          sum(len(row["records"]) for row in fresh["mechs"]), "recent records")
    print(sum(row["records"] for row in stats["mechs"]), "census records,",
          stats["merged_prs_total"], "merged PRs")


def activity():
    stats = read("mech_stats")
    rows = stats["mechs"] + stats["additional_repositories"]
    assert len(rows) == len(roots.public_members()) + 2
    query = "query { " + " ".join(
        f'r{i}:repository(owner:"CultureBotAI",name:"{row["repo"]}")'
        '{pullRequests(states:MERGED){totalCount}}' for i, row in enumerate(rows)) + " }"
    values = json.loads(subprocess.check_output(["gh", "api", "graphql", "-f", "query=" + query]))["data"]
    for i, row in enumerate(rows):
        actual = values[f"r{i}"]["pullRequests"]["totalCount"]
        if actual != row["merged_prs"]:
            raise ValueError((row, actual))
    print(len(rows), "repository totals independently verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--rna", action="store_true")
    options.add_argument("--activity", action="store_true")
    options.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.rna:
        rna()
    elif args.activity:
        activity()
    else:
        verify()
