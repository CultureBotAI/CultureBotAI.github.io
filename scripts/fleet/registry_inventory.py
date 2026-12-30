"""Check the native public registries at exact Git hashes during acquisition."""
import argparse
import json
from pathlib import PurePosixPath
import subprocess

from participation import DATA, MEMBERS, REGISTRIES, STATE, eligibility


def count_files(name, tree, revision):
    pattern, = MEMBERS[name].paths
    directory = pattern.split("/*")[0]
    if tree.get("truncated") is not False or tree.get("sha") != revision:
        raise ValueError(f"{name}: incomplete or mismatched Git tree")
    if not any(r["type"] == "tree" and r["path"] == directory for r in tree["tree"]):
        raise ValueError(f"{name}: missing native registry directory {directory}")
    files = []
    for item in tree["tree"]:
        path = PurePosixPath(item["path"])
        if not path.is_relative_to(directory) or path.suffix != ".yaml":
            continue
        if (item["type"] != "blob" or item["mode"] not in ("100644", "100755")
                or any(part.startswith(".") for part in path.parts)
                or ("**" not in pattern and str(path.parent) != directory)):
            raise ValueError(f"{name}: unexpected record path {path}")
        files.append(path)
    return len(files)


def gh(route):
    return json.loads(subprocess.check_output(["gh", "api", route]))


def observe(name, repo, sha):
    if name not in REGISTRIES or repo != f"CultureBotAI/{name}":
        raise ValueError("Unexpected public registry")
    tree = gh(f"repos/{repo}/git/trees/{sha}?recursive=1")
    return {"source_revision": sha, "records": count_files(name, tree, sha)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--plan", action="store_true")
    options.add_argument("--only", choices=sorted(REGISTRIES))
    options.add_argument("--write", action="store_true")
    args = parser.parse_args()
    members = json.loads((DATA / "manifest.json").read_text())["mechs"]
    rows = {}
    for name in [args.only] if args.only else sorted(REGISTRIES):
        repo = members[name]["github"]
        if repo != "CultureBotAI/" + name:
            parser.error("Registry repository mismatch")
        if args.plan:
            print(name, MEMBERS[name].paths)
            continue
        sha = gh(f"repos/{repo}/commits/main")["sha"]
        rows[name] = observe(name, repo, sha)
        print(name, rows[name])
    if args.write:
        eligibility(members, rows)
        STATE.write_text(json.dumps(rows, indent=2) + "\n")
    elif not args.plan and not args.only and rows != json.loads(STATE.read_text()):
        raise SystemExit("Registry sources advanced. Refresh registry inventories and census.")


if __name__ == "__main__":
    main()
