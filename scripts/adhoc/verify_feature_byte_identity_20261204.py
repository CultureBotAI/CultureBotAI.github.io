#!/usr/bin/env python3
"""Reconcile 24 historical feature verdicts against unchanged Pages assets.

Inputs: December 4 live-route receipt, November 19 audit, local Mech Git objects.
Output: per-criterion verification with the served blob and its baseline proof.
Serves the December hub refresh PR.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / "_fleet/reviews/site-features-20261119"
OBS = ROOT / "_fleet/reviews/site-features-20261204"
NAMES = ("AntibioticMech", "HabitatMech", "NaturalProductMech", "TraitMech")


def git(clone, *args):
    return subprocess.check_output(["git", "-C", str(clone), *args], text=True).strip()


def input_json(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mech", choices=NAMES)
    parser.add_argument("--mechs-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    name = args.mech
    clone = args.mechs_root / name
    config = input_json(ROOT / "_fleet/data/site_features.json")["mechs"][name]
    old_data = input_json(OBS / f"{name}.json")
    old, new = old_data["baseline_revision"], old_data["deployment_after"]["sha"]
    repo = config["repository"]
    origin = git(clone, "remote", "get-url", "origin").removesuffix(".git")
    if origin != repo:
        raise ValueError(f"Wrong origin {origin!r}; expected {repo!r}")
    changed = git(clone, "diff", "--name-only", old, new, "--", "pages", "index.html").splitlines()
    expected = ["pages/term-requests.html"] if name == "HabitatMech" else []
    if changed != expected:
        raise ValueError(f"Additional changed site inputs require a live review: {changed}")
    group = {"TraitMech":"root", "NaturalProductMech":"group-b"}.get(name, "group-a")
    baseline_name = "evidence.json" if group == "group-b" else "proposals.json"
    baseline = input_json(OLD / group / baseline_name)[name]["features"]
    if set(baseline) != set(config["features"]):
        raise ValueError("Feature catalogue differs from November baseline")
    if args.plan:
        print(f"{name}: {len(baseline)} criteria; changed published paths: {changed}")
        return
    result = {"mech": name, "baseline":old, "revision":new, "changed_published_paths":changed,
              "baseline_pages_tree":git(clone, "rev-parse", f"{old}:pages"),
              "current_pages_tree":git(clone, "rev-parse", f"{new}:pages"),
              "baseline_evidence":str((OLD / group / baseline_name).relative_to(ROOT)),
              "resources":{}, "features":{}}
    for key, value in config["features"].items():
        url = value["url"].split("?")[0].split("#")[0]
        name_in_repo = unquote(urlsplit(url).path.removeprefix(f"/{name}/"))
        if not name_in_repo or name_in_repo.endswith("/"):
            name_in_repo += "index.html"
        if name_in_repo in changed or not name_in_repo.startswith("pages/"):
            raise ValueError(f"Changed or unexpected evidence target: {name_in_repo}")
        if url not in result["resources"]:
            previous = git(clone, "rev-parse", f"{old}:{name_in_repo}")
            current = git(clone, "rev-parse", f"{new}:{name_in_repo}")
            with urlopen(url, timeout=45) as response:
                content = response.read()
            git_blob = hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
            if not previous == current == git_blob:
                raise ValueError(f"Evidence HTML differs from the prior deployed blob at {url}")
            result["resources"][url] = {"path":name_in_repo, "git_blob":git_blob, "bytes":len(content)}
        result["features"][key] = {"status":value["status"], "resource":url,
                                    "prior_evidence":baseline[key].get("evidence", baseline[key].get("locator"))}
    with args.output.open("x") as target:
        json.dump(result, target, indent=2)
        target.write("\n")
    assert result == input_json(args.output)
    print(f"{name}: verified {len(result['features'])} criteria and {len(result['resources'])} unique URLs")


if __name__ == "__main__":
    main()
