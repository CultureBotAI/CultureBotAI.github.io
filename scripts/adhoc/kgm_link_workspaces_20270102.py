"""2027-01-02 KGM link rollout. Read kgm_sites head snapshots and coverage, prepare isolated native branches."""

import argparse
import json
from pathlib import Path
import subprocess

BRANCH = "feature/kgm-reference-map-link-20270102"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()


def prepare(source, work, repo, sha):
    clone = work / "sites-src" / repo
    if not clone.exists():
        git(source, "clone", "--quiet", "--shared", "--no-checkout", source / repo, clone)
        git(clone, "remote", "set-url", "origin", f"https://github.com/CultureBotAI/{repo}.git")
        git(clone, "fetch", "--quiet", "--no-tags", "origin", sha)
        if repo == "CMMMech":
            # Review bundles can refer to tagged pre-squash revisions outside main.
            git(
                clone,
                "fetch",
                "--quiet",
                "--no-tags",
                "origin",
                "refs/tags/review-base/*:refs/tags/review-base/*",
            )
        if repo == "PathwayMech":
            git(
                clone,
                "sparse-checkout",
                "set",
                "--cone",
                "src",
                "scripts",
                "tests",
                "conf",
                ".github",
                "schema",
                "app",
                "workflow",
                "data",
                "curation",
                "history",
                "reviews",
                "templates",
                "pages",
            )
        git(clone, "checkout", "--quiet", "-b", BRANCH, sha)
    if git(clone, "rev-parse", "HEAD") != sha or git(clone, "branch", "--show-current") != BRANCH:
        raise ValueError(repo)
    print(repo, sha, "ready", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("work", type=Path)
    p.add_argument("repos", nargs="+")
    p.add_argument("--prepare", action="store_true")
    args = p.parse_args()
    heads = dict(
        row.split()
        for row in (args.work / "sites").read_text().splitlines()
        if row and not row.startswith(" ")
    )
    for name in args.repos:
        if not json.loads((args.work / "matched" / (name + ".json")).read_text())["included"]:
            raise ValueError("Not qualified: " + name)
        if args.prepare:
            prepare(args.source, args.work, name, heads[name])
        else:
            print(name, heads[name])
