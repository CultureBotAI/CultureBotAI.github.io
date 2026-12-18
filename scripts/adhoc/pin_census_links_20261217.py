"""Hub #759, 2026-12-17. Repair only census record bases and affected cell hashes.

Read saved cells, overlaps, summaries and the two local Git trees at their pins.
Dry run by default. Use --only cells/CultureMech--CHEBI.json --apply first.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets/fleet"
DATA = ROOT / "_fleet/data"
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from build_subsets import GH, record_base
from roots import mech_root

NAMES = {"CultureMech", "MediaIngredientMech"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="One asset relative to assets/fleet")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    summary_path = DATA / "cells_summary.json"
    cells = json.loads(summary_path.read_bytes())
    edges = json.loads((DATA / "subsets_summary.json").read_bytes())
    pins = json.loads((DATA / "prefix_census.json").read_bytes())["_revisions"]
    if pins != cells["_revisions"] or pins != edges["_revisions"]:
        raise ValueError("Mismatched census revisions")
    paths = {f"cells/{key.replace('|', '--')}.json": key for key in cells["cells"]}
    paths.update({f"edges/{key.replace('|', '--')}.json": key for key in edges["edges"]})
    if args.only:
        paths = {args.only: paths[args.only]}
    changes = {}
    trees = {}
    checked = set()
    for relative, key in paths.items():
        if not NAMES.intersection(key.split("|")):
            continue
        path = ASSETS / relative
        raw = path.read_bytes()
        doc = json.loads(raw)
        cell = relative.startswith("cells/")
        if cell and hashlib.sha256(raw).hexdigest() != cells["cells"][key]["sha256"]:
            raise ValueError(f"Invalid initial digest for {path}")
        for side in (["mech"] if cell else ["a", "b"]):
            name = doc[side]
            if name not in NAMES:
                continue
            pin = pins[name]
            base = record_base(name, pin)
            old = base.replace(f"/blob/{pin}/", "/blob/main/")
            current = doc["base"] if cell else doc["base"][name]
            if current not in (old, base):
                raise ValueError(f"Unexpected base in {path}: {current}")
            if name not in trees:
                listing = subprocess.check_output([
                    "git", "-C", mech_root(name), "ls-tree", "-rz", "--name-only", pin,
                ])
                trees[name] = set(listing.decode().split("\0"))
            prefix = base.removeprefix(f"{GH}{name}/blob/{pin}/")
            rows = doc["records"] if cell else (r for term in doc["terms"] for r in term[side])
            for row in rows:
                target = prefix + unquote(row[0])
                if len(row) != 2 or target not in trees[name]:
                    raise ValueError(f"Unresolved {name} record in {path}: {target}")
                checked.add((name, target))
            if current == old:
                if raw.count(old.encode()) != 1:
                    raise ValueError(f"Ambiguous base in {path}")
                raw = raw.replace(old.encode(), base.encode())
                if cell:
                    cells["cells"][key]["sha256"] = hashlib.sha256(raw).hexdigest()
                changes[path] = raw
    if not trees:
        parser.error("Choose a CultureMech or MediaIngredientMech asset")
    print(f"Verified {len(checked)} distinct records. {len(changes)} assets need new bases.")
    if args.apply and changes:
        changes[summary_path] = (json.dumps(cells, indent=1) + "\n").encode()
        for path, raw in changes.items():
            path.write_bytes(raw)
            if path.read_bytes() != raw:
                raise OSError(f"Write verification failed for {path}")


if __name__ == "__main__":
    main()
