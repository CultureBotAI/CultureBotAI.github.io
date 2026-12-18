"""Hub #759, 2026-12-17. Repair only census record bases and affected cell hashes.

Read saved cells, overlaps, summaries and the two local Git trees at their pins.
Dry run by default. Use --only cells/CultureMech--CHEBI.json --apply first.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets/fleet"
DATA = ROOT / "_fleet/data"
sys.path.insert(0, str(ROOT / "scripts/fleet"))
from build_subsets import GH, record_base
from roots import mech_root

NAMES = {"CultureMech", "MediaIngredientMech"}


def publish(changes):
    """Stage all bytes, replace each file atomically, roll back caught failures."""
    with tempfile.TemporaryDirectory(dir=ROOT) as staging:
        files = []
        for i, (path, raw) in enumerate(changes.items()):
            new = Path(staging) / f"{i}.new"
            old = Path(staging) / f"{i}.old"
            old.write_bytes(path.read_bytes())
            new.write_bytes(raw)
            if new.read_bytes() != raw:
                raise OSError(f"Staging failed for {path}")
            files.append((path, new, old))
        try:
            for path, new, old in files:
                os.replace(new, path)
                if path.read_bytes() != changes[path]:
                    raise OSError(f"Write verification failed for {path}")
        except BaseException:
            for path, new, old in reversed(files):
                if not new.exists():
                    os.replace(old, path)
            raise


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
    cells_changed = False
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
                    doc["base"] = base
                    cells_changed = True
                    cells["cells"][key]["sha256"] = hashlib.sha256(raw).hexdigest()
                else:
                    doc["base"][name] = base
                if json.loads(raw) != doc:
                    raise ValueError(f"Unexpected change beyond record base in {path}")
                changes[path] = raw
    if not trees:
        parser.error("Choose a CultureMech or MediaIngredientMech asset")
    print(f"Verified {len(checked)} distinct records. {len(changes)} assets need new bases.")
    if cells_changed:
        changes[summary_path] = (json.dumps(cells, indent=1) + "\n").encode()
    if args.apply and changes:
        publish(changes)


if __name__ == "__main__":
    main()
