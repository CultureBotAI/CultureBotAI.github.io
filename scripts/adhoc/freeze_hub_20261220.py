"""2026-12-20 X-Mech refresh. Pin public GitHub main branches and materialize
isolated sparse clones. Inputs: refreshed manifest, local read-only object
stores and SNAP/claw. Outputs: SNAP/revisions.json, SNAP/mechs and check log.
Use --plan, then --pin, then --only AssayMech before --all.
"""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "scripts/fleet"))
import roots
from participation import REGISTRIES, eligibility
from registry_inventory import observe


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def git(path, *args):
    return run("git", "-C", path, *args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(roots.MECHS_ROOT))
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--plan", action="store_true")
    choice.add_argument("--pin", action="store_true")
    choice.add_argument("--only", choices=roots.ORDER)
    choice.add_argument("--all", action="store_true")
    args = parser.parse_args()
    snap = Path(os.environ["SNAP"]).resolve(strict=True)
    manifest = json.loads((root / "_fleet/data/manifest.json").read_text())
    claw = git(snap / "claw", "rev-parse", "HEAD")
    if manifest["source"]["revision"] != claw or not set(roots.ORDER) <= set(manifest["mechs"]):
        raise ValueError("Check the canonical manifest and CLAW revision")
    file = snap / "revisions.json"
    for name in roots.ORDER:
        if git(args.source / name, "rev-parse", "--is-shallow-repository") != "false":
            raise ValueError(f"{name} needs full history for recent entries")
    if args.plan:
        print(len(roots.ORDER), "local source histories available", claw)
        return
    if args.pin:
        query = "query { " + " ".join(
            f'{name}:repository(owner:"CultureBotAI",name:"{name}")'
            '{name defaultBranchRef{name target{... on Commit{oid committedDate}}}}'
            for name in sorted(set(roots.ORDER) | REGISTRIES)) + " }"
        response = json.loads(run("gh", "api", "graphql", "-f", "query=" + query))["data"]
        pins = {}
        inventories = {}
        for name in sorted(REGISTRIES):
            repo = manifest["mechs"][name]["github"]
            ref = response[name]["defaultBranchRef"]
            if ref["name"] != "main":
                raise ValueError(name)
            inventories[name] = observe(name, repo, ref["target"]["oid"])
        from participation import STATE
        roles = eligibility(manifest["mechs"], inventories)
        active = [m for m in roles if "census" in roles[m]]
        for name in active:
            item = response[name]
            ref = item["defaultBranchRef"]
            if item["name"].lower() != name.lower() or ref["name"] != "main":
                raise ValueError(name)
            pins[name] = dict(repo=item["name"], sha=ref["target"]["oid"],
                              commit_date=ref["target"]["committedDate"])
        frozen = dict(pinned_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                      mechs=pins, claw=claw)
        with file.open("x") as handle:
            json.dump(frozen, handle, indent=2)
        STATE.write_text(json.dumps(inventories, indent=2) + "\n")
        print(file, len(json.loads(file.read_text())["mechs"]), "repositories")
        return
    snapshot = json.loads(file.read_text())
    if snapshot["claw"] != claw or set(snapshot["mechs"]) != set(roots.ORDER):
        raise ValueError("Inconsistent snapshot")
    clones = snap / "mechs"
    clones.mkdir(exist_ok=True)
    roots.MECHS_ROOT = str(clones)
    for name in ([args.only] if args.only else roots.ORDER):
        row = snapshot["mechs"][name]
        sha = row["sha"]
        path = clones / name
        if not path.exists():
            run("git", "clone", "-q", "--shared", "--no-checkout", args.source / name, path)
        if subprocess.call(["git", "-C", path, "cat-file", "-e", sha + "^{commit}"]):
            git(path, "fetch", "-q", "--no-tags",
                f"https://github.com/CultureBotAI/{row['repo']}.git", sha)
        if git(path, "rev-parse", "--is-shallow-repository") != "false":
            raise ValueError(name)
        dirs = set(roots._record_dirs(name)) | {"src"}
        if name == "HabitatMech":
            dirs.add("pages/habitats")
        git(path, "sparse-checkout", "set", "--cone", *sorted(dirs))
        git(path, "checkout", "-q", "--detach", sha)
        paths = roots.record_paths(name)
        if roots.revision(name, paths=paths) != sha:
            raise ValueError(f"{name} has incomplete or modified records")
        if git(path, "show", "-s", "--format=%ct", sha) != str(int(
                dt.datetime.fromisoformat(row["commit_date"]).timestamp())):
            raise ValueError("Commit date mismatch for " + name)
        print(name, sha, roots.record_count(name, paths=paths), "records verified", flush=True)


if __name__ == "__main__":
    main()
