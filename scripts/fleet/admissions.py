"""Record first main-branch fleet entries for the public X-Mech directory.

Input: full CLAW history through the pinned manifest. Output: admissions.json
or a one-commit verification. Excludes nonpublic entries. 2026-12-30.
"""
import argparse
from datetime import datetime, timezone
import json
import re
import subprocess

from participation import DATA, eligibility, registry_state


def history(root, manifest, latest=False):
    roles = eligibility(manifest["mechs"], registry_state())
    admitted = {name for name, features in roles.items() if "admissions" in features}
    source = manifest["source"]
    repo = {m["github"].lower(): name for name, m in manifest["mechs"].items() if name in admitted}
    cmd = ["git", "-C", root]
    # A different branch in this clone may be shallow. Verify that the
    # pinned first-parent chain reaches an actual root commit.
    oldest = subprocess.check_output(cmd + ["rev-list", "--max-parents=0", "--first-parent",
                                            source["revision"]], text=True).strip()
    header = subprocess.check_output(cmd + ["cat-file", "commit", oldest]).split(b"\n\n")[0]
    if b"\nparent " in header:
        raise ValueError("A full CLAW history is required for admission dates")
    path = "src/kg_microbe_fleet/fleet.yaml"
    output = subprocess.check_output(cmd + ["log", "--first-parent", "--diff-merges=first-parent", "--format=REV %H %cI",
                                           "-U0", "--no-color", "--no-ext-diff",
                                           *(["-1"] if latest else []), source["revision"], "--", path],
                                     text=True)
    dates = {}
    for line in output.splitlines():
        if line.startswith("REV "):
            _, sha, date = line.split()
            day = datetime.fromisoformat(date).astimezone(timezone.utc).date().isoformat()
        match = re.fullmatch(r"\+    github: ([\w.-]+/[\w.-]+)\s*", line)
        if match and (name := repo.get(match[1].lower())):
            # Newest first. The oldest addition wins over later reformatting.
            dates[name] = {"date": day, "revision": sha}
    if not latest and set(dates) != admitted:
        raise ValueError("Could not verify one admission per public member")
    return dates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claw-root", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--latest", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    rows = history(args.claw_root, json.loads((DATA / "manifest.json").read_text()), args.latest)
    target = DATA / "admissions.json"
    if args.write:
        target.write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    elif not args.latest and rows != json.loads(target.read_text()):
        raise SystemExit("Refresh CLAW admission evidence")
    for name, row in rows.items():
        print(name, row["date"], row["revision"])


if __name__ == "__main__":
    main()
