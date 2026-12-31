"""X-Mech discovery rollout 2026-12-30. Inventory Pages owners and related work.

Read GitHub and local repository checkouts, never change them. Use --only for
a canary. Write one private inspection bundle per public member under --out.
"""

import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
MEMBERS = json.loads((ROOT / "_fleet/data/manifest.json").read_text())["mechs"]


def run(*args):
    return subprocess.check_output(args, text=True, timeout=90)


def inspect(name, root, output):
    repo = MEMBERS[name]["github"]
    if repo.lower() != "culturebotai/" + name.lower():
        raise ValueError(name)
    source = root / name
    origin = (
        run("git", "-C", source, "remote", "get-url", "origin")
        .strip()
        .removesuffix(".git")
    )
    if origin.lower() not in {
        "https://github.com/" + repo.lower(),
        "git@github.com:" + repo.lower(),
    }:
        raise ValueError(name + " origin mismatch")
    out = output / name
    out.mkdir(parents=True, exist_ok=True)

    def api(path):
        return json.loads(run("gh", "api", f"repos/{repo}/" + path))

    sha = api("commits/main")["sha"]
    files = api(f"git/trees/{sha}")
    top = {f["path"]: f["sha"] for f in files["tree"]}
    workflows = api(f"contents/.github/workflows?ref={sha}")
    deploys = api("deployments?environment=github-pages&per_page=1")
    checkout = run("git", "-C", source, "rev-parse", "HEAD").strip()
    cached = (
        subprocess.run(
            ["git", "-C", source, "cat-file", "-e", sha + "^{commit}"],
            stderr=subprocess.DEVNULL,
        ).returncode
        == 0
    )

    def read(path):
        if cached:
            return run("git", "-C", source, "show", f"{sha}:{path}")
        return run(
            "gh",
            "api",
            "-H",
            "Accept: application/vnd.github.raw+json",
            f"repos/{repo}/contents/{path}?ref={sha}",
        )

    pages = []
    for item in workflows:
        key = item["name"]
        if not re.search(r"(docs|pages|web|site|publish|deploy).*ya?ml$", key, re.I):
            continue
        code = read(item["path"])
        if re.search("pages|gh-deploy", code, re.I):
            (out / key).write_text(code)
            pages.append(key)
    for key in ("AGENTS.md", "CLAUDE.md"):
        if key in top:
            (out / key).write_text(read(key))
    search = json.loads(
        run(
            "gh",
            "api",
            "-X",
            "GET",
            "search/issues",
            "-f",
            f"q=repo:{repo} is:open in:title (SEO OR sitemap OR llms.txt OR discoverability OR canonical)",
            "-f",
            "per_page=100",
        )
    )
    issues = [
        [x["number"], x["title"]]
        for x in search["items"]
        if x["repository_url"].lower().endswith("/" + repo.lower())
        and re.search(
            "SEO|sitemap|llms.txt|discoverability|canonical URL", x["title"], re.I
        )
    ]
    result = dict(
        repo=repo,
        head=sha,
        checkout=checkout,
        cached=cached,
        workflows=pages,
        deployed=deploys[0]["sha"] if deploys else None,
        related=issues,
    )
    (out / "info.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        name, sha[:8], "cached" if cached else "fetch needed", pages, issues, flush=True
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--only", choices=sorted(MEMBERS))
    p.add_argument("--skip", choices=sorted(MEMBERS))
    a = p.parse_args()
    for mech in [a.only] if a.only else sorted(MEMBERS):
        if mech != a.skip:
            inspect(mech, a.root, a.out)
