"""December 20, 2026 hub refresh. Check changed public data and review receipts
against TraitMech aggregate-only rules. Verify recent links at the pinned Git
objects and served Pages routes. Inputs are SNAP and repository files. Prints
counts only. Use --plan, --screen, --recent HabitatMech, then --recent all.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
BASE = "039e1672dd4d60f015b0307c4f216e39a7289522"
snap = Path(os.environ["SNAP"])
os.environ["MECHS_ROOT"] = str(snap / "mechs")
sys.path.insert(0, str(ROOT / "scripts/fleet"))
import aggregate_only
import build_subsets
import roots


def screen():
    name = "TraitMech"
    aggregate_only.prepare(roots.mech_root(name), roots.record_documents(name),
                           build_subsets.record_identity)
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", "--diff-filter=ACMR", BASE], cwd=ROOT, text=True
    ).splitlines()
    count = 0
    for path in paths:
        if Path(path).suffix not in (".md", ".json", ".html", ".py", ".cjs"):
            continue
        if not aggregate_only.public_text((ROOT / path).read_text()):
            raise ValueError(f"Check aggregate-only disclosure in {path}")
        count += 1
    if count == 0:
        raise ValueError("Empty comparison")
    print(count, "changed files screened")


def recent(selection):
    terms = json.loads((ROOT / "_fleet/data/recent_terms.json").read_text())
    pins = json.loads((snap / "revisions.json").read_text())["mechs"]
    counts = {m["mech"]: m["records"] for m in json.loads(
        (ROOT / "_fleet/data/mech_stats.json").read_text())["mechs"]}
    if {m["mech"] for m in terms["mechs"]} != set(counts) or set(counts) != set(pins):
        raise ValueError("Recent roster or inventory is incomplete")
    files = routes = expected = 0
    for group in terms["mechs"]:
        name = group["mech"]
        if selection not in ("all", name):
            continue
        expected += min(terms["count_per_mech"], counts[name]) + len(group["updates"])
        for row in group["records"] + group["updates"]:
            parsed = urlsplit(row["url"])
            if parsed.scheme != "https" or group["source_revision"] != pins[name]["sha"]:
                raise ValueError(name)
            if parsed.netloc == "github.com":
                prefix = f'/CultureBotAI/{pins[name]["repo"]}/blob/{pins[name]["sha"]}/'
                if unquote(parsed.path) != prefix + row["path"]:
                    raise ValueError(f"Incorrect source for {name}")
                subprocess.run(["git", "-C", snap / "mechs" / name, "cat-file", "-e",
                                pins[name]["sha"] + ":" + row["path"]], check=True)
                files += 1
            elif parsed.netloc == "culturebotai.github.io" and parsed.path.lower().startswith("/" + name.lower() + "/"):
                body = subprocess.check_output(
                    ["curl", "-fsS", "--retry", "2", "--max-time", "40", row["url"]])
                if len(body) < 500 or b"<html" not in body.lower():
                    raise ValueError(f"Missing record page for {name}")
                routes += 1
            else:
                raise ValueError(f"Unexpected route for {name}")
        print(name, len(group["records"]), "additions and", len(group["updates"]), "edits verified")
    if not expected or files + routes != expected:
        raise ValueError("Missing recent additions")
    print(files, "Git paths and", routes, "Pages links including dynamic route shells")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE, help="Hub revision before the refresh")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--screen", action="store_true")
    mode.add_argument("--recent", choices=[*roots.ORDER, "all"])
    args = parser.parse_args()
    BASE = args.base
    if args.screen:
        screen()
    elif args.recent:
        recent(args.recent)
    else:
        print(len(roots.ORDER), "catalogues", len(roots.record_paths("TraitMech")), "traits")
